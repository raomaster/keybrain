"""Serve a fake KeyBrain release on 127.0.0.1 for the get.ps1 smoke test.

    python fake_release.py <work dir>

Writes <work dir>/port once it listens. /good/... is a correct release and
/bad/... one whose SHA256SUMS doesn't match. The fake install.ps1 only records
the arguments it got in <work dir>/install-args.txt.
"""
import hashlib
import http.server
import io
import json
import sys
import tarfile
from pathlib import Path

VERSION = "0.9.0"
work = Path(sys.argv[1])
record = (work / "install-args.txt").as_posix()
fake_install = (
    "$args | Out-File -FilePath '" + record + "' -Encoding ascii\n"
)


def package_bytes():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, text in {
            f"keybrain-{VERSION}/setup/install.ps1": fake_install,
            f"keybrain-{VERSION}/bin/kb.ps1": "# fake\n",
        }.items():
            data = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


PACKAGE = package_bytes()
NAME = f"keybrain-{VERSION}.tar.gz"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        kind, _, rest = self.path.lstrip("/").partition("/")
        base = f"http://127.0.0.1:{self.server.server_port}/{kind}"
        if rest == "releases/latest":
            body = json.dumps({"tag_name": f"v{VERSION}", "assets": [
                {"name": NAME, "browser_download_url": f"{base}/dl/{NAME}"},
                {"name": "SHA256SUMS", "browser_download_url": f"{base}/dl/SHA256SUMS"},
            ]}).encode()
            ctype = "application/json"
        elif rest == f"dl/{NAME}":
            body, ctype = PACKAGE, "application/gzip"
        elif rest == "dl/SHA256SUMS":
            digest = hashlib.sha256(PACKAGE).hexdigest() if kind == "good" else "0" * 64
            body, ctype = f"{digest}  {NAME}\n".encode(), "text/plain"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
(work / "port").write_text(str(server.server_port))
server.serve_forever()
