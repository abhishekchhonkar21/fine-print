"""The web page. Run `python3 app.py`, then open http://localhost:3000.

Uses only Python's standard library.
"""

import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from cases import CASES, POLICY
from checker import check
from page import edit_page, result_page

STATIC = Path(__file__).parent / "static"
FILE_TYPES = {".css": "text/css; charset=utf-8", ".woff2": "font/woff2"}
MAX_BYTES = 1_000_000


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        case = parse_qs(url.query).get("case", [""])[0]

        if url.path == "/":
            key = case if case in CASES else "in-between"  # opens on the interesting one
            answer = CASES[key]["answer"]
            self.reply(result_page(POLICY, answer, check(POLICY, answer), key))
        elif url.path == "/edit":
            if case in CASES:
                self.reply(edit_page(POLICY, CASES[case]["answer"], cancel=f"/?case={case}"))
            else:
                self.reply(edit_page("", "", cancel="/"))
        elif url.path.startswith("/static/"):
            self.reply_with_file(url.path[len("/static/"):])
        else:
            self.reply("Not found", 404)

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > MAX_BYTES:
            self.close_connection = True
            return self.reply("That text is too long.", 413)
        form = parse_qs(self.rfile.read(size).decode("utf-8", "replace"), keep_blank_values=True)
        # Browsers send line breaks as \r\n.
        policy, answer = (form.get(name, [""])[0].replace("\r\n", "\n") for name in ("policy", "answer"))

        if self.path == "/edit":
            self.reply(edit_page(policy, answer))
        elif self.path == "/check":
            try:
                self.reply(result_page(policy, answer, check(policy, answer), "own"))
            except ValueError as error:
                self.reply(edit_page(policy, answer, error=str(error)))
        else:
            self.reply("Not found", 404)

    def reply_with_file(self, name):
        file = (STATIC / name).resolve()
        if STATIC.resolve() not in file.parents or file.suffix not in FILE_TYPES or not file.is_file():
            return self.reply("Not found", 404)
        self.reply(file.read_bytes(), content_type=FILE_TYPES[file.suffix])

    def reply(self, body, status=200, content_type="text/html; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass  # keep the terminal quiet


def main():
    port = int(os.environ.get("PORT", 3000))
    try:
        server = ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), port), Handler)
    except OSError:
        sys.exit(f"Port {port} is busy. Try: PORT=3001 python3 app.py")
    print(f"Fine Print is running at http://localhost:{port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
