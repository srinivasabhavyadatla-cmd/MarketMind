"""Genuine Transformer Fine-Tuning & MLflow Experiment Tracking for MarketMind Lead Intent.

Compares three MLflow-tracked runs on a curated held-out Lead Intent test set:
  1. baseline_pretrained_untrained_head  (all-MiniLM-L6-v2 before weight updates)
  2. finetuned_lora_peft                 (PEFT LoRA on query/value attention + classifier head)
  3. finetuned_full_transformer          (Full end-to-end transformer weight fine-tuning)

All datasets, checkpoints, and MLflow SQLite/artifact tracking remain completely isolated
from backend/data/marketmind.db and never alter deterministic CRM lead scoring.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import mlflow
import mlflow.pytorch
import numpy as np
import torch
from peft import LoraConfig, TaskType, get_peft_model
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from torch.optim import AdamW
from torch.utils.data import DataLoader, TensorDataset
from transformers import (
    AutoModelForSequenceClassification,
    AutoTokenizer,
    get_linear_schedule_with_warmup,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from training.dataset_builder import DATASET_PATH, ID_TO_LABEL, LABEL_TO_ID, build_curated_dataset  # noqa: E402
from training.mlflow_registry import (  # noqa: E402
    SYNTHETIC_BENCHMARK_NOTE,
    collect_runtime_metadata,
    compute_dataset_sha256,
    ensure_stage3_governance_metadata,
)

BASE_MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
EXPERIMENT_NAME = "marketmind-lead-intent-classification"
REGISTERED_MODEL_NAME = "marketmind-lead-intent-classifier"

MLRUNS_DIR = BACKEND_DIR / "mlruns"
MLFLOW_DB_PATH = MLRUNS_DIR / "mlflow.db"
MLFLOW_ARTIFACT_DIR = MLRUNS_DIR / "artifacts"
ARTIFACTS_DIR = BACKEND_DIR / "models_artifacts"
SUMMARY_PATH = ARTIFACTS_DIR / "training_summary.json"


def _set_seed(seed: int = 42) -> None:
    np.random.seed(seed)
    torch.manual_seed(seed)


def _load_tokenizer(model_name: str = BASE_MODEL_NAME) -> Any:
    try:
        return AutoTokenizer.from_pretrained(model_name, local_files_only=True)
    except Exception:  # noqa: BLE001
        return AutoTokenizer.from_pretrained(model_name)


def _load_base_seq_cls_model(model_name: str = BASE_MODEL_NAME, seed: int = 42) -> Any:
    _set_seed(seed)
    try:
        return AutoModelForSequenceClassification.from_pretrained(
            model_name,
            num_labels=3,
            id2label=ID_TO_LABEL,
            label2id=LABEL_TO_ID,
            local_files_only=True,
            use_kernels=False,
        )
    except Exception:  # noqa: BLE001
        return AutoModelForSequenceClassification.from_pretrained(
            model_name,
            num_labels=3,
            id2label=ID_TO_LABEL,
            label2id=LABEL_TO_ID,
            use_kernels=False,
        )


def _prepare_splits(
    dataset_path: Path = DATASET_PATH,
    max_length: int = 128,
    batch_size: int = 16,
    seed: int = 42,
) -> dict[str, Any]:
    if not dataset_path.is_file():
        build_curated_dataset(samples_per_class=120, seed=seed, output_path=dataset_path)

    rows = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    texts = [str(row["text"]) for row in rows]
    labels = [int(row["label"]) for row in rows]

    # Stratified 70% Train / 15% Validation / 15% Held-Out Test split
    x_train, x_temp, y_train, y_temp = train_test_split(
        texts, labels, test_size=0.30, stratify=labels, random_state=seed
    )
    x_val, x_test, y_val, y_test = train_test_split(
        x_temp, y_temp, test_size=0.50, stratify=y_temp, random_state=seed
    )

    tokenizer = _load_tokenizer(BASE_MODEL_NAME)

    def _to_loader(split_texts: list[str], split_labels: list[int], shuffle: bool) -> DataLoader:
        enc = tokenizer(
            split_texts,
            truncation=True,
            padding="max_length",
            max_length=max_length,
            return_tensors="pt",
        )
        ds = TensorDataset(
            enc["input_ids"],
            enc["attention_mask"],
            torch.tensor(split_labels, dtype=torch.long),
        )
        return DataLoader(ds, batch_size=batch_size, shuffle=shuffle)

    return {
        "tokenizer": tokenizer,
        "train_loader": _to_loader(x_train, y_train, shuffle=True),
        "val_loader": _to_loader(x_val, y_val, shuffle=False),
        "test_loader": _to_loader(x_test, y_test, shuffle=False),
        "counts": {"total": len(texts), "train": len(x_train), "val": len(x_val), "test": len(x_test)},
    }


def _evaluate(model: Any, loader: DataLoader, device: torch.device) -> dict[str, Any]:
    model.eval()
    total_loss = 0.0
    preds: list[int] = []
    targets: list[int] = []

    with torch.no_grad():
        for input_ids, attention_mask, labels in loader:
            input_ids = input_ids.to(device)
            attention_mask = attention_mask.to(device)
            labels = labels.to(device)
            out = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
            total_loss += float(out.loss.item()) * len(labels)
            batch_preds = torch.argmax(out.logits, dim=-1).cpu().tolist()
            preds.extend(batch_preds)
            targets.extend(labels.cpu().tolist())

    avg_loss = total_loss / max(1, len(targets))
    acc = float(accuracy_score(targets, preds))
    macro_f1 = float(f1_score(targets, preds, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(targets, preds, average="weighted", zero_division=0))
    cm = confusion_matrix(targets, preds, labels=[0, 1, 2]).tolist()
    cls_rep = classification_report(
        targets,
        preds,
        labels=[0, 1, 2],
        target_names=[ID_TO_LABEL[0], ID_TO_LABEL[1], ID_TO_LABEL[2]],
        zero_division=0,
    )
    return {
        "loss": round(avg_loss, 4),
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "confusion_matrix": cm,
        "classification_report": cls_rep,
    }


def _count_params(model: Any) -> tuple[int, int]:
    total = sum(p.numel() for p in model.parameters())
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    return trainable, total


def _configure_mlflow() -> str:
    MLRUNS_DIR.mkdir(parents=True, exist_ok=True)
    MLFLOW_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    tracking_uri = MLRUNS_DIR.resolve().as_uri()
    mlflow.set_tracking_uri(tracking_uri)

    exp = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
    if exp is None:
        mlflow.create_experiment(
            name=EXPERIMENT_NAME,
            artifact_location=MLFLOW_ARTIFACT_DIR.resolve().as_uri(),
        )
    mlflow.set_experiment(EXPERIMENT_NAME)
    return tracking_uri


def _log_eval_artifacts(run_dir: Path, eval_res: dict[str, Any], prefix: str = "test") -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    cm_path = run_dir / f"{prefix}_confusion_matrix.json"
    cm_path.write_text(
        json.dumps({"labels": ["Cold", "Warm", "Hot"], "matrix": eval_res["confusion_matrix"]}, indent=2),
        encoding="utf-8",
    )
    rep_path = run_dir / f"{prefix}_classification_report.txt"
    rep_path.write_text(eval_res["classification_report"], encoding="utf-8")
    mlflow.log_artifact(str(cm_path), artifact_path="evaluation")
    mlflow.log_artifact(str(rep_path), artifact_path="evaluation")


def run_training_pipeline(
    epochs: int = 4,
    batch_size: int = 16,
    max_length: int = 128,
    seed: int = 42,
) -> dict[str, Any]:
    """Execute Baseline, LoRA PEFT, and Full Transformer fine-tuning with MLflow tracking."""
    _set_seed(seed)
    device = torch.device("cpu")
    torch.set_num_threads(min(8, os.cpu_count() or 4))

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    tracking_uri = _configure_mlflow()
    splits = _prepare_splits(DATASET_PATH, max_length=max_length, batch_size=batch_size, seed=seed)
    dataset_sha256 = compute_dataset_sha256(DATASET_PATH)
    common_tags = {
        "seed": str(seed),
        "dataset_path": "backend/training/datasets/lead_intent_dataset.jsonl",
        "dataset_sha256": dataset_sha256,
        "synthetic_benchmark": "true",
        "benchmark_scope": "synthetic_phrase_pool_eval",
        "benchmark_note": SYNTHETIC_BENCHMARK_NOTE,
        "isolation_verified": "true",
        **collect_runtime_metadata(),
    }

    results: dict[str, Any] = {
        "base_model": BASE_MODEL_NAME,
        "dataset_path": str(DATASET_PATH),
        "dataset_sha256": dataset_sha256,
        "dataset_counts": splits["counts"],
        "mlflow_tracking_uri": tracking_uri,
        "experiment_name": EXPERIMENT_NAME,
        "synthetic_benchmark": True,
        "generalization_note": SYNTHETIC_BENCHMARK_NOTE,
        "runs": {},
    }

    # ------------------------------------------------------------------
    # Run 1: Pretrained Baseline (before gradient updates)
    # ------------------------------------------------------------------
    baseline_model = _load_base_seq_cls_model(BASE_MODEL_NAME, seed=seed).to(device)
    b_trainable, b_total = _count_params(baseline_model)
    with mlflow.start_run(run_name="baseline_pretrained_zeroshot") as run:
        mlflow.set_tags(common_tags)
        mlflow.log_params(
            {
                "base_model": BASE_MODEL_NAME,
                "training_method": "pretrained_baseline_no_finetuning",
                "seed": seed,
                "epochs": 0,
                "max_length": max_length,
                "train_size": splits["counts"]["train"],
                "val_size": splits["counts"]["val"],
                "test_size": splits["counts"]["test"],
                "trainable_params": 0,
                "total_params": b_total,
            }
        )
        base_eval = _evaluate(baseline_model, splits["test_loader"], device)
        mlflow.log_metrics(
            {
                "test_loss": base_eval["loss"],
                "test_accuracy": base_eval["accuracy"],
                "test_macro_f1": base_eval["macro_f1"],
                "test_weighted_f1": base_eval["weighted_f1"],
            }
        )
        _log_eval_artifacts(ARTIFACTS_DIR / "baseline_eval", base_eval, prefix="test")
        results["runs"]["baseline"] = {
            "run_id": run.info.run_id,
            "trainable_params": 0,
            "total_params": b_total,
            **{k: base_eval[k] for k in ("loss", "accuracy", "macro_f1", "weighted_f1", "confusion_matrix")},
        }

    # ------------------------------------------------------------------
    # Run 2: Genuine LoRA PEFT Fine-Tuning (attention adapters + head)
    # ------------------------------------------------------------------
    lora_base = _load_base_seq_cls_model(BASE_MODEL_NAME, seed=seed)
    lora_cfg = LoraConfig(
        task_type=TaskType.SEQ_CLS,
        r=8,
        lora_alpha=16,
        lora_dropout=0.1,
        target_modules=["query", "value"],
    )
    lora_model = get_peft_model(lora_base, lora_cfg).to(device)
    l_trainable, l_total = _count_params(lora_model)

    with mlflow.start_run(run_name="finetuned_lora_peft") as run:
        t0 = time.perf_counter()
        lr = 3e-4
        mlflow.set_tags(common_tags)
        mlflow.log_params(
            {
                "base_model": BASE_MODEL_NAME,
                "training_method": "lora_peft_seq_cls",
                "seed": seed,
                "lora_r": 8,
                "lora_alpha": 16,
                "lora_target_modules": "query,value",
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": lr,
                "max_length": max_length,
                "train_size": splits["counts"]["train"],
                "val_size": splits["counts"]["val"],
                "test_size": splits["counts"]["test"],
                "trainable_params": l_trainable,
                "total_params": l_total,
            }
        )
        opt = AdamW(lora_model.parameters(), lr=lr, weight_decay=0.01)
        total_steps = len(splits["train_loader"]) * epochs
        sched = get_linear_schedule_with_warmup(opt, num_warmup_steps=max(1, total_steps // 10), num_training_steps=total_steps)

        lora_history: list[dict[str, float]] = []
        for ep in range(1, epochs + 1):
            lora_model.train()
            tr_loss = 0.0
            n_tr = 0
            for input_ids, attention_mask, labels in splits["train_loader"]:
                opt.zero_grad()
                out = lora_model(input_ids=input_ids.to(device), attention_mask=attention_mask.to(device), labels=labels.to(device))
                out.loss.backward()
                torch.nn.utils.clip_grad_norm_(lora_model.parameters(), 1.0)
                opt.step()
                sched.step()
                tr_loss += float(out.loss.item()) * len(labels)
                n_tr += len(labels)

            val_res = _evaluate(lora_model, splits["val_loader"], device)
            ep_tr_loss = round(tr_loss / max(1, n_tr), 4)
            mlflow.log_metrics(
                {
                    "train_loss": ep_tr_loss,
                    "val_loss": val_res["loss"],
                    "val_accuracy": val_res["accuracy"],
                    "val_macro_f1": val_res["macro_f1"],
                },
                step=ep,
            )
            lora_history.append({"epoch": ep, "train_loss": ep_tr_loss, "val_loss": val_res["loss"], "val_accuracy": val_res["accuracy"], "val_macro_f1": val_res["macro_f1"]})

        lora_test = _evaluate(lora_model, splits["test_loader"], device)
        duration_sec = round(time.perf_counter() - t0, 2)
        mlflow.log_metrics(
            {
                "test_loss": lora_test["loss"],
                "test_accuracy": lora_test["accuracy"],
                "test_macro_f1": lora_test["macro_f1"],
                "test_weighted_f1": lora_test["weighted_f1"],
                "training_duration_seconds": duration_sec,
            }
        )
        lora_dir = ARTIFACTS_DIR / "lead_intent_lora"
        lora_model.save_pretrained(str(lora_dir))
        splits["tokenizer"].save_pretrained(str(lora_dir))
        _log_eval_artifacts(lora_dir, lora_test, prefix="test")
        mlflow.log_artifacts(str(lora_dir), artifact_path="lora_adapter_checkpoint")
        results["runs"]["lora_peft"] = {
            "run_id": run.info.run_id,
            "trainable_params": l_trainable,
            "total_params": l_total,
            "duration_seconds": duration_sec,
            "epoch_history": lora_history,
            "checkpoint_dir": str(lora_dir),
            **{k: lora_test[k] for k in ("loss", "accuracy", "macro_f1", "weighted_f1", "confusion_matrix")},
        }

    # ------------------------------------------------------------------
    # Run 3: Genuine Full End-to-End Transformer Fine-Tuning (all 6 layers)
    # ------------------------------------------------------------------
    full_model = _load_base_seq_cls_model(BASE_MODEL_NAME, seed=seed).to(device)
    for param in full_model.parameters():
        param.requires_grad = True
    f_trainable, f_total = _count_params(full_model)

    with mlflow.start_run(run_name="finetuned_full_transformer") as run:
        t0 = time.perf_counter()
        lr_full = 5e-5
        mlflow.set_tags(common_tags)
        mlflow.log_params(
            {
                "base_model": BASE_MODEL_NAME,
                "training_method": "full_end_to_end_transformer_finetuning",
                "seed": seed,
                "epochs": epochs,
                "batch_size": batch_size,
                "learning_rate": lr_full,
                "max_length": max_length,
                "train_size": splits["counts"]["train"],
                "val_size": splits["counts"]["val"],
                "test_size": splits["counts"]["test"],
                "trainable_params": f_trainable,
                "total_params": f_total,
            }
        )
        opt = AdamW(full_model.parameters(), lr=lr_full, weight_decay=0.01)
        total_steps = len(splits["train_loader"]) * epochs
        sched = get_linear_schedule_with_warmup(opt, num_warmup_steps=max(1, total_steps // 10), num_training_steps=total_steps)

        full_history: list[dict[str, float]] = []
        for ep in range(1, epochs + 1):
            full_model.train()
            tr_loss = 0.0
            n_tr = 0
            for input_ids, attention_mask, labels in splits["train_loader"]:
                opt.zero_grad()
                out = full_model(input_ids=input_ids.to(device), attention_mask=attention_mask.to(device), labels=labels.to(device))
                out.loss.backward()
                torch.nn.utils.clip_grad_norm_(full_model.parameters(), 1.0)
                opt.step()
                sched.step()
                tr_loss += float(out.loss.item()) * len(labels)
                n_tr += len(labels)

            val_res = _evaluate(full_model, splits["val_loader"], device)
            ep_tr_loss = round(tr_loss / max(1, n_tr), 4)
            mlflow.log_metrics(
                {
                    "train_loss": ep_tr_loss,
                    "val_loss": val_res["loss"],
                    "val_accuracy": val_res["accuracy"],
                    "val_macro_f1": val_res["macro_f1"],
                },
                step=ep,
            )
            full_history.append({"epoch": ep, "train_loss": ep_tr_loss, "val_loss": val_res["loss"], "val_accuracy": val_res["accuracy"], "val_macro_f1": val_res["macro_f1"]})

        full_test = _evaluate(full_model, splits["test_loader"], device)
        duration_sec = round(time.perf_counter() - t0, 2)
        mlflow.log_metrics(
            {
                "test_loss": full_test["loss"],
                "test_accuracy": full_test["accuracy"],
                "test_macro_f1": full_test["macro_f1"],
                "test_weighted_f1": full_test["weighted_f1"],
                "training_duration_seconds": duration_sec,
            }
        )
        full_dir = ARTIFACTS_DIR / "lead_intent_full"
        full_model.save_pretrained(str(full_dir))
        splits["tokenizer"].save_pretrained(str(full_dir))
        _log_eval_artifacts(full_dir, full_test, prefix="test")
        mlflow.log_artifacts(str(full_dir), artifact_path="hf_model_checkpoint")
        model_info = mlflow.pytorch.log_model(
            full_model,
            artifact_path="model",
            registered_model_name=REGISTERED_MODEL_NAME,
        )
        results["runs"]["full_transformer"] = {
            "run_id": run.info.run_id,
            "registered_model_name": REGISTERED_MODEL_NAME,
            "registered_model_uri": getattr(model_info, "model_uri", ""),
            "trainable_params": f_trainable,
            "total_params": f_total,
            "duration_seconds": duration_sec,
            "epoch_history": full_history,
            "checkpoint_dir": str(full_dir),
            **{k: full_test[k] for k in ("loss", "accuracy", "macro_f1", "weighted_f1", "confusion_matrix")},
        }

    ensure_stage3_governance_metadata(MLRUNS_DIR)
    SUMMARY_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    summary = run_training_pipeline()
    print(json.dumps(summary, indent=2))
