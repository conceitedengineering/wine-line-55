#!/usr/bin/env python3
"""Wine Line Command Center — tiny local server.

Serves index.html and persists the board to data.json.
Stdlib only. Run:  python3 server.py
"""

import datetime
import http.server
import json
import os
import shutil
import socketserver
import sys
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data.json")
BACKUPS = os.path.join(ROOT, "backups")
PORT = int(os.environ.get("PORT", "8791"))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def do_PUT(self):
        if self.path.split("?")[0] != "/data.json":
            self.send_error(404, "only /data.json is writable")
            return

        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)

        try:
            json.loads(body.decode("utf-8"))
        except Exception:
            self.send_error(400, "not valid json — refusing to write")
            return

        # One snapshot per day, taken before the first write of that day.
        try:
            os.makedirs(BACKUPS, exist_ok=True)
            stamp = datetime.date.today().isoformat()
            snap = os.path.join(BACKUPS, "data-%s.json" % stamp)
            if os.path.exists(DATA) and not os.path.exists(snap):
                shutil.copy2(DATA, snap)
        except Exception as exc:
            print("  (backup skipped: %s)" % exc, file=sys.stderr)

        tmp = DATA + ".tmp"
        with open(tmp, "wb") as fh:
            fh.write(body)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, DATA)

        self.send_response(204)
        self.end_headers()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):
        pass


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def bind():
    """Take PORT, or the next free one after it — other local apps use these."""
    for port in range(PORT, PORT + 12):
        try:
            return Server(("127.0.0.1", port), Handler), port
        except OSError:
            continue
    raise SystemExit("no free port in %d-%d" % (PORT, PORT + 11))


if __name__ == "__main__":
    httpd, port = bind()
    url = "http://localhost:%d/" % port
    print("Wine Line Command Center → %s" % url)
    print("Saving to %s   (ctrl-c to stop)" % DATA)
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        with httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped.")
