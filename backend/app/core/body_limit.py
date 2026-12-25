"""Reject request bodies that are too large, before the app stores them.

The largest real request is the 2 MB drug CSV plus its multipart wrapper. The
Content-Length header is checked first; a body sent without one is counted as
it arrives.
"""

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_response

MAX_BODY_BYTES = 3 * 1024 * 1024


class _BodyTooLarge(Exception):
    pass


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, max_bytes: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        reject = error_response(413, "PAYLOAD_TOO_LARGE", "The request is too large.")
        for name, value in scope["headers"]:
            if name == b"content-length" and value.isdigit():
                if int(value) > self.max_bytes:
                    await reject(scope, receive, send)
                    return

        received = 0
        too_large = False
        started = False

        async def counted_receive() -> Message:
            nonlocal received, too_large
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    too_large = True
                    raise _BodyTooLarge
            return message

        async def guarded_send(message: Message) -> None:
            nonlocal started
            # The framework turns the exception into its own 400; drop that.
            if too_large and not started:
                return
            started = True
            await send(message)

        try:
            await self.app(scope, counted_receive, guarded_send)
        except _BodyTooLarge:
            pass
        if too_large and not started:
            await reject(scope, receive, send)
