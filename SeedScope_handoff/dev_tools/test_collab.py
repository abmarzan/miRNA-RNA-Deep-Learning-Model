import sys, tempfile, os, glob
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app
from seedscope_account.settings import Settings
from seedscope_account.collab import mirna_query_names

class R:
    def __init__(self, js): self._js = js; self.status_code = 200
    def json(self): return self._js
    def raise_for_status(self): pass
class FakeEPMC:
    def __init__(self): self.queries = []
    def get(self, url, params=None, headers=None, timeout=None):
        self.queries.append(params["query"])
        return R({"resultList": {"result": [
            {"id": "40000001", "source": "MED", "pmid": "40000001", "title": "miR-21 targets PTEN <b>in</b> glioma", "journalTitle": "Oncogene", "pubYear": "2026", "authorString": "Doe J"},
            {"id": "PPR123", "source": "PPR", "title": "A preprint", "pubYear": "2026"}]}})

d = tempfile.mkdtemp()
http = FakeEPMC()
s = Settings(session_secret="c" * 40, storage_backend="local", data_dir=d, allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://abmarzan-seedscope.hf.space")
app = create_app(s, http=http); c = app.test_client(); ext = app.extensions["seedscope"]; svc = ext["service"]
uid = svc.upsert_user({"sub": "owner"}, provider="google")["uid"]; tok, _ = svc.create_session(uid)
H = {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}
svc.save_run(uid, {"id": "run-a", "title": "Panel A", "count": 1, "rows": []})
svc.save_run(uid, {"id": "run-b", "title": "Panel B", "count": 1, "rows": []})

# projects
assert c.post("/account/projects", json={"name": ""}, headers=H).status_code == 400
p = c.post("/account/projects", json={"name": "Glioma screen", "notes": "n", "run_ids": ["run-a", "run-b", "run-a"]}, headers=H).get_json()["project"]
assert p["run_ids"] == ["run-a", "run-b"], p
pid = p["id"]
assert c.put(f"/account/projects/{pid}", json={"name": "Glioma screen v2"}, headers=H).get_json()["project"]["name"] == "Glioma screen v2"
assert c.put("/account/projects/../../x", json={"name": "a"}, headers=H).status_code in (404, 405)
assert c.post("/account/projects", json={"name": "bad", "run_ids": ["../etc"]}, headers=H).status_code == 400
assert len(c.get("/account/projects", headers=H).get_json()["projects"]) == 1

# share link: unguessable token, public read, only hashed on disk
sh = c.post(f"/account/projects/{pid}/share", json={"days": 30}, headers=H).get_json()
token = sh["token"]; assert len(token) == 32 and sh["runs"] == 2
files = [os.path.relpath(f, d) for f in glob.glob(os.path.join(d, "**", "*.json"), recursive=True)]
assert not any(token in f for f in files), files
pub = c.get(f"/account/share/{token}", headers={"Origin": "https://marzan.org"})
assert pub.status_code == 200 and pub.get_json()["project"]["name"] == "Glioma screen v2" and len(pub.get_json()["runs"]) == 2
assert "uid" not in pub.get_json()                                         # owner id not exposed
assert c.get("/account/share/" + "A" * 32).status_code == 404
assert c.get("/account/share/short").status_code == 404
assert c.get(f"/account/share/{token}", headers={"Origin": "https://evil.example"}).status_code == 403
# revoke
assert c.delete(f"/account/projects/{pid}/share/{sh['id']}", headers=H).status_code == 200
assert c.get(f"/account/share/{token}").status_code == 404
# expiry
sh2 = c.post(f"/account/projects/{pid}/share", json={"days": 1}, headers=H).get_json()
svc.clock = lambda: __import__("time").time() + 2 * 86400
ext["collab"].svc.clock = svc.clock
assert c.get(f"/account/share/{sh2['token']}").status_code == 410
svc.clock = __import__("time").time

# alerts
assert set(mirna_query_names("hsa-miR-21-5p")) >= {"hsa-miR-21-5p", "miR-21-5p", "miR-21", "microRNA-21"}
assert c.post("/account/alerts/watch", json={"mirna": "hsa-miR-21-5p", "gene": "PTEN\" OR 1=1"}, headers=H).status_code == 400
w = c.post("/account/alerts/watch", json={"mirna": "hsa-miR-21-5p", "gene": "PTEN"}, headers=H).get_json()["watch"]
assert c.post("/account/alerts/watch", json={"mirna": "hsa-miR-21-5p", "gene": "pten"}, headers=H).status_code == 409
r = c.post("/account/alerts/check", headers=H).get_json()
assert r["new"] == 2 and r["unread"] == 2, r
assert '"PTEN"' in http.queries[-1] and "FIRST_PDATE" in http.queries[-1]
assert c.post("/account/alerts/check", headers=H).get_json()["new"] == 0      # no duplicates
c.post("/account/alerts/read", json={}, headers=H)
assert c.get("/account/alerts", headers=H).get_json()["unread"] == 0
# background job finds this user through the index
assert ext["collab"].check_due()["users"] == 1

# deleting the account removes share files and the alerts index entry
sh3 = c.post(f"/account/projects/{pid}/share", json={"days": 0}, headers=H).get_json()
assert c.delete("/account/me", json={"confirm": "DELETE"}, headers=H).status_code == 200
assert c.get(f"/account/share/{sh3['token']}").status_code == 404
leftover = [os.path.relpath(f, d) for f in glob.glob(os.path.join(d, "**", "*.json"), recursive=True)]
assert not any(f.startswith("shares") for f in leftover) and not any(uid in f for f in leftover), leftover
assert ext["collab"].check_due()["users"] == 0

# payments on + free user -> 403
s2 = Settings(session_secret="c" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
              oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space", ls_api_key="k", ls_webhook_secret="w", ls_store_id="1", ls_variant_monthly="2")
app2 = create_app(s2); svc2 = app2.extensions["seedscope"]["service"]; u2 = svc2.upsert_user({"sub": "f"}, provider="google")["uid"]; t2, _ = svc2.create_session(u2)
assert app2.test_client().get("/account/projects", headers={"Authorization": "Bearer " + t2}).status_code == 403
print("COLLAB TESTS PASSED")
