"""Regression checks for the loopback browser trust boundary (no model loads)."""
import asyncio
import importlib
import unittest

from clinical_app import LocalBrowserContent


class LocalBoundaryTests(unittest.TestCase):
    def request(self, *, host="127.0.0.1:7860", origin=None, body=b"", chunks=None, path="/gradio_api/run/predict", method="POST", scope_type="http", extra_headers=()):
        headers = [(b"host", host.encode())]
        if origin is not None:
            headers.append((b"origin", origin.encode()))
        headers.extend(extra_headers)
        scope = {"type": scope_type, "method": method, "path": path, "scheme": "ws" if scope_type == "websocket" else "http", "headers": headers}
        requests = [{"type": "http.request", "body": part, "more_body": index < len(chunks or [body]) - 1}
                    for index, part in enumerate(chunks or [body])]
        messages = []
        seen = []

        async def receive():
            return requests.pop(0) if requests else {"type": "http.disconnect"}

        async def send(message):
            messages.append(message)

        async def app(scope, receive, send):
            seen.append(scope)
            if scope["type"] == "websocket":
                await send({"type": "websocket.accept"})
                return
            total = b""
            while True:
                message = await receive()
                total += message.get("body", b"")
                if not message.get("more_body", False):
                    break
            await send({"type": "http.response.start", "status": 200, "headers": []})
            await send({"type": "http.response.body", "body": total or b"ok"})

        asyncio.run(LocalBrowserContent(app)(scope, receive, send))
        return messages, seen

    def test_local_native_and_same_origin_requests_pass(self):
        for origin in (None, "http://127.0.0.1:7860"):
            messages, seen = self.request(origin=origin, body=b"{}")
            self.assertEqual(messages[0]["status"], 200)
            self.assertEqual(messages[-1]["body"], b"{}")
            self.assertEqual(len(seen), 1)

    def test_non_loopback_and_malformed_hosts_are_rejected(self):
        for host in ("rebind.example.invalid", "127.0.0.1.evil.invalid", "user@localhost", "localhost:0", "localhost:99999", "localhost/path", "localhost.", "localhost\t"):
            with self.subTest(host=host):
                messages, seen = self.request(host=host)
                self.assertEqual(messages[0]["status"], 400)
                self.assertEqual(seen, [])

    def test_duplicate_authority_and_origin_headers_are_rejected(self):
        for headers in ([(b"host", b"localhost")], [(b"origin", b"http://127.0.0.1:7860")]):
            messages, seen = self.request(origin="http://127.0.0.1:7860", extra_headers=headers)
            self.assertEqual(messages[0]["status"], 400)
            self.assertEqual(seen, [])

    def test_foreign_and_opaque_origins_are_rejected_before_callback(self):
        for origin in ("https://evil.example.invalid", "null", "http://localhost:7860", "http://127.0.0.1:9999", "https://127.0.0.1:7860", "http://127.0.0.1:7860/path"):
            with self.subTest(origin=origin):
                messages, seen = self.request(origin=origin)
                self.assertEqual(messages[0]["status"], 403)
                self.assertEqual(seen, [])

    def test_filesystem_escape_paths_are_rejected_before_file_resolution(self):
        for path in ("/static/C:canary.txt", "/static/C:/canary.txt", "/static//windows/win.ini",
                     "/static/../canary.txt", "/static/" + chr(92) + "canary.txt", "/static/" + chr(0)):
            with self.subTest(path=path):
                messages, seen = self.request(path=path, method="GET")
                self.assertEqual(messages[0]["status"], 400)
                self.assertEqual(seen, [])

    def test_unused_upload_route_is_rejected(self):
        for path in ("/upload", "/upload/", "/gradio_api/upload", "/gradio_api/upload/"):
            messages, seen = self.request(path=path, body=b"unneeded upload")
            self.assertEqual(messages[0]["status"], 403)
            self.assertEqual(seen, [])

    def test_unsafe_asset_path_formats_are_rejected_before_routing(self):
        for path in ("/static/C:fixture/file.txt", "/static/../fixture.txt", "/static/./fixture.txt",
                     "/static/..\\fixture.txt", "/static//fixture.txt", "/static/%2e%2e/fixture.txt",
                     "/static/fixture\x00.txt"):
            with self.subTest(path=path):
                messages, seen = self.request(path=path, method="GET")
                self.assertEqual(messages[0]["status"], 400)
                self.assertEqual(seen, [])

    def test_oversized_body_rejected_even_with_missing_or_false_length(self):
        for headers in ([], [(b"content-length", b"2")]):
            messages, seen = self.request(chunks=[b"a" * 32768, b"b" * 32768, b"c"], extra_headers=headers)
            self.assertEqual(messages[0]["status"], 413)
            self.assertEqual(seen, [])

    def test_websocket_checks_authority_before_acceptance(self):
        for host, origin in (("rebind.example.invalid", "http://rebind.example.invalid"), ("127.0.0.1:7860", "https://evil.example.invalid")):
            messages, seen = self.request(host=host, origin=origin, scope_type="websocket")
            self.assertEqual(messages, [{"type": "websocket.close", "code": 1008}])
            self.assertEqual(seen, [])


class ActualGradioBoundaryTests(unittest.TestCase):
    def test_real_root_config_and_numeric_rules_callback_obey_boundary(self):
        importlib.import_module("pydantic.v1")
        from gradio.routes import App
        from starlette.middleware import Middleware
        from starlette.testclient import TestClient

        from frontend.workspace import create_clinical_app

        blocks = create_clinical_app()
        blocks.queue(default_concurrency_limit=1, max_size=16)
        blocks.max_file_size = None
        app = App.create_app(blocks, app_kwargs={"middleware": [Middleware(LocalBrowserContent)]})
        clicks = {blocks.blocks[c].value: i for i, callback in blocks.fns.items()
                  for c, event in callback.targets if event == "click"}
        payload = {"data": ["The patient has OD pain and blurred vision.", "OD", "rules"],
                   "fn_index": clicks["Show meaning"], "session_hash": "security-audit"}
        with TestClient(app, base_url="http://127.0.0.1:7860") as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/config").status_code, 200)
            self.assertEqual(client.get("/static/img/logo.svg").status_code, 200)
            response = client.post("/gradio_api/run/predict", json=payload, headers={"Origin": "http://127.0.0.1:7860"})
            self.assertEqual(response.status_code, 200)
            self.assertIn("right eye", response.json()["data"][0])
            for path in ("/config", "/gradio_api/run/predict"):
                response = client.request("GET" if path == "/config" else "POST", path,
                                          json=None if path == "/config" else payload,
                                          headers={"Host": "rebind.example.invalid", "Origin": "http://rebind.example.invalid"})
                self.assertEqual(response.status_code, 400)
            # A drive-relative name previously made ntpath.join discard the D: static root.
            from tempfile import TemporaryDirectory

            with TemporaryDirectory(prefix="medpulse-audit-") as directory:
                from pathlib import Path

                canary = Path(directory) / "canary.txt"
                canary.write_text("harmless canary", encoding="utf-8")
                response = client.get("/static/" + str(canary).replace(chr(92), "/").replace(":/", ":", 1))
                self.assertEqual(response.status_code, 400)
            response = client.post("/gradio_api/upload", files={"files": ("audit.txt", b"probe", "text/plain")})
            self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
