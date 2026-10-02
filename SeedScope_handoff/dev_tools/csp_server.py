# Test-only: serves the site with the REAL Content-Security-Policy from _headers as an ENFORCING header,
# plus a /cspreport endpoint that logs violations reported by the browser.
import http.server, socketserver, sys, os, re, json
ROOT = r"E:/1. Github/3. portfolio-source"
hdr = open(os.path.join(ROOT, "_headers"), encoding="utf-8").read()
m = re.search(r"Content-Security-Policy-Report-Only: (.*)", hdr)
csp = m.group(1).strip()
csp = csp.replace("upgrade-insecure-requests", "").rstrip("; ").strip()
csp += "; report-uri /cspreport"
VIOL = []

class H(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".json": "application/json"}
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        if self.path.startswith("/seedscope"):
            self.send_header("Content-Security-Policy", csp)
        super().end_headers()
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); body = self.rfile.read(n).decode("utf-8", "replace")
        VIOL.append(body[:400]); open(os.path.join(os.path.dirname(__file__), "csp_violations.log"), "a", encoding="utf-8").write(body[:600] + "\n")
        self.send_response(204); self.end_headers()
    def log_message(self, *a): pass

os.chdir(ROOT)
socketserver.ThreadingTCPServer.allow_reuse_address = True
print("CSP:", csp[:200], flush=True)
with socketserver.ThreadingTCPServer(("127.0.0.1", 8010), H) as s:
    s.serve_forever()
