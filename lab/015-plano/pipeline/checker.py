"""Checker: Plano HTTP output filter. 4xx = reject (fail closed), 200 + body = pass."""
import difflib, json, pathlib, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

EXISTING = pathlib.Path(sys.argv[1]).read_text()
THRESHOLD = 0.6

class Checker(BaseHTTPRequestHandler):
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        draft = json.loads(raw)["choices"][0]["message"]["content"]
        ratio = difflib.SequenceMatcher(None, draft, EXISTING).ratio()
        code = 409 if ratio > THRESHOLD else 200
        out = raw if code == 200 else json.dumps({"error": f"too similar ({ratio:.2f})"}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

HTTPServer(("127.0.0.1", 10510), Checker).serve_forever()
