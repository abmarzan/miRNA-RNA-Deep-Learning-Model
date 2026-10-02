import sys, tempfile, time, gzip, json, os
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app, datasets as D
from seedscope_account.settings import Settings
from seedscope_account.storage import check_blob_path
# fake builders (no network)
def fake_mirbase(f):
    ck = D.Checks(); ck.add("x", True, "ok")
    return {"payloads": {"mirnas": {"columns": ["name","accession","sequence"], "mirnas": [["hsa-let-7a-5p","MIMAT0000062","UGAGGUAGUAGGUUGUAUAGUUU"]]},
                         "mirbase_all": {"mirnas": []}, "hairpins": {"hairpins": []}},
            "records": {"mirnas": 1, "mirbase_all": 0, "hairpins": 0}, "checks": ck.items, "version": "23.1", "facts": {}}
calls = []
def counted(fn):
    def w(f): calls.append(1); return fn(f)
    return w
for d in D.DATASETS:
    if d["id"] == "mirbase": d["builder"] = counted(fake_mirbase)
# only run mirbase + a tiny viral library from a local gz via a fake Fetcher.to_file
tmp = tempfile.mkdtemp()
fa = os.path.join(tmp, "v.fa.gz")
with gzip.open(fa, "wt") as fh:
    fh.write(">NC_001802.1 Human immunodeficiency virus 1, complete genome\nACGT\nACGTN\n>NC_045512.2 Severe acute respiratory syndrome coronavirus 2 isolate Wuhan-Hu-1, complete genome\nGGGG\n")
def fake_to_file(self, url, path, timeout=0):
    import shutil; shutil.copy(fa, path); self.hashes[url] = {"sha256": "x", "bytes": 1, "retrieved_at": "now"}
D.Fetcher.to_file = fake_to_file
D.DATASETS[:] = [d for d in D.DATASETS if d["id"] in ("mirbase", "viral")]
s = Settings(session_secret="u" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space")
app = create_app(s); ext = app.extensions["seedscope"]; svc = ext["service"]; c = app.test_client(); lib = ext["datalib"]
lib.workdir = tempfile.mkdtemp()
uid = svc.upsert_user({"sub": "g"}, provider="google")["uid"]; tok, _ = svc.create_session(uid); H = {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}
# catalog is public and shows queued datasets
r = c.get("/account/data/catalog", headers={"Origin": "https://marzan.org"}); assert r.status_code == 200, r.status_code
cat = r.get_json(); assert {d["id"] for d in cat["datasets"]} == {"mirbase", "viral"} and cat["datasets"][0]["status"] == "queued"
assert r.headers.get("Access-Control-Allow-Origin") == "https://marzan.org", dict(r.headers)
assert c.get("/account/data/mirnas").status_code == 401
assert c.get("/account/data/mirnas", headers=H).status_code == 503
lib._run(0)
r = c.get("/account/data/mirnas", headers=H); assert r.status_code == 200 and r.headers["Content-Encoding"] == "gzip"
assert json.loads(gzip.decompress(r.data))["mirnas"][0][0] == "hsa-let-7a-5p"
assert c.get("/account/data/set/hairpins", headers=H).status_code == 200
assert c.get("/account/data/set/nope", headers=H).status_code == 404
r = c.get("/account/data/seq/viral?q=coronavirus", headers=H); j = r.get_json()
assert r.status_code == 200 and j["results"][0]["id"] == "NC_045512" and j["total"] == 2, j
r = c.get("/account/data/seq/viral/NC_001802.1", headers=H); j = r.get_json()
assert j["sequence"] == "ACGTACGTN" and j["length"] == 9, j
assert c.get("/account/data/seq/viral/..%2Fetc", headers=H).status_code == 404
assert c.get("/account/data/seq/other?q=x", headers=H).status_code == 404
cat = c.get("/account/data/catalog").get_json()
v = [d for d in cat["datasets"] if d["id"] == "viral"][0]
assert v["status"] == "ready" and v["records"] == {"viral": 2} and any(not x["passed"] for x in v["checks"])  # tiny set fails size checks
# restart: restored from storage, no rebuild
app2 = create_app(s); l2 = app2.extensions["seedscope"]["datalib"]; l2.workdir = tempfile.mkdtemp(); l2._run(0)
assert len(calls) == 1 and "viral" in l2.libs and "mirnas" in l2.blobs, calls
# blob path safety
for bad in ("datasets/lib/../x.bin", "users/x.bin", "datasets/lib/X.bin"):
    try: check_blob_path(bad); raise SystemExit("unsafe accepted " + bad)
    except ValueError: pass
# Pro gate once billing is configured: free user gets 403
s2 = Settings(session_secret="u" * 40, storage_backend="local", data_dir=s.data_dir, allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space", ls_api_key="k", ls_store_id="1",
             ls_webhook_secret="w", ls_variant_monthly="1", ls_variant_yearly="2")
app3 = create_app(s2); e3 = app3.extensions["seedscope"]; e3["datalib"].blobs["mirnas"] = b"x"
t3, _ = e3["service"].create_session(uid)
r = app3.test_client().get("/account/data/mirnas", headers={"Authorization": "Bearer " + t3})
print("free-user status with billing on:", r.status_code)
assert r.status_code == 403
# GENCODE header parsing
assert D.gencode_header("ENST00000534336.2|ENSG00000251562.10|OTTHUMG1|OTTHUMT1|MALAT1-201|MALAT1|8779|lncRNA|") == ("ENST00000534336", "MALAT1-201", "MALAT1 ENSG00000251562 lncRNA")
print("DATASET TESTS PASSED")
