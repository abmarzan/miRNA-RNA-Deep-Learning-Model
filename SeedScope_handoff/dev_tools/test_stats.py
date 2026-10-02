import sys, tempfile, os, glob, json
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app, stats as S
from seedscope_account.settings import Settings

class FakeGeo:
    MAP = {"1.1.1.1": "BD", "2.2.2.2": "BD", "3.3.3.3": "GB", "4.4.4.4": "US", "5.5.5.5": "US", "6.6.6.6": "US", "7.7.7.7": "FR"}
    def country(self, ip): return self.MAP.get(ip, "ZZ")
    def ensure(self): pass

d = tempfile.mkdtemp()
s = Settings(session_secret="s" * 40, storage_backend="local", data_dir=d, allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space")
app = create_app(s); ext = app.extensions["seedscope"]; st = ext["stats"]; st.geo = FakeGeo()
c = app.test_client()
def ev(ip, t, tool=""):
    return c.post("/account/stats/event", json={"type": t, "tool": tool}, headers={"Origin": "https://marzan.org"}, environ_base={"REMOTE_ADDR": ip, "seedscope.client_ip": ip})
# visits: one per visitor per day
for ip in ["1.1.1.1", "1.1.1.1", "1.1.1.1", "2.2.2.2", "3.3.3.3", "4.4.4.4", "5.5.5.5", "6.6.6.6", "7.7.7.7"]:
    assert ev(ip, "visit").status_code == 204
for ip in ["1.1.1.1", "1.1.1.1", "4.4.4.4"]: ev(ip, "prediction")
ev("1.1.1.1", "tool", "genome"); ev("4.4.4.4", "tool", "genome"); ev("4.4.4.4", "tool", "composer"); ev("4.4.4.4", "tool", "<script>")
assert ev("1.1.1.1", "bogus").status_code == 204
pub = c.get("/account/stats/public", headers={"Origin": "https://marzan.org"}).get_json()
t = pub["totals"]
assert t["visits"] == 7 and t["predictions"] == 3 and t["tool_uses"] == 4, t
codes = [x["code"] for x in pub["countries"]]
assert codes[0] in ("BD", "US") and "ZZ" in codes and "GB" not in codes and "FR" not in codes, pub["countries"]   # GB, FR (<3) grouped
other = next(x for x in pub["countries"] if x["code"] == "ZZ"); assert other["visits"] == 2, other
assert pub["active_now"] == 7 and len(pub["last_30_days"]) == 30
assert {"tool": "genome", "uses": 2} in pub["top_tools"] and not any("<" in x["tool"] for x in pub["top_tools"])
# persisted daily document contains no IP addresses or hashes
st.persist()
blob = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(d, "stats", "**", "*.json"), recursive=True))
assert blob and not any(ip in blob for ip in FakeGeo.MAP) and "1.1.1" not in blob, blob[:300]
# a restarted server keeps the counts but not who visited
app2 = create_app(s); st2 = app2.extensions["stats"] if "stats" in app2.extensions else app2.extensions["seedscope"]["stats"]; st2.geo = FakeGeo()
c2 = app2.test_client()
p2 = c2.get("/account/stats/public").get_json(); assert p2["totals"]["visits"] == 7 and p2["active_now"] == 0, p2["totals"]
# other origins refused; rate limit
assert c.post("/account/stats/event", json={"type": "visit"}, headers={"Origin": "https://evil.example"}).status_code == 403
print("STATS TESTS PASSED")
