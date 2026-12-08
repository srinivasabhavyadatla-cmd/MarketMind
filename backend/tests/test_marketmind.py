"""Comprehensive unit and integration tests for all MarketMind backend modules."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Settings  # noqa: E402
from database.db import init_db  # noqa: E402
from main import app  # noqa: E402
from utils.errors import ConfigurationError, ValidationError  # noqa: E402


def call_wsgi(
    method: str,
    path: str,
    body: bytes = b"",
    query_string: str = "",
    content_type: str = "application/json",
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], dict]:
    """Invoke the WSGI app directly without network sockets."""
    environ = {
        "REQUEST_METHOD": method.upper(),
        "PATH_INFO": path,
        "QUERY_STRING": query_string,
        "CONTENT_TYPE": content_type,
        "CONTENT_LENGTH": str(len(body)),
        "wsgi.input": io.BytesIO(body),
        "HTTP_ORIGIN": "http://localhost:5173",
    }
    if headers:
        for k, v in headers.items():
            environ[f"HTTP_{k.upper().replace('-', '_')}"] = v

    captured: dict[str, object] = {}

    def start_response(status: str, response_headers: list[tuple[str, str]]) -> None:
        captured["status"] = int(status.split(" ", 1)[0])
        captured["headers"] = {k: v for k, v in response_headers}

    chunks = app(environ, start_response)
    raw_resp = b"".join(chunks)
    parsed = json.loads(raw_resp.decode("utf-8")) if raw_resp else {}
    return int(captured["status"]), captured["headers"], parsed  # type: ignore[return-value]


class MarketMindTestCase(unittest.TestCase):
    """End-to-end verification of MarketMind modules using isolated temp SQLite & ChromaDB."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        tmp_path = Path(self.temp_dir.name)
        Settings.DATABASE_PATH = tmp_path / "test_marketmind.db"
        Settings.CHROMA_PERSIST_DIR = tmp_path / "test_chroma"
        Settings.GROQ_API_KEY = ""
        import services.rag_service as rag_service

        rag_service._CHROMA_CLIENT = None
        init_db()

    def tearDown(self) -> None:
        import gc
        import services.rag_service as rag_service

        rag_service._CHROMA_CLIENT = None
        try:
            import chromadb

            chromadb.api.client.SharedSystemClient.clear_system_cache()
        except Exception:
            pass
        gc.collect()
        self.temp_dir.cleanup()

    def _create_sample_business(self, name: str = "Acme Cloud Analytics") -> int:
        status, _, res = call_wsgi(
            "POST",
            "/api/businesses",
            body=json.dumps(
                {
                    "name": name,
                    "industry": "B2B SaaS",
                    "product_name": "PulseIQ",
                    "product_description": "Automated revenue intelligence for mid-market sales teams.",
                    "product_features": "Pipeline scoring, forecast tracking, CRM sync",
                    "target_audience": "VP of Sales and RevOps leaders",
                    "brand_tone": "Consultative",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 201)
        return res["business"]["id"]

    def test_health_and_preferences_security(self) -> None:
        status, headers, res = call_wsgi("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(res["database_backend"], "sqlite3")
        self.assertEqual(res["vector_database"], "chromadb")
        self.assertIn("Access-Control-Allow-Origin", headers)

        # Ensure sensitive API keys cannot be stored in SQLite preferences
        status, _, err = call_wsgi(
            "PUT",
            "/api/preferences",
            body=json.dumps({"groq_api_key": "gsk_secret"}).encode("utf-8"),
        )
        self.assertEqual(status, 400)
        self.assertEqual(err["error"]["code"], "validation_error")

        # Non-sensitive preferences succeed
        status, _, pref_res = call_wsgi(
            "PUT",
            "/api/preferences",
            body=json.dumps({"preferred_tone": "Executive", "currency": "USD"}).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(pref_res["preferences"]["preferred_tone"], "Executive")

    def test_dashboard_empty_state_never_fabricates_data(self) -> None:
        biz_id = self._create_sample_business()
        status, _, dash = call_wsgi("GET", "/api/dashboard", query_string=f"business_id={biz_id}")
        self.assertEqual(status, 200)
        self.assertFalse(dash["has_any_data"])
        self.assertEqual(dash["kpis"]["total_leads"], 0)
        self.assertEqual(dash["kpis"]["total_campaigns"], 0)
        self.assertEqual(dash["kpis"]["total_revenue"], 0.0)
        self.assertIsNone(dash["kpis"]["roas"])

    def test_lead_scoring_csv_import_and_crud(self) -> None:
        biz_id = self._create_sample_business()

        # Hot lead
        status, _, hot_res = call_wsgi(
            "POST",
            "/api/leads",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "customer_name": "Priya Nair",
                    "email": "priya@finscale.io",
                    "company": "FinScale",
                    "product_interest": "PulseIQ Enterprise",
                    "budget_range": "$15,000 approved",
                    "previous_interactions": "Completed live demo and technical call",
                    "engagement_level": "High",
                    "purchase_intention": "High",
                    "customer_requirements": "Need CRM pipeline forecasting for 45 account executives within 30 days.",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 201)
        hot_lead = hot_res["lead"]
        self.assertEqual(hot_lead["lead_category"], "Hot")
        self.assertGreaterEqual(hot_lead["lead_score"], 75)
        self.assertEqual(len(hot_lead["score_breakdown"]), 6)

        # CSV import via multipart
        csv_data = (
            "customer_name,email,company,product_interest,budget_range,engagement_level,purchase_intention\n"
            "Arjun Mehta,arjun@retailhub.com,RetailHub,PulseIQ,Unknown,Low,Low\n"
            ",bad@example.com,NoCo,PulseIQ,$5000,Medium,Medium\n"
            "Elena Rostova,elena@cloudops.io,CloudOps,PulseIQ,$8000,Medium,High\n"
        ).encode("utf-8")
        boundary = "----MarketMindBoundary7MA4YWxkTrZu0gW"
        multipart_body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="business_id"\r\n\r\n{biz_id}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="leads.csv"\r\n'
            f"Content-Type: text/csv\r\n\r\n"
        ).encode("utf-8") + csv_data + f"\r\n--{boundary}--\r\n".encode("utf-8")

        status, _, imp = call_wsgi(
            "POST",
            "/api/leads/import-csv",
            body=multipart_body,
            content_type=f"multipart/form-data; boundary={boundary}",
        )
        self.assertEqual(status, 200)
        self.assertEqual(imp["imported_count"], 2)
        self.assertEqual(imp["skipped_count"], 1)

        # Search & filter
        status, _, list_res = call_wsgi(
            "GET", "/api/leads", query_string=f"business_id={biz_id}&category=Hot"
        )
        self.assertEqual(status, 200)
        self.assertEqual(list_res["summary"]["total"], 3)
        self.assertGreaterEqual(list_res["summary"]["hot"], 1)

    def test_analytics_calculations_and_insufficient_data_guard(self) -> None:
        biz_id = self._create_sample_business()

        # Add 2 records -> insufficient for prediction (<3 periods)
        for dt, spend, leads, conv, rev in [
            ("2026-01-01", 1000, 50, 10, 4000),
            ("2026-02-01", 1200, 60, 15, 6000),
        ]:
            status, _, _ = call_wsgi(
                "POST",
                "/api/analytics/records",
                body=json.dumps(
                    {
                        "business_id": biz_id,
                        "record_date": dt,
                        "campaign_name": "Q1 Launch",
                        "channel": "LinkedIn",
                        "ad_spend": spend,
                        "impressions": 10000,
                        "clicks": 500,
                        "leads_generated": leads,
                        "conversions": conv,
                        "revenue": rev,
                    }
                ).encode("utf-8"),
            )
            self.assertEqual(status, 201)

        status, _, a1 = call_wsgi("GET", "/api/analytics", query_string=f"business_id={biz_id}")
        self.assertEqual(status, 200)
        self.assertTrue(a1["has_data"])
        self.assertFalse(a1["predictions"]["sufficient_data"])
        self.assertEqual(a1["overview"]["ad_spend"], 2200.0)
        self.assertEqual(a1["overview"]["revenue"], 10000.0)
        self.assertEqual(a1["overview"]["cost_per_lead"], 20.0)
        self.assertEqual(a1["overview"]["cac"], 88.0)
        self.assertEqual(a1["overview"]["roas"], 4.55)

        # Add 3rd & 4th period + underperforming channel
        for dt, ch, spend, leads, conv, rev in [
            ("2026-03-01", "LinkedIn", 1500, 80, 20, 9000),
            ("2026-04-01", "Display Ads", 2000, 20, 1, 500),
        ]:
            call_wsgi(
                "POST",
                "/api/analytics/records",
                body=json.dumps(
                    {
                        "business_id": biz_id,
                        "record_date": dt,
                        "campaign_name": "Spring Push",
                        "channel": ch,
                        "ad_spend": spend,
                        "impressions": 20000,
                        "clicks": 400,
                        "leads_generated": leads,
                        "conversions": conv,
                        "revenue": rev,
                    }
                ).encode("utf-8"),
            )

        status, _, a2 = call_wsgi("GET", "/api/analytics", query_string=f"business_id={biz_id}")
        self.assertEqual(status, 200)
        self.assertTrue(a2["predictions"]["sufficient_data"])
        self.assertEqual(len(a2["predictions"]["revenue_forecast"]["forecast_next_periods"]), 3)
        under_channels = [u["channel"] for u in a2["underperforming_channels"]]
        self.assertIn("Display Ads", under_channels)

    def test_campaign_and_pitch_groq_error_and_versioning(self) -> None:
        biz_id = self._create_sample_business()

        # Without GROQ_API_KEY, generation must fail cleanly with 503 ConfigurationError
        status, _, err = call_wsgi(
            "POST",
            "/api/campaigns/generate",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "marketing_objective": "Generate 200 qualified B2B demos",
                    "platform": "LinkedIn",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 503)
        self.assertEqual(err["error"]["code"], "configuration_error")

        # With mocked Groq structured JSON response, verify 15 sections, edits & version comparison
        mock_campaign_sections = {
            "campaign_name": "PulseIQ Revenue Sprint",
            "campaign_concept": "Data-backed pipeline clarity for B2B RevOps.",
            "campaign_objective": "Generate 200 qualified demos in 4 weeks.",
            "target_audience_recommendations": "VP Sales & RevOps Directors at 50-500 person SaaS firms.",
            "customer_pain_points": "Spreadsheet forecasting errors and stale CRM stages.",
            "unique_selling_proposition": "Real-time pipeline scoring without manual rep entry.",
            "marketing_strategy": "ABM LinkedIn carousel ads + gated benchmark guide.",
            "campaign_messaging": "Stop guessing your quarterly commit.",
            "advertising_headlines": ["Forecast With Evidence", "See Stalled Deals Early"],
            "social_media_captions": ["Clean pipeline data changes every Monday forecast."],
            "promotional_content": "Download the 2026 RevOps Playbook.",
            "call_to_action_suggestions": ["Book a 15-Minute Pipeline Audit"],
            "content_calendar": "Week 1: Pain awareness | Week 2: Product walkthrough",
            "budget_allocation_suggestions": "60% LinkedIn Sponsored Content, 40% Retargeting",
            "campaign_success_metrics": ["Demo request rate", "Cost per qualified demo"],
        }

        with patch(
            "services.campaign_service.generate_structured_json",
            return_value=(mock_campaign_sections, "llama-3.3-70b-versatile"),
        ):
            status, _, gen_res = call_wsgi(
                "POST",
                "/api/campaigns/generate",
                body=json.dumps(
                    {
                        "business_id": biz_id,
                        "marketing_objective": "Generate 200 qualified demos",
                        "budget": 5000,
                        "platform": "LinkedIn",
                    }
                ).encode("utf-8"),
            )
            self.assertEqual(status, 201)
            camp = gen_res["campaign"]
            self.assertEqual(len(camp["versions"]), 1)
            v1_id = camp["versions"][0]["id"]

        # Edit campaign -> creates v2
        status, _, edit_res = call_wsgi(
            "PUT",
            f"/api/campaigns/{camp['id']}",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "sections": {"campaign_messaging": "Updated: Precision forecasting for modern revenue teams."},
                    "notes": "Refined messaging",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        v2_id = edit_res["campaign"]["versions"][0]["id"]
        self.assertEqual(len(edit_res["campaign"]["versions"]), 2)

        # Compare v1 & v2
        status, _, cmp_res = call_wsgi(
            "GET",
            f"/api/campaigns/{camp['id']}/compare",
            query_string=f"business_id={biz_id}&version_a={v1_id}&version_b={v2_id}",
        )
        self.assertEqual(status, 200)
        changed = [c["section_key"] for c in cmp_res["comparisons"] if c["changed"]]
        self.assertEqual(changed, ["campaign_messaging"])

        # Sales pitch generation with mock Groq
        mock_pitch_sections = {
            "personalized_sales_pitch": "Tailored pitch for RevOps.",
            "short_elevator_pitch": "30-second summary.",
            "detailed_product_pitch": "Full walkthrough.",
            "sales_email": "Subject: Faster forecast reviews",
            "whatsapp_followup_message": "Hi, sharing a quick 2-min overview.",
            "product_value_proposition": "Automated pipeline accuracy.",
            "customer_benefit_explanation": "Saves 4 hours/week per manager.",
            "objection_responses": ["Too complex -> Deploys in 15 minutes."],
            "closing_statements": ["Shall we schedule a pilot review Thursday?"],
            "followup_strategy": "Day 1 email, Day 3 WhatsApp, Day 7 call.",
        }
        with patch(
            "services.sales_service.generate_structured_json",
            return_value=(mock_pitch_sections, "llama-3.3-70b-versatile"),
        ):
            status, _, pitch_res = call_wsgi(
                "POST",
                "/api/sales-pitches/generate",
                body=json.dumps(
                    {
                        "business_id": biz_id,
                        "customer_type": "Mid-market VP of Sales",
                        "customer_requirements": "Accurate weekly forecast rollups",
                        "sales_objective": "Book a pilot discovery call",
                    }
                ).encode("utf-8"),
            )
            self.assertEqual(status, 201)
            self.assertEqual(len(pitch_res["pitch"]["sections"]), 10)

    def test_rag_chunking_embeddings_chromadb_and_isolation(self) -> None:
        biz_a = self._create_sample_business("Alpha BioTech")
        biz_b = self._create_sample_business("Beta Logistics")

        import services.rag_service as rag_service

        # Deterministic lightweight fake embedder to test ChromaDB & isolation without requiring internet download in CI
        class FakeEmbedder:
            def encode(self, texts, normalize_embeddings=True):
                import numpy as np

                vecs = []
                for t in texts:
                    low = t.lower()
                    v = [
                        1.0 if "biotech" in low or "genomic" in low else 0.0,
                        1.0 if "freight" in low or "shipping" in low else 0.0,
                        1.0 if "pricing" in low or "advantage" in low else 0.1,
                        float((len(low) % 10) + 1) / 10.0,
                    ]
                    arr = np.array(v, dtype=float)
                    norm = np.linalg.norm(arr)
                    vecs.append(arr / (norm if norm > 0 else 1.0))
                return np.array(vecs)

        with patch.object(rag_service, "_get_embedder", return_value=(FakeEmbedder(), "fake-test-embedder")):
            doc_a = rag_service.ingest_document(
                biz_a,
                "alphabiotech.md",
                b"# Alpha BioTech\nOur flagship genomic sequencing kit reduces lab turnaround by 40%.",
            )
            self.assertGreaterEqual(doc_a["chunk_count"], 1)

            rag_service.ingest_document(
                biz_b,
                "betalogistics.txt",
                b"Beta Logistics offers cold-chain freight shipping across 12 ports.",
            )

            # Querying Biz A must ONLY return Biz A's documents, never Biz B's
            hits_a = rag_service.retrieve_relevant_chunks(biz_a, "genomic sequencing", top_k=3)
            self.assertTrue(all(h["filename"] == "alphabiotech.md" for h in hits_a))

            with patch(
                "services.rag_service.generate_text",
                return_value=("Our genomic sequencing kit reduces lab turnaround by 40% [alphabiotech.md].", "llama-3.3-70b-versatile"),
            ):
                ans = rag_service.ask_knowledge_assistant(biz_a, "What are the main features of our product?")
                self.assertTrue(ans["grounded"])
                self.assertIn("alphabiotech.md", ans["answer"])

            # Delete document removes from SQLite & ChromaDB
            rag_service.delete_document(doc_a["id"], biz_a)
            self.assertEqual(len(rag_service.list_documents(biz_a)), 0)

    def test_real_huggingface_rag_pipeline(self) -> None:
        """Verify actual Hugging Face all-MiniLM-L6-v2 embeddings + ChromaDB similarity search."""
        biz_id = self._create_sample_business("NovaPulse AI")
        import services.rag_service as rag_service

        doc = rag_service.ingest_document(
            biz_id,
            "product_brief.md",
            (
                b"# NovaPulse AI\n"
                b"Main features: real-time pipeline scoring, automated CRM sync, and churn alerts.\n"
                b"Target customer: Mid-market B2B SaaS revenue operations teams.\n"
                b"Competitive advantage: Zero manual data entry required by sales reps."
            ),
            embedding_model="sentence-transformers/all-MiniLM-L6-v2",
        )
        self.assertEqual(doc["embedding_model"], "sentence-transformers/all-MiniLM-L6-v2")
        hits = rag_service.retrieve_relevant_chunks(biz_id, "Who is our target customer?", top_k=2)
        self.assertGreaterEqual(len(hits), 1)
        self.assertIn("Mid-market B2B SaaS", hits[0]["content"])

    def test_saved_reports_and_dashboard_live_updates(self) -> None:
        biz_id = self._create_sample_business("GrowthLab")
        # Create lead & performance record
        call_wsgi(
            "POST",
            "/api/leads",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "customer_name": "Jordan Lee",
                    "purchase_intention": "High",
                    "engagement_level": "High",
                    "budget_range": "$10000",
                    "product_interest": "PulseIQ",
                }
            ).encode("utf-8"),
        )
        call_wsgi(
            "POST",
            "/api/analytics/records",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "record_date": "2026-05-01",
                    "campaign_name": "May Launch",
                    "channel": "Instagram",
                    "ad_spend": 500,
                    "impressions": 10000,
                    "clicks": 300,
                    "leads_generated": 20,
                    "conversions": 5,
                    "revenue": 2500,
                }
            ).encode("utf-8"),
        )
        status, _, dash = call_wsgi("GET", "/api/dashboard", query_string=f"business_id={biz_id}")
        self.assertEqual(status, 200)
        self.assertTrue(dash["has_any_data"])
        self.assertEqual(dash["kpis"]["total_leads"], 1)
        self.assertEqual(dash["kpis"]["total_revenue"], 2500.0)
        self.assertEqual(dash["kpis"]["roas"], 5.0)

        # Save & retrieve report
        status, _, rep = call_wsgi(
            "POST",
            "/api/reports",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "report_type": "analytics",
                    "title": "May Snapshot",
                    "summary": "ROAS 5.0x",
                    "payload": {"roas": 5.0},
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 201)
        status, _, list_rep = call_wsgi("GET", "/api/reports", query_string=f"business_id={biz_id}")
        self.assertEqual(status, 200)
        self.assertEqual(len(list_rep["reports"]), 1)
        self.assertEqual(list_rep["reports"][0]["title"], "May Snapshot")
        self.assertIn("channels", dash["campaign_performance_overview"][0])
        self.assertIn("score_breakdown", dash["top_leads"][0])

        # Rename & search report
        rep_id = rep["report"]["id"]
        status, _, ren = call_wsgi(
            "PUT",
            f"/api/reports/{rep_id}",
            body=json.dumps({"business_id": biz_id, "title": "May 2026 Snapshot"}).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(ren["report"]["title"], "May 2026 Snapshot")
        status, _, filtered = call_wsgi(
            "GET", "/api/reports", query_string=f"business_id={biz_id}&search=2026"
        )
        self.assertEqual(len(filtered["reports"]), 1)

    def test_currency_inr_default_and_sales_pitch_social_channels(self) -> None:
        status, _, pref_res = call_wsgi("GET", "/api/preferences")
        self.assertEqual(status, 200)
        self.assertEqual(pref_res["preferences"]["currency"], "INR")

        biz_id = self._create_sample_business("GlowSkin")
        mock_pitch_sections = {
            "personalized_sales_pitch": "Hey! Saw your comment on our Vitamin C reel.",
            "short_elevator_pitch": "20-sec serum overview.",
            "detailed_product_pitch": "Full glow breakdown.",
            "sales_email": "Subject: Vitamin C Serum Routine",
            "whatsapp_followup_message": "Hey, checking in on your skincare routine!",
            "product_value_proposition": "Lightweight daily glow.",
            "customer_benefit_explanation": "Brightens dull skin gently.",
            "objection_responses": ["Sensitive skin -> Gentle daily formula."],
            "closing_statements": ["Want me to share our starter guide?"],
            "followup_strategy": "Follow up in 48 hours via DM.",
        }

        for ch in ("Instagram DM", "Facebook Messenger"):
            with patch(
                "services.sales_service.generate_structured_json",
                return_value=(mock_pitch_sections, "openai/gpt-oss-120b"),
            ):
                status, _, res = call_wsgi(
                    "POST",
                    "/api/sales-pitches/generate",
                    body=json.dumps(
                        {
                            "business_id": biz_id,
                            "customer_type": "Skincare Enthusiast",
                            "customer_requirements": "Lightweight Vitamin C serum",
                            "sales_objective": "Share product details and drive purchase",
                            "channel": ch,
                            "tone": "Friendly & Conversational",
                        }
                    ).encode("utf-8"),
                )
                self.assertEqual(status, 201)
                self.assertEqual(res["pitch"]["channel"], ch)
                self.assertEqual(res["pitch"]["input_payload"]["currency"], "INR")

        # Reject unsupported channel cleanly
        status, _, bad = call_wsgi(
            "POST",
            "/api/sales-pitches/generate",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "customer_type": "Retail",
                    "customer_requirements": "Serum",
                    "sales_objective": "Convert",
                    "channel": "Carrier Pigeon",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 400)

    def test_analytics_edit_and_duplicate_detection_and_rag_docx_reindex(self) -> None:
        biz_id = self._create_sample_business("GlowSkin")
        status, _, rec = call_wsgi(
            "POST",
            "/api/analytics/records",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "record_date": "2026-06-01",
                    "campaign_name": "Summer Glow",
                    "channel": "Instagram",
                    "ad_spend": 1000,
                    "impressions": 5000,
                    "clicks": 200,
                    "leads_generated": 20,
                    "conversions": 4,
                    "revenue": 4000,
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 201)
        rec_id = rec["record"]["id"]

        # Edit analytics record
        status, _, upd = call_wsgi(
            "PUT",
            f"/api/analytics/records/{rec_id}",
            body=json.dumps({"business_id": biz_id, "revenue": 5500}).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        self.assertEqual(upd["record"]["revenue"], 5500.0)

        # Duplicate CSV row detection in analytics import
        csv_data = (
            "date,campaign_name,channel,ad_spend,impressions,clicks,leads_generated,conversions,revenue\n"
            "2026-06-01,Summer Glow,Instagram,1000,5000,200,20,4,4000\n"
            "2026-06-05,Summer Glow,Facebook,800,4000,150,15,3,3000\n"
        ).encode("utf-8")
        boundary = "----MarketMindTestBoundary"
        multipart = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="business_id"\r\n\r\n{biz_id}\r\n'
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="perf.csv"\r\n'
            f"Content-Type: text/csv\r\n\r\n"
        ).encode("utf-8") + csv_data + f"\r\n--{boundary}--\r\n".encode("utf-8")
        status, _, imp = call_wsgi(
            "POST",
            "/api/analytics/import-csv",
            body=multipart,
            content_type=f"multipart/form-data; boundary={boundary}",
        )
        self.assertEqual(status, 200)
        self.assertEqual(imp["imported_count"], 1)
        self.assertEqual(imp["duplicates_skipped"], 1)

        # RAG DOCX extraction, duplicate rejection, preview, replace & reindex
        import io as _io
        import zipfile as _zf
        import services.rag_service as rag_service

        docx_buf = _io.BytesIO()
        with _zf.ZipFile(docx_buf, "w") as z:
            z.writestr(
                "word/document.xml",
                '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>GlowSkin Vitamin C Serum contains 15% L-Ascorbic Acid.</w:t></w:r></w:p></w:body></w:document>',
            )

        class FakeEmbedder:
            def encode(self, texts, normalize_embeddings=True):
                import numpy as np

                return np.ones((len(texts), 4), dtype=float) * 0.5

        with patch.object(
            rag_service,
            "_get_embedder",
            side_effect=lambda model_name=None: (FakeEmbedder(), model_name or "fake-embedder"),
        ):
            doc = rag_service.ingest_document(biz_id, "formula.docx", docx_buf.getvalue())
            preview = rag_service.get_document_preview(doc["id"], biz_id)
            self.assertIn("15% L-Ascorbic Acid", preview["full_text"])
            with self.assertRaises(ValidationError):
                rag_service.ingest_document(biz_id, "formula.docx", docx_buf.getvalue(), replace=False)
            reindexed = rag_service.reindex_document(doc["id"], biz_id, "fake-embedder-v2")
            self.assertEqual(reindexed["embedding_model"], "fake-embedder-v2")

    def test_qa_business_profile_isolation_and_multi_profile_persistence(self) -> None:
        glow_id = self._create_sample_business("GlowSkin")
        s, _, tb_res = call_wsgi(
            "POST",
            "/api/businesses",
            body=json.dumps(
                {
                    "name": "Test Brand",
                    "industry": "Beauty & Personal Care",
                    "product_name": "Face Moisturizer",
                    "product_description": "A daily moisturizer for skincare routines",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(s, 201)
        tb_id = tb_res["business"]["id"]
        self.assertNotEqual(glow_id, tb_id)

        s, _, list_res = call_wsgi("GET", "/api/businesses")
        self.assertEqual(s, 200)
        names = [b["name"] for b in list_res["businesses"]]
        self.assertIn("GlowSkin", names)
        self.assertIn("Test Brand", names)

        # Add lead to GlowSkin; Test Brand must remain isolated with 0 leads
        call_wsgi(
            "POST",
            "/api/leads",
            body=json.dumps({"business_id": glow_id, "customer_name": "Glow Lead"}).encode("utf-8"),
        )
        s, _, tb_leads = call_wsgi("GET", "/api/leads", query_string=f"business_id={tb_id}")
        self.assertEqual(s, 200)
        self.assertEqual(tb_leads["summary"]["total"], 0)

    def test_qa_report_types_save_filter_and_payload_search(self) -> None:
        biz_id = self._create_sample_business("GlowSkin")
        for rtype in ("campaign", "pitch", "analytics", "lead_audit", "rag_summary"):
            s, _, created = call_wsgi(
                "POST",
                "/api/reports",
                body=json.dumps(
                    {
                        "business_id": biz_id,
                        "report_type": rtype,
                        "title": f"Sample {rtype} report",
                        "summary": f"Summary for {rtype}",
                        "payload": {"insight": f"UniqueMarker_{rtype}_Value"},
                    }
                ).encode("utf-8"),
            )
            self.assertEqual(s, 201, msg=f"Failed creating report_type={rtype}: {created}")

        # Verify filtering by rag_summary retrieves rag_summary report
        s, _, rag_list = call_wsgi(
            "GET",
            "/api/reports",
            query_string=f"business_id={biz_id}&report_type=rag_summary",
        )
        self.assertEqual(s, 200)
        self.assertEqual(len(rag_list["reports"]), 1)
        self.assertEqual(rag_list["reports"][0]["report_type"], "rag_summary")

        # Verify search also finds payload content
        s, _, search_res = call_wsgi(
            "GET",
            "/api/reports",
            query_string=f"business_id={biz_id}&search=UniqueMarker_pitch_Value",
        )
        self.assertEqual(s, 200)
        self.assertEqual(len(search_res["reports"]), 1)

    def test_qa_lead_interest_alignment_strict_csv_and_status_persistence(self) -> None:
        # GlowSkin primary product is 'PulseIQ Cloud' from _create_sample_business; create skincare profile
        s, _, biz_res = call_wsgi(
            "POST",
            "/api/businesses",
            body=json.dumps(
                {
                    "name": "GlowSkin",
                    "product_name": "Vitamin C Serum",
                    "product_description": "Lightweight Vitamin C serum",
                }
            ).encode("utf-8"),
        )
        biz_id = biz_res["business"]["id"]

        # Lead with distinct serum must NOT falsely claim alignment with Vitamin C Serum
        s, _, lead_res = call_wsgi(
            "POST",
            "/api/leads",
            body=json.dumps(
                {
                    "business_id": biz_id,
                    "customer_name": "Rahul Test",
                    "product_interest": "Niacinamide Serum",
                    "engagement_level": "Medium",
                    "purchase_intention": "High",
                    "budget_range": "₹500–₹1,000",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(s, 201)
        lead = lead_res["lead"]
        pi_factor = next(f for f in lead["score_breakdown"] if f["factor"] == "Product Interest")
        self.assertNotIn("directly aligns with 'Vitamin C Serum'", pi_factor["reason"])
        self.assertIn("Niacinamide Serum", pi_factor["reason"])

        # Status update persistence
        s, _, upd_res = call_wsgi(
            "PUT",
            f"/api/leads/{lead['id']}",
            body=json.dumps({"business_id": biz_id, "follow_up_status": "Qualified"}).encode("utf-8"),
        )
        self.assertEqual(s, 200)
        self.assertEqual(upd_res["lead"]["follow_up_status"], "Qualified")

        # Strict CSV validation: missing required header & invalid rows/enums/scores/blank rows
        bad_csv = (
            "wrong_col,email\n"
            "Test User,test@example.com\n"
        ).encode("utf-8")
        from services.lead_service import import_leads_csv

        with self.assertRaises(ValidationError):
            import_leads_csv(biz_id, bad_csv)

        mixed_csv = (
            "customer_name,email,engagement_level,follow_up_status,lead_score\n"
            ",,,,\n"
            "Valid Prospect,valid@example.com,Medium,Contacted,80\n"
            "Bad Email,not-an-email,High,New,70\n"
            "Bad Enum,enum@example.com,UltraHigh,New,70\n"
            "Bad Status,stat@example.com,High,Opportunity,70\n"
            "Bad Score,score@example.com,High,New,150\n"
        ).encode("utf-8")
        imp = import_leads_csv(biz_id, mixed_csv)
        self.assertEqual(imp["imported_count"], 1)
        self.assertEqual(imp["skipped_count"], 4)

    def test_qa_ai_sanitizers_and_rag_reindex_chunk_stability(self) -> None:
        from services.campaign_service import _sanitize_campaign_value
        from services.sales_service import _sanitize_pitch_value
        import services.rag_service as rag_service

        cleaned_camp = _sanitize_campaign_value("Post a UGU repost with a swipe-up link on IG!")
        self.assertIn("UGC repost", cleaned_camp)
        self.assertIn("link sticker", cleaned_camp)
        self.assertNotIn("UGU", cleaned_camp)

        cleaned_pitch = _sanitize_pitch_value("Hi {{first_name}}, check out {{product}}.")
        self.assertIn("[Customer Name]", cleaned_pitch)
        self.assertNotIn("{{", cleaned_pitch)

        # Verify RAG re-indexing maintains stable chunk count even when raw_text was cleared
        biz_id = self._create_sample_business("StableDocs")
        sample_doc = ("\n\n".join(f"Paragraph {i}: Verified GlowSkin Vitamin C Serum detail number {i}." * 4 for i in range(1, 10))).encode("utf-8")

        class FakeEmbedder:
            def encode(self, texts, normalize_embeddings=True):
                import numpy as np

                return np.ones((len(texts), 4), dtype=float) * 0.5

        with patch.object(
            rag_service,
            "_get_embedder",
            side_effect=lambda model_name=None: (FakeEmbedder(), model_name or "fake-embedder"),
        ):
            doc = rag_service.ingest_document(biz_id, "notes.txt", sample_doc)
            initial_chunks = doc["chunk_count"]
            # Simulate legacy document missing raw_text
            from database.db import db_session

            with db_session() as conn:
                conn.execute("UPDATE uploaded_documents SET raw_text = '' WHERE id = ?", (doc["id"],))
            r1 = rag_service.reindex_document(doc["id"], biz_id)
            r2 = rag_service.reindex_document(doc["id"], biz_id)
            self.assertEqual(r1["chunk_count"], initial_chunks)
            self.assertEqual(r2["chunk_count"], initial_chunks)

    def test_theme_preferences_persistence_and_security(self) -> None:
        theme_payload = {
            "defaultTheme": {
                "presetId": "lavender-luxe",
                "name": "Lavender Luxe",
                "mode": "dark",
                "tokens": {"pageBg": "#161324", "primaryBtn": "#8b6eff"},
                "isCustom": False,
            },
            "profiles": {
                "1": {
                    "presetId": "emerald-dark",
                    "name": "Emerald Dark",
                    "mode": "dark",
                    "tokens": {"pageBg": "#111514", "primaryBtn": "#10b981"},
                    "isCustom": False,
                }
            },
            "customThemes": [
                {
                    "id": "custom_1",
                    "name": "Studio Brand",
                    "mode": "light",
                    "tokens": {"pageBg": "#faf7ef", "primaryBtn": "#b47409"},
                }
            ],
        }
        status, _, res = call_wsgi(
            "PUT",
            "/api/preferences",
            body=json.dumps({"theme_preferences": json.dumps(theme_payload)}).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        self.assertIn("theme_preferences", res["preferences"])
        stored = json.loads(res["preferences"]["theme_preferences"])
        self.assertEqual(stored["profiles"]["1"]["presetId"], "emerald-dark")
        self.assertEqual(stored["customThemes"][0]["name"], "Studio Brand")

        # Invalid JSON must fail cleanly
        bad_status, _, _ = call_wsgi(
            "PUT",
            "/api/preferences",
            body=json.dumps({"theme_preferences": "{bad json"}).encode("utf-8"),
        )
        self.assertEqual(bad_status, 400)

    def test_rag_no_match_save_report_isolation_and_analytics_neutral_prompt(self) -> None:
        glow_id = self._create_sample_business("GlowSkin")
        tb_id = self._create_sample_business("Test Brand")

        # Ask RAG on Test Brand (0 docs -> grounded=False, sources=[])
        status, _, rag_res = call_wsgi(
            "POST",
            "/api/rag/ask",
            body=json.dumps(
                {
                    "business_id": tb_id,
                    "question": "What are the hero ingredients and clinical benefits of our Face Moisturizer?",
                }
            ).encode("utf-8"),
        )
        self.assertEqual(status, 200)
        self.assertFalse(rag_res["grounded"])
        self.assertEqual(rag_res["sources"], [])

        # Save No Match RAG Insight under Test Brand
        s_save, _, rep = call_wsgi(
            "POST",
            "/api/reports",
            body=json.dumps(
                {
                    "business_id": tb_id,
                    "report_type": "rag_summary",
                    "title": f"RAG Insight: {rag_res['question'][:72]}",
                    "summary": "No Match — 0 retrieved source passages",
                    "payload": {
                        "question": rag_res["question"],
                        "answer": rag_res["answer"],
                        "grounded": False,
                        "match_status": "No Match",
                        "sources": [],
                    },
                }
            ).encode("utf-8"),
        )
        self.assertEqual(s_save, 201)
        self.assertEqual(rep["report"]["report_type"], "rag_summary")
        self.assertEqual(rep["report"]["payload"]["match_status"], "No Match")

        # Verify retrieval under Test Brand & isolation from GlowSkin
        _, _, tb_reps = call_wsgi(
            "GET",
            "/api/reports",
            query_string=f"business_id={tb_id}&report_type=rag_summary",
        )
        self.assertEqual(len(tb_reps["reports"]), 1)
        _, _, glow_reps = call_wsgi(
            "GET",
            "/api/reports",
            query_string=f"business_id={glow_id}&report_type=rag_summary",
        )
        self.assertEqual(len(glow_reps["reports"]), 0)

        # Verify Analytics AI briefing prompt enforces neutral non-benchmark wording & ROAS disclaimer
        call_wsgi(
            "POST",
            "/api/analytics/records",
            body=json.dumps(
                {
                    "business_id": glow_id,
                    "record_date": "2026-11-01",
                    "campaign_name": "GlowSkin Launch",
                    "channel": "Instagram",
                    "ad_spend": 10000,
                    "impressions": 50000,
                    "clicks": 2500,
                    "leads_generated": 200,
                    "conversions": 40,
                    "revenue": 40000,
                }
            ).encode("utf-8"),
        )
        import services.analytics_service as analytics_service

        captured_prompts: dict[str, str] = {}

        def fake_gen_text(**kwargs):
            captured_prompts["system"] = kwargs.get("system_prompt", "")
            return ("## Performance Summary\n- Observed CTR is 5.0%.", "mock-model")

        with patch.object(analytics_service, "generate_text", side_effect=fake_gen_text):
            explained = analytics_service.explain_analytics_with_ai(glow_id)

        sys_p = captured_prompts["system"].lower()
        self.assertIn("neutral numeric phrasing", sys_p)
        self.assertIn("cogs and operating costs", sys_p)
        self.assertIn("does not prove net profitability", explained["explanation"].lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
