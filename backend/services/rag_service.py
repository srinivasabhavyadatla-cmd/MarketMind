"""Module 6: AI Knowledge Assistant using RAG (Hugging Face Embeddings + ChromaDB + Groq)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from config import Settings
from database.db import db_session, log_activity, utc_now_iso
from models.repository import get_business, get_preferences
from services.ai_service import generate_text
from utils.errors import ConfigurationError, ExternalServiceError, NotFoundError, ValidationError

logger = logging.getLogger("marketmind.rag")

ALLOWED_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".docx"}
_EMBEDDER_CACHE: dict[str, Any] = {}
_ONNX_EMBEDDER: Any = None
_CHROMA_CLIENT: Any = None
_EMBEDDER_LOCK = threading.Lock()
_ONNX_LOCK = threading.Lock()
_CHROMA_LOCK = threading.Lock()
_ONNX_CANONICAL_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _get_embedder(model_name: str | None = None) -> tuple[Any, str]:
    """Load and cache the configured Hugging Face SentenceTransformer embedding model."""
    prefs = get_preferences()
    chosen_model = (model_name or prefs.get("hf_embedding_model") or Settings.HF_EMBEDDING_MODEL).strip()
    if chosen_model in _EMBEDDER_CACHE:
        return _EMBEDDER_CACHE[chosen_model], chosen_model

    if Settings.HF_TOKEN:
        os.environ.setdefault("HF_TOKEN", Settings.HF_TOKEN)

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise ConfigurationError(
            "sentence-transformers is not installed. Run pip install -r requirements.txt."
        ) from exc

    with _EMBEDDER_LOCK:
        if chosen_model in _EMBEDDER_CACHE:
            return _EMBEDDER_CACHE[chosen_model], chosen_model
        try:
            logger.info("Loading Hugging Face embedding model: %s", chosen_model)
            # Try fast local cache first to avoid slow network retries when already downloaded
            try:
                model = SentenceTransformer(
                    chosen_model,
                    local_files_only=True,
                    model_kwargs={"use_kernels": False},
                )
            except Exception:  # noqa: BLE001
                try:
                    model = SentenceTransformer(chosen_model, model_kwargs={"use_kernels": False})
                except TypeError:
                    model = SentenceTransformer(chosen_model)
            _EMBEDDER_CACHE[chosen_model] = model
            return model, chosen_model
        except Exception as exc:  # noqa: BLE001
            raise ExternalServiceError(
                f"Failed to load Hugging Face embedding model '{chosen_model}': {exc}"
            ) from exc


def _resolve_embedding_model_name(model_name: str | None = None) -> str:
    prefs = get_preferences()
    return (model_name or prefs.get("hf_embedding_model") or Settings.HF_EMBEDDING_MODEL).strip()


def _normalize_embedding_matrix(raw_payload: Any, expected_rows: int) -> list[list[float]]:
    """Convert HF feature-extraction 1D/2D/3D output into L2-normalized 2D float vectors."""
    if isinstance(raw_payload, dict) and raw_payload.get("error"):
        raise ExternalServiceError(f"Hugging Face Inference API error: {raw_payload.get('error')}")
    if not isinstance(raw_payload, list) or not raw_payload:
        raise ExternalServiceError("Hugging Face Inference API returned an empty or invalid embedding payload.")

    # Single input may return 1D vector [dim] or 2D token matrix [tokens, dim]
    if expected_rows == 1 and isinstance(raw_payload[0], (int, float)):
        arr = np.asarray([raw_payload], dtype=np.float32)
    else:
        try:
            arr = np.asarray(raw_payload, dtype=np.float32)
        except ValueError:
            # Ragged token lengths across multiple inputs: mean-pool each item individually
            pooled_rows = []
            for item in raw_payload:
                item_arr = np.asarray(item, dtype=np.float32)
                if item_arr.ndim == 2:
                    item_arr = item_arr.mean(axis=0)
                if item_arr.ndim != 1 or item_arr.size == 0:
                    raise ExternalServiceError("Unexpected embedding shape from Hugging Face Inference API.")
                pooled_rows.append(item_arr)
            arr = np.vstack(pooled_rows)

    if arr.ndim == 3:
        arr = arr.mean(axis=1)
    elif arr.ndim == 2 and expected_rows == 1 and arr.shape[0] > 1:
        # Handle unbatched [tokens, dim] response returned for a single input string
        arr = arr.mean(axis=0, keepdims=True)
    elif arr.ndim == 1:
        arr = arr.reshape(1, -1)

    if arr.ndim != 2 or arr.shape[0] != expected_rows or arr.shape[1] == 0:
        raise ExternalServiceError(
            f"Unexpected embedding tensor shape {tuple(arr.shape)} from Hugging Face Inference API."
        )

    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    safe_norms = np.where(norms > 0, norms, 1.0)
    normalized = arr / safe_norms
    return normalized.tolist()


def _hf_api_encode(texts: list[str], model_name: str) -> list[list[float]]:
    """Generate L2-normalized embeddings via authenticated Hugging Face Router Inference API."""
    if not texts:
        return []
    token = Settings.HF_TOKEN
    if not token:
        raise ConfigurationError(
            "HF_TOKEN is required when EMBEDDING_PROVIDER='hf_api'. "
            "Configure HF_TOKEN or switch EMBEDDING_PROVIDER=local."
        )

    try:
        import httpx
    except ImportError as exc:
        raise ConfigurationError("httpx is required for EMBEDDING_PROVIDER='hf_api'.") from exc

    url = f"https://router.huggingface.co/hf-inference/models/{model_name}/pipeline/feature-extraction"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    payload = {"inputs": texts, "options": {"wait_for_model": True}}

    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=25.0)
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise ExternalServiceError(
                f"Hugging Face Inference API connection failed: {exc}"
            ) from exc

        if resp.status_code in (401, 403):
            raise ConfigurationError(
                f"Hugging Face Inference API authentication failed (HTTP {resp.status_code}). "
                "Verify HF_TOKEN has Inference Providers permission."
            )
        if resp.status_code == 402:
            raise ExternalServiceError(
                "Hugging Face Inference API requires pre-paid credits or PRO subscription (HTTP 402)."
            )
        if resp.status_code == 503 and attempt == 0:
            time.sleep(1.5)
            continue
        if resp.status_code == 429:
            raise ExternalServiceError(
                "Hugging Face Inference API rate limit exceeded (HTTP 429). Please retry shortly."
            )
        if resp.status_code >= 400:
            snippet = resp.text.strip()[:160]
            if "<html" in snippet.lower() or "<!doctype" in snippet.lower():
                snippet = "HTML error response returned by upstream service"
            raise ExternalServiceError(
                f"Hugging Face Inference API failed (HTTP {resp.status_code}): {snippet}"
            )

        try:
            parsed = resp.json()
        except (ValueError, json.JSONDecodeError) as exc:
            raise ExternalServiceError(
                "Hugging Face Inference API returned non-JSON response."
            ) from exc

        return _normalize_embedding_matrix(parsed, len(texts))

    raise ExternalServiceError(f"Hugging Face Inference API unavailable: {last_exc}")


def _get_onnx_embedder() -> Any:
    """Return cached ChromaDB built-in ONNXMiniLM_L6_V2 embedder (zero PyTorch required)."""
    global _ONNX_EMBEDDER  # noqa: PLW0603
    if _ONNX_EMBEDDER is not None:
        return _ONNX_EMBEDDER
    try:
        from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
    except ImportError:
        try:
            from chromadb.utils.embedding_functions import DefaultEmbeddingFunction as ONNXMiniLM_L6_V2
        except ImportError as exc:
            raise ConfigurationError(
                "ChromaDB ONNX embedding function is unavailable in this environment."
            ) from exc

    with _ONNX_LOCK:
        if _ONNX_EMBEDDER is None:
            _ONNX_EMBEDDER = ONNXMiniLM_L6_V2()
        return _ONNX_EMBEDDER


def _onnx_encode(texts: list[str]) -> list[list[float]]:
    """Generate L2-normalized 384-dim all-MiniLM-L6-v2 embeddings using ONNX Runtime."""
    if not texts:
        return []
    embedder = _get_onnx_embedder()
    try:
        raw_vecs = embedder(texts)
    except Exception as exc:  # noqa: BLE001
        raise ExternalServiceError(
            f"ONNX embedding inference failed: {exc}"
        ) from exc

    rows = [np.asarray(vec, dtype=np.float32).tolist() for vec in raw_vecs]
    return _normalize_embedding_matrix(rows, len(texts))


def _encode_texts(texts: list[str], model_name: str | None = None) -> tuple[list[list[float]], str]:
    """Encode texts using configured EMBEDDING_PROVIDER ('local' default, 'onnx', 'hf_api', or 'auto')."""
    chosen_model = _resolve_embedding_model_name(model_name)
    provider = (Settings.EMBEDDING_PROVIDER or "local").strip().lower()

    if provider == "local":
        embedder, model_used = _get_embedder(chosen_model)
        return embedder.encode(texts, normalize_embeddings=True).tolist(), model_used

    if provider == "onnx":
        return _onnx_encode(texts), _ONNX_CANONICAL_MODEL

    if provider == "hf_api":
        return _hf_api_encode(texts, chosen_model), chosen_model

    if provider == "auto":
        if Settings.HF_TOKEN:
            try:
                return _hf_api_encode(texts, chosen_model), chosen_model
            except (ConfigurationError, ExternalServiceError) as api_exc:
                logger.warning("HF API embedding fallback check triggered: %s", api_exc)
        try:
            embedder, model_used = _get_embedder(chosen_model)
            return embedder.encode(texts, normalize_embeddings=True).tolist(), model_used
        except (ConfigurationError, ExternalServiceError) as local_exc:
            logger.warning("Local SentenceTransformer unavailable; falling back to ONNX: %s", local_exc)
            return _onnx_encode(texts), _ONNX_CANONICAL_MODEL

    raise ConfigurationError(
        f"Unsupported EMBEDDING_PROVIDER '{provider}'. Expected 'local', 'onnx', 'hf_api', or 'auto'."
    )


def _get_chroma_client() -> Any:
    """Return persistent ChromaDB client (thread-safe singleton initialization)."""
    global _CHROMA_CLIENT  # noqa: PLW0603
    if _CHROMA_CLIENT is not None:
        return _CHROMA_CLIENT
    try:
        import chromadb
    except ImportError as exc:
        raise ConfigurationError(
            "chromadb is not installed. Run pip install -r requirements.txt."
        ) from exc

    with _CHROMA_LOCK:
        if _CHROMA_CLIENT is None:
            Settings.CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
            _CHROMA_CLIENT = chromadb.PersistentClient(path=str(Settings.CHROMA_PERSIST_DIR))
        return _CHROMA_CLIENT


def _collection_name_for(business_id: int, model_name: str) -> str:
    """Create a deterministic, business-isolated ChromaDB collection name."""
    digest = hashlib.sha1(model_name.encode("utf-8")).hexdigest()[:8]
    return f"mm_biz_{business_id}_{digest}"


def _extract_docx_text(raw_bytes: bytes) -> str:
    """Extract paragraph text from a .docx archive using Python standard library."""
    try:
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise ValidationError("Invalid DOCX file: missing document content.")
            xml_bytes = zf.read("word/document.xml")
    except zipfile.BadZipFile as exc:
        raise ValidationError("Invalid or corrupted DOCX file.") from exc

    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    for p in root.iter():
        if p.tag.endswith("}p") or p.tag == "p":
            texts = [t.text for t in p.iter() if (t.tag.endswith("}t") or t.tag == "t") and t.text]
            if texts:
                paragraphs.append("".join(texts).strip())
    return "\n\n".join(p for p in paragraphs if p)


def _extract_text(filename: str, raw_bytes: bytes) -> tuple[str, str]:
    """Validate file type/size and extract clean UTF-8 text from TXT, Markdown, CSV, or DOCX."""
    if not raw_bytes:
        raise ValidationError("Uploaded file is empty.")
    if len(raw_bytes) > Settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File exceeds maximum allowed size of {Settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file type '{ext}'. Allowed types: .txt, .md, .csv, .docx"
        )

    if ext == ".docx":
        text = _extract_docx_text(raw_bytes)
        file_type = "docx"
    else:
        try:
            decoded = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            decoded = raw_bytes.decode("latin-1", errors="replace")

        if ext == ".csv":
            reader = csv.DictReader(io.StringIO(decoded))
            if reader.fieldnames:
                lines = []
                for idx, row in enumerate(reader, start=1):
                    pairs = [
                        f"{k.strip()}: {str(v).strip()}"
                        for k, v in row.items()
                        if k and v is not None and str(v).strip()
                    ]
                    if pairs:
                        lines.append(f"Row {idx} — " + " | ".join(pairs))
                text = "\n".join(lines)
            else:
                text = decoded
            file_type = "csv"
        elif ext in (".md", ".markdown"):
            text = decoded
            file_type = "markdown"
        else:
            text = decoded
            file_type = "txt"

    # Normalize excessive whitespace while preserving paragraph breaks
    cleaned = re.sub(r"\r\n?", "\n", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if not cleaned:
        raise ValidationError("No readable text could be extracted from the uploaded file.")
    return cleaned, file_type


def chunk_text(text: str, chunk_size: int = 750, overlap: int = 120) -> list[str]:
    """Split text into overlapping semantic chunks preserving paragraph/sentence boundaries."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > chunk_size:
            # Flush current buffer first
            if current:
                chunks.append(current.strip())
                current = ""
            # Split long paragraph by sentences or words
            sentences = re.split(r"(?<=[.!?])\s+|\n", para)
            buf = ""
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                if len(buf) + len(sent) + 1 <= chunk_size:
                    buf = f"{buf} {sent}".strip()
                else:
                    if buf:
                        chunks.append(buf)
                        tail = buf[-overlap:] if len(buf) > overlap else buf
                        buf = f"{tail} {sent}".strip()
                    else:
                        # Hard-split extraordinarily long single token/line
                        for i in range(0, len(sent), chunk_size - overlap):
                            chunks.append(sent[i : i + chunk_size])
                        buf = ""
            if buf:
                chunks.append(buf)
        else:
            if len(current) + len(para) + 2 <= chunk_size:
                current = f"{current}\n\n{para}".strip()
            else:
                if current:
                    chunks.append(current.strip())
                    tail = current[-overlap:] if len(current) > overlap else current
                    current = f"{tail}\n\n{para}".strip()
                else:
                    current = para

    if current:
        chunks.append(current.strip())

    # Deduplicate adjacent identical chunks if any
    return [c for c in chunks if c.strip()]


def ingest_document(
    business_id: int,
    filename: str,
    raw_bytes: bytes,
    embedding_model: str | None = None,
    replace: bool = False,
) -> dict[str, Any]:
    """Extract text, chunk, embed via Hugging Face, store in ChromaDB, and log metadata in SQLite."""
    get_business(business_id)
    safe_name = Path(filename or "document.txt").name
    cleaned_text, file_type = _extract_text(safe_name, raw_bytes)

    # Duplicate check by filename within the same business
    with db_session() as conn:
        existing_doc = conn.execute(
            "SELECT id, filename FROM uploaded_documents WHERE business_id = ? AND LOWER(filename) = LOWER(?)",
            (business_id, safe_name),
        ).fetchone()
    if existing_doc:
        if not replace:
            raise ValidationError(
                f"A document named '{safe_name}' is already indexed for this business. Enable 'Replace existing' or delete the old file first."
            )
        delete_document(int(existing_doc["id"]), business_id)

    chunks = chunk_text(cleaned_text)
    if not chunks:
        raise ValidationError("Document produced zero indexable text chunks.")

    embeddings, model_used = _encode_texts(chunks, embedding_model)

    client = _get_chroma_client()
    collection_name = _collection_name_for(business_id, model_used)
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine", "business_id": business_id, "embedding_model": model_used},
    )

    now = utc_now_iso()
    preview = cleaned_text[:500]
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO uploaded_documents (
                business_id, filename, file_type, file_size_bytes, chunk_count,
                embedding_model, chroma_collection, content_preview, raw_text, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                business_id,
                safe_name,
                file_type,
                len(raw_bytes),
                len(chunks),
                model_used,
                collection_name,
                preview,
                cleaned_text,
                now,
            ),
        )
        doc_id = cur.lastrowid

    try:
        ids = [f"doc_{doc_id}_chunk_{idx}" for idx in range(len(chunks))]
        metadatas = [
            {
                "business_id": business_id,
                "document_id": int(doc_id),
                "filename": safe_name,
                "file_type": file_type,
                "chunk_index": idx,
            }
            for idx in range(len(chunks))
        ]
        collection.add(
            ids=ids,
            documents=chunks,
            embeddings=embeddings,
            metadatas=metadatas,
        )
    except Exception as exc:  # noqa: BLE001
        # Roll back SQLite metadata row if Chroma insert fails
        with db_session() as conn:
            conn.execute("DELETE FROM uploaded_documents WHERE id = ?", (doc_id,))
        raise ExternalServiceError(f"Failed to index vectors in ChromaDB: {exc}") from exc

    with db_session() as conn:
        log_activity(
            conn,
            business_id,
            "rag",
            "document_replaced" if replace and existing_doc else "document_uploaded",
            f"Indexed '{safe_name}' ({len(chunks)} chunks) using {model_used}.",
        )
        row = conn.execute(
            """
            SELECT id, business_id, filename, file_type, file_size_bytes, chunk_count,
                   embedding_model, chroma_collection, content_preview, created_at
            FROM uploaded_documents WHERE id = ?
            """,
            (doc_id,),
        ).fetchone()
        return dict(row)


def list_documents(business_id: int) -> list[dict[str, Any]]:
    get_business(business_id)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT id, business_id, filename, file_type, file_size_bytes, chunk_count,
                   embedding_model, chroma_collection, content_preview, created_at
            FROM uploaded_documents
            WHERE business_id = ?
            ORDER BY created_at DESC, id DESC
            """,
            (business_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def _merge_overlapping_chunks(ordered_chunks: list[str]) -> str:
    """Reconstruct text from ordered Chroma chunks while removing overlapping tails."""
    if not ordered_chunks:
        return ""
    merged = ordered_chunks[0]
    for nxt in ordered_chunks[1:]:
        overlap_len = 0
        max_check = min(len(merged), len(nxt), 250)
        for k in range(max_check, 15, -1):
            if merged.endswith(nxt[:k]):
                overlap_len = k
                break
        if overlap_len > 0:
            merged += nxt[overlap_len:]
        else:
            merged += "\n\n" + nxt
    return merged


def _load_document_full_text(doc: dict[str, Any]) -> str:
    """Return full extracted text from SQLite or reconstruct cleanly from ChromaDB chunks."""
    if doc.get("raw_text"):
        return str(doc["raw_text"])
    client = _get_chroma_client()
    try:
        collection = client.get_collection(name=doc["chroma_collection"])
        res = collection.get(
            where={"document_id": int(doc["id"])},
            include=["documents", "metadatas"],
        )
        pairs = sorted(
            zip(res.get("metadatas") or [], res.get("documents") or []),
            key=lambda x: int(x[0].get("chunk_index", 0)),
        )
        if pairs:
            return _merge_overlapping_chunks([str(text) for _, text in pairs])
    except Exception:  # noqa: BLE001
        pass
    return str(doc.get("content_preview") or "")


def get_document_preview(document_id: int, business_id: int) -> dict[str, Any]:
    """Return document metadata, full text preview, and indexed chunks."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM uploaded_documents WHERE id = ? AND business_id = ?",
            (document_id, business_id),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Document #{document_id} not found.")
        doc = dict(row)
    full_text = _load_document_full_text(doc)
    doc.pop("raw_text", None)
    doc["full_text"] = full_text
    return doc


def reindex_document(
    document_id: int, business_id: int, embedding_model: str | None = None
) -> dict[str, Any]:
    """Re-chunk and re-embed an existing document into ChromaDB with the active/selected HF model."""
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM uploaded_documents WHERE id = ? AND business_id = ?",
            (document_id, business_id),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Document #{document_id} not found.")
        doc = dict(row)

    full_text = _load_document_full_text(doc)
    if not full_text.strip():
        raise ValidationError(f"No stored text available to re-index '{doc['filename']}'.")

    chunks = chunk_text(full_text)
    embeddings, model_used = _encode_texts(chunks, embedding_model)
    new_collection_name = _collection_name_for(business_id, model_used)

    client = _get_chroma_client()
    # Clean old vectors first
    try:
        old_coll = client.get_collection(name=doc["chroma_collection"])
        old_coll.delete(where={"document_id": int(document_id)})
    except Exception:  # noqa: BLE001
        pass

    new_coll = client.get_or_create_collection(
        name=new_collection_name,
        metadata={"hnsw:space": "cosine", "business_id": business_id, "embedding_model": model_used},
    )
    ids = [f"doc_{document_id}_chunk_{idx}" for idx in range(len(chunks))]
    metadatas = [
        {
            "business_id": business_id,
            "document_id": int(document_id),
            "filename": doc["filename"],
            "file_type": doc["file_type"],
            "chunk_index": idx,
        }
        for idx in range(len(chunks))
    ]
    new_coll.add(ids=ids, documents=chunks, embeddings=embeddings, metadatas=metadatas)

    with db_session() as conn:
        conn.execute(
            """
            UPDATE uploaded_documents
            SET chunk_count = ?, embedding_model = ?, chroma_collection = ?, raw_text = ?
            WHERE id = ? AND business_id = ?
            """,
            (len(chunks), model_used, new_collection_name, full_text, document_id, business_id),
        )
        log_activity(
            conn,
            business_id,
            "rag",
            "document_reindexed",
            f"Re-indexed '{doc['filename']}' ({len(chunks)} chunks) with {model_used}.",
        )
        updated = conn.execute(
            """
            SELECT id, business_id, filename, file_type, file_size_bytes, chunk_count,
                   embedding_model, chroma_collection, content_preview, created_at
            FROM uploaded_documents WHERE id = ?
            """,
            (document_id,),
        ).fetchone()
        return dict(updated)


def reindex_all_documents(business_id: int, embedding_model: str | None = None) -> dict[str, Any]:
    """Re-index all documents for a business profile using the configured Hugging Face model."""
    docs = list_documents(business_id)
    if not docs:
        return {"reindexed_count": 0, "documents": []}
    updated = [reindex_document(int(d["id"]), business_id, embedding_model) for d in docs]
    return {"reindexed_count": len(updated), "documents": updated}


def delete_document(document_id: int, business_id: int) -> None:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM uploaded_documents WHERE id = ? AND business_id = ?",
            (document_id, business_id),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Document #{document_id} not found.")
        doc = dict(row)

    client = _get_chroma_client()
    try:
        collection = client.get_collection(name=doc["chroma_collection"])
        collection.delete(where={"document_id": int(document_id)})
    except Exception as exc:  # noqa: BLE001
        logger.warning("Chroma cleanup warning for document #%s: %s", document_id, exc)

    with db_session() as conn:
        conn.execute(
            "DELETE FROM uploaded_documents WHERE id = ? AND business_id = ?",
            (document_id, business_id),
        )
        log_activity(
            conn,
            business_id,
            "rag",
            "document_deleted",
            f"Removed knowledge document '{doc['filename']}'.",
        )


def retrieve_relevant_chunks(
    business_id: int, query: str, top_k: int = 5
) -> list[dict[str, Any]]:
    """Retrieve top-k semantically similar chunks strictly isolated to business_id."""
    docs = list_documents(business_id)
    if not docs:
        return []

    client = _get_chroma_client()
    # Lazily index any unindexed document that still holds raw_text (e.g. demo seed on ephemeral boot)
    needs_reload = False
    for d in docs:
        needs_index = False
        try:
            coll = client.get_collection(name=d["chroma_collection"])
            existing = coll.get(where={"document_id": int(d["id"])}, limit=1)
            if not (existing.get("ids") or []):
                needs_index = True
        except Exception:  # noqa: BLE001
            needs_index = True
        if needs_index:
            reindex_document(int(d["id"]), business_id, d.get("embedding_model"))
            needs_reload = True

    if needs_reload:
        docs = list_documents(business_id)

    # Group by (collection_name, embedding_model) in case docs were indexed with different models
    collection_models: dict[str, str] = {}
    for d in docs:
        collection_models[d["chroma_collection"]] = d["embedding_model"]

    all_hits: list[dict[str, Any]] = []
    for coll_name, model_name in collection_models.items():
        try:
            collection = client.get_collection(name=coll_name)
        except Exception:  # noqa: BLE001
            continue
        count = collection.count()
        if count == 0:
            continue

        q_vec, _ = _encode_texts([query], model_name)
        res = collection.query(
            query_embeddings=q_vec,
            n_results=min(top_k, count),
            where={"business_id": business_id},
            include=["documents", "metadatas", "distances"],
        )
        docs_list = (res.get("documents") or [[]])[0]
        metas_list = (res.get("metadatas") or [[]])[0]
        dists_list = (res.get("distances") or [[]])[0]
        for text_chunk, meta, dist in zip(docs_list, metas_list, dists_list):
            similarity = max(0.0, round(1.0 - float(dist), 4))
            all_hits.append(
                {
                    "document_id": meta.get("document_id"),
                    "filename": meta.get("filename", "Unknown"),
                    "chunk_index": meta.get("chunk_index", 0),
                    "similarity": similarity,
                    "content": text_chunk,
                }
            )

    all_hits.sort(key=lambda h: h["similarity"], reverse=True)
    return all_hits[:top_k]


def ask_knowledge_assistant(
    business_id: int,
    question: str,
    top_k: int = 5,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Answer user question using retrieved business document chunks and Groq."""
    biz = get_business(business_id)
    cleaned_q = (question or "").strip()
    if not cleaned_q:
        raise ValidationError("Question is required.")

    docs = list_documents(business_id)
    if not docs:
        return {
            "question": cleaned_q,
            "answer": "No business documents have been uploaded for this business profile yet. Upload TXT, Markdown, CSV, or DOCX documents first so I can answer grounded questions.",
            "sources": [],
            "grounded": False,
            "model_used": None,
        }

    # Combine recent follow-up question context ONLY for retrieval disambiguation if short follow-up
    retrieval_query = cleaned_q
    if history and len(cleaned_q.split()) <= 8:
        last_turn = history[-1] if isinstance(history[-1], dict) else {}
        prev_q = str(last_turn.get("question") or "").strip()
        if prev_q:
            retrieval_query = f"{prev_q} {cleaned_q}".strip()

    hits = retrieve_relevant_chunks(business_id, retrieval_query, top_k=top_k)
    relevant_hits = [h for h in hits if h["similarity"] >= 0.15] or hits[:3]

    if not relevant_hits:
        return {
            "question": cleaned_q,
            "answer": "I could not find relevant passages in your uploaded documents to answer this question.",
            "sources": [],
            "grounded": False,
            "model_used": None,
        }

    context_blocks = []
    for idx, hit in enumerate(relevant_hits, start=1):
        context_blocks.append(
            f"[Source {idx}: {hit['filename']} | Chunk #{hit['chunk_index']} | Similarity: {hit['similarity']}]\n"
            f"{hit['content']}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    history_block = ""
    if history:
        recent_turns = [
            f"Previous Q: {str(t.get('question', '')).strip()}\nPrevious A: {str(t.get('answer', '')).strip()[:400]}"
            for t in history[-3:]
            if isinstance(t, dict) and t.get("question")
        ]
        if recent_turns:
            history_block = "Recent Conversation Context (for follow-up reference only):\n" + "\n\n".join(recent_turns) + "\n\n"

    prefs = get_preferences()
    system_prompt = (
        f"You are the MarketMind Knowledge Assistant for '{biz['name']}'. "
        "Answer the user's question using ONLY the retrieved document excerpts below. "
        "STRICT RULES:\n"
        "- NEVER convert items listed only under 'Customer Problems' or 'Pain Points' into proven 'Product Benefits' or clinical efficacy claims unless the document explicitly states the product achieves that effect.\n"
        "- NEVER invent product ingredients, concentrations, prices, certifications, clinical claims, or benefits not explicitly stated in the excerpts.\n"
        "- Cite the source filename(s) in square brackets like [filename.md] when stating facts.\n"
        "- If the excerpts do not contain sufficient information to answer the question, clearly say: "
        "'The uploaded documents do not provide enough information to answer this fully.' and state what is missing."
    )
    user_prompt = f"{history_block}Retrieved Document Context:\n{context_text}\n\nUser Question: {cleaned_q}"

    answer, model_used = generate_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=prefs.get("groq_model"),
        temperature=0.2,
        max_tokens=1400,
    )

    with db_session() as conn:
        log_activity(
            conn,
            business_id,
            "rag",
            "rag_question_answered",
            f"Answered knowledge question: '{cleaned_q[:100]}'",
            is_ai_recommendation=True,
        )

    return {
        "question": cleaned_q,
        "answer": answer,
        "sources": relevant_hits,
        "grounded": True,
        "model_used": model_used,
    }
