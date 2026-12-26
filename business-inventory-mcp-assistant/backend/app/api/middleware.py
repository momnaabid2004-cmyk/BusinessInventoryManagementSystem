"""Pure ASGI middleware: request id, body size limit, access log, security headers."""
import json
import logging
import re
import time
import uuid

from app.core.config import get_settings
from app.core.logging import request_id_var

log = logging.getLogger("app.access")


class _TooLarge(Exception):
    pass


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        supplied = headers.get(b"x-request-id", b"").decode("latin-1")
        request_id = supplied if re.fullmatch(r"[A-Za-z0-9\-]{8,64}", supplied) else uuid.uuid4().hex
        token = request_id_var.set(request_id)
        limit, started, status, received = get_settings().max_request_bytes, time.perf_counter(), 500, 0
        response_started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > limit:
                raise _TooLarge
            return message

        async def wrapped_send(message):
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status, response_started = message["status"], True
                message["headers"] = [*message["headers"], (b"x-request-id", request_id.encode()),
                                      (b"x-content-type-options", b"nosniff"), (b"x-frame-options", b"DENY"),
                                      (b"referrer-policy", b"no-referrer"), (b"cache-control", b"no-store")]
            await send(message)

        async def reject():
            body = json.dumps({"error": {"code": "request_too_large", "message": "Request body is too large",
                                         "request_id": request_id}}).encode()
            await wrapped_send({"type": "http.response.start", "status": 413,
                                "headers": [(b"content-type", b"application/json")]})
            await wrapped_send({"type": "http.response.body", "body": body})

        try:
            declared = headers.get(b"content-length", b"0")
            if declared.isdigit() and int(declared) > limit:
                await reject()
            else:
                try:
                    await self.app(scope, limited_receive, wrapped_send)
                except _TooLarge:
                    if not response_started:
                        await reject()
        finally:
            log.info("request", extra={"method": scope["method"], "path": scope["path"], "status": status,
                                       "duration_ms": round((time.perf_counter() - started) * 1000)})
            request_id_var.reset(token)
