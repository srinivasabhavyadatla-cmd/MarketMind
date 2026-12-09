"""MarketMind FastAPI ASGI application preserving 100% compatibility with WSGI routes.

Runs side-by-side with `main.py` (WSGI) without altering existing endpoint handlers,
business services, SQLite data, or ChromaDB collections.

Run locally with Uvicorn:
    uvicorn fastapi_app:app --host 127.0.0.1 --port 8001
"""

from __future__ import annotations

from contextlib import asynccontextmanager
import inspect
import json
import logging
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

# Ensure backend directory and local .venv work cleanly whether invoked from root or backend/
BACKEND_DIR = Path(__file__).resolve().parent
if __name__ == "__main__" and sys.prefix == sys.base_prefix and os.environ.get("MARKETMIND_NO_REEXEC") != "1":
    _venv_candidates = [
        BACKEND_DIR / ".venv" / "Scripts" / "python.exe",
        BACKEND_DIR / ".venv" / "bin" / "python",
    ]
    for _venv_py in _venv_candidates:
        if _venv_py.is_file() and Path(sys.executable).resolve() != _venv_py.resolve():
            _env = os.environ.copy()
            _env["MARKETMIND_NO_REEXEC"] = "1"
            raise SystemExit(subprocess.call([str(_venv_py), str(Path(__file__).resolve()), *sys.argv[1:]], env=_env))

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import Body, FastAPI, Path as FastAPIPath, Query, Request as FastAPIRequest, Response  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

from config import Settings  # noqa: E402
from database.db import db_session, init_db  # noqa: E402
from database.demo_seed import seed_demo_if_empty  # noqa: E402
from monitoring.metrics import (  # noqa: E402
    record_http_request,
    render_prometheus_metrics,
    track_in_flight,
)
from routes.api import health_check as wsgi_health_check, router as wsgi_router  # noqa: E402
from routes.router import enforce_demo_guards  # noqa: E402
from schemas import (  # noqa: E402
    AiModelsResponse,
    AnalyticsExplainRequest,
    AnalyticsExplainResponse,
    AnalyticsRecordCreateRequest,
    AnalyticsRecordResponse,
    AnalyticsRecordUpdateRequest,
    AnalyticsResponse,
    BusinessCreateRequest,
    BusinessResponse,
    BusinessScopeRequest,
    BusinessUpdateRequest,
    BusinessesResponse,
    CampaignCompareResponse,
    CampaignEditRequest,
    CampaignGenerateRequest,
    CampaignResponse,
    CampaignsResponse,
    CsvImportResponse,
    DashboardResponse,
    DeleteResponse,
    DocumentResponse,
    DocumentsResponse,
    ErrorResponse,
    HealthResponse,
    LeadCreateRequest,
    LeadResponse,
    LeadUpdateRequest,
    LeadsResponse,
    PitchResponse,
    PitchesResponse,
    PreferencesResponse,
    PreferencesUpdateRequest,
    RagAskRequest,
    RagAskResponse,
    RagReindexRequest,
    ReadinessResponse,
    RegenerateSectionRequest,
    ReindexAllResponse,
    ReportCreateRequest,
    ReportRenameRequest,
    ReportResponse,
    ReportsResponse,
    SalesPitchGenerateRequest,
    SalesPitchUpdateRequest,
)
from utils.errors import AppError  # noqa: E402
from utils.http import Request as MarketMindRequest  # noqa: E402

logging.basicConfig(
    level=logging.INFO if not Settings.DEBUG else logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("marketmind.fastapi")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema safely on ASGI startup without wiping existing data."""
    init_db()
    seed_result = seed_demo_if_empty()
    logger.info(
        "MarketMind FastAPI lifespan started (db=%s, registered_endpoints=%s, seeded=%s)",
        Settings.DATABASE_PATH,
        REGISTERED_EXISTING_ENDPOINTS_COUNT,
        seed_result.get("seeded", False),
    )
    yield
    logger.info("MarketMind FastAPI lifespan shutting down.")


app = FastAPI(
    title="MarketMind API",
    description=(
        "Generative AI–Powered Sales & Marketing Intelligence Platform API "
        "(FastAPI ASGI compatibility layer preserving existing MarketMind contracts)."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
    responses={
        400: {"model": ErrorResponse, "description": "Validation Error"},
        404: {"model": ErrorResponse, "description": "Resource Not Found"},
        413: {"model": ErrorResponse, "description": "Payload Too Large"},
        500: {"model": ErrorResponse, "description": "Internal Server Error"},
    },
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=Settings.ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-Business-Id", "X-Demo-Password", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
    max_age=3600,
)


def _resolve_request_id(request: FastAPIRequest) -> str:
    existing = getattr(request.state, "request_id", None)
    if existing:
        return str(existing)
    incoming = (request.headers.get("x-request-id") or "").strip()
    if incoming and re.fullmatch(r"[A-Za-z0-9._\-]{1,64}", incoming):
        req_id = incoming
    else:
        req_id = uuid.uuid4().hex[:16]
    request.state.request_id = req_id
    return req_id


def _max_payload_bytes() -> int:
    return Settings.MAX_UPLOAD_SIZE_BYTES + 1024 * 1024


def _payload_too_large_response(request_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=413,
        content={
            "error": {
                "code": "payload_too_large",
                "message": f"Request payload exceeds maximum allowed size of {Settings.MAX_UPLOAD_SIZE_MB} MB.",
            }
        },
        headers={
            "X-Content-Type-Options": "nosniff",
            "X-Request-ID": request_id,
        },
    )


@app.middleware("http")
async def prometheus_and_security_middleware(request: FastAPIRequest, call_next: Any) -> Response:
    """Attach X-Request-ID, enforce 413 payload limit, log requests, and collect metrics."""
    start = time.perf_counter()
    req_id = _resolve_request_id(request)
    track_in_flight(1)
    status_code = 500
    try:
        max_bytes = _max_payload_bytes()
        cl_hdr = request.headers.get("content-length")
        if cl_hdr:
            try:
                if int(cl_hdr) > max_bytes:
                    resp = _payload_too_large_response(req_id)
                    status_code = resp.status_code
                    return resp
            except ValueError:
                pass

        # Buffer request body once in middleware for non-GET/HEAD/OPTIONS so 413 guard runs before Pydantic parsing
        if request.method.upper() in {"POST", "PUT", "PATCH"}:
            body_bytes = await request.body()
            if len(body_bytes) > max_bytes:
                resp = _payload_too_large_response(req_id)
                status_code = resp.status_code
                return resp

        response = await call_next(request)
        status_code = response.status_code
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers["X-Request-ID"] = req_id
        return response
    finally:
        elapsed = time.perf_counter() - start
        track_in_flight(-1)
        route_obj = request.scope.get("route")
        endpoint_label = getattr(route_obj, "path", None) or request.url.path
        logger.info(
            "request_completed method=%s path=%s endpoint=%s status=%s duration_ms=%.2f request_id=%s",
            request.method,
            request.url.path,
            endpoint_label,
            status_code,
            elapsed * 1000.0,
            req_id,
        )
        if endpoint_label != "/metrics":
            record_http_request(
                method=request.method,
                endpoint=endpoint_label,
                status_code=status_code,
                duration_seconds=elapsed,
            )


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: FastAPIRequest, exc: RequestValidationError
) -> JSONResponse:
    """Convert FastAPI/Pydantic 422 validation errors into MarketMind's 400 error envelope."""
    req_id = _resolve_request_id(request)
    errs = exc.errors()
    first = errs[0] if errs else {}
    loc_parts = [str(part) for part in first.get("loc", []) if part not in ("body", "query", "path")]
    loc_label = ".".join(loc_parts)
    msg = first.get("msg") or "Invalid request parameters or payload."
    if loc_label:
        msg = f"{loc_label}: {msg}"
    return JSONResponse(
        status_code=400,
        content={
            "error": {
                "code": "validation_error",
                "message": msg,
                "details": {"errors": errs},
            }
        },
        headers={"X-Content-Type-Options": "nosniff", "X-Request-ID": req_id},
    )


@app.exception_handler(AppError)
async def app_error_handler(request: FastAPIRequest, exc: AppError) -> JSONResponse:
    req_id = _resolve_request_id(request)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            }
        },
        headers={"X-Content-Type-Options": "nosniff", "X-Request-ID": req_id},
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: FastAPIRequest, exc: StarletteHTTPException) -> JSONResponse:
    req_id = _resolve_request_id(request)
    if exc.status_code == 404:
        code = "not_found"
        msg = f"Endpoint '{request.url.path}' was not found."
    elif exc.status_code == 405:
        code = "method_not_allowed"
        msg = f"Method {request.method} not allowed for {request.url.path}."
    else:
        code = "http_error"
        msg = str(exc.detail)
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"code": code, "message": msg}},
        headers={"X-Content-Type-Options": "nosniff", "X-Request-ID": req_id},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: FastAPIRequest, exc: Exception) -> JSONResponse:
    req_id = _resolve_request_id(request)
    logger.exception(
        "Unhandled FastAPI server error on %s %s request_id=%s",
        request.method,
        request.url.path,
        req_id,
    )
    msg = str(exc) if Settings.DEBUG else "An unexpected internal server error occurred."
    return JSONResponse(
        status_code=500,
        content={"error": {"code": "internal_error", "message": msg}},
        headers={"X-Content-Type-Options": "nosniff", "X-Request-ID": req_id},
    )


async def _to_marketmind_request(
    request: FastAPIRequest,
    override_body: bytes | None = None,
    path_params_override: dict[str, str] | None = None,
) -> MarketMindRequest:
    """Convert a FastAPI Request into MarketMind's internal Request dataclass safely."""
    max_bytes = _max_payload_bytes()
    content_length_hdr = request.headers.get("content-length")
    if content_length_hdr:
        try:
            declared_len = int(content_length_hdr)
        except ValueError as exc:
            raise AppError("Invalid Content-Length header.", status_code=400, error_code="validation_error") from exc
        if declared_len > max_bytes:
            raise AppError(
                f"Request payload exceeds maximum allowed size of {Settings.MAX_UPLOAD_SIZE_MB} MB.",
                status_code=413,
                error_code="payload_too_large",
            )

    body = override_body if override_body is not None else await request.body()
    if len(body) > max_bytes:
        raise AppError(
            f"Request payload exceeds maximum allowed size of {Settings.MAX_UPLOAD_SIZE_MB} MB.",
            status_code=413,
            error_code="payload_too_large",
        )

    headers_dict: dict[str, str] = {}
    for k, v in request.headers.items():
        upper_key = k.upper().replace("-", "_")
        headers_dict[upper_key] = v
    if override_body is not None:
        headers_dict.setdefault("CONTENT_TYPE", "application/json")

    raw_path_params = path_params_override if path_params_override is not None else {
        k: str(v) for k, v in request.path_params.items()
    }
    return MarketMindRequest(
        method=request.method.upper(),
        path=request.url.path,
        query=parse_qs(request.url.query, keep_blank_values=True),
        headers=headers_dict,
        body=body,
        path_params=raw_path_params,
    )


def _pattern_to_openapi_path(compiled_regex: str) -> str:
    """Convert WSGIRouter regex (`^/api/leads/(?P<id>[^/]+)/?$`) back to `/api/leads/{id}`."""
    path = compiled_regex
    if path.startswith("^"):
        path = path[1:]
    if path.endswith("$"):
        path = path[:-1]
    if path.endswith("/?"):
        path = path[:-2]
    path = re.sub(r"\(\?P<([a-zA-Z_][a-zA-Z0-9_]*)>[^)]+\)", r"{\1}", path)
    return path or "/"


def _infer_route_tag(path: str) -> str:
    if path.startswith("/api/health") or path.startswith("/api/ready") or path.startswith("/api/ai") or path.startswith("/api/preferences"):
        return "Health & Preferences"
    if path.startswith("/api/businesses"):
        return "Businesses"
    if path.startswith("/api/dashboard"):
        return "Dashboard"
    if path.startswith("/api/campaigns"):
        return "Campaign Generator"
    if path.startswith("/api/sales-pitches"):
        return "Sales Pitch Generator"
    if path.startswith("/api/leads"):
        return "Lead Intelligence"
    if path.startswith("/api/analytics"):
        return "Marketing Analytics"
    if path.startswith("/api/rag"):
        return "Knowledge Assistant (RAG)"
    if path.startswith("/api/reports"):
        return "Saved Reports"
    return "General"


def _check_sqlite_readiness() -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute("SELECT 1 AS ok").fetchone()
        select_ok = bool(row and row["ok"] == 1)
    return {
        "status": "ready" if select_ok else "degraded",
        "database": "ok" if select_ok else "error",
        "checks": {
            "sqlite_select_1": select_ok,
            "database_path": str(Settings.DATABASE_PATH),
            "chroma_dir_exists": Settings.CHROMA_PERSIST_DIR.exists(),
        },
    }


@app.get(
    "/api/health",
    response_model=HealthResponse,
    tags=["Health & Preferences"],
    summary="Health & Environment Configuration Check",
)
async def fastapi_health_check(request: FastAPIRequest) -> dict[str, Any]:
    mm_req = await _to_marketmind_request(request)
    enforce_demo_guards(mm_req.method, mm_req.path, mm_req)
    status_code, payload = await run_in_threadpool(wsgi_health_check, mm_req)
    if status_code != 200:
        return JSONResponse(status_code=status_code, content=payload)  # type: ignore[return-value]
    return payload


@app.get(
    "/api/ready",
    response_model=ReadinessResponse,
    tags=["Health & Preferences"],
    summary="Database & Storage Readiness Probe (SQLite SELECT 1)",
)
async def fastapi_readiness_check() -> Response:
    try:
        info = await run_in_threadpool(_check_sqlite_readiness)
        return JSONResponse(status_code=200, content=info)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Readiness check failed.")
        return JSONResponse(
            status_code=503,
            content={
                "status": "unavailable",
                "database": "error",
                "checks": {"sqlite_select_1": False, "error": str(exc)},
            },
        )


@app.get(
    "/metrics",
    tags=["Monitoring"],
    summary="Prometheus Metrics Scrape Endpoint",
    include_in_schema=True,
)
async def prometheus_metrics() -> Response:
    payload, media_type = render_prometheus_metrics()
    return Response(content=payload, media_type=media_type)


def _multipart_openapi(description: str, include_rag_fields: bool = False) -> dict[str, Any]:
    props: dict[str, Any] = {
        "file": {"type": "string", "format": "binary", "description": description},
        "business_id": {"type": "integer", "description": "Optional target business profile ID"},
    }
    if include_rag_fields:
        props["replace"] = {"type": "boolean", "description": "Replace existing document with same filename"}
        props["embedding_model"] = {"type": "string", "description": "Optional Hugging Face embedding model override"}
    return {
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": props,
                    }
                }
            },
        }
    }


_BIZ_QUERY = ("business_id", int | None, Query(default=None, gt=0, description="Business profile ID scope"))

_ROUTE_SPECS: dict[tuple[str, str], dict[str, Any]] = {
    ("GET", "/api/ai/models"): {"response_model": AiModelsResponse},
    ("GET", "/api/preferences"): {"response_model": PreferencesResponse},
    ("PUT", "/api/preferences"): {"body_model": PreferencesUpdateRequest, "response_model": PreferencesResponse},
    ("GET", "/api/businesses"): {"response_model": BusinessesResponse},
    ("POST", "/api/businesses"): {"body_model": BusinessCreateRequest, "response_model": BusinessResponse, "status_code": 201},
    ("GET", "/api/businesses/{id}"): {"has_id": True, "response_model": BusinessResponse},
    ("PUT", "/api/businesses/{id}"): {"has_id": True, "body_model": BusinessUpdateRequest, "response_model": BusinessResponse},
    ("DELETE", "/api/businesses/{id}"): {"has_id": True, "response_model": DeleteResponse},
    ("GET", "/api/dashboard"): {
        "queries": [
            _BIZ_QUERY,
            ("start_date", str | None, Query(default=None, description="Filter start date (YYYY-MM-DD)")),
            ("end_date", str | None, Query(default=None, description="Filter end date (YYYY-MM-DD)")),
        ],
        "response_model": DashboardResponse,
    },
    ("GET", "/api/campaigns"): {"queries": [_BIZ_QUERY], "response_model": CampaignsResponse},
    ("POST", "/api/campaigns/generate"): {"body_model": CampaignGenerateRequest, "response_model": CampaignResponse, "status_code": 201},
    ("GET", "/api/campaigns/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": CampaignResponse},
    ("PUT", "/api/campaigns/{id}"): {"has_id": True, "body_model": CampaignEditRequest, "body_optional": True, "response_model": CampaignResponse},
    ("POST", "/api/campaigns/{id}/regenerate-section"): {"has_id": True, "body_model": RegenerateSectionRequest, "response_model": CampaignResponse},
    ("GET", "/api/campaigns/{id}/compare"): {
        "has_id": True,
        "queries": [
            _BIZ_QUERY,
            ("version_a", int | None, Query(default=None, gt=0, description="First campaign version ID")),
            ("version_b", int | None, Query(default=None, gt=0, description="Second campaign version ID")),
        ],
        "response_model": CampaignCompareResponse,
    },
    ("DELETE", "/api/campaigns/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
    ("GET", "/api/sales-pitches"): {"queries": [_BIZ_QUERY], "response_model": PitchesResponse},
    ("POST", "/api/sales-pitches/generate"): {"body_model": SalesPitchGenerateRequest, "response_model": PitchResponse, "status_code": 201},
    ("GET", "/api/sales-pitches/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": PitchResponse},
    ("PUT", "/api/sales-pitches/{id}"): {"has_id": True, "body_model": SalesPitchUpdateRequest, "response_model": PitchResponse},
    ("POST", "/api/sales-pitches/{id}/regenerate-section"): {"has_id": True, "body_model": RegenerateSectionRequest, "response_model": PitchResponse},
    ("DELETE", "/api/sales-pitches/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
    ("GET", "/api/leads"): {
        "queries": [
            _BIZ_QUERY,
            ("search", str | None, Query(default=None)),
            ("category", str | None, Query(default=None)),
            ("status", str | None, Query(default=None)),
        ],
        "response_model": LeadsResponse,
    },
    ("POST", "/api/leads"): {"body_model": LeadCreateRequest, "response_model": LeadResponse, "status_code": 201},
    ("POST", "/api/leads/import-csv"): {
        "openapi_extra": _multipart_openapi("CSV file of leads to import under field 'file'"),
        "response_model": CsvImportResponse,
    },
    ("GET", "/api/leads/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": LeadResponse},
    ("PUT", "/api/leads/{id}"): {"has_id": True, "body_model": LeadUpdateRequest, "response_model": LeadResponse},
    ("DELETE", "/api/leads/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
    ("POST", "/api/leads/{id}/ai-followup"): {"has_id": True, "body_model": BusinessScopeRequest, "body_optional": True, "response_model": LeadResponse},
    ("GET", "/api/analytics"): {
        "queries": [
            _BIZ_QUERY,
            ("horizon", int | None, Query(default=3, ge=1, le=12, description="Forecast periods horizon (1-12)")),
            ("start_date", str | None, Query(default=None)),
            ("end_date", str | None, Query(default=None)),
            ("channel", str | None, Query(default=None)),
            ("search", str | None, Query(default=None)),
        ],
        "response_model": AnalyticsResponse,
    },
    ("POST", "/api/analytics/records"): {"body_model": AnalyticsRecordCreateRequest, "response_model": AnalyticsRecordResponse, "status_code": 201},
    ("PUT", "/api/analytics/records/{id}"): {"has_id": True, "body_model": AnalyticsRecordUpdateRequest, "response_model": AnalyticsRecordResponse},
    ("POST", "/api/analytics/import-csv"): {
        "openapi_extra": _multipart_openapi("CSV file of marketing records under field 'file'"),
        "response_model": CsvImportResponse,
    },
    ("DELETE", "/api/analytics/records/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
    ("POST", "/api/analytics/explain"): {"body_model": AnalyticsExplainRequest, "body_optional": True, "response_model": AnalyticsExplainResponse},
    ("GET", "/api/rag/documents"): {"queries": [_BIZ_QUERY], "response_model": DocumentsResponse},
    ("POST", "/api/rag/documents"): {
        "openapi_extra": _multipart_openapi("Document (.txt, .md, .csv, .docx) under field 'file'", include_rag_fields=True),
        "response_model": DocumentResponse,
        "status_code": 201,
    },
    ("GET", "/api/rag/documents/{id}/preview"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DocumentResponse},
    ("POST", "/api/rag/documents/{id}/reindex"): {"has_id": True, "body_model": RagReindexRequest, "body_optional": True, "response_model": DocumentResponse},
    ("POST", "/api/rag/reindex-all"): {"body_model": RagReindexRequest, "body_optional": True, "response_model": ReindexAllResponse},
    ("DELETE", "/api/rag/documents/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
    ("POST", "/api/rag/ask"): {"body_model": RagAskRequest, "body_optional": True, "response_model": RagAskResponse},
    ("GET", "/api/reports"): {
        "queries": [
            _BIZ_QUERY,
            ("report_type", str | None, Query(default=None)),
            ("search", str | None, Query(default=None)),
            ("start_date", str | None, Query(default=None)),
            ("end_date", str | None, Query(default=None)),
        ],
        "response_model": ReportsResponse,
    },
    ("POST", "/api/reports"): {"body_model": ReportCreateRequest, "response_model": ReportResponse, "status_code": 201},
    ("PUT", "/api/reports/{id}"): {"has_id": True, "body_model": ReportRenameRequest, "body_optional": True, "response_model": ReportResponse},
    ("DELETE", "/api/reports/{id}"): {"has_id": True, "queries": [_BIZ_QUERY], "response_model": DeleteResponse},
}


def _make_fastapi_endpoint(handler_fn: Any, spec: dict[str, Any]) -> Any:
    """Create a typed FastAPI endpoint wrapper preserving WSGI handler behavior & OpenAPI schemas."""
    has_id = bool(spec.get("has_id"))
    body_model = spec.get("body_model")
    body_optional = bool(spec.get("body_optional", False))
    query_specs = spec.get("queries") or []

    async def _adapted_endpoint(request: FastAPIRequest, **kwargs: Any) -> Any:
        path_override = {"id": str(kwargs["id"])} if has_id and "id" in kwargs else None
        override_body: bytes | None = None
        if body_model is not None:
            payload_obj = kwargs.get("payload")
            if payload_obj is not None:
                override_body = json.dumps(payload_obj.model_dump(exclude_unset=True), ensure_ascii=False).encode("utf-8")
            else:
                override_body = b"{}"

        mm_req = await _to_marketmind_request(
            request,
            override_body=override_body,
            path_params_override=path_override,
        )
        enforce_demo_guards(mm_req.method, mm_req.path, mm_req)
        status_code, payload = await run_in_threadpool(handler_fn, mm_req)
        if status_code == 204:
            return Response(status_code=204, headers={"X-Content-Type-Options": "nosniff"})
        return JSONResponse(
            status_code=status_code,
            content=payload,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    params: list[inspect.Parameter] = [
        inspect.Parameter("request", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=FastAPIRequest)
    ]
    annotations: dict[str, Any] = {"request": FastAPIRequest, "return": Any}

    if has_id:
        params.append(
            inspect.Parameter(
                "id",
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                default=FastAPIPath(..., gt=0, description="Positive integer resource ID"),
                annotation=int,
            )
        )
        annotations["id"] = int

    for q_name, q_type, q_default in query_specs:
        params.append(
            inspect.Parameter(
                q_name,
                inspect.Parameter.KEYWORD_ONLY,
                default=q_default,
                annotation=q_type,
            )
        )
        annotations[q_name] = q_type

    if body_model is not None:
        default_body = Body(default=None) if body_optional else Body(...)
        ann = body_model | None if body_optional else body_model
        params.append(
            inspect.Parameter(
                "payload",
                inspect.Parameter.KEYWORD_ONLY,
                default=default_body,
                annotation=ann,
            )
        )
        annotations["payload"] = ann

    _adapted_endpoint.__signature__ = inspect.Signature(params)  # type: ignore[attr-defined]
    _adapted_endpoint.__annotations__ = annotations
    return _adapted_endpoint


def _register_compatible_wsgi_routes() -> int:
    """Expose all existing WSGIRouter handlers natively via typed FastAPI OpenAPI routes."""
    registered = 1  # /api/health already registered above with typed Pydantic schema
    for route in wsgi_router._routes:
        openapi_path = _pattern_to_openapi_path(route.pattern.pattern)
        if openapi_path == "/api/health" and route.method == "GET":
            continue

        handler_fn = route.handler
        method = route.method
        spec = _ROUTE_SPECS.get((method, openapi_path), {})

        app.add_api_route(
            path=openapi_path,
            endpoint=_make_fastapi_endpoint(handler_fn, spec),
            methods=[method],
            tags=[_infer_route_tag(openapi_path)],
            name=f"{method.lower()}_{handler_fn.__name__}",
            summary=handler_fn.__name__.replace("handle_", "").replace("_", " ").title(),
            status_code=int(spec.get("status_code", 200)),
            response_model=spec.get("response_model"),
            openapi_extra=spec.get("openapi_extra"),
        )
        registered += 1

    return registered


REGISTERED_EXISTING_ENDPOINTS_COUNT = _register_compatible_wsgi_routes()


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("FASTAPI_PORT", "8001"))
    logger.info(
        "Starting MarketMind FastAPI server with %s registered endpoints at http://%s:%s",
        REGISTERED_EXISTING_ENDPOINTS_COUNT,
        Settings.HOST,
        port,
    )
    uvicorn.run(app, host=Settings.HOST, port=port)
