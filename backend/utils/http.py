"""Pure-Python WSGI HTTP parsing, multipart handling, and JSON responses."""

from __future__ import annotations

import json
from dataclasses import dataclass
from email.parser import BytesParser
from email.policy import default as email_default_policy
from typing import Any
from urllib.parse import parse_qs

from config import Settings
from utils.errors import ValidationError


@dataclass
class UploadedFile:
    field_name: str
    filename: str
    content_type: str
    data: bytes


@dataclass
class Request:
    method: str
    path: str
    query: dict[str, list[str]]
    headers: dict[str, str]
    body: bytes
    path_params: dict[str, str]

    def query_param(self, key: str, default: str = "") -> str:
        values = self.query.get(key)
        return values[0] if values else default

    def json(self) -> dict[str, Any]:
        if not self.body:
            return {}
        try:
            parsed = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValidationError("Request body must be valid JSON.") from exc
        if not isinstance(parsed, dict):
            raise ValidationError("JSON payload must be an object.")
        return parsed

    def multipart(self) -> tuple[dict[str, str], dict[str, UploadedFile]]:
        """Parse multipart/form-data body without deprecated stdlib cgi."""
        content_type = self.headers.get("CONTENT_TYPE", "")
        if "multipart/form-data" not in content_type.lower():
            raise ValidationError("Expected multipart/form-data content type.")
        raw_message = (
            f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
            + self.body
        )
        msg = BytesParser(policy=email_default_policy).parsebytes(raw_message)
        if not msg.is_multipart():
            raise ValidationError("Malformed multipart/form-data payload.")

        fields: dict[str, str] = {}
        files: dict[str, UploadedFile] = {}
        for part in msg.iter_parts():
            disposition = part.get("Content-Disposition", "")
            if not disposition:
                continue
            name = part.get_param("name", header="Content-Disposition")
            if not name:
                continue
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""
            if filename is not None:
                files[name] = UploadedFile(
                    field_name=name,
                    filename=filename,
                    content_type=part.get_content_type(),
                    data=payload,
                )
            else:
                fields[name] = payload.decode("utf-8", errors="replace")
        return fields, files


def parse_wsgi_request(environ: dict[str, Any]) -> Request:
    """Build a Request object from a WSGI environ dict with upload size guard."""
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/") or "/"
    query = parse_qs(environ.get("QUERY_STRING", ""), keep_blank_values=True)

    headers: dict[str, str] = {}
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            headers[k[5:]] = v
        elif k in ("CONTENT_TYPE", "CONTENT_LENGTH"):
            headers[k] = v

    content_length_raw = environ.get("CONTENT_LENGTH") or "0"
    try:
        content_length = int(content_length_raw)
    except ValueError as exc:
        raise ValidationError("Invalid Content-Length header.") from exc

    max_bytes = Settings.MAX_UPLOAD_SIZE_BYTES + 1024 * 1024  # overhead allowance
    if content_length > max_bytes:
        raise ValidationError(
            f"Request payload exceeds maximum allowed size of {Settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    body = b""
    if content_length > 0 and environ.get("wsgi.input") is not None:
        body = environ["wsgi.input"].read(content_length)

    return Request(
        method=method,
        path=path,
        query=query,
        headers=headers,
        body=body,
        path_params={},
    )


def build_cors_headers(origin: str) -> list[tuple[str, str]]:
    """Compute safe CORS headers based on configured ALLOWED_ORIGINS."""
    allowed = Settings.ALLOWED_ORIGINS
    headers: list[tuple[str, str]] = [
        ("Vary", "Origin"),
        ("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS"),
        ("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Business-Id, X-Demo-Password"),
        ("Access-Control-Max-Age", "3600"),
    ]
    if "*" in allowed:
        headers.append(("Access-Control-Allow-Origin", "*"))
    elif origin and origin in allowed:
        headers.append(("Access-Control-Allow-Origin", origin))
    elif allowed:
        headers.append(("Access-Control-Allow-Origin", allowed[0]))
    return headers


def json_response(
    status_code: int,
    payload: Any,
    origin: str = "",
) -> tuple[str, list[tuple[str, str]], bytes]:
    """Serialize response body to UTF-8 JSON with standard HTTP headers."""
    status_phrases = {
        200: "200 OK",
        201: "201 Created",
        204: "204 No Content",
        400: "400 Bad Request",
        401: "401 Unauthorized",
        403: "403 Forbidden",
        404: "404 Not Found",
        405: "405 Method Not Allowed",
        413: "413 Payload Too Large",
        429: "429 Too Many Requests",
        500: "500 Internal Server Error",
        502: "502 Bad Gateway",
        503: "503 Service Unavailable",
    }
    status_text = status_phrases.get(status_code, f"{status_code} Status")
    body = b"" if status_code == 204 else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("X-Content-Type-Options", "nosniff"),
        *build_cors_headers(origin),
    ]
    return status_text, headers, body
