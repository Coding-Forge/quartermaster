"""Loopback-only Pages preview under the repository's project-site prefix."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class PagesHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        prefix = "/quartermaster/"
        if not self.path.startswith(prefix):
            self.send_error(404)
            return
        self.path = "/" + self.path[len(prefix):]
        super().do_GET()

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    docs = Path(__file__).resolve().parents[4] / "docs"
    handler = partial(PagesHandler, directory=str(docs))
    ThreadingHTTPServer(("127.0.0.1", 8768), handler).serve_forever()
