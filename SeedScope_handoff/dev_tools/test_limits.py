import sys, tempfile
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account.service import AccountService, ServiceError
from seedscope_account.settings import Settings
from seedscope_account.storage import LocalDocStore

def mk(billing):
    extra = dict(ls_api_key="k", ls_webhook_secret="w", ls_store_id="1", ls_variant_monthly="2") if billing else {}
    s = Settings(session_secret="q" * 40, max_runs=3, pro_max_runs=5, retention_days=30, pro_retention_days=90, **extra)
    return AccountService(s, LocalDocStore(tempfile.mkdtemp()))

def run(i): return {"id": f"run-{i}", "title": f"r{i}", "count": 1, "rows": []}

# payments on, free user: 3 runs, 30 days
svc = mk(True); uid = svc.upsert_user({"sub": "a"}, provider="google")["uid"]
p = svc.load_profile(uid)
assert not svc.pro_features(p) and svc.limits_for(p) == (3, 30)
for i in range(3): svc.save_run(uid, run(i))
try: svc.save_run(uid, run(9)); raise SystemExit("free limit not enforced")
except ServiceError as e: assert e.status == 409 and "Pro keeps up to 5" in e.message, e.message
d = svc.delete_run(uid, "run-0"); assert d["purge_after"] - d["deleted_at"] == 30 * 86400000
assert svc.public_user(p)["pro_features"] is False and svc.policy(p)["max_runs"] == 3
# the same user with an active subscription: 5 runs, 90 days
p["billing"] = {"status": "active"}; svc._put(svc._p(uid, "profile.json"), p)
p = svc.load_profile(uid)
assert svc.pro_features(p) and svc.limits_for(p) == (5, 90)
svc.save_run(uid, run(9)); svc.save_run(uid, run(10))
d = svc.delete_run(uid, "run-1"); assert d["purge_after"] - d["deleted_at"] == 90 * 86400000
# payments off (beta): everyone gets Pro limits
svc2 = mk(False); u2 = svc2.upsert_user({"sub": "b"}, provider="google")["uid"]
p2 = svc2.load_profile(u2)
assert svc2.pro_features(p2) and svc2.limits_for(p2) == (5, 90) and svc2.public_user(p2)["pro_features"]
assert svc2.policy()["plans"] == {"free": {"max_runs": 3, "retention_days": 30}, "pro": {"max_runs": 5, "retention_days": 90}}
print("LIMIT TESTS PASSED")
