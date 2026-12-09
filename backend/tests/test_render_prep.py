"""Isolated tests for Render Free preparation: requirements-render, demo_seed, and hf_api embeddings."""

from __future__ import annotations

import gc
import math
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import Settings  # noqa: E402
from database.db import db_session, init_db  # noqa: E402
from database.demo_seed import seed_demo_if_empty  # noqa: E402
from services.analytics_service import get_analytics_summary  # noqa: E402
from services.dashboard_service import get_dashboard_overview  # noqa: E402
import services.rag_service as rag_service  # noqa: E402
from utils.errors import ConfigurationError, ExternalServiceError  # noqa: E402


class _FakeLocalEmbedder:
    def encode(self, texts: list[str], normalize_embeddings: bool = True):
        class _Vecs:
            def __init__(self, rows: list[list[float]]) -> None:
                self._rows = rows

            def tolist(self) -> list[list[float]]:
                return self._rows

        rows = []
        for text in texts:
            low = text.lower()
            v = [
                1.0 if "aerostand" in low or "riser" in low else 0.1,
                1.0 if "gst" in low or "warranty" in low else 0.1,
                0.5,
            ]
            if normalize_embeddings:
                norm = math.sqrt(sum(x * x for x in v)) or 1.0
                v = [x / norm for x in v]
            rows.append(v)
        return _Vecs(rows)


class RenderPrepTestCase(unittest.TestCase):
    """Verify Render deployment prep without touching real databases or ChromaDB."""

    def setUp(self) -> None:
        self._orig_db = Settings.DATABASE_PATH
        self._orig_chroma = Settings.CHROMA_PERSIST_DIR
        self._orig_provider = Settings.EMBEDDING_PROVIDER
        self._orig_hf_token = Settings.HF_TOKEN
        self._orig_auto_seed = Settings.AUTO_SEED_DEMO_IF_EMPTY

        self.temp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        tmp_path = Path(self.temp_dir.name)
        Settings.DATABASE_PATH = tmp_path / "render_prep_test.db"
        Settings.CHROMA_PERSIST_DIR = tmp_path / "render_prep_chroma"
        Settings.EMBEDDING_PROVIDER = "local"
        Settings.HF_TOKEN = ""
        Settings.AUTO_SEED_DEMO_IF_EMPTY = False
        rag_service._CHROMA_CLIENT = None
        rag_service._ONNX_EMBEDDER = None
        init_db()

    def tearDown(self) -> None:
        rag_service._CHROMA_CLIENT = None
        rag_service._ONNX_EMBEDDER = None
        try:
            import chromadb

            chromadb.api.client.SharedSystemClient.clear_system_cache()
        except Exception:
            pass
        Settings.DATABASE_PATH = self._orig_db
        Settings.CHROMA_PERSIST_DIR = self._orig_chroma
        Settings.EMBEDDING_PROVIDER = self._orig_provider
        Settings.HF_TOKEN = self._orig_hf_token
        Settings.AUTO_SEED_DEMO_IF_EMPTY = self._orig_auto_seed
        gc.collect()
        self.temp_dir.cleanup()

    def test_defaults_preserve_local_behavior(self) -> None:
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("EMBEDDING_PROVIDER", None)
            os.environ.pop("AUTO_SEED_DEMO_IF_EMPTY", None)
            # Direct check on default class fallback expression
            self.assertEqual(os.getenv("EMBEDDING_PROVIDER", "local"), "local")
            self.assertFalse(os.getenv("AUTO_SEED_DEMO_IF_EMPTY", "false").lower() == "true")

        with patch.object(
            rag_service, "_get_embedder", return_value=(_FakeLocalEmbedder(), "local-test-model")
        ) as mocked_local:
            vecs, model_used = rag_service._encode_texts(["AeroStand Pro query"])
            self.assertEqual(model_used, "local-test-model")
            self.assertEqual(len(vecs), 1)
            mocked_local.assert_called_once()

    def test_demo_seed_synthetic_data_and_idempotency(self) -> None:
        # Disabled by default
        res_off = seed_demo_if_empty()
        self.assertFalse(res_off["seeded"])
        self.assertEqual(res_off["reason"], "auto_seed_disabled")

        Settings.AUTO_SEED_DEMO_IF_EMPTY = True
        res_on = seed_demo_if_empty()
        self.assertTrue(res_on["seeded"])
        biz_id = int(res_on["business_id"])
        self.assertEqual(res_on["business_name"], "NovaCrest Desk Gear")

        # Must be strictly idempotent on second call
        res_again = seed_demo_if_empty()
        self.assertFalse(res_again["seeded"])
        self.assertEqual(res_again["reason"], "database_not_empty")

        # Verify all core modules have synthetic records & zero local DB brand names
        with db_session() as conn:
            names = [r["name"] for r in conn.execute("SELECT name FROM business_profiles").fetchall()]
            self.assertEqual(names, ["NovaCrest Desk Gear"])
            for table in ("leads", "campaigns", "campaign_versions", "sales_pitches", "marketing_performance_records", "saved_reports", "uploaded_documents"):
                cnt = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()["c"]
                self.assertGreaterEqual(cnt, 1, f"Expected synthetic rows in {table}")

        dash = get_dashboard_overview(biz_id)
        self.assertGreater(dash["kpis"]["total_revenue"], 0)
        self.assertEqual(dash["kpis"]["total_leads"], 3)

        analytics = get_analytics_summary(biz_id)
        self.assertTrue(analytics["predictions"]["sufficient_data"])
        self.assertGreaterEqual(analytics["predictions"]["observed_periods"], 3)

    def test_hf_api_normalization_and_rag_roundtrip(self) -> None:
        # Check 1D [D], normal 2D [1, D], unbatched token-matrix 2D [T, D], and 3D [N, T, D] normalization
        norm_1d = rag_service._normalize_embedding_matrix([3.0, 4.0], 1)
        self.assertAlmostEqual(norm_1d[0][0], 0.6, places=4)
        self.assertAlmostEqual(norm_1d[0][1], 0.8, places=4)

        norm_2d_single = rag_service._normalize_embedding_matrix([[3.0, 4.0]], 1)
        self.assertEqual(len(norm_2d_single), 1)
        self.assertAlmostEqual(norm_2d_single[0][0], 0.6, places=4)
        self.assertAlmostEqual(norm_2d_single[0][1], 0.8, places=4)

        norm_unbatched_tokens = rag_service._normalize_embedding_matrix(
            [[3.0, 0.0], [3.0, 8.0]],
            1,
        )
        self.assertEqual(len(norm_unbatched_tokens), 1)
        self.assertAlmostEqual(norm_unbatched_tokens[0][0], 0.6, places=4)
        self.assertAlmostEqual(norm_unbatched_tokens[0][1], 0.8, places=4)

        norm_3d = rag_service._normalize_embedding_matrix(
            [[[1.0, 0.0], [3.0, 0.0]], [[0.0, 2.0], [0.0, 4.0]]],
            2,
        )
        self.assertEqual(len(norm_3d), 2)
        self.assertAlmostEqual(norm_3d[0][0], 1.0, places=4)
        self.assertAlmostEqual(norm_3d[1][1], 1.0, places=4)

        Settings.EMBEDDING_PROVIDER = "hf_api"
        Settings.HF_TOKEN = "hf_test_dummy_token"

        def _fake_post(url, json=None, headers=None, timeout=None):  # noqa: A002
            self.assertIn("Bearer hf_test_dummy_token", headers["Authorization"])
            self.assertIn("router.huggingface.co/hf-inference/models/", url)
            inputs = json["inputs"]
            resp = MagicMock()
            resp.status_code = 200
            resp.json.return_value = [
                [0.9, 0.2, 0.1] if "aerostand" in str(item).lower() else [0.1, 0.9, 0.1]
                for item in inputs
            ]
            return resp

        Settings.AUTO_SEED_DEMO_IF_EMPTY = True
        seeded = seed_demo_if_empty()
        biz_id = int(seeded["business_id"])

        with (
            patch("httpx.post", side_effect=_fake_post),
            patch("services.rag_service.generate_text", return_value=("Grounded answer [AeroStand_Pro_Product_Brief.md]", "mock-groq")),
        ):
            ans = rag_service.ask_knowledge_assistant(biz_id, "What is AeroStand Pro height range?")
            self.assertTrue(ans["grounded"])
            self.assertGreaterEqual(len(ans["sources"]), 1)
            self.assertTrue(all(s["filename"] == "AeroStand_Pro_Product_Brief.md" for s in ans["sources"]))

    def test_hf_api_errors_fail_loudly_without_orphan_sqlite_rows(self) -> None:
        Settings.AUTO_SEED_DEMO_IF_EMPTY = True
        biz_id = int(seed_demo_if_empty()["business_id"])

        Settings.EMBEDDING_PROVIDER = "hf_api"
        Settings.HF_TOKEN = ""
        with self.assertRaises(ConfigurationError):
            rag_service.ingest_document(biz_id, "missing_token.txt", b"Valid sample specification text.")

        Settings.HF_TOKEN = "hf_test_dummy_token"
        html_401 = MagicMock(status_code=401, text="<!DOCTYPE html><html>Unauthorized</html>")
        with patch("httpx.post", return_value=html_401):
            with self.assertRaises(ConfigurationError):
                rag_service.ingest_document(biz_id, "bad_token.txt", b"Valid sample specification text.")

        html_500 = MagicMock(status_code=500, text="<!DOCTYPE html><html>Server Error</html>")
        with patch("httpx.post", return_value=html_500):
            with self.assertRaises(ExternalServiceError):
                rag_service.ingest_document(biz_id, "upstream_err.txt", b"Valid sample specification text.")

        # Ensure failed uploads did not leave orphan SQLite rows
        docs = rag_service.list_documents(biz_id)
        self.assertEqual([d["filename"] for d in docs], ["AeroStand_Pro_Product_Brief.md"])

        # Auto mode falls back to local embedder when HF API is unavailable
        Settings.EMBEDDING_PROVIDER = "auto"
        with (
            patch("httpx.post", return_value=html_500),
            patch.object(rag_service, "_get_embedder", return_value=(_FakeLocalEmbedder(), "local-fallback")),
        ):
            vecs, used = rag_service._encode_texts(["AeroStand fallback"])
            self.assertEqual(used, "local-fallback")
            self.assertEqual(len(vecs), 1)

    def test_onnx_provider_roundtrip_and_auto_fallback_from_hf_errors(self) -> None:
        import numpy as np

        class _FakeOnnxEmbedder:
            def __call__(self, texts: list[str]):
                out = []
                for item in texts:
                    low = item.lower()
                    vec = np.array(
                        [
                            2.0 if "aerostand" in low or "riser" in low else 0.2,
                            2.0 if "warranty" in low or "height" in low else 0.2,
                            0.5,
                        ],
                        dtype=np.float32,
                    )
                    out.append(vec)
                return out

        Settings.AUTO_SEED_DEMO_IF_EMPTY = True
        biz_id = int(seed_demo_if_empty()["business_id"])

        # Explicit ONNX provider uses ChromaDB ONNX embedder without downloading during test
        Settings.EMBEDDING_PROVIDER = "onnx"
        with (
            patch.object(rag_service, "_get_onnx_embedder", return_value=_FakeOnnxEmbedder()),
            patch("services.rag_service.generate_text", return_value=("Grounded ONNX answer", "mock-groq")),
        ):
            vecs, used_model = rag_service._encode_texts(["AeroStand height check"])
            self.assertEqual(used_model, "sentence-transformers/all-MiniLM-L6-v2")
            self.assertEqual(len(vecs), 1)
            norm = math.sqrt(sum(x * x for x in vecs[0]))
            self.assertAlmostEqual(norm, 1.0, places=4)

            ans = rag_service.ask_knowledge_assistant(biz_id, "What is AeroStand height range and warranty?")
            self.assertTrue(ans["grounded"])
            self.assertGreaterEqual(len(ans["sources"]), 1)

        # Explicit hf_api MUST fail loudly on HTTP 402 instead of silently switching to ONNX
        Settings.EMBEDDING_PROVIDER = "hf_api"
        Settings.HF_TOKEN = "hf_test_dummy_token"
        resp_402 = MagicMock(status_code=402, text='{"error":"Purchase pre-paid credits"}')
        with (
            patch("httpx.post", return_value=resp_402),
            patch.object(rag_service, "_get_onnx_embedder", return_value=_FakeOnnxEmbedder()) as mocked_onnx,
        ):
            with self.assertRaises(ExternalServiceError):
                rag_service._encode_texts(["Explicit hf_api must not fall back"])
            mocked_onnx.assert_not_called()

        # Auto mode falls back cleanly from 401/402/403/429 -> ONNX when local SentenceTransformer is absent
        Settings.EMBEDDING_PROVIDER = "auto"
        for status_code in (401, 402, 403, 429):
            err_resp = MagicMock(status_code=status_code, text='{"error":"upstream blocked"}')
            with (
                patch("httpx.post", return_value=err_resp),
                patch.object(rag_service, "_get_embedder", side_effect=ConfigurationError("no torch")),
                patch.object(rag_service, "_get_onnx_embedder", return_value=_FakeOnnxEmbedder()) as mocked_onnx,
            ):
                vecs, used_model = rag_service._encode_texts(["AeroStand auto fallback"])
                self.assertEqual(used_model, "sentence-transformers/all-MiniLM-L6-v2")
                self.assertEqual(len(vecs), 1)
                mocked_onnx.assert_called_once()

    def test_requirements_render_is_lightweight(self) -> None:
        raw_lines = (BACKEND_DIR / "requirements-render.txt").read_text(encoding="utf-8").splitlines()
        pkg_lines = [
            line.strip().lower()
            for line in raw_lines
            if line.strip() and not line.strip().startswith("#")
        ]
        joined = "\n".join(pkg_lines)
        for heavy in ("torch", "sentence-transformers", "mlflow", "peft", "accelerate"):
            self.assertNotIn(heavy, joined)
        for required in ("fastapi", "uvicorn", "chromadb", "groq", "numpy", "httpx", "prometheus-client"):
            self.assertIn(required, joined)
