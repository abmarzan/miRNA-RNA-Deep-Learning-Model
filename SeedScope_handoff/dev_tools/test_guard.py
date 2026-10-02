import sys, tempfile, time
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from flask import Flask, jsonify, request
from flask_limiter import Limiter
from seedscope_account import create_app
from seedscope_account.settings import Settings
from engine_guard import EngineGuard, exempt_pro_from_engine_limits
import types

# a fake engine with the same limiter setup as the real one (key = X-Client-IP)
eng = Flask("fake_engine")
limiter = Limiter(key_func=lambda: request.headers.get("X-Client-IP", "x"), app=eng)
@eng.post("/predict")
@limiter.limit("2 per 15 minutes")
def predict(): return jsonify({"ok": True, "saw_key": request.headers.get("X-API-KEY")})
@eng.get("/download/<j>/heatmap.png")
def hm(j): return jsonify({"steps": request.args.get("steps")})
@eng.post("/precheck")
def pre(): return jsonify({"ok": True})
mod = types.SimpleNamespace(limiter=limiter)
assert exempt_pro_from_engine_limits(mod)

def mk(billing):
    extra = dict(ls_api_key="k", ls_webhook_secret="w", ls_store_id="1", ls_variant_monthly="2") if billing else {}
    s = Settings(session_secret="g" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
                 oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space", **extra)
    acc = create_app(s); svc = acc.extensions["seedscope"]["service"]
    guard = EngineGuard(eng.wsgi_app, svc, time.time, ["https://marzan.org"], max_body_mb=1)
    eng.wsgi_app_guarded = guard
    return guard, svc

def client(guard, ip):
    # wrap to set the client ip like ClientIPMiddleware does
    def app(environ, sr):
        environ["seedscope.client_ip"] = ip; environ["HTTP_X_CLIENT_IP"] = ip
        return guard(environ, sr)
    from werkzeug.test import Client
    from werkzeug.wrappers import Response
    return Client(app, Response)

limiter.reset()
guard, svc = mk(True)                       # payments on
free_uid = svc.upsert_user({"sub": "free"}, provider="google")["uid"]; free_tok, _ = svc.create_session(free_uid)
pro_uid = svc.upsert_user({"sub": "pro"}, provider="google")["uid"]; p = svc.load_profile(pro_uid); p["billing"] = {"status": "active"}; svc._put(svc._p(pro_uid, "profile.json"), p)
pro_tok, _ = svc.create_session(pro_uid)

c = client(guard, "1.1.1.1")
codes = [c.post("/predict").status_code for _ in range(3)]; assert codes == [200, 200, 429], codes          # fair use applies
cf = client(guard, "2.2.2.2")
codes = [cf.post("/predict", headers={"X-API-KEY": free_tok}).status_code for _ in range(3)]; assert codes == [200, 200, 429], codes   # free account: same
cp = client(guard, "3.3.3.3")
rs = [cp.post("/predict", headers={"X-API-KEY": pro_tok}) for _ in range(5)]
assert [r.status_code for r in rs] == [200] * 5, [r.status_code for r in rs]                                 # Pro: no fair-use wait
assert all(r.get_json()["saw_key"] is None for r in rs)                                                      # token never reaches the engine
cx = client(guard, "4.4.4.4")
codes = [cx.post("/predict", headers={"X-API-KEY": "forged.token.value"}).status_code for _ in range(3)]; assert codes == [200, 200, 429]  # forged token: no exemption
# a client cannot set the internal flag via headers
cy = client(guard, "5.5.5.5")
codes = [cy.post("/predict", headers={"Seedscope.Pro-Ok": "1", "X-Seedscope-Pro-Ok": "1"}).status_code for _ in range(3)]; assert codes[-1] == 429
# body cap and parameter clamps
assert c.post("/precheck", data=b"x" * (2 * 1024 * 1024), headers={"Content-Type": "application/octet-stream"}).status_code == 413
assert c.get("/download/j1/heatmap.png?steps=100000").status_code == 400
assert c.get("/download/j1/heatmap.png?steps=abc").status_code == 400
assert c.get("/download/j1/heatmap.png?steps=64").status_code == 200
# heavy endpoint rate limit (downloads group: 90 per 15 min)
cz = client(guard, "6.6.6.6")
codes = [cz.get("/download/j1/heatmap.png?steps=32").status_code for _ in range(92)]
assert codes[:90] == [200] * 90 and codes[90:] == [429, 429], codes[85:]
r = cz.get("/download/j1/heatmap.png", headers={"Origin": "https://marzan.org"}); assert r.headers.get("Access-Control-Allow-Origin") == "https://marzan.org"
# beta (payments off): every signed-in account is Pro -> exempt
limiter.reset()
guard2, svc2 = mk(False); u = svc2.upsert_user({"sub": "b"}, provider="google")["uid"]; t, _ = svc2.create_session(u)
cb = client(guard2, "7.7.7.7")
assert [cb.post("/predict", headers={"X-API-KEY": t}).status_code for _ in range(4)] == [200] * 4
print("GUARD TESTS PASSED")
