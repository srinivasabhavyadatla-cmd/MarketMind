"""Lightweight pure-Python WSGI router without external web frameworks."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, Callable

from config import Settings
from utils.errors import AppError, NotFoundError
from utils.http import Request, build_cors_headers, json_response, parse_wsgi_request

logger = logging.getLogger("marketmind.router")

Handler = Callable[[Request], tuple[int, Any]]


@dataclass
class Route:
    method: str
    pattern: re.Pattern[str]
    handler: Handler


class WSGIRouter:
    """Regex-backed WSGI router supporting path parameters, CORS, and error mapping."""

    def __init__(self) -> None:
        self._routes: list[Route] = []

    def add(self, method: str, path_template: str, handler: Handler) -> None:
        regex_str = re.sub(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}", r"(?P<\1>[^/]+)", path_template)
        pattern = re.compile(f"^{regex_str}/?$")
        self._routes.append(Route(method=method.upper(), pattern=pattern, handler=handler))

    def get(self, path: str) -> Callable[[Handler], Handler]:
        return self._decorator("GET", path)

    def post(self, path: str) -> Callable[[Handler], Handler]:
        return self._decorator("POST", path)

    def put(self, path: str) -> Callable[[Handler], Handler]:
        return self._decorator("PUT", path)

    def patch(self, path: str) -> Callable[[Handler], Handler]:
        return self._decorator("PATCH", path)

    def delete(self, path: str) -> Callable[[Handler], Handler]:
        return self._decorator("DELETE", path)

    def _decorator(self, method: str, path: str) -> Callable[[Handler], Handler]:
        def wrapper(fn: Handler) -> Handler:
            self.add(method, path, fn)
            return fn

        return wrapper

    def __call__(self, environ: dict[str, Any], start_response: Callable[..., Any]) -> list[bytes]:
        origin = environ.get("HTTP_ORIGIN", "")
        method = environ.get("REQUEST_METHOD", "GET").upper()
        path = environ.get("PATH_INFO", "/") or "/"

        if method == "OPTIONS":
            headers = [("Content-Length", "0"), *build_cors_headers(origin)]
            start_response("204 No Content", headers)
            return [b""]

        try:
            req = parse_wsgi_request(environ)
            matched_path = False
            for route in self._routes:
                match = route.pattern.match(path)
                if match:
                    matched_path = True
                    if route.method == method:
                        req.path_params = match.groupdict()
                        status_code, payload = route.handler(req)
                        status_text, headers, body = json_response(status_code, payload, origin)
                        start_response(status_text, headers)
                        return [body]

            if matched_path:
                status_text, headers, body = json_response(
                    405,
                    {"error": {"code": "method_not_allowed", "message": f"Method {method} not allowed for {path}."}},
                    origin,
                )
                start_response(status_text, headers)
                return [body]

            raise NotFoundError(f"Endpoint '{path}' was not found.")
        except AppError as exc:
            status_text, headers, body = json_response(
                exc.status_code,
                {
                    "error": {
                        "code": exc.error_code,
                        "message": exc.message,
                        "details": exc.details,
                    }
                },
                origin,
            )
            start_response(status_text, headers)
            return [body]
        except Exception as exc:  # noqa: BLE001
            logger.exception("Unhandled server error on %s %s", method, path)
            msg = str(exc) if Settings.DEBUG else "An unexpected internal server error occurred."
            status_text, headers, body = json_response(
                500,
                {"error": {"code": "internal_error", "message": msg}},
                origin,
            )
            start_response(status_text, headers)
            return [body]
