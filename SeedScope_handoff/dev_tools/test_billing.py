import hashlib, hmac, json, sys, tempfile
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app
from seedscope_account.settings import Settings

SECRET = "whsec-test-123"


class Resp:
    def __init__(self, code, js): self.status_code, self._js, self.content = code, js, b"x"
    def json(self): return self._js


class FakeLS:
    def __init__(self): self.calls = []
    def request(self, method, url, json=None, headers=None, timeout=None):
        self.calls.append((method, url, json, headers.get("Authorization")))
        if method == "POST" and url.endswith("/checkouts"):
            return Resp(201, {"data": {"attributes": {"url": "https://seedscope.lemonsqueezy.com/checkout/custom/abc"}}})
        if method == "GET" and "/subscriptions/" in url:
            return Resp(200, {"data": {"attributes": {"urls": {"customer_portal": "https://seedscope.lemonsqueezy.com/billing?sig=1"}}}})
        if method == "DELETE":
            return Resp(200, {})
        return Resp(404, {})


ls = FakeLS()
s = Settings(session_secret="z" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://abmarzan-seedscope.hf.space",
             ls_api_key="key", ls_webhook_secret=SECRET, ls_store_id="42", ls_variant_monthly="101", ls_variant_yearly="202")
app = create_app(s, http=ls)
c = app.test_client()
svc = app.extensions["seedscope"]["service"]
prof = svc.upsert_user({"sub": "g-9", "name": "Ada"}, provider="google"); uid = prof["uid"]
tok, _ = svc.create_session(uid)
H = {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}

st = c.get("/account/status").get_json()
assert st["billing"] == {"enabled": True, "plans": ["monthly", "yearly"]}, st

# checkout: uid set by the server, variant limited, redirect to the site
r = c.post("/account/billing/checkout", json={"plan": "yearly"}, headers=H)
assert r.status_code == 200 and r.get_json()["url"].startswith("https://"), r.data
m, url, body, auth = ls.calls[-1]
assert body["data"]["attributes"]["checkout_data"]["custom"] == {"uid": uid}
assert body["data"]["relationships"]["variant"]["data"]["id"] == "202"
assert body["data"]["attributes"]["product_options"]["enabled_variants"] == [202]
assert auth == "Bearer key"
assert c.post("/account/billing/checkout", json={"plan": "lifetime"}, headers=H).status_code == 400
assert c.post("/account/billing/checkout", json={"plan": "monthly"}).status_code == 401   # not signed in


def hook(event, status, updated, sub="777", variant=101, custom_uid=None, test=False, ends=None, sign=True, secret=SECRET):
    body = json.dumps({"meta": {"event_name": event, "custom_data": {"uid": custom_uid or uid}},
                       "data": {"type": "subscriptions", "id": sub, "attributes": {
                           "status": status, "variant_id": variant, "cancelled": status == "cancelled",
                           "renews_at": "2026-11-01T00:00:00.000000Z", "ends_at": ends,
                           "updated_at": updated, "test_mode": test, "user_email": "ada@example.com", "user_name": "Ada L"}}}).encode()
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest() if sign else "00"
    return c.post("/account/billing/webhook", data=body, headers={"X-Signature": sig, "Content-Type": "application/json"})


# forged / tampered webhooks are refused and change nothing
assert hook("subscription_created", "active", "2026-10-01T10:00:00Z", sign=False).status_code == 401
assert hook("subscription_created", "active", "2026-10-01T10:00:00Z", secret="wrong").status_code == 401
assert c.post("/account/billing/webhook", data=b"{}", headers={"Content-Type": "application/json"}).status_code == 401
assert svc.plan_for(svc.load_profile(uid)) == "beta"

# test-mode purchases do not grant Pro unless LEMONSQUEEZY_TEST_MODE is on
assert hook("subscription_created", "active", "2026-10-01T10:00:00Z", test=True).get_json()["result"] == "test_ignored"
assert svc.plan_for(svc.load_profile(uid)) == "beta"

# a real purchase grants Pro; no e-mail or name is stored
assert hook("subscription_created", "active", "2026-10-01T10:00:00Z").get_json()["result"] == "applied"
p = svc.load_profile(uid)
assert svc.plan_for(p) == "pro" and p["billing"]["interval"] == "monthly"
assert "ada@example.com" not in json.dumps(p) and "Ada L" not in json.dumps(p)
me = c.get("/account/me", headers=H).get_json()
assert me["user"]["plan"] == "pro", me
b = c.get("/account/billing", headers=H).get_json()
assert b["active"] and b["status"] == "active" and b["plan"] == "pro", b
assert c.post("/account/billing/checkout", json={"plan": "monthly"}, headers=H).status_code == 409   # no double subscription

# out-of-order: an older event cannot roll the state back
assert hook("subscription_updated", "past_due", "2026-10-01T09:00:00Z").get_json()["result"] == "stale"
assert svc.load_profile(uid)["billing"]["status"] == "active"

# cancelled: still Pro until ends_at, then not
assert hook("subscription_cancelled", "cancelled", "2026-10-02T10:00:00Z", ends="2999-01-01T00:00:00Z").get_json()["result"] == "applied"
assert svc.plan_for(svc.load_profile(uid)) == "pro"
assert hook("subscription_expired", "expired", "2026-10-03T10:00:00Z", ends="2026-10-03T10:00:00Z").get_json()["result"] == "applied"
assert svc.plan_for(svc.load_profile(uid)) == "beta"

# someone else's uid in a correctly signed event only affects that account (signature = Lemon Squeezy)
other = "0" * 40
assert hook("subscription_created", "active", "2026-10-04T10:00:00Z", custom_uid=other).get_json()["result"] == "no_account"
# junk uid ignored
assert hook("subscription_created", "active", "2026-10-04T10:00:00Z", custom_uid="../x").get_json()["result"] == "ignored"

# portal link fetched fresh from the provider
assert hook("subscription_resumed", "active", "2026-10-05T10:00:00Z").get_json()["result"] == "applied"
r = c.post("/account/billing/portal", headers=H)
assert r.status_code == 200 and r.get_json()["url"].startswith("https://"), r.data

# deleting the account cancels the live subscription first
r = c.delete("/account/me", json={"confirm": "DELETE"}, headers=H)
assert r.status_code == 200, r.data
assert any(m == "DELETE" and u.endswith("/subscriptions/777") for m, u, *_ in ls.calls)
assert svc.load_profile(uid) is None

# billing off -> status says so, checkout 503
s2 = Settings(session_secret="z" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
              oauth_client_id="x", oauth_client_secret="y", public_url="https://abmarzan-seedscope.hf.space")
c2 = create_app(s2).test_client()
assert c2.get("/account/status").get_json()["billing"] == {"enabled": False, "plans": []}
assert c2.post("/account/billing/webhook", data=b"{}").status_code == 503
print("BILLING TESTS PASSED")
