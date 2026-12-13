import base64, os, sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "horses")
os.makedirs(OUT, exist_ok=True)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=ROOT, **kw)

    def do_POST(self):
        q = parse_qs(urlparse(self.path).query)
        name = os.path.basename(q.get("name", [""])[0])
        if not name:
            self.send_response(400); self.end_headers(); return
        data = self.rfile.read(int(self.headers["Content-Length"])).decode()
        data = data.split(",", 1)[-1]
        with open(os.path.join(OUT, name), "wb") as f:
            f.write(base64.b64decode(data))
        self.send_response(200); self.end_headers(); self.wfile.write(b"ok")


port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
