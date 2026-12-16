"""Test double: OpenAI-style /v1/embeddings using hashed bag-of-words (256 dims).
Needed because the sandbox endpoint has no embeddings and HuggingFace is blocked."""
import hashlib, json, math, re
from http.server import BaseHTTPRequestHandler, HTTPServer
DIM = 256
def vec(text):
    v = [0.0] * DIM
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % DIM] += 1.0
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]
class H(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        inp = body["input"] if isinstance(body["input"], list) else [body["input"]]
        out = {"object": "list", "model": body.get("model", "stub"),
               "data": [{"object": "embedding", "index": i, "embedding": vec(str(t))} for i, t in enumerate(inp)],
               "usage": {"prompt_tokens": 0, "total_tokens": 0}}
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def log_message(self, *a): pass
HTTPServer(("127.0.0.1", 8823), H).serve_forever()
