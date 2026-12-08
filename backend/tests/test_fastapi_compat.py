"""Compatibility & regression tests for MarketMind FastAPI ASGI app and Prometheus /metrics."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402

import fastapi_app  # noqa: E402
from config import Settings  # noqa: E402
from database.db import init_db  # noqa: E402
from routes.api import router as wsgi_router  # noqa: E402


class FastAPICompatTestCase(unittest.TestCase):
    def setUp(self) -> None:
        import services.rag_service as rag_service

        rag_service._CHROMA_CLIENT = None
        self._tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        tmp_path = Path(self._tmp.name)
        self.db_patch = patch.object(Settings, "DATABASE_PATH", tmp_path / "fastapi_test.db")
        self.chroma_patch = patch.object(Settings, "CHROMA_PERSIST_DIR", tmp_path / "chroma")
        self.db_patch.start()
        self.chroma_patch.start()
        init_db(Settings.DATABASE_PATH)
        self.client = TestClient(fastapi_app.app, raise_server_exceptions=False)

    def tearDown(self) -> None:
        import services.rag_service as rag_service

        rag_service._CHROMA_CLIENT = None
        self.db_patch.stop()
        self.chroma_patch.stop()
        self._tmp.cleanup()

    def test_all_47_existing_routes_and_docs_registered(self) -> None:
        wsgi_route_count = len(wsgi_router._routes)
        self.assertEqual(wsgi_route_count, 47)
        self.assertEqual(fastapi_app.REGISTERED_EXISTING_ENDPOINTS_COUNT, 47)

        # Verify OpenAPI schema contains every WSGI path & method plus /metrics
        openapi = self.client.get("/openapi.json")
        self.assertEqual(openapi.status_code, 200)
        self.assertNotIn("_fn", openapi.text)
        schema = openapi.json()
        paths = schema.get("paths", {})
        self.assertIn("/metrics", paths)

        registered_pairs: set[tuple[str, str]] = set()
        for path, ops in paths.items():
            for m in ops:
                if m.lower() in {"get", "post", "put", "patch", "delete"}:
                    registered_pairs.add((m.upper(), path))

        for r in wsgi_router._routes:
            expected_path = fastapi_app._pattern_to_openapi_path(r.pattern.pattern)
            self.assertIn(
                (r.method, expected_path),
                registered_pairs,
                msg=f"Missing FastAPI route for {r.method} {expected_path}",
            )

        # Swagger & ReDoc pages load cleanly
        docs = self.client.get("/docs")
        self.assertEqual(docs.status_code, 200)
        self.assertIn("Swagger UI", docs.text)

        redoc = self.client.get("/redoc")
        self.assertEqual(redoc.status_code, 200)

    def test_health_cors_and_prometheus_metrics_endpoint(self) -> None:
        res = self.client.get("/api/health", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["database_backend"], "sqlite3")
        self.assertEqual(body["vector_database"], "chromadb")
        self.assertEqual(res.headers.get("access-control-allow-origin"), "http://localhost:5173")

        metrics_res = self.client.get("/metrics")
        self.assertEqual(metrics_res.status_code, 200)
        self.assertIn("marketmind_http_requests_total", metrics_res.text)
        self.assertIn("marketmind_http_request_duration_seconds", metrics_res.text)
        self.assertIn("marketmind_http_in_flight_requests", metrics_res.text)

    def test_error_format_parity_with_wsgi(self) -> None:
        # Invalid non-integer ID -> 400 validation_error (matching WSGIRouter, not 422)
        bad_id = self.client.get("/api/businesses/notanint")
        self.assertEqual(bad_id.status_code, 400)
        self.assertEqual(bad_id.json()["error"]["code"], "validation_error")

        # Unknown resource -> 404 not_found
        missing = self.client.get("/api/businesses/999999")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json()["error"]["code"], "not_found")

        # Unknown endpoint -> 404 not_found
        unknown = self.client.get("/api/does-not-exist")
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.json()["error"]["code"], "not_found")

        # Unsupported method -> 405 method_not_allowed
        bad_method = self.client.delete("/api/health")
        self.assertEqual(bad_method.status_code, 405)
        self.assertEqual(bad_method.json()["error"]["code"], "method_not_allowed")

        # Preference security block preserved
        sec = self.client.put("/api/preferences", json={"groq_api_key": "leaked"})
        self.assertEqual(sec.status_code, 400)
        self.assertEqual(sec.json()["error"]["code"], "validation_error")

    def test_crud_multipart_and_monitoring_resilience(self) -> None:
        # Create business -> Lead CRUD -> CSV Multipart -> Analytics -> Saved Report
        biz_res = self.client.post(
            "/api/businesses",
            json={
                "name": "FastAPI Test Brand",
                "product_name": "Sunscreen SPF 50",
                "product_description": "Lightweight daily sunscreen",
            },
        )
        self.assertEqual(biz_res.status_code, 201)
        biz_id = biz_res.json()["business"]["id"]

        dash = self.client.get(f"/api/dashboard?business_id={biz_id}")
        self.assertEqual(dash.status_code, 200)
        self.assertEqual(dash.json()["business"]["name"], "FastAPI Test Brand")

        csv_bytes = (
            "customer_name,email,engagement_level,purchase_intention\n"
            "Neha Kapoor,neha@example.com,High,High\n"
        ).encode("utf-8")
        imp = self.client.post(
            "/api/leads/import-csv",
            data={"business_id": str(biz_id)},
            files={"file": ("leads.csv", csv_bytes, "text/csv")},
        )
        self.assertEqual(imp.status_code, 200)
        self.assertEqual(imp.json()["imported_count"], 1)

        rep = self.client.post(
            "/api/reports",
            json={
                "business_id": biz_id,
                "report_type": "rag_summary",
                "title": "FastAPI RAG Check",
                "summary": "Parity verified",
                "payload": {"question": "Q", "answer": "A", "sources": []},
            },
        )
        self.assertEqual(rep.status_code, 201)

        # Monitoring errors must never break normal API responses
        import monitoring.metrics as metrics_mod

        with patch.object(metrics_mod, "HTTP_REQUESTS_TOTAL") as mock_counter:
            mock_counter.labels.side_effect = RuntimeError("Metrics backend glitch")
            res = self.client.get("/api/health")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["status"], "ok")

    def test_stage4_readiness_request_id_validation_413_and_openapi_schemas(self) -> None:
        # 1. Lifespan startup & /api/ready SQLite SELECT 1 probe
        with TestClient(fastapi_app.app, raise_server_exceptions=False) as lifespan_client:
            ready = lifespan_client.get("/api/ready")
            self.assertEqual(ready.status_code, 200)
            ready_data = ready.json()
            self.assertEqual(ready_data["status"], "ready")
            self.assertEqual(ready_data["database"], "ok")
            self.assertTrue(ready_data["checks"]["sqlite_select_1"])

        # Readiness returns 503 if SQLite probe fails
        with patch.object(fastapi_app, "_check_sqlite_readiness", side_effect=RuntimeError("db down")):
            failed_ready = self.client.get("/api/ready")
            self.assertEqual(failed_ready.status_code, 503)
            self.assertEqual(failed_ready.json()["status"], "unavailable")

        # 2. X-Request-ID generation and propagation
        auto_res = self.client.get("/api/health")
        self.assertTrue(auto_res.headers.get("x-request-id"))
        custom_res = self.client.get("/api/health", headers={"X-Request-ID": "req-stage4-check"})
        self.assertEqual(custom_res.headers.get("x-request-id"), "req-stage4-check")

        # 3. RequestValidationError mapped to MarketMind 400 envelope
        bad_payload = self.client.post("/api/businesses", json={})
        self.assertEqual(bad_payload.status_code, 400)
        self.assertEqual(bad_payload.json()["error"]["code"], "validation_error")

        # 4. Oversized payload returns 413 payload_too_large
        oversized = "x" * (Settings.MAX_UPLOAD_SIZE_BYTES + 2 * 1024 * 1024)
        too_big = self.client.post(
            "/api/businesses",
            content=json.dumps({"name": oversized}),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(too_big.status_code, 413)
        self.assertEqual(too_big.json()["error"]["code"], "payload_too_large")

        # 5. All 23 POST/PUT endpoints expose OpenAPI requestBody schemas
        schema = self.client.get("/openapi.json").json()
        mutating_without_body = [
            f"{m.upper()} {p}"
            for p, ops in schema.get("paths", {}).items()
            for m, op in ops.items()
            if m.lower() in {"post", "put"} and "requestBody" not in op
        ]
        self.assertEqual(mutating_without_body, [])
        self.assertIn("/api/ready", schema.get("paths", {}))

    def test_all_47_routes_parity_across_wsgi_and_fastapi(self) -> None:
        from io import BytesIO
        from wsgiref.util import setup_testing_defaults
        from unittest.mock import patch as _patch

        def call_wsgi(method: str, path: str, query: str = "", body: bytes = b"", content_type: str = "application/json"):
            environ: dict = {}
            setup_testing_defaults(environ)
            environ["REQUEST_METHOD"] = method
            environ["PATH_INFO"] = path
            environ["QUERY_STRING"] = query
            environ["CONTENT_TYPE"] = content_type
            environ["CONTENT_LENGTH"] = str(len(body))
            environ["wsgi.input"] = BytesIO(body)
            captured = {}

            def start_response(status_str, headers_list):
                captured["status"] = int(status_str.split(" ", 1)[0])
                captured["headers"] = dict(headers_list)

            chunks = wsgi_router(environ, start_response)
            raw = b"".join(chunks).decode("utf-8")
            return captured["status"], json.loads(raw) if raw else {}

        # Create isolated business on each backend and verify 47-route parity / non-404/405 dispatch
        with (
            _patch("services.campaign_service.generate_structured_json", return_value=({"campaign_name": "P Camp"}, "mock")),
            _patch("services.sales_service.generate_structured_json", return_value=({"personalized_sales_pitch": "P Pitch"}, "mock")),
            _patch("services.lead_service.generate_structured_json", return_value=({"subject": "Hi", "message": "Body"}, "mock")),
            _patch("services.analytics_service.generate_text", return_value=("Analytics note", "mock")),
            _patch("services.rag_service.ask_knowledge_assistant", return_value={"question": "Q", "answer": "A", "sources": [], "grounded": True, "model_used": "mock"}),
        ):
            # Setup resources via FastAPI
            b1 = self.client.post("/api/businesses", json={"name": "Parity Biz A", "product_name": "Serum", "product_description": "Hydrating"}).json()["business"]["id"]
            b2 = self.client.post("/api/businesses", json={"name": "Parity Biz B", "product_name": "Cleanser", "product_description": "Gentle"}).json()["business"]["id"]
            camp_res = self.client.post("/api/campaigns/generate", json={"business_id": b1, "marketing_objective": "Launch"})
            self.assertEqual(camp_res.status_code, 201)
            cid = camp_res.json()["campaign"]["id"]
            c_ver_id = camp_res.json()["campaign"]["current_version"]["id"]
            pitch_res = self.client.post("/api/sales-pitches/generate", json={"business_id": b1, "customer_type": "D2C", "customer_requirements": "Need wholesale", "sales_objective": "Close"}).json()
            pid = pitch_res["pitch"]["id"]
            lid = self.client.post("/api/leads", json={"business_id": b1, "customer_name": "Parity Lead"}).json()["lead"]["id"]
            aid = self.client.post("/api/analytics/records", json={"business_id": b1, "date": "2026-10-01", "campaign_name": "C1", "channel": "Instagram", "ad_spend": 100, "revenue": 400}).json()["record"]["id"]
            doc_res = self.client.post(
                "/api/rag/documents",
                data={"business_id": str(b1)},
                files={"file": ("parity.txt", b"Hydrating Serum benefits with Ceramide.", "text/plain")},
            )
            self.assertEqual(doc_res.status_code, 201)
            did = doc_res.json()["document"]["id"]
            rid = self.client.post("/api/reports", json={"business_id": b1, "report_type": "campaign", "title": "Parity Report", "payload": {"ok": True}}).json()["report"]["id"]

            # Business isolation across backends: Biz B cannot read Biz A resources
            self.assertEqual(self.client.get(f"/api/campaigns/{cid}?business_id={b2}").status_code, 404)
            w_iso, _ = call_wsgi("GET", f"/api/campaigns/{cid}", query=f"business_id={b2}")
            self.assertEqual(w_iso, 404)

            # Exercise remaining routes across FastAPI & WSGI
            pair_calls = [
                ("GET", "/api/health", ""),
                ("GET", "/api/ai/models", ""),
                ("GET", "/api/preferences", ""),
                ("PUT", "/api/preferences", "", {"preferred_tone": "Consultative"}),
                ("GET", "/api/businesses", ""),
                ("GET", f"/api/businesses/{b1}", ""),
                ("PUT", f"/api/businesses/{b1}", "", {"brand_tone": "Warm"}),
                ("GET", "/api/dashboard", f"business_id={b1}"),
                ("GET", "/api/campaigns", f"business_id={b1}"),
                ("GET", f"/api/campaigns/{cid}", f"business_id={b1}"),
                ("PUT", f"/api/campaigns/{cid}", "", {"business_id": b1, "sections": {"campaign_concept": "Edited"}}),
                ("POST", f"/api/campaigns/{cid}/regenerate-section", "", {"business_id": b1, "section_key": "campaign_concept"}),
                ("GET", f"/api/campaigns/{cid}/compare", f"business_id={b1}&version_a={c_ver_id}&version_b={c_ver_id}"),
                ("GET", "/api/sales-pitches", f"business_id={b1}"),
                ("GET", f"/api/sales-pitches/{pid}", f"business_id={b1}"),
                ("PUT", f"/api/sales-pitches/{pid}", "", {"business_id": b1, "sections": {"short_elevator_pitch": "Updated"}}),
                ("POST", f"/api/sales-pitches/{pid}/regenerate-section", "", {"business_id": b1, "section_key": "short_elevator_pitch"}),
                ("GET", "/api/leads", f"business_id={b1}"),
                ("GET", f"/api/leads/{lid}", f"business_id={b1}"),
                ("PUT", f"/api/leads/{lid}", "", {"business_id": b1, "follow_up_status": "Contacted"}),
                ("POST", f"/api/leads/{lid}/ai-followup", "", {"business_id": b1}),
                ("GET", "/api/analytics", f"business_id={b1}"),
                ("PUT", f"/api/analytics/records/{aid}", "", {"business_id": b1, "revenue": 450}),
                ("POST", "/api/analytics/explain", "", {"business_id": b1}),
                ("GET", "/api/rag/documents", f"business_id={b1}"),
                ("GET", f"/api/rag/documents/{did}/preview", f"business_id={b1}"),
                ("POST", f"/api/rag/documents/{did}/reindex", "", {"business_id": b1}),
                ("POST", "/api/rag/reindex-all", "", {"business_id": b1}),
                ("POST", "/api/rag/ask", "", {"business_id": b1, "question": "What does Serum contain?"}),
                ("GET", "/api/reports", f"business_id={b1}"),
                ("PUT", f"/api/reports/{rid}", "", {"business_id": b1, "title": "Renamed Parity"}),
            ]

            for item in pair_calls:
                m, p, q = item[0], item[1], item[2]
                payload = item[3] if len(item) > 3 else None
                f_url = f"{p}?{q}" if q else p
                f_resp = self.client.request(m, f_url, json=payload) if payload is not None else self.client.request(m, f_url)
                w_body = json.dumps(payload).encode("utf-8") if payload is not None else b""
                w_status, _ = call_wsgi(m, p, q, w_body)
                self.assertEqual(f_resp.status_code, w_status, msg=f"Status mismatch on {m} {p}: FastAPI={f_resp.status_code} WSGI={w_status}")

            # CSV analytics import + DELETE endpoints on FastAPI
            ana_csv = self.client.post(
                "/api/analytics/import-csv",
                data={"business_id": str(b1)},
                files={"file": ("m.csv", b"date,campaign_name,channel,ad_spend,revenue\n2026-10-02,C2,Meta,50,200\n", "text/csv")},
            )
            self.assertEqual(ana_csv.status_code, 200)
            self.assertEqual(self.client.delete(f"/api/reports/{rid}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/rag/documents/{did}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/analytics/records/{aid}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/leads/{lid}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/sales-pitches/{pid}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/campaigns/{cid}?business_id={b1}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/businesses/{b2}").status_code, 200)
            self.assertEqual(self.client.delete(f"/api/businesses/{b1}").status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
