import sys, tempfile
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app
from seedscope_account.settings import Settings

def mk(billing, rl=120):
    extra = dict(ls_api_key="k", ls_webhook_secret="w", ls_store_id="1", ls_variant_monthly="2") if billing else {}
    s = Settings(session_secret="t" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
                 oauth_client_id="x", oauth_client_secret="y", public_url="https://abmarzan-seedscope.hf.space", rl_tools_per_10min=rl, **extra)
    app = create_app(s); svc = app.extensions["seedscope"]["service"]
    uid = svc.upsert_user({"sub": "u1"}, provider="google")["uid"]; tok, _ = svc.create_session(uid)
    return app.test_client(), {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}, svc, uid

MIR = "UGAGGUAGUAGGUUGUAUAGUU"; TGT = "AUGCAUUAGCUAGCUAGGCUUAACGGAUCCAUGGCAUAUCGCUAUACAACCUACUACCUCAGAUUACGAUCG"
# beta (payments off): signed-in users can use the tools
c, H, svc, uid = mk(False)
assert c.post("/account/tools/fold", json={"sequence": TGT}).status_code == 401            # sign-in required
r = c.post("/account/tools/fold", json={"sequence": TGT}, headers=H); assert r.status_code == 200 and r.get_json()["ensemble"] == "global", r.data
r = c.post("/account/tools/duplex", json={"mirna": MIR, "target": TGT}, headers=H); j = r.get_json(); assert r.status_code == 200 and j["duplex"]["kcal_mol"] < -20, j
r = c.post("/account/tools/oligo", json={"sequence": "GTCGTATCCAGTGCAGGGTCCGAGG"}, headers=H); assert r.status_code == 200 and r.get_json()["tm_c"] > 50
import random; random.seed(1); tpl = "".join(random.choice("ACGT") for _ in range(600))
r = c.post("/account/tools/primers", json={"template": tpl, "target_start": 250, "target_length": 40}, headers=H); assert r.status_code == 200 and r.get_json()["pairs"], r.data
# input validation
assert c.post("/account/tools/fold", json={"sequence": "ACGX<script>"}, headers=H).status_code == 400
assert c.post("/account/tools/fold", json={"sequence": "A" * 1001}, headers=H).status_code == 400
assert c.post("/account/tools/duplex", json={"mirna": "A" * 41, "target": TGT}, headers=H).status_code == 400
assert c.post("/account/tools/primers", json={"template": tpl, "target_start": 590, "target_length": 40}, headers=H).status_code == 400
long = "".join(random.choice("ACGU") for _ in range(800))
assert c.post("/account/tools/fold", json={"sequence": long}, headers=H).get_json()["ensemble"].startswith("local")
# payments on, free user -> 403; Pro user -> 200
c2, H2, svc2, uid2 = mk(True)
r = c2.post("/account/tools/fold", json={"sequence": TGT}, headers=H2); assert r.status_code == 403 and r.get_json()["error"] == "pro_required", r.data
p = svc2.load_profile(uid2); p["billing"] = {"status": "active"}; svc2._put(svc2._p(uid2, "profile.json"), p)
assert c2.post("/account/tools/fold", json={"sequence": TGT}, headers=H2).status_code == 200
# rate limit
c3, H3, _, _ = mk(False, rl=2)
codes = [c3.post("/account/tools/oligo", json={"sequence": "ACGTACGTACGTACGT"}, headers=H3).status_code for _ in range(3)]
assert codes == [200, 200, 429], codes
print("TOOLS TESTS PASSED")
