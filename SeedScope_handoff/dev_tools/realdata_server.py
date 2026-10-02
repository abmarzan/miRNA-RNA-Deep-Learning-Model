# Test-only: serves the locally built REAL datasets (same bytes the Space serves) with CORS, for browser tests.
import sys, os, gzip, json, re
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
sys.path.insert(0, r"E:/1. Github/3. portfolio-source/hf-space")
from seedscope_account import datasets as D
ROOT = os.path.abspath("dsroot/datasets")
UTR3 = gzip.compress(open(os.path.join(ROOT, "mane_v1.5_utr3.json"), "rb").read(), 6)
libs = {}
for lid, hdr in (("viral", D.viral_header), ("lncrna", D.gencode_header)):
    L = D.SeqLibrary(os.path.abspath(f"dswork/{lid}.fa"), hdr); L.build_index(); libs[lid] = L
CAT = None
class H(BaseHTTPRequestHandler):
    def _send(self, code, body, gz=False):
        self.send_response(code)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Type", "application/json")
        if gz: self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlparse(self.path); p = u.path
        if p == "/utr3": return self._send(200, UTR3, True)
        if p == "/mirnas": p = "/set/mirnas"
        m = re.fullmatch(r"/set/([a-z_]+)", p)
        if m:
            f = os.path.join(ROOT, "lib", f"{m.group(1)}-b1.bin")
            return self._send(200, open(f, "rb").read(), True) if os.path.exists(f) else self._send(404, b'{"error":"not_found"}')
        m = re.fullmatch(r"/seq/(viral|lncrna)(?:/([A-Za-z0-9_.]+))?", p)
        if m:
            L = libs[m.group(1)]
            if m.group(2):
                r = L.get(m.group(2).split(".")[0])
                return self._send(200 if r else 404, json.dumps(r or {"error": "not_found"}).encode())
            q = parse_qs(u.query).get("q", [""])[0]
            return self._send(200, json.dumps({"library": m.group(1), "query": q, "total": len(L.order), "results": L.search(q, 50)}).encode())
        self._send(404, b'{"error":"not_found"}')
ThreadingHTTPServer(("127.0.0.1", 8999), H).serve_forever()
