"""Local browser policy and entry points for the clinical workspace."""
import re

from frontend.workspace import create_clinical_app, render_clinical_result

__all__ = ["LocalBrowserContent", "create_clinical_app", "render_clinical_result"]

LOCAL_CONTENT_POLICY = (
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; frame-src 'self' blob:; object-src 'none'; "
    "base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
)
OPTIONAL_IFRAME_RESIZER = re.compile(
    rb"<script\b(?=[^>]*\bsrc=[\"']https://cdnjs\.cloudflare\.com/ajax/libs/iframe-resizer/4\.3\.1/"
    rb"iframeResizer\.contentWindow\.min\.js[\"'])[^>]*>\s*</script\s*>", re.IGNORECASE
)

MAX_REQUEST_BYTES = 64 * 1024
_LOOPBACK_AUTHORITY = re.compile(r"(localhost|127\.0\.0\.1|\[::1\])(?::([0-9]{1,5}))?", re.IGNORECASE)


def _authority(value, scheme):
    match = _LOOPBACK_AUTHORITY.fullmatch(value)
    if not match:
        return None
    port = int(match[2]) if match[2] is not None else (443 if scheme == "https" else 80)
    return (match[1].lower(), port) if 1 <= port <= 65535 else None


class LocalBrowserContent:
    """Keep the stock Gradio page and its dependencies on loopback."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        kind = scope.get("type")
        if kind not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        headers = scope.get("headers", [])
        hosts = [value.decode("latin-1") for name, value in headers if name.lower() == b"host"]
        origins = [value.decode("latin-1") for name, value in headers if name.lower() == b"origin"]
        scheme = {"ws": "http", "wss": "https"}.get(scope.get("scheme"), scope.get("scheme", "http"))
        status, error = 0, ""
        authority = _authority(hosts[0], scheme) if len(hosts) == 1 else None
        if authority is None or len(origins) > 1:
            status, error = 400, "Invalid local request authority."
        elif origins:
            origin = re.fullmatch(r"(https?)://(.+)", origins[0])
            if not origin or origin[1] != scheme or _authority(origin[2], scheme) != authority:
                status, error = 403, "Cross-origin local requests are not allowed."
        path = scope.get("path", "")
        if (any(char in path for char in (":", "\\", "%")) or "//" in path
                or any(part in {".", ".."} for part in path.split("/"))
                or any(ord(char) < 32 for char in path)):
            status, error = status or 400, error or "Invalid local request path."
        if scope.get("path", "").rstrip("/") in {"/upload", "/gradio_api/upload"}:
            status, error = status or 403, error or "File uploads are not available."
        if status:
            if kind == "websocket":
                await send({"type": "websocket.close", "code": 1008})
            else:
                await send({"type": "http.response.start", "status": status,
                            "headers": [(b"content-type", b"text/plain; charset=utf-8"),
                                        (b"x-content-type-options", b"nosniff")]})
                await send({"type": "http.response.body", "body": error.encode("ascii")})
            return
        if kind == "websocket":
            await self.app(scope, receive, send)
            return
        # Bound bytes before Gradio parses JSON or multipart, including chunked requests.
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            part = message.get("body", b"")
            if len(body) + len(part) > MAX_REQUEST_BYTES:
                await send({"type": "http.response.start", "status": 413, "headers": []})
                await send({"type": "http.response.body", "body": b"Local request body is too large."})
                return
            body.extend(part)
            if not message.get("more_body", False):
                break
        pending_body = bytes(body)

        async def receive_local():
            nonlocal pending_body
            if pending_body is not None:
                value, pending_body = pending_body, None
                return {"type": "http.request", "body": value, "more_body": False}
            return await receive()

        is_document = scope.get("method") == "GET" and scope.get("path") == "/"
        start_message = None
        body_chunks = []

        async def send_local(message):
            nonlocal start_message
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []),
                                                   (b"content-security-policy", LOCAL_CONTENT_POLICY.encode("ascii"))]}
                if is_document:
                    start_message = message
                    return
            if is_document and message["type"] == "http.response.body":
                body_chunks.append(message.get("body", b""))
                if message.get("more_body", False):
                    return
                body = OPTIONAL_IFRAME_RESIZER.sub(b"", b"".join(body_chunks))
                headers = [(name, value) for name, value in start_message["headers"] if name.lower() != b"content-length"]
                headers.append((b"content-length", str(len(body)).encode("ascii")))
                await send({**start_message, "headers": headers})
                await send({"type": "http.response.body", "body": body})
                return
            await send(message)

        await self.app(scope, receive_local, send_local)
