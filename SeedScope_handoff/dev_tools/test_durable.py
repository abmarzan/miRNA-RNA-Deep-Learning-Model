import sys
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account.storage import HubDocStore
from seedscope_account.service import AccountService, ServiceError
from seedscope_account.settings import Settings

class FakeBucket:
    kind, versioned = "hf_bucket", False
    def __init__(self): self.files = {}
    def list(self): return list(self.files)
    def download(self, p):
        if p not in self.files:
            e = Exception("nf"); e.response = type("R", (), {"status_code": 404})(); raise e
        return self.files[p]
    def apply(self, adds, deletes):
        for p, d in adds: self.files[p] = d
        for p in deletes: self.files.pop(p, None)
    def erase_history(self): pass

bucket = FakeBucket()
s = Settings(session_secret="y" * 40)
A = AccountService(s, HubDocStore(bucket, start_thread=False))
B = AccountService(s, HubDocStore(bucket, start_thread=False))
prof = A.upsert_user({"sub": "g1", "name": "Ada"}, provider="google"); uid = prof["uid"]
A.save_now()
# B (new container) caches the profile before the next sign-in happens on A
assert B.load_profile(uid)["sessions"] == {}
tok, _ = A.create_session(uid); A.save_now()
assert "/" not in tok[:0]
u, sid, p = B.verify_session(tok)          # stale cache on B must not reject a real session
assert u == uid
# a sign-in on B after that must not wipe A's session (B reads fresh before extending)
tok2, _ = B.create_session(uid); B.save_now()
A2 = AccountService(s, HubDocStore(bucket, start_thread=False))
A2.verify_session(tok); A2.verify_session(tok2)
# save_now really writes: a fresh container sees the session without any flush loop
assert len(A2.load_profile(uid)["sessions"]) == 2
print("DURABILITY TESTS PASSED")
