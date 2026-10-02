import sys, tempfile, time, gzip, json
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app, genome
from seedscope_account.settings import Settings
calls = []
def fake_build(http=None):
    calls.append(1)
    return {"source": "test", "version": "1.5", "columns": ["symbol","ensembl_gene","ensembl_transcript","utr3"], "genes": [["PTEN","ENSG1","ENST1","ACGU"*10]]}
genome.build_table = fake_build
# GTF logic on a tiny example: + strand, CDS 100-199, stop 200-202, UTRs 1-50 (5') and 203-260 + 300-310 (3')
gtf = "\n".join([
 'chr1\tx\tCDS\t100\t199\t.\t+\t0\ttranscript_id "ENST9.1";',
 'chr1\tx\tstop_codon\t200\t202\t.\t+\t0\ttranscript_id "ENST9.1";',
 'chr1\tx\tUTR\t1\t50\t.\t+\t.\ttranscript_id "ENST9.1";',
 'chr1\tx\tUTR\t203\t260\t.\t+\t.\ttranscript_id "ENST9.1";',
 'chr1\tx\tUTR\t300\t310\t.\t+\t.\ttranscript_id "ENST9.1";',
 'chr1\tx\tCDS\t500\t599\t.\t-\t0\ttranscript_id "ENST8.1";',
 'chr1\tx\tstop_codon\t497\t499\t.\t-\t0\ttranscript_id "ENST8.1";',
 'chr1\tx\tUTR\t400\t496\t.\t-\t.\ttranscript_id "ENST8.1";',
 'chr1\tx\tUTR\t600\t650\t.\t-\t.\ttranscript_id "ENST8.1";'])
assert genome.utr3_lengths(gtf) == {"ENST9": 58 + 11, "ENST8": 97}, genome.utr3_lengths(gtf)
s = Settings(session_secret="u" * 40, storage_backend="local", data_dir=tempfile.mkdtemp(), allowed_origins=("https://marzan.org",),
             oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space")
app = create_app(s); ext = app.extensions["seedscope"]; svc = ext["service"]; c = app.test_client()
uid = svc.upsert_user({"sub": "g"}, provider="google")["uid"]; tok, _ = svc.create_session(uid); H = {"Authorization": "Bearer " + tok, "Origin": "https://marzan.org"}
assert c.get("/account/data/utr3").status_code == 401
r = c.get("/account/data/utr3", headers=H); assert r.status_code in (200, 503), r.status_code
for _ in range(50):
    if ext["utr3"].status() == "ready": break
    time.sleep(0.1)
r = c.get("/account/data/utr3", headers=H)
assert r.status_code == 200 and r.headers["Content-Encoding"] == "gzip"
doc = json.loads(gzip.decompress(r.data)); assert doc["genes"][0][0] == "PTEN"
# a second server instance reuses the stored table instead of rebuilding
app2 = create_app(s); e2 = app2.extensions["seedscope"]; e2["utr3"].ensure()
for _ in range(50):
    if e2["utr3"].status() == "ready": break
    time.sleep(0.1)
assert e2["utr3"].status() == "ready" and len(calls) == 1, calls
print("GENOME TESTS PASSED")
