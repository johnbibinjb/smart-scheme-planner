"""Request correlation and safe access logging.

The middleware never logs request bodies, query strings, authorization headers
or document content. It records only what is needed to correlate an audit event
with a server log line.
"""

from __future__ import annotations

import ipaddress
import logging
import re
import time
import uuid
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("schemewise.http")
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{8,128}$")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if REQUEST_ID_PATTERN.fullmatch(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        # audit_events.ip_address is INET; TestClient and some proxies provide
        # non-IP hosts, so only a parsed address is recorded.
        client_ip = None
        if request.client:
            try:
                client_ip = str(ipaddress.ip_address(request.client.host))
            except ValueError:
                client_ip = None
        request.state.client_ip = client_ip
        request.state.user_agent = (request.headers.get("User-Agent") or "")[:512] or None
        request.state.started_at = time.perf_counter()

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        duration_ms = int((time.perf_counter() - request.state.started_at) * 1000)
        logger.info(
            "%s %s -> %s (%d ms) request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response
