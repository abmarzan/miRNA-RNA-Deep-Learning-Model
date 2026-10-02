import sys, tempfile, io, zipfile, glob, os, json
sys.path.insert(0, r"E:\1. Github\3. portfolio-source\hf-space")
from seedscope_account import create_app
from seedscope_account.settings import Settings

d = tempfile.mkdtemp()
def mk(owner_uids=()):
    s = Settings(session_secret="f" * 40, storage_backend="local", data_dir=d, allowed_origins=("https://marzan.org",),
                 oauth_client_id="x", oauth_client_secret="y", public_url="https://x.hf.space", owner_uids=owner_uids)
    app = create_app(s); return app, app.extensions["seedscope"]["service"], app.test_client()

app0, svc0, c0 = mk()
owner = svc0.upsert_user({"sub": "me"}, provider="google")["uid"]
other = svc0.upsert_user({"sub": "someone"}, provider="google")["uid"]
app, svc, c = mk((owner,))
ot, _ = svc.create_session(owner); xt, _ = svc.create_session(other)
O = {"Authorization": "Bearer " + ot, "Origin": "https://marzan.org"}
X = {"Authorization": "Bearer " + xt, "Origin": "https://marzan.org"}
P = {"Origin": "https://marzan.org"}
def ip(n): return {"REMOTE_ADDR": n, "seedscope.client_ip": n}
def post(body, ipn="9.9.9.1", headers=P): return c.post("/account/feedback", json=body, headers=headers, environ_base=ip(ipn))

assert c.get("/account/status").get_json()["feedback"]["inbox_configured"] is True
assert c0.get("/account/status").get_json()["feedback"]["inbox_configured"] is False

# --- validation
assert post({"message": "short"}).status_code == 400
assert post({"message": "x" * 4001}, "9.9.9.2").status_code == 400
r = post({"message": "This is a real message about the genome scan", "email": "not-an-email"}, "9.9.9.3"); assert r.status_code == 400 and r.get_json()["error"] == "bad_email", r.get_json()
assert c.post("/account/feedback", json={"message": "valid message here ok"}, headers={"Origin": "https://evil.example"}, environ_base=ip("9.9.9.4")).status_code == 403

# --- a good anonymous message, and a signed-in one
r = post({"type": "idea", "area": "pro", "rating": 5, "message": "Please add a heatmap export to the genome scan tool.\r\n\r\n\r\n\r\nThanks!",
          "email": "ada@example.org", "meta": {"version": "3.12.5", "device": "phone", "lang": "en-GB", "page": "#/results"}}, "9.9.8.1")
assert r.status_code == 201, r.get_json()
r = post({"type": "bug", "area": "predict", "rating": 9, "message": "=HYPERLINK(\"http://evil\",\"click\") the run button fails on my sequence"}, "9.9.8.2", {**X})
assert r.status_code == 201
r = post({"type": "weird", "area": "nope", "message": "<script>alert(1)</script> unknown type and area get folded to other"}, "9.9.8.3"); assert r.status_code == 201
# honeypot: accepted silently, nothing stored
assert post({"message": "Buy cheap pills now, click this link!!", "website": "http://spam"}, "9.9.8.4").status_code == 201
# double click: second identical message from the same address is dropped
assert post({"message": "Double click test message number one"}, "9.9.8.5").status_code == 201
assert post({"message": "Double click test message number one"}, "9.9.8.5").status_code == 201

# --- the inbox is owner-only; everyone else sees a plain 404
assert c.get("/account/feedback/inbox").status_code == 401
for path in ("/account/feedback/inbox", "/account/feedback/export", "/account/feedback/export?format=csv"):
    assert c.get(path, headers=X).status_code == 404, path
assert c.get("/account/feedback/access", headers=X).get_json() == {"owner": False}
assert c.get("/account/feedback/access", headers=O).get_json() == {"owner": True}
inbox = c.get("/account/feedback/inbox", headers=O).get_json()
items = inbox["items"]
assert len(items) == 4, [i["message"][:30] for i in items]       # honeypot and duplicate not stored
assert inbox["summary"]["total"] == 4 and inbox["summary"]["by_type"]["idea"] == 1 and inbox["summary"]["by_type"]["other"] == 2
idea = next(i for i in items if i["type"] == "idea")
assert idea["email"] == "ada@example.org" and idea["rating"] == 5 and idea["device"] == "phone" and idea["signed_in"] is False
assert "\n\n\n" not in idea["message"], "blank lines collapsed"
sig = next(i for i in items if i["type"] == "bug"); assert sig["signed_in"] is True and sig["rating"] == 0 and sig["plan"]
assert next(i for i in items if "script" in i["message"])["area"] == "other"
assert items == sorted(items, key=lambda i: i["id"], reverse=True)
# no address of the sender is stored anywhere
blob = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(d, "feedback", "**", "*.json"), recursive=True))
assert blob and "9.9.8" not in blob and owner not in blob and other not in blob

# --- triage
fid = idea["id"]
r = c.post(f"/account/feedback/{fid}", json={"status": "planned", "note": "Do in 3.13"}, headers=O); assert r.get_json()["item"]["status"] == "planned"
assert c.post(f"/account/feedback/{fid}", json={"status": "bogus"}, headers=O).status_code == 400
assert c.post(f"/account/feedback/{fid}", json={"status": "done"}, headers=X).status_code == 404
assert c.post("/account/feedback/f0000000000000aaaaaa", json={"status": "done"}, headers=O).status_code == 404
assert c.post("/account/feedback/../../x", json={"status": "done"}, headers=O).status_code == 404
assert next(i for i in c.get("/account/feedback/inbox", headers=O).get_json()["items"] if i["id"] == fid)["note"] == "Do in 3.13"

# --- exports
r = c.get("/account/feedback/export", headers=O); assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and r.headers["Content-Disposition"].endswith('.xlsx"')
z = zipfile.ZipFile(io.BytesIO(r.data)); assert "xl/worksheets/sheet1.xml" in z.namelist()
try:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(r.data))
    ws = wb["Feedback"]; assert ws.max_row == 5 and ws.freeze_panes == "A2" and ws.auto_filter.ref.startswith("A1:")
    assert [c.value for c in ws[1]][:7] == ["ID", "Received (UTC)", "Type", "Area", "Rating", "Status", "Message"]
    rows = {ws.cell(r, 1).value: [c.value for c in ws[r]] for r in range(2, 6)}
    assert rows[fid][2] == "Idea or request" and rows[fid][4] == 5 and rows[fid][5] == "planned" and "heatmap" in rows[fid][6]
    assert hasattr(rows[fid][1], "year") and rows[fid][1].year >= 2026
    ev = [v for row in rows.values() for v in row if isinstance(v, str) and v.startswith("=")]
    assert all(not ws.cell(r, 7).data_type == "f" for r in range(2, 6)), "no formulas"
    sm = wb["Summary"]; txt = [c.value for row in sm.iter_rows() for c in row if c.value is not None]
    assert 4 in txt and "Idea or request" in txt
    print("openpyxl reads the export: OK")
except ImportError:
    print("openpyxl not installed: zip structure only")
c1 = c.get("/account/feedback/export?format=csv", headers=O); assert c1.status_code == 200 and c1.data.startswith(b"\xef\xbb\xbfID,")
text = c1.data.decode("utf-8-sig"); assert "'=HYPERLINK" in text and ",=HYPERLINK" not in text, "CSV formula injection guard"
# empty export works
app2, svc2, c2 = mk((owner,));
# (same data dir) skip; empty case checked via builder
from seedscope_account import feedback as F
assert zipfile.ZipFile(io.BytesIO(F.to_xlsx([], 1.7e9))).testzip() is None

# --- delete
assert c.delete(f"/account/feedback/{fid}", headers=X).status_code == 404
assert c.delete(f"/account/feedback/{fid}", headers=O).get_json() == {"deleted": True}
assert c.delete(f"/account/feedback/{fid}", headers=O).status_code == 404
assert len(c.get("/account/feedback/inbox", headers=O).get_json()["items"]) == 3

# --- rate limits: 6 per hour per address
codes = [post({"message": f"Rate limit probe message {i} ok"}, "9.9.7.1").status_code for i in range(8)]
assert codes[:2] == [201, 429] or 429 in codes, codes      # burst limit (2 per 20 s) kicks in first
# an expired / bad session never blocks feedback
assert post({"message": "Message sent with a stale token ok"}, "9.9.6.1", {**P, "Authorization": "Bearer garbage"}).status_code == 201
# no owner configured: the inbox does not exist
assert c0.get("/account/feedback/inbox", headers={"Authorization": "Bearer " + svc0.create_session(owner)[0], "Origin": "https://marzan.org"}).status_code == 404
print("FEEDBACK TESTS PASSED")
