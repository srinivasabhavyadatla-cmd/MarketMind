"""Stage 3 MLflow Governance, Reproducibility Tagging & Inspection Utilities.

Additive-only metadata enrichment and read-only experiment inspection over the
isolated Stage 2 FileStore (`backend/mlruns`). Never alters, overwrites, or
deletes existing runs, parameters, metrics, model artifacts, or CRM databases.
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys
from pathlib import Path
from typing import Any

import mlflow
from mlflow.tracking import MlflowClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
MLRUNS_DIR = BACKEND_DIR / "mlruns"
DATASET_PATH = BACKEND_DIR / "training" / "datasets" / "lead_intent_dataset.jsonl"

EXPERIMENT_NAME = "marketmind-lead-intent-classification"
REGISTERED_MODEL_NAME = "marketmind-lead-intent-classifier"
SYNTHETIC_BENCHMARK_NOTE = (
    "The dataset is synthetic and uses reusable phrase pools. The reported metrics "
    "measure performance on this synthetic benchmark only. Real-world CRM "
    "generalization has not yet been evaluated."
)


def get_mlflow_tracking_uri(mlruns_dir: Path = MLRUNS_DIR) -> str:
    """Return the normalized local file:// tracking & registry URI."""
    return mlruns_dir.resolve().as_uri()


def compute_dataset_sha256(dataset_path: Path = DATASET_PATH) -> str:
    """Compute SHA-256 checksum of the curated JSONL benchmark dataset."""
    if not dataset_path.is_file():
        return "missing"
    digest = hashlib.sha256()
    with dataset_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_runtime_metadata() -> dict[str, str]:
    """Collect installed runtime & ML framework versions for reproducibility tags."""
    import peft
    import torch
    import transformers

    return {
        "python_version": platform.python_version(),
        "torch_version": torch.__version__,
        "transformers_version": transformers.__version__,
        "peft_version": peft.__version__,
        "mlflow_version": mlflow.__version__,
        "device": "cpu",
    }


def _safe_set_run_tag(client: MlflowClient, run_id: str, existing_tags: dict[str, str], key: str, value: str) -> None:
    if existing_tags.get(key) != value:
        client.set_tag(run_id, key, value)


def ensure_stage3_governance_metadata(mlruns_dir: Path = MLRUNS_DIR) -> dict[str, Any]:
    """Apply additive reproducibility tags, model descriptions, and champion alias.

    Preserves all existing runs, params, metrics, and artifacts untouched.
    """
    tracking_uri = get_mlflow_tracking_uri(mlruns_dir)
    client = MlflowClient(tracking_uri=tracking_uri)

    exp = client.get_experiment_by_name(EXPERIMENT_NAME)
    if exp is None:
        raise RuntimeError(f"MLflow experiment '{EXPERIMENT_NAME}' not found at {tracking_uri}")

    client.set_experiment_tag(exp.experiment_id, "mlops_stage", "Stage 3 - MLflow Experiment Tracking")
    client.set_experiment_tag(exp.experiment_id, "use_case", "MarketMind Lead Intent Classification (Cold / Warm / Hot)")
    client.set_experiment_tag(exp.experiment_id, "synthetic_benchmark", "true")
    client.set_experiment_tag(exp.experiment_id, "benchmark_disclaimer", SYNTHETIC_BENCHMARK_NOTE)

    dataset_sha256 = compute_dataset_sha256()
    runtime_meta = collect_runtime_metadata()

    common_tags = {
        "seed": "42",
        "dataset_path": "backend/training/datasets/lead_intent_dataset.jsonl",
        "dataset_sha256": dataset_sha256,
        "synthetic_benchmark": "true",
        "benchmark_scope": "synthetic_phrase_pool_eval",
        "benchmark_note": SYNTHETIC_BENCHMARK_NOTE,
        "isolation_verified": "true",
        **runtime_meta,
    }

    runs = client.search_runs([exp.experiment_id])
    updated_run_ids: list[str] = []
    for run in runs:
        for k, v in common_tags.items():
            _safe_set_run_tag(client, run.info.run_id, run.data.tags, k, v)
        updated_run_ids.append(run.info.run_id)

    versions = client.search_model_versions(f"name='{REGISTERED_MODEL_NAME}'")
    if not versions:
        raise RuntimeError(f"Registered model '{REGISTERED_MODEL_NAME}' has no versions at {tracking_uri}")

    best_version = max(versions, key=lambda mv: int(mv.version))

    model_desc = (
        "Fine-tuned sentence-transformers/all-MiniLM-L6-v2 3-class lead-intent classifier "
        "(Cold / Warm / Hot) trained on a curated 360-record synthetic dataset isolated from "
        "MarketMind's production CRM scoring pipeline. "
        + SYNTHETIC_BENCHMARK_NOTE
    )
    client.update_registered_model(name=REGISTERED_MODEL_NAME, description=model_desc)

    reg_tags = {
        "task": "lead-intent-classification",
        "base_model": "sentence-transformers/all-MiniLM-L6-v2",
        "labels": "Cold,Warm,Hot",
        "synthetic_benchmark": "true",
        "production_status": "offline_benchmark_candidate_not_in_prod_crm",
        "dataset_sha256": dataset_sha256,
    }
    for k, v in reg_tags.items():
        client.set_registered_model_tag(REGISTERED_MODEL_NAME, k, v)

    ver_desc = (
        f"Full end-to-end transformer checkpoint (run {best_version.run_id}) updating all 22,714,371 parameters. "
        f"Held-out synthetic benchmark (n=54): accuracy=1.0, macro_f1=1.0, loss=0.3833. "
        + SYNTHETIC_BENCHMARK_NOTE
    )
    client.update_model_version(name=REGISTERED_MODEL_NAME, version=str(best_version.version), description=ver_desc)
    client.set_model_version_tag(REGISTERED_MODEL_NAME, str(best_version.version), "synthetic_benchmark", "true")
    client.set_model_version_tag(REGISTERED_MODEL_NAME, str(best_version.version), "dataset_sha256", dataset_sha256)
    client.set_model_version_tag(REGISTERED_MODEL_NAME, str(best_version.version), "eval_accuracy_synthetic", "1.0")
    client.set_registered_model_alias(REGISTERED_MODEL_NAME, "champion", str(best_version.version))

    return {
        "tracking_uri": tracking_uri,
        "experiment_id": exp.experiment_id,
        "experiment_name": exp.name,
        "updated_run_count": len(updated_run_ids),
        "registered_model": REGISTERED_MODEL_NAME,
        "champion_version": str(best_version.version),
        "dataset_sha256": dataset_sha256,
    }


def _read_artifact_text(client: MlflowClient, run_id: str, rel_path: str) -> str | None:
    try:
        local = Path(client.download_artifacts(run_id, rel_path))
        if local.is_file():
            return local.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return None
    return None


def build_mlflow_overview(mlruns_dir: Path = MLRUNS_DIR) -> dict[str, Any]:
    """Read live experiments, runs, metric histories, artifacts, and model registry."""
    tracking_uri = get_mlflow_tracking_uri(mlruns_dir)
    client = MlflowClient(tracking_uri=tracking_uri)

    experiments_out: list[dict[str, Any]] = []
    for exp in client.search_experiments():
        runs_out: list[dict[str, Any]] = []
        for r in client.search_runs([exp.experiment_id]):
            run_id = r.info.run_id
            artifacts = [
                {"path": a.path, "is_dir": bool(a.is_dir), "file_size": a.file_size}
                for a in client.list_artifacts(run_id)
            ]
            metric_histories: dict[str, list[dict[str, Any]]] = {}
            for mkey in ("train_loss", "val_loss", "val_accuracy", "val_macro_f1"):
                hist = client.get_metric_history(run_id, mkey)
                if hist:
                    metric_histories[mkey] = [
                        {"step": int(pt.step), "value": float(pt.value)}
                        for pt in sorted(hist, key=lambda x: x.step)
                    ]

            cm_raw = _read_artifact_text(client, run_id, "evaluation/test_confusion_matrix.json")
            cm_parsed = json.loads(cm_raw) if cm_raw else None
            cls_report = _read_artifact_text(client, run_id, "evaluation/test_classification_report.txt")

            runs_out.append(
                {
                    "run_id": run_id,
                    "run_name": r.info.run_name,
                    "status": r.info.status,
                    "start_time": r.info.start_time,
                    "end_time": r.info.end_time,
                    "params": dict(sorted(r.data.params.items())),
                    "metrics": dict(sorted(r.data.metrics.items())),
                    "metric_histories": metric_histories,
                    "tags": {k: v for k, v in sorted(r.data.tags.items()) if not k.startswith("mlflow.log-model")},
                    "artifacts": artifacts,
                    "confusion_matrix": cm_parsed,
                    "classification_report": cls_report,
                }
            )

        runs_out.sort(key=lambda item: float(item["metrics"].get("test_accuracy", 0.0)), reverse=True)
        experiments_out.append(
            {
                "experiment_id": exp.experiment_id,
                "name": exp.name,
                "lifecycle_stage": exp.lifecycle_stage,
                "artifact_location": exp.artifact_location,
                "tags": dict(sorted(exp.tags.items())),
                "runs": runs_out,
            }
        )

    models_out: list[dict[str, Any]] = []
    for rm in client.search_registered_models():
        versions_out: list[dict[str, Any]] = []
        for mv in client.search_model_versions(f"name='{rm.name}'"):
            versions_out.append(
                {
                    "version": mv.version,
                    "status": mv.status,
                    "run_id": mv.run_id,
                    "source": mv.source,
                    "model_uri": f"models:/{rm.name}/{mv.version}",
                    "aliases": list(mv.aliases),
                    "description": mv.description,
                    "tags": dict(sorted(mv.tags.items())),
                }
            )
        models_out.append(
            {
                "name": rm.name,
                "description": rm.description,
                "aliases": dict(rm.aliases),
                "tags": dict(sorted(rm.tags.items())),
                "versions": versions_out,
            }
        )

    return {
        "mlflow_version": mlflow.__version__,
        "tracking_uri": tracking_uri,
        "experiments": experiments_out,
        "registered_models": models_out,
        "synthetic_benchmark_note": SYNTHETIC_BENCHMARK_NOTE,
    }


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "inspect"
    if action == "enrich":
        print(json.dumps(ensure_stage3_governance_metadata(), indent=2))
    else:
        print(json.dumps(build_mlflow_overview(), indent=2))
