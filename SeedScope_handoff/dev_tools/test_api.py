import sys, tempfile, time, os, glob, json
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from flask import Flask, jsonify, request
from werkzeug.test import Client
from werkzeug.wrappers import Response
from seedscope_account import create_app
from seedscope_account.settings import Settings
import engine_guard as EG
from engine_guard import ApiGateway, EngineGuard

eng = Flask("eng")
@eng.post("/predict")
def predict(): return jsonify({"job_id": "11111111-2222", "saw_auth": request.headers.get("Authorization"), "saw_key": request.headers.get("X-API-KEY")})
@eng.get("/progress/<j>")
def prog(j): return jsonify({"status": "completed", "job": j})
@eng.get("/secret-admin")
def admin(): return jsonify({"oops": True})

def mk(billing):
    extra = dict(ls_api_key="k", ls_webhook_secret="w", ls_store_id="1", ls_variant_monthly="2") if billing else {}
    d = tempfile.mkdtemp()
    s = Settings(session_secret="a" * 40, storage_backend="local", data_dir=d, allowed_origins=("https://marzan.org",),
                 oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space", **extra)
    acc = create_app(s); ext = acc.extensions["seedscope"]
    guarded = EngineGuard(eng.wsgi_app, ext["service"], time.time, ["https://marzan.org"])
    def dispatch(environ, sr):
        p = environ["PATH_INFO"]
        return (acc if p.startswith("/account") else guarded)(environ, sr)
    gw = ApiGateway(dispatch, guarded, ext["apikeys"], time.time)
    def app(environ, sr):
        environ["seedscope.client_ip"] = "8.8.8.8"; return gw(environ, sr)
    return Client(app, Response), ext, d

c, ext, d = mk(False)
svc = ext["service"]; uid = svc.upsert_user({"sub": "dev"}, provider="google")["uid"]; tok, _ = svc.create_session(uid)
H = {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}
r = c.post("/account/apikeys", json={"name": "lab pipeline"}, headers=H); assert r.status_code == 200, r.data
key = r.get_json()["created"]["key"]; kid = r.get_json()["created"]["id"]
assert key.startswith("ssk_") and len(key) == 47
lst = c.get("/account/apikeys", headers=H).get_json()["keys"]; assert lst[0]["prefix"] == key[:8] and "key" not in lst[0] and "hash" not in lst[0]
disk = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(d, "**", "*.json"), recursive=True))
assert key not in disk                                                           # only the hash is stored
# API calls
assert c.post("/v1/predict").status_code == 401
assert c.post("/v1/predict", headers={"Authorization": "Bearer ssk_" + "x" * 43}).status_code == 401
r = c.post("/v1/predict", headers={"Authorization": "Bearer " + key}); j = r.get_json()
assert r.status_code == 200 and j["job_id"] and j["saw_auth"] is None and j["saw_key"] is None, j   # key never reaches the engine
assert c.get("/v1/progress/11111111-2222", headers={"X-API-Key": key}).get_json()["status"] == "completed"
assert c.get("/v1/secret-admin", headers={"Authorization": "Bearer " + key}).status_code == 404       # only whitelisted routes
assert c.get("/v1/progress/../../etc", headers={"Authorization": "Bearer " + key}).status_code == 404
# a session token is not an API key and vice versa
assert c.post("/v1/predict", headers={"Authorization": "Bearer " + tok}).status_code == 401
assert c.get("/account/me", headers={"Authorization": "Bearer " + key, "Origin": "https://marzan.org"}).status_code == 401
# quota
EG.API_REQUESTS_PER_MIN = 3
c2, ext2, _ = mk(False); s2 = ext2["service"]; u2 = s2.upsert_user({"sub": "q"}, provider="google")["uid"]; k2 = ext2["apikeys"].create(u2, "q")["key"]
codes = [c2.get("/v1/progress/11111111-2222", headers={"Authorization": "Bearer " + k2}).status_code for _ in range(4)]
assert codes == [200, 200, 200, 429], codes
EG.API_REQUESTS_PER_MIN = 120
# revoke
assert c.delete(f"/account/apikeys/{kid}", headers=H).status_code == 200
ext["apikeys"]._cache.clear()
assert c.post("/v1/predict", headers={"Authorization": "Bearer " + key}).status_code == 401
# payments on: free owner -> 403 at use time; Pro owner -> 200
c3, ext3, _ = mk(True); s3 = ext3["service"]; u3 = s3.upsert_user({"sub": "p"}, provider="google")["uid"]
p = s3.load_profile(u3); p["billing"] = {"status": "active"}; s3._put(s3._p(u3, "profile.json"), p)
k3 = ext3["apikeys"].create(u3, "p")["key"]
assert c3.post("/v1/predict", headers={"Authorization": "Bearer " + k3}).status_code == 200
p["billing"] = {"status": "expired"}; s3._put(s3._p(u3, "profile.json"), p); ext3["apikeys"]._cache.clear()
assert c3.post("/v1/predict", headers={"Authorization": "Bearer " + k3}).status_code == 403
# account deletion removes key lookups
c4, ext4, d4 = mk(False); s4 = ext4["service"]; u4 = s4.upsert_user({"sub": "z"}, provider="google")["uid"]; t4, _ = s4.create_session(u4)
k4 = ext4["apikeys"].create(u4, "z")["key"]
assert c4.delete("/account/me", json={"confirm": "DELETE"}, headers={"Authorization": "Bearer " + t4, "Origin": "https://marzan.org"}).status_code == 200
ext4["apikeys"]._cache.clear()
assert c4.post("/v1/predict", headers={"Authorization": "Bearer " + k4}).status_code == 401
assert not glob.glob(os.path.join(d4, "apikeys", "*.json"))
print("API TESTS PASSED")
