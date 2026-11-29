"""Local browser policy and entry points for the clinical workspace."""
from frontend.workspace import create_clinical_app, render_clinical_result

__all__ = ["LocalBrowserContent", "create_clinical_app", "render_clinical_result"]

LOCAL_CONTENT_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; frame-src 'self' blob:; object-src 'none'; base-uri 'self'"
)


class LocalBrowserContent:
    """Keep the stock Gradio page and its dependencies on loopback."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        async def send_local(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []),
                                      (b"content-security-policy", LOCAL_CONTENT_POLICY.encode("ascii"))]
            await send(message)

        await self.app(scope, receive, send_local)
