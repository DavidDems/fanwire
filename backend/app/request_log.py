"""One log line per API request on Lambda: which route, its answer, its time.

API Gateway sends every address through one catch-all route, so its access log
cannot say which route was slow. This line can, and shares `request_id` with the
access log line, which has the whole time, a container's start included. Neither
holds an address, a query, a header or a user (ADR 0062 item 2).
"""

import time

from aws_lambda_powertools import Logger
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = Logger()


class RequestLog:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # Mangum puts Lambda's event here; the dev server and the tests have none.
        event = scope.get("aws.event")
        # The keep-warm call and the start's rehearsal ask /health; no visitor does.
        if event is None or scope["path"] == "/health":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status = 500  # what the caller gets when the app raises before answering

        async def watch(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, watch)
        finally:
            route = scope.get("route")
            logger.info(
                "request",
                extra={
                    "request_id": event["requestContext"].get("requestId"),
                    "method": scope["method"],
                    # The template, /players/{player_id}: the address itself holds ids.
                    "route": route.path if route else "unmatched",
                    "status": status,
                    "app_ms": round((time.perf_counter() - started) * 1000),
                },
            )
