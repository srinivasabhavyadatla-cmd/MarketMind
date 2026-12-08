"""Isolated Prometheus-compatible metrics instrumentation for MarketMind.

Designed so monitoring failures can never disrupt normal API request handling.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("marketmind.monitoring")

try:
    from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, Counter, Gauge, Histogram, generate_latest

    _PROMETHEUS_AVAILABLE = True
except ImportError:  # pragma: no cover - safe fallback if prometheus_client absent
    CONTENT_TYPE_LATEST = "text/plain; version=0.0.4; charset=utf-8"
    REGISTRY = None
    _PROMETHEUS_AVAILABLE = False

    def generate_latest(_registry: Any = None) -> bytes:
        return b""


def _get_or_create_metrics() -> tuple[Any, Any, Any] | tuple[None, None, None]:
    if not _PROMETHEUS_AVAILABLE:
        return None, None, None

    try:
        req_counter = Counter(
            "marketmind_http_requests_total",
            "Total HTTP requests processed by MarketMind backend",
            ["method", "endpoint", "status_code"],
        )
    except ValueError:
        req_counter = REGISTRY._names_to_collectors.get("marketmind_http_requests_total")  # type: ignore[union-attr]

    try:
        req_latency = Histogram(
            "marketmind_http_request_duration_seconds",
            "HTTP request latency in seconds",
            ["method", "endpoint"],
            buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0),
        )
    except ValueError:
        req_latency = REGISTRY._names_to_collectors.get("marketmind_http_request_duration_seconds")  # type: ignore[union-attr]

    try:
        in_flight = Gauge(
            "marketmind_http_in_flight_requests",
            "Number of HTTP requests currently in progress",
        )
    except ValueError:
        in_flight = REGISTRY._names_to_collectors.get("marketmind_http_in_flight_requests")  # type: ignore[union-attr]

    return req_counter, req_latency, in_flight


HTTP_REQUESTS_TOTAL, HTTP_REQUEST_DURATION_SECONDS, HTTP_IN_FLIGHT_REQUESTS = _get_or_create_metrics()


def track_in_flight(delta: int) -> None:
    """Safely increment or decrement the in-flight request gauge."""
    try:
        if HTTP_IN_FLIGHT_REQUESTS is not None:
            if delta > 0:
                HTTP_IN_FLIGHT_REQUESTS.inc(delta)
            elif delta < 0:
                HTTP_IN_FLIGHT_REQUESTS.dec(abs(delta))
    except Exception:  # noqa: BLE001
        logger.debug("Ignoring non-fatal in-flight gauge metric error.", exc_info=True)


def record_http_request(
    method: str,
    endpoint: str,
    status_code: int,
    duration_seconds: float,
) -> None:
    """Safely record request count and latency histogram metrics."""
    try:
        clean_method = (method or "UNKNOWN").upper()
        clean_endpoint = endpoint or "/"
        clean_status = str(int(status_code))
        if HTTP_REQUESTS_TOTAL is not None:
            HTTP_REQUESTS_TOTAL.labels(
                method=clean_method,
                endpoint=clean_endpoint,
                status_code=clean_status,
            ).inc()
        if HTTP_REQUEST_DURATION_SECONDS is not None:
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=clean_method,
                endpoint=clean_endpoint,
            ).observe(max(0.0, float(duration_seconds)))
    except Exception:  # noqa: BLE001
        logger.debug("Ignoring non-fatal HTTP metrics recording error.", exc_info=True)


def render_prometheus_metrics() -> tuple[bytes, str]:
    """Return Prometheus exposition payload and content-type header."""
    try:
        payload = generate_latest(REGISTRY) if _PROMETHEUS_AVAILABLE else b"# prometheus_client unavailable\n"
        return payload, CONTENT_TYPE_LATEST
    except Exception:  # noqa: BLE001
        logger.debug("Metrics rendering fallback triggered.", exc_info=True)
        return b"", CONTENT_TYPE_LATEST
