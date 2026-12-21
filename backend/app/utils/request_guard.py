"""Bound API payloads and prevent sensitive exception details reaching logs or clients."""
import logging
import uuid
from starlette.responses import JSONResponse
from starlette.datastructures import MutableHeaders

logger = logging.getLogger("rayachoti_rentals")
MAX_BODY_BYTES = 1024 * 1024


class RequestGuard:
    def __init__(self, app, *, production=False, allow_local_upload=False, api_prefix="/api/v1"):
        self.app = app
        self.production = production
        self.api_prefix = api_prefix
        self.allow_local_upload = allow_local_upload

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = uuid.uuid4().hex
        started = False

        async def guarded_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                headers["Cache-Control"] = "private, no-store"
                if self.production:
                    headers["Strict-Transport-Security"] = "max-age=31536000"
            await send(message)

        async def reject(code, detail):
            await JSONResponse({"detail": detail}, status_code=code)(scope, receive, guarded_send)

        try:
            path = scope.get("path", "")
            local_upload = self.allow_local_upload and path == self.api_prefix + "/media/upload-local"
            if scope["method"] in {"POST", "PUT", "PATCH", "DELETE"} and not local_upload:
                headers = dict(scope["headers"])
                length = headers.get(b"content-length")
                if length is not None:
                    if not length.isdigit():
                        return await reject(400, "Invalid Content-Length.")
                    if len(length) > 10 or int(length) > MAX_BODY_BYTES:
                        return await reject(413, "Request body too large.")
                chunks = bytearray()
                while True:
                    msg = await receive()
                    if msg["type"] == "http.disconnect":
                        return
                    chunk = msg.get("body", b"")
                    if len(chunks) + len(chunk) > MAX_BODY_BYTES:
                        return await reject(413, "Request body too large.")
                    chunks.extend(chunk)
                    if not msg.get("more_body", False):
                        break
                body = bytes(chunks)
                delivered = False
                original_receive = receive

                async def replay():
                    nonlocal delivered
                    if not delivered:
                        delivered = True
                        return {"type": "http.request", "body": body, "more_body": False}
                    return await original_receive()

                receive = replay
            await self.app(scope, receive, guarded_send)
        except Exception as exc:
            # Exception strings, traces, headers and parsed input can contain secrets.
            logger.error("request_failed request_id=%s error_type=%s", request_id, type(exc).__name__)
            if started:
                raise
            await reject(500, "Unexpected server error. Please try again later.")
