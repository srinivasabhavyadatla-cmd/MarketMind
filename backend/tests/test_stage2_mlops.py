"""Verification tests for Stage 2: Curated dataset, transformer fine-tuning, and MLflow."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


class Stage2FineTuningMLflowTestCase(unittest.TestCase):
    def test_training_artifacts_metrics_and_mlflow_tracking(self) -> None:
        summary_path = BACKEND_DIR / "models_artifacts" / "training_summary.json"
        dataset_path = BACKEND_DIR / "training" / "datasets" / "lead_intent_dataset.jsonl"
        mlruns_dir = BACKEND_DIR / "mlruns"

        self.assertTrue(dataset_path.is_file(), "Curated JSONL dataset missing.")
        self.assertTrue(summary_path.is_file(), "training_summary.json missing — run finetune_lead_classifier.py.")
        self.assertTrue(mlruns_dir.is_dir(), "Isolated mlruns directory missing.")

        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["dataset_counts"]["total"], 360)
        self.assertEqual(summary["dataset_counts"]["train"], 252)
        self.assertEqual(summary["dataset_counts"]["val"], 54)
        self.assertEqual(summary["dataset_counts"]["test"], 54)

        runs = summary["runs"]
        baseline = runs["baseline"]
        lora = runs["lora_peft"]
        full = runs["full_transformer"]

        # Verify genuine parameter updates (not frozen head only)
        self.assertEqual(baseline["trainable_params"], 0)
        self.assertGreater(lora["trainable_params"], 0)
        self.assertLess(lora["trainable_params"], lora["total_params"])
        self.assertEqual(full["trainable_params"], full["total_params"])
        self.assertGreater(full["trainable_params"], 20_000_000)

        # Verify held-out evaluation improved over pretrained untrained baseline
        self.assertGreater(full["accuracy"], baseline["accuracy"])
        self.assertGreater(full["macro_f1"], baseline["macro_f1"])
        self.assertGreater(lora["accuracy"], baseline["accuracy"])
        self.assertEqual(len(full["confusion_matrix"]), 3)

        # Verify MLflow experiment, runs, metrics, artifacts, and registered model version
        import mlflow
        from mlflow.tracking import MlflowClient

        tracking_uri = mlruns_dir.resolve().as_uri()
        mlflow.set_tracking_uri(tracking_uri)
        client = MlflowClient(tracking_uri=tracking_uri)

        exp = client.get_experiment_by_name("marketmind-lead-intent-classification")
        self.assertIsNotNone(exp)
        logged_runs = client.search_runs([exp.experiment_id])
        self.assertGreaterEqual(len(logged_runs), 3)

        full_run = client.get_run(full["run_id"])
        self.assertIn("test_accuracy", full_run.data.metrics)
        self.assertIn("test_macro_f1", full_run.data.metrics)
        self.assertIn("test_weighted_f1", full_run.data.metrics)
        self.assertEqual(full_run.data.params.get("training_method"), "full_end_to_end_transformer_finetuning")

        arts = [a.path for a in client.list_artifacts(full["run_id"])]
        self.assertIn("evaluation", arts)
        self.assertIn("hf_model_checkpoint", arts)
        self.assertIn("model", arts)

        versions = client.search_model_versions("name='marketmind-lead-intent-classifier'")
        self.assertGreaterEqual(len(versions), 1)

    def test_saved_finetuned_checkpoint_inference_works(self) -> None:
        ckpt_dir = BACKEND_DIR / "models_artifacts" / "lead_intent_full"
        self.assertTrue((ckpt_dir / "config.json").is_file(), "Fine-tuned HF checkpoint config missing.")

        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(str(ckpt_dir), local_files_only=True)
        model = AutoModelForSequenceClassification.from_pretrained(str(ckpt_dir), local_files_only=True, use_kernels=False)
        model.eval()

        samples = [
            "Industry: B2B SaaS | Budget: ₹1,20,000 approved | Purchase Intent: Urgent | Interactions: Requested final contract and payment link for immediate deployment.",
            "Industry: EdTech | Budget: No budget allocated | Purchase Intent: Low | Interactions: Student researching free PDF for college assignment.",
        ]
        enc = tokenizer(samples, truncation=True, padding=True, max_length=128, return_tensors="pt")
        with torch.no_grad():
            preds = torch.argmax(model(**enc).logits, dim=-1).tolist()
        self.assertEqual(model.config.id2label[preds[0]], "Hot")
        self.assertEqual(model.config.id2label[preds[1]], "Cold")


if __name__ == "__main__":
    unittest.main(verbosity=2)
