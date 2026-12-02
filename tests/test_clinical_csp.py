import asyncio
import unittest

from clinical_app import LOCAL_CONTENT_POLICY, LocalBrowserContent


class LocalBrowserContentTests(unittest.TestCase):
    def test_root_removes_only_gradio_optional_remote_resizer(self):
        page = (b'<html><head><script src="/assets/app.js"></script>'
                b'<script async\n src="https://cdnjs.cloudflare.com/ajax/libs/iframe-resizer/4.3.1/'
                b'iframeResizer.contentWindow.min.js"></script>'
                b'<script src="https://example.invalid/other.js"></script></head></html>')

        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"text/html"), (b"content-length", b"999")]})
            await send({"type": "http.response.body", "body": page[:96], "more_body": True})
            await send({"type": "http.response.body", "body": page[96:]})

        messages = []

        async def capture(message):
            messages.append(message)

        async def receive():
            return {"type": "http.request", "body": b""}

        asyncio.run(LocalBrowserContent(app)({"type": "http", "method": "GET", "path": "/",
                                              "headers": [(b"host", b"127.0.0.1:7860")]}, receive, capture))

        start, body = messages
        headers = dict(start["headers"])
        self.assertEqual(headers[b"content-security-policy"].decode(), LOCAL_CONTENT_POLICY)
        self.assertEqual(headers[b"content-length"], str(len(body["body"])).encode())
        self.assertIn(b"/assets/app.js", body["body"])
        self.assertIn(b"https://example.invalid/other.js", body["body"])
        self.assertNotIn(b"iframe-resizer", body["body"])

    def test_queue_stream_is_not_buffered_or_rewritten(self):
        chunks = [{"type": "http.response.body", "body": b"data: first\n\n", "more_body": True},
                  {"type": "http.response.body", "body": b"data: done\n\n"}]

        async def app(scope, receive, send):
            await send({"type": "http.response.start", "status": 200,
                        "headers": [(b"content-type", b"text/event-stream")]})
            for chunk in chunks:
                await send(chunk)

        messages = []

        async def capture(message):
            messages.append(message)

        async def receive():
            return {"type": "http.request", "body": b""}

        asyncio.run(LocalBrowserContent(app)({"type": "http", "method": "GET", "path": "/gradio_api/queue/data",
                                              "headers": [(b"host", b"127.0.0.1:7860")]}, receive, capture))

        self.assertEqual(messages[1:], chunks)
        self.assertIn(LOCAL_CONTENT_POLICY.encode(), dict(messages[0]["headers"])[b"content-security-policy"])


if __name__ == "__main__":
    unittest.main()
