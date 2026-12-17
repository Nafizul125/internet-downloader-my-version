"""Small local server: receives links from the browser extension."""
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 47821


def start(on_link):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            # The custom header stops ordinary websites from calling this server
            if (self.headers.get("X-IDM") != "1"
                    or self.headers.get("Host") != f"127.0.0.1:{PORT}"):
                self.send_response(403)
            else:
                length = min(int(self.headers.get("Content-Length", 0)), 4096)
                url = self.rfile.read(length).decode("utf-8", errors="ignore").strip()
                if url.startswith(("http://", "https://")):
                    on_link(url)
                self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()