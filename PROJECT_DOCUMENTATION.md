# MarketMind — Technical Architecture & Project Documentation

## 1. Problem Statement & Objectives

Small and mid-sized businesses frequently operate with fragmented sales spreadsheets, ad-hoc marketing copy, opaque lead qualification, and siloed product documents. MarketMind unifies these workflows into a single intelligence platform powered by:
- **Groq Cloud LLMs** for low-latency structured marketing & sales generation and grounded explanations.
- **SQLite3** for deterministic relational storage across businesses, leads, campaigns, analytics, and reports.
- **Python Statistical Analysis (NumPy)** for transparent KPI computation and linear trend projections without LLM hallucination.
- **Hugging Face Embeddings + ChromaDB** for business-isolated Retrieval-Augmented Generation (RAG).

---

## 2. System Architecture

```text
+-------------------------------------------------------------------+
|                   Frontend (React 19 + Vite + Tailwind)           |
|  Dashboard | Campaigns | Sales Pitch | Leads | Analytics | RAG    |
+----------------------------------+--------------------------------+
                                   | HTTP / JSON & Multipart
                                   v
+-------------------------------------------------------------------+
|         Pure-Python WSGI Router (routes/router.py, routes/api.py) |
|         Served via wsgiref (dev) or Gunicorn (production)         |
+----+------------------+------------------+-------------------+----+
     |                  |                  |                   |
     v                  v                  v                   v
+---------+      +--------------+   +-------------+     +--------------+
| SQLite3 |      | Groq Cloud   |   | Python Math |     | ChromaDB +   |
| (db.py) |      | (ai_service) |   | (NumPy OLS) |     | Hugging Face |
+---------+      +--------------+   +-------------+     +--------------+
```

### Pure-Python WSGI Design Decision
To strictly honor the approved technology stack without introducing unapproved frameworks (Django, Flask, FastAPI), the backend implements a zero-dependency WSGI router (`WSGIRouter` in `backend/routes/router.py`) exposing a standard `app(environ, start_response)` callable. Multipart uploads are parsed using Python's standard `email.parser.BytesParser`.

---

## 3. Relational Database Schema (SQLite3)

Initialized automatically by `backend/database/db.py` from `backend/database/schema.sql` with `PRAGMA foreign_keys = ON` and WAL journaling:

1. **`business_profiles`**: Multi-tenant business entities (`name`, `industry`, `product_name`, `product_description`, `product_features`, `target_audience`, `value_proposition`, `brand_tone`, `website`).
2. **`user_preferences`**: Non-sensitive key-value workspace settings (`active_business_id`, `preferred_tone`, `groq_model`, `hf_embedding_model`, `currency`). Credential keys (`api_key`, `token`, `secret`, `password`) are explicitly rejected by `ensure_safe_preference_key`.
3. **`leads`**: Customer contact info, qualification fields, deterministic `lead_score`, `lead_category` (`Hot`/`Warm`/`Cold`), `score_breakdown_json`, `suggested_next_action`, and optional `ai_followup_json`.
4. **`campaigns`** & **`campaign_versions`**: Parent campaign metadata linked via `current_version_id` to immutable version snapshots containing `input_payload_json`, 15-section `output_sections_json`, `model_used`, and `notes`.
5. **`sales_pitches`**: 10-section customer-segment pitch kits with edit history.
6. **`marketing_performance_records`** & **`historical_sales_records`**: Chronological marketing and sales data linked by `business_id` and `record_date`.
7. **`uploaded_documents`**: Metadata for RAG documents (`filename`, `file_type`, `file_size_bytes`, `chunk_count`, `embedding_model`, `chroma_collection`, `content_preview`).
8. **`saved_reports`**: User-archived JSON report snapshots (`campaign`, `pitch`, `analytics`, `rag_summary`).
9. **`activity_logs`**: Audit trail powering Dashboard "Recent Activities" and "Recent AI-Generated Recommendations".

---

## 4. Module Workflows & Algorithms

### 4.1 Lead Scoring Mechanism (Module 4)
Every lead is scored deterministically on a `0–100` scale across 6 weighted dimensions:
- **Purchase Intent** (`0–25` pts)
- **Budget Suitability** (`0–20` pts)
- **Product Interest Alignment** (`0–15` pts)
- **Engagement Level** (`0–15` pts)
- **Previous Interactions** (`0–15` pts)
- **Customer Requirements Clarity** (`0–10` pts)

Classification thresholds: **Hot** (`>= 75`), **Warm** (`45–74`), **Cold** (`< 45`). Observed data and rule-based scores are stored and displayed separately from Groq AI follow-up suggestions, which include a mandatory non-guarantee disclaimer.

### 4.2 Marketing Analytics & Predictive Modeling (Module 5)
- **KPI Formulas:**
  - $\text{CTR (\%)} = \frac{\text{Clicks}}{\text{Impressions}} \times 100$
  - $\text{Cost Per Lead} = \frac{\text{Ad Spend}}{\text{Leads Generated}}$
  - $\text{CAC} = \frac{\text{Ad Spend}}{\text{Conversions}}$ (returned as `null` when conversions $= 0$)
  - $\text{ROAS} = \frac{\text{Revenue}}{\text{Ad Spend}}$ (returned as `null` when ad spend $= 0$)
- **Predictive Modeling:**
  - Enforces a minimum threshold of **3 distinct chronological reporting dates**. Below 3 periods, returns `sufficient_data: false` with an explicit explanation.
  - Above 3 periods, fits Ordinary Least Squares (OLS) linear regression (`numpy.polyfit`) on Revenue, Leads, and Conversions, returning slope, $R^2$, next-period forecasts clamped at zero, historical date range, assumptions, and sample-size/variance limitations.

### 4.3 RAG Pipeline (Module 6)
1. **Validation & Extraction:** Validates `.txt`, `.md`, `.csv` extensions and `MAX_UPLOAD_SIZE_MB`. Converts CSV rows into structured `"Column: Value"` passages.
2. **Chunking:** Paragraph- and sentence-aware sliding-window chunker (`chunk_size=750`, `overlap=120`).
3. **Embeddings:** Encodes chunks with `SentenceTransformer(chosen_model, model_kwargs={"use_kernels": False})` and L2 normalization (`normalize_embeddings=True`).
4. **Vector Storage & Isolation:** Stores vectors in persistent ChromaDB collections scoped per `(business_id, embedding_model_hash)` and filters queries with `where={"business_id": business_id}`.
5. **Grounded Generation:** Passes top-$k$ retrieved chunks to Groq with strict instructions to cite `[filename]` and refuse fabrication when evidence is absent.

---

## 5. Security & Reliability Controls

- **API Key Isolation:** `GROQ_API_KEY` and `HF_TOKEN` live exclusively in backend environment variables (`backend/.env`). Never stored in SQLite or bundled into frontend assets.
- **SQL Injection Prevention:** 100% parameterized `?` queries across all repositories and services.
- **CORS & Upload Limits:** Origin allow-list via `ALLOWED_ORIGINS` and payload/file size enforcement via `MAX_UPLOAD_SIZE_MB`.
- **Error Sanitization:** Custom `AppError` hierarchy returns structured JSON `{ error: { code, message } }`; unhandled 500 errors hide internal stack traces unless `DEBUG=true`.
