import sys, os, json, time, logging
sys.path.insert(0, r"E:/1. Github/3. portfolio-source/hf-space")
logging.basicConfig(level=logging.INFO)
from seedscope_account.storage import LocalDocStore
from seedscope_account import datasets as D

class Svc:
    def __init__(self, root):
        self.store = LocalDocStore(root)
    def _get(self, p): return self.store.get(p)
    def _put(self, p, o): self.store.put(p, o)
    def save_now(self): pass

root = os.path.abspath("dsroot")
svc = Svc(root)
lib = D.DataLibrary(svc, workdir=os.path.abspath("dswork"))
only = sys.argv[1:] or [d["id"] for d in D.DATASETS]
for d in D.DATASETS:
    if d["id"] in only:
        t = time.time(); lib._ensure(d); print(d["id"], "done in", round(time.time()-t,1), "s")
lib._cross_checks()
cat = lib.catalog()
for ds in cat["datasets"]:
    print("==", ds["id"], ds["status"], ds["version"], ds["records"], ds["gzip_bytes"])
    for c in ds["checks"]:
        print("   ", "PASS" if c["passed"] else "FAIL", c["check"], "-", c["detail"])
print("== cross")
for c in cat["cross_checks"]: print("   ", "PASS" if c["passed"] else "FAIL", c["check"], "-", c["detail"])
print("SUMMARY", cat["summary"])
if "viral" in lib.libs:
    print(lib.libs["viral"].search("hepatitis B", 3)); print(lib.libs["viral"].get("NC_045512")["sequence"][:60])
if "lncrna" in lib.libs:
    print(lib.libs["lncrna"].search("MALAT1", 3))
