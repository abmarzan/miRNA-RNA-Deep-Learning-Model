import base64, hashlib, os, secrets, sys, tempfile
from urllib.parse import parse_qs, urlsplit
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app
from seedscope_account.settings import Settings


class Resp:
    def __init__(self, code, js): self.status_code, self._js, self.ok = code, js, code == 200
    def json(self): return self._js


class FakeHTTP:
    """Plays both providers: token + userinfo keyed by host."""
    def __init__(self): self.calls = []
    def get(self, url, headers=None, timeout=None):
        self.calls.append(("GET", url))
        if "well-known" in url: return Resp(404, {})
        if url.startswith("https://openidconnect.googleapis.com/"):
            return Resp(200, {"sub": "1234567890", "name": "Ada Google", "picture": "https://lh3.googleusercontent.com/a"})
        if url.startswith("https://huggingface.co/oauth/userinfo"):
            return Resp(200, {"sub": "1234567890", "preferred_username": "ada", "name": "Ada HF"})
        return Resp(404, {})
    def post(self, url, data=None, auth=None, headers=None, timeout=None):
        self.calls.append(("POST", url, data.get("redirect_uri"), bool(data.get("code_verifier"))))
        return Resp(200, {"access_token": "at-" + urlsplit(url).netloc})


def b64u(b): return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


s = Settings(session_secret="x" * 40, oauth_client_id="hf-id", oauth_client_secret="hf-secret",
             public_url="https://abmarzan-seedscope.hf.space", google_client_id="g-id", google_client_secret="g-secret",
             google_public_url="https://api.marzan.org", storage_backend="local", data_dir=tempfile.mkdtemp(),
             allowed_origins=("https://marzan.org",))
http = FakeHTTP()
app = create_app(s, http=http)
c = app.test_client()

st = c.get("/account/status").get_json()
assert st["accounts_ready"] and st["providers"] == ["huggingface", "google"], st
print("status ok:", st["providers"], st["problems"])


def sign_in(provider, host):
    verifier = secrets.token_urlsafe(32)
    challenge = b64u(hashlib.sha256(verifier.encode()).digest())
    ret = "https://marzan.org/seedscope/"
    q = {"return_to": ret, "challenge": challenge}
    if provider: q["provider"] = provider
    r = c.get("/account/login", query_string=q, base_url=f"https://{host}")
    if r.status_code == 302 and urlsplit(r.location).netloc == "api.marzan.org" and host != "api.marzan.org":
        print("  hop to", urlsplit(r.location).netloc)
        host = "api.marzan.org"
        r = c.get(r.location, base_url=f"https://{host}")
    assert r.status_code == 302, r.status_code
    auth = urlsplit(r.location)
    aq = parse_qs(auth.query)
    print("  authorize at", auth.netloc + auth.path, "redirect_uri", aq["redirect_uri"][0], "prompt", aq.get("prompt"))
    cb = urlsplit(aq["redirect_uri"][0])
    r2 = c.get(cb.path, query_string={"code": "abc", "state": aq["state"][0]}, base_url=f"https://{cb.netloc}")
    assert r2.status_code == 302, (r2.status_code, r2.data[:300])
    back = parse_qs(urlsplit(r2.location).query)
    assert "ss_login" in back, r2.location
    r3 = c.post("/account/session", json={"code": back["ss_login"][0], "verifier": verifier},
                headers={"Origin": "https://marzan.org"}, base_url="https://abmarzan-seedscope.hf.space")
    assert r3.status_code == 200, r3.data
    return r3.get_json()


g = sign_in("google", "abmarzan-seedscope.hf.space")
print("google user:", g["user"])
h = sign_in(None, "abmarzan-seedscope.hf.space")
print("hf user:", h["user"])
assert g["user"]["id"] != h["user"]["id"], "same sub at two providers must be two accounts"
assert g["user"]["provider"] == "google" and h["user"]["provider"] == "huggingface"

# HF uid unchanged from the pre-Google formula (existing accounts keep working)
from seedscope_account.service import uid_for_sub
assert h["user"]["id"] == uid_for_sub("1234567890")

# token from Google sign-in works on the API
me = c.get("/account/me", headers={"Authorization": "Bearer " + g["token"], "Origin": "https://marzan.org"})
assert me.status_code == 200 and me.get_json()["user"]["name"] == "Ada Google", me.data
# cross-provider state replay is refused
verifier = secrets.token_urlsafe(32)
r = c.get("/account/login", query_string={"return_to": "https://marzan.org/seedscope/x", "challenge": b64u(hashlib.sha256(verifier.encode()).digest())},
          base_url="https://abmarzan-seedscope.hf.space")
state = parse_qs(urlsplit(r.location).query)["state"][0]
bad = c.get("/login/google/callback", query_string={"code": "x", "state": state}, base_url="https://api.marzan.org")
assert bad.status_code == 400, bad.status_code
# sign-in only returns to /seedscope/ pages
ch = b64u(hashlib.sha256(b"v"*43).digest())
assert c.get("/account/login", query_string={"return_to": "https://marzan.org/right4-dashboard/", "challenge": ch}, base_url="https://abmarzan-seedscope.hf.space").status_code == 400
assert c.get("/account/login", query_string={"return_to": "https://marzan.org/seedscope/", "challenge": ch}, base_url="https://abmarzan-seedscope.hf.space").status_code == 302
# unknown provider refused
assert c.get("/account/login", query_string={"provider": "evil"}).status_code == 400
# Google token requests used the api.marzan.org redirect and PKCE
gpost = [x for x in http.calls if x[0] == "POST" and "googleapis" in x[1]][0]
assert gpost[2] == "https://api.marzan.org/login/google/callback" and gpost[3]

# Google not configured -> status lists only HF, google login 503
s2 = Settings(session_secret="x" * 40, oauth_client_id="hf-id", oauth_client_secret="hf-secret",
              public_url="https://abmarzan-seedscope.hf.space", storage_backend="local", data_dir=tempfile.mkdtemp(),
              allowed_origins=("https://marzan.org",))
c2 = create_app(s2, http=FakeHTTP()).test_client()
assert c2.get("/account/status").get_json()["providers"] == ["huggingface"]
assert c2.get("/account/login", query_string={"provider": "google"}).status_code == 503
# Google only: HF sign-in off, Google on, status lists only google
s3 = Settings(session_secret="x" * 40, oauth_client_id="hf-id", oauth_client_secret="hf-secret",
              public_url="https://abmarzan-seedscope.hf.space", google_client_id="g-id", google_client_secret="g-secret",
              google_public_url="https://api.marzan.org", storage_backend="local", data_dir=tempfile.mkdtemp(),
              allowed_origins=("https://marzan.org",), signin_providers=("google",))
app = create_app(s3, http=FakeHTTP()); c = app.test_client()
assert c.get("/account/status").get_json()["providers"] == ["google"]
v = secrets.token_urlsafe(32); ch = b64u(hashlib.sha256(v.encode()).digest())
assert c.get("/account/login", query_string={"return_to": "https://marzan.org/seedscope/x", "challenge": ch}).status_code == 503
g3 = sign_in("google", "abmarzan-seedscope.hf.space")
assert g3["user"]["provider"] == "google"
from seedscope_account.settings import Settings as S2
os.environ["SIGNIN_PROVIDERS"] = "google"; assert S2.from_env().signin_providers == ("google",)
del os.environ["SIGNIN_PROVIDERS"]; assert S2.from_env().signin_providers == ("huggingface", "google")
print("ALL TESTS PASSED")
