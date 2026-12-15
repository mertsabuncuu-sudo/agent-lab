"""Sandbox workaround, not pipeline glue: the local test endpoint cannot read chunked
request bodies, which is how Plano forwards them. De-chunk and forward with Content-Length."""
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Relay(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def do_POST(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            body = b""
            while (size := int(self.rfile.readline().split(b";")[0], 16)):
                body += self.rfile.read(size); self.rfile.readline()
            self.rfile.readline()
        else:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        up = http.client.HTTPConnection("127.0.0.1", 8799, timeout=120)
        up.request("POST", self.path, body, {"Content-Type": "application/json",
                                             "Authorization": self.headers.get("Authorization", "")})
        r = up.getresponse(); data = r.read()
        self.send_response(r.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)

ThreadingHTTPServer(("127.0.0.1", 8898), Relay).serve_forever()
