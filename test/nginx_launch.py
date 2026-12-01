"""Run with python3 test/nginx_launch.py. Override NGINX_BIN and NGINX_MIME_TYPES as needed."""

import os
import socket
import subprocess
import tempfile
import time
import unittest
from datetime import datetime
from email.utils import formatdate
from http.client import HTTPConnection
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEADLINE = int(datetime.fromisoformat("2026-12-01T22:22:00+04:00").timestamp())
HOLDING = (ROOT / "holding.html").read_bytes()
HOSTS = ("exampl.com", "www.example.com")
CHALLENGE_PATH = "/.well-known/acme-challenge/test-token"
CHALLENGE_BODY = "test-token.test-key"
ASSETS = {
    "/": ("dist/index.html", "text/html"),
    "/index.html": ("dist/index.html", "text/html"),
    "/styles.css": ("dist/styles.css", "text/css"),
    "/assets/al-zaman-symbol.svg": ("dist/assets/al-zaman-symbol.svg", "image/svg+xml"),
    "/assets/garment-collection.webp": ("dist/assets/garment-collection.webp", "image/webp"),
}


def nginx_path(path):
    return '"' + str(path).replace('\\', '\\\\').replace('"', '\\"').replace('$', '\\$') + '"'


class NativeLaunchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        scratch = tempfile.TemporaryDirectory(prefix="alzaman-nginx-")
        cls.addClassCleanup(scratch.cleanup)
        prefix = Path(scratch.name)
        (prefix / "logs").mkdir()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            cls.port = sock.getsockname()[1]

        # Only the temporary test configuration uses a request header as its clock.
        site = (ROOT / "deploy/alzaman.conf").read_text()
        server_names = f"server_name {' '.join(HOSTS)};"
        challenge = f'location = {CHALLENGE_PATH} {{ return 200 "{CHALLENGE_BODY}"; }}'
        replacements = {
            "map $msec $alzaman_site_prelaunch": "map $http_x_test_epoch $alzaman_site_prelaunch",
            "listen 80;": f"listen 127.0.0.1:{cls.port};",
            "listen [::]:80;": "",
            "set $alzaman_checkout /home/website/alzaman-website;":
                f"set $alzaman_checkout {nginx_path(ROOT)};",
            server_names: f"{server_names}\n{challenge}",
        }
        for source, replacement in replacements.items():
            if site.count(source) != 1:
                raise ValueError(f"Expected one production directive containing {source!r}")
            site = site.replace(source, replacement)
        mime = nginx_path(Path(os.environ.get("NGINX_MIME_TYPES", "/etc/nginx/mime.types")).resolve())
        config = f"""
            daemon off;
            master_process off;
            error_log stderr;
            pid logs/nginx.pid;
            events {{ worker_connections 32; }}
            http {{
                access_log off;
                client_body_temp_path body;
                proxy_temp_path proxy;
                fastcgi_temp_path fastcgi;
                uwsgi_temp_path uwsgi;
                scgi_temp_path scgi;
                include {mime};
                server {{ listen 127.0.0.1:{cls.port} default_server; return 404; }}
                {site}
            }}
        """
        (prefix / "nginx.conf").write_text(config)
        cmd = [os.environ.get("NGINX_BIN", "nginx"), "-p", str(prefix) + "/", "-c", "nginx.conf"]
        subprocess.run([*cmd, "-t"], check=True)
        process = subprocess.Popen(cmd)
        def stop():
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)
        cls.addClassCleanup(stop)
        until = time.monotonic() + 5
        while time.monotonic() < until and process.poll() is None:
            try:
                with socket.create_connection(("127.0.0.1", cls.port), timeout=.2):
                    return
            except OSError:
                time.sleep(.025)
        raise RuntimeError("Temporary Nginx listener failed to start")

    def request(self, method, path, clock, extra_headers=None):
        client = HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            client.request(method, path, headers={"Host": HOSTS[0], "X-Test-Epoch": clock, **(extra_headers or {})})
            response = client.getresponse()
            return response.status, response.headers, response.read()
        finally:
            client.close()

    def test_locked(self):
        before = f"{DEADLINE - 1}.999"
        for path in [*ASSETS, "/index.html?probe=1", "/missing"]:
            for method in ("GET", "HEAD"):
                with self.subTest(path=path, method=method):
                    status, headers, body = self.request(method, path, before, {"Range": "bytes=0-19"})
                    self.assertEqual(status, 503)
                    self.assertEqual(headers.get_content_type(), "text/html")
                    self.assertIn("no-store", headers["Cache-Control"])
                    self.assertEqual(headers["Retry-After"], formatdate(DEADLINE, usegmt=True))
                    self.assertEqual(headers["Refresh"], "5")
                    self.assertEqual(body, HOLDING if method == "GET" else b"")

    def test_released(self):
        for when in (f"{DEADLINE}.000", f"{DEADLINE}.001", f"{DEADLINE + 86400}.000"):
            for path, (disk_path, mime_type) in ASSETS.items():
                for method in ("GET", "HEAD"):
                    with self.subTest(when=when, path=path, method=method):
                        status, headers, body = self.request(method, path, when)
                        expected = (ROOT / disk_path).read_bytes()
                        self.assertEqual(status, 200)
                        self.assertEqual(headers.get_content_type(), mime_type)
                        self.assertEqual(int(headers["Content-Length"]), len(expected))
                        self.assertEqual(body, expected if method == "GET" else b"")
                        self.assertIsNone(headers.get("Refresh"))

    def test_time_map_ranges(self):
        boundaries = [DEADLINE, 1796149400, 1796150000, 1796200000, 1797000000,
                      1800000000, 2000000000, 10000000000]
        for base in boundaries:
            for seconds in (base - 1, base, base + 1):
                with self.subTest(seconds=seconds):
                    status, _, _ = self.request("HEAD", "/", f"{seconds}.500")
                    self.assertEqual(status, 503 if seconds < DEADLINE else 200)

    def test_virtual_hosts_and_certbot_challenge(self):
        before = f"{DEADLINE - 1}.999"
        for host in HOSTS:
            with self.subTest(host=host):
                headers = {"Host": host}
                status, _, body = self.request("GET", "/", before, headers)
                self.assertEqual((status, body), (503, HOLDING))
                self.assertEqual(self.request("HEAD", "/", f"{DEADLINE}.000", headers)[0], 200)
                status, _, body = self.request("GET", CHALLENGE_PATH, before, headers)
                self.assertEqual((status, body), (200, CHALLENGE_BODY.encode()))
        self.assertEqual(self.request("HEAD", "/", before, {"Host": "unknown.invalid"})[0], 404)

    def test_public_root_excludes_internal_and_project_files(self):
        for path in ("/_alzaman_holding.html", "/holding.html", "/.git/HEAD", "/README.md",
                     "/deploy/alzaman.conf", "/missing", "/assets/missing"):
            with self.subTest(path=path):
                status, _, _ = self.request("GET", path, f"{DEADLINE}.000")
                self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
