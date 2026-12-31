"""Entry point inside a Barfbow review ZIP. Only the local browser can connect."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mimetypes
import sys
from urllib.parse import unquote, urlsplit
import webbrowser
from zipfile import ZipFile


class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        # Resolve within the archive. Never expose files in the working directory.
        path = unquote(urlsplit(self.path).path)
        if path in {"/", "/barfbow"}:
            self.send_response(302)
            self.send_header("Location", "/barfbow/")
            self.end_headers()
            return
        if not path.startswith("/barfbow/"):
            self.send_error(404)
            return
        if path.endswith("/"):
            path += "index.html"
        try:
            content = self.server.archive.read(path[1:])
        except KeyError:
            self.send_error(404)
            return
        mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith((".js", ".mjs")):
            mime = "text/javascript"
        if path.endswith(".wasm"):
            mime = "application/wasm"
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(content)
        except (BrokenPipeError, ConnectionResetError):
            # Browsers may abandon a speculative fetch when the worker starts.
            pass

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8008)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    with ZipFile(sys.argv[0]) as archive, ThreadingHTTPServer(("127.0.0.1", args.port), Preview) as server:
        server.archive = archive
        url = f"http://127.0.0.1:{server.server_port}/barfbow/"
        print(f"Barfbow is available at {url}   Press Ctrl+C to stop.", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
