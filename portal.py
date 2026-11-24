#!/usr/bin/env python3
"""Portail captif Pi2w : redirige :80 vers l'app TONEX (:8069) sur le meme hote."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def target_for(host):
    h = (host or "192.168.54.1").split(":")[0]
    if not h or h in ("localhost", "127.0.0.1"):
        h = "192.168.54.1"
    return f"http://{h}:8069/"

class H(BaseHTTPRequestHandler):
    def _redir(self):
        t = target_for(self.headers.get("Host", ""))
        self.send_response(302)
        self.send_header("Location", t)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
    def do_GET(self): self._redir()
    def do_HEAD(self): self._redir()
    do_POST = do_GET
    def log_message(self, *a): pass

if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 80), H).serve_forever()
