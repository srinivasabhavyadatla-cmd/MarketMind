"""Verification tests for Stage 3: MLflow Experiment Tracking Governance & UI."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.mlflow_registry import (  # noqa: E402
    EXPERIMENT_NAME,
    REGISTERED_MODEL_NAME,
    build_mlflow_overview,
    compute_dataset_sha256,
    get_mlflow_tracking_uri,
)
from training.mlflow_ui_server import app as mlflow_ui_app  # noqa: E402


class Stage3MLflowTrackingTestCase(unittest.TestCase):
    def test_experiment_runs_governance_tags_and_metric_histories(self) -> None:
        overview = build_mlflow_overview()
        self.assertEqual(overview["tracking_uri"], get_mlflow_tracking_uri())

        exp = next((e for e in overview["experiments"] if e["name"] == EXPERIMENT_NAME), None)
        self.assertIsNotNone(exp, "Expected MLflow experiment missing.")
        self.assertEqual(exp["tags"].get("synthetic_benchmark"), "true")

        run_names = {r["run_name"]: r for r in exp["runs"]}
        self.assertIn("baseline_pretrained_zeroshot", run_names)
        self.assertIn("finetuned_lora_peft", run_names)
        self.assertIn("finetuned_full_transformer", run_names)

        expected_sha = compute_dataset_sha256()
        for rname, run in run_names.items():
            self.assertEqual(run["status"], "FINISHED", msg=f"Run {rname} is not FINISHED")
            self.assertEqual(run["tags"].get("seed"), "42")
            self.assertEqual(run["tags"].get("dataset_sha256"), expected_sha)
            self.assertEqual(run["tags"].get("synthetic_benchmark"), "true")
            self.assertIn("torch_version", run["tags"])
            self.assertIn("test_accuracy", run["metrics"])
            self.assertIsNotNone(run["confusion_matrix"], msg=f"Confusion matrix missing for {rname}")
            self.assertIsNotNone(run["classification_report"], msg=f"Classification report missing for {rname}")

        full = run_names["finetuned_full_transformer"]
        self.assertEqual(len(full["metric_histories"].get("train_loss", [])), 4)
        self.assertEqual(len(full["metric_histories"].get("val_loss", [])), 4)
        self.assertEqual(len(full["metric_histories"].get("val_accuracy", [])), 4)

    def test_model_registry_alias_and_model_loading(self) -> None:
        import mlflow.pytorch
        import torch
        from mlflow.tracking import MlflowClient
        from transformers import AutoTokenizer

        tracking_uri = get_mlflow_tracking_uri()
        mlflow.set_tracking_uri(tracking_uri)
        client = MlflowClient(tracking_uri=tracking_uri)

        reg = client.get_registered_model(REGISTERED_MODEL_NAME)
        self.assertIn("synthetic", (reg.description or "").lower())
        self.assertEqual(reg.tags.get("synthetic_benchmark"), "true")

        champ = client.get_model_version_by_alias(REGISTERED_MODEL_NAME, "champion")
        self.assertEqual(str(champ.version), "1")
        self.assertEqual(champ.tags.get("synthetic_benchmark"), "true")

        loaded = mlflow.pytorch.load_model(f"models:/{REGISTERED_MODEL_NAME}@champion")
        loaded.eval()
        tok = AutoTokenizer.from_pretrained(
            str(BACKEND_DIR / "models_artifacts" / "lead_intent_full"),
            local_files_only=True,
        )
        enc = tok(
            ["Industry: B2B SaaS | Budget: ₹50,000 approved | Purchase Intent: Urgent | Interactions: Requested contract."],
            return_tensors="pt",
            truncation=True,
            max_length=128,
        )
        with torch.no_grad():
            pred = int(torch.argmax(loaded(**enc).logits, dim=-1).item())
        self.assertEqual(loaded.config.id2label[pred], "Hot")

    def test_mlflow_ui_and_rest_endpoints_accessible(self) -> None:
        client = mlflow_ui_app.test_client()

        health = client.get("/health")
        self.assertEqual(health.status_code, 200)

        index = client.get("/")
        self.assertEqual(index.status_code, 200)
        body = index.get_data(as_text=True)
        self.assertIn("MarketMind MLflow Experiment Tracking", body)
        self.assertNotIn("landing page (index.html) not found", body)

        overview = client.get("/api/stage3/overview")
        self.assertEqual(overview.status_code, 200)
        ov_data = json.loads(overview.get_data(as_text=True))
        self.assertEqual(len(ov_data["registered_models"]), 1)

        rest_exp = client.get("/api/2.0/mlflow/experiments/search?max_results=10")
        self.assertEqual(rest_exp.status_code, 200)
        self.assertIn(EXPERIMENT_NAME, rest_exp.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
