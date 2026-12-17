"""Workaround, not pipeline logic: DeepCode always streams chat completions,
the local endpoint does not stream. Forward non-streaming, replay as SSE.
Also logs one JSON line per model call (tokens) to out/../calls.jsonl."""
import json, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UP = "http://127.0.0.1:8799"
LOG = sys.argv[2] if len(sys.argv) > 2 else "calls.jsonl"


class H(BaseHTTPRequestHandler):
    def _fwd(self, body=None):
        req = urllib.request.Request(UP + self.path, data=body, method=self.command,
                                     headers={"Content-Type": "application/json",
                                              "Authorization": self.headers.get("Authorization", "")})
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.read()

    def do_GET(self):
        st, data = self._fwd()
        self.send_response(st); self.send_header("Content-Type", "application/json"); self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        stream = req.pop("stream", False); req.pop("stream_options", None)
        st, data = self._fwd(json.dumps(req).encode())
        resp = json.loads(data)
        with open(LOG, "a") as f:
            f.write(json.dumps({"usage": resp.get("usage")}) + "\n")
        if not stream:
            self.send_response(st); self.send_header("Content-Type", "application/json"); self.end_headers()
            self.wfile.write(data); return
        ch = resp["choices"][0]; msg = ch["message"]
        delta = {"role": "assistant", "content": msg.get("content")}
        if msg.get("tool_calls"):
            delta["tool_calls"] = [dict(tc, index=i) for i, tc in enumerate(msg["tool_calls"])]
        base = {"id": resp.get("id", "x"), "object": "chat.completion.chunk",
                "created": resp.get("created", 0), "model": resp.get("model", "m")}
        events = [dict(base, choices=[{"index": 0, "delta": delta, "finish_reason": None}]),
                  dict(base, choices=[{"index": 0, "delta": {}, "finish_reason": ch.get("finish_reason")}]),
                  dict(base, choices=[], usage=resp.get("usage"))]
        self.send_response(200); self.send_header("Content-Type", "text/event-stream"); self.end_headers()
        for e in events:
            self.wfile.write(f"data: {json.dumps(e)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")

    def log_message(self, *a):
        pass


ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
