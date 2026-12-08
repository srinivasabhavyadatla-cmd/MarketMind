# MarketMind — Generative AI–Powered Sales & Marketing Intelligence Platform

MarketMind is a full-stack SaaS intelligence platform combining **Groq Cloud LLMs**, **Hugging Face SentenceTransformer embeddings**, **ChromaDB vector retrieval**, **SQLite3 relational persistence**, and **Python statistical analytics** inside a **React + Tailwind CSS + Vite** workspace.

It helps businesses answer three core commercial questions:
1. **WHAT** should we market?
2. **WHO** should we target?
3. **HOW** can we convert potential customers into sales?

---

## Key Features (6 Core Modules)

1. **Business Intelligence Dashboard**
   - Consolidated live metrics from SQLite3 (`total_leads`, Hot/Warm/Cold distribution, `total_campaigns`, revenue, ROAS, CAC, recent AI recommendations, and recent activities).
   - Date-range filtering and honest empty states (never fabricates placeholder statistics).
2. **AI Marketing Campaign Generator**
   - Generates structured 15-section marketing campaigns via Groq (`llama-3.3-70b-versatile` or other live-verified Groq models).
   - Platform-specific outputs (Instagram, Facebook, LinkedIn, Google Ads, YouTube, Email, Multi-Channel).
   - Inline section editing, individual section regeneration, version history, and side-by-side version comparison.
3. **AI Sales Pitch Generator**
   - Generates a 10-part sales kit (personalized pitch, elevator pitch, detailed pitch, sales email, WhatsApp follow-up, value proposition, benefits, objection responses, closing statements, follow-up strategy).
   - Supports segment targeting, tone customization, editing, section regeneration, and history.
4. **Lead Intelligence**
   - Manual lead creation and bulk CSV import with row-level validation.
   - Transparent, deterministic rule-based scoring (`0–100`) across 6 weighted factors (Purchase Intent, Budget Suitability, Product Interest, Engagement Level, Previous Interactions, Requirements Clarity).
   - Clear separation between observed CRM records, rule-based scores, and Groq AI follow-up recommendations.
5. **Marketing Intelligence & Predictive Analysis**
   - Manual entry and CSV import for historical performance records (`date`, `campaign_name`, `channel`, `ad_spend`, `impressions`, `clicks`, `leads_generated`, `conversions`, `revenue`).
   - Exact Python calculations for CTR, Click/Lead Conversion Rate, Cost Per Lead (CPL), CAC, ROAS, and underperforming channel detection.
   - Transparent Python OLS linear trend forecasting with $R^2$, assumptions, limitations, and an insufficient-data guard (`>= 3` distinct reporting periods required).
   - Groq executive plain-English interpretation strictly grounded in verified metrics.
6. **AI Knowledge Assistant (RAG)**
   - Upload `.txt`, `.md`, and `.csv` documents per business profile.
   - Overlapping semantic chunking, Hugging Face embeddings (`sentence-transformers/all-MiniLM-L6-v2` by default, configurable), and per-business isolated ChromaDB vector collections.
   - Grounded Q&A with retrieved source chunk citations and strict anti-hallucination prompting.

---

## Approved Technology Stack

- **Frontend:** React 19, HTML5, CSS, JavaScript, Tailwind CSS v4, Vite
- **Backend:** Pure Python WSGI (`wsgiref` multi-threaded server in development; **Gunicorn** WSGI server in production — no unapproved web frameworks)
- **Database:** SQLite3 (Python standard library)
- **Generative AI:** Groq Cloud API (`groq` Python SDK)
- **Vector Database:** ChromaDB (`chromadb` PersistentClient)
- **Embeddings:** Hugging Face (`sentence-transformers`)
- **Deployment Targets:** Vercel (frontend), Gunicorn (backend WSGI server)

---

## Folder Structure

```text
MarketMind/
├── backend/
│   ├── main.py                     # Gunicorn WSGI entry point (`app`) & local dev server
│   ├── config.py                   # Environment variable & path configuration
│   ├── gunicorn.conf.py            # Production Gunicorn server settings
│   ├── requirements.txt            # Python backend dependencies
│   ├── .env.example                # Backend environment template
│   ├── database/
│   │   ├── db.py                   # SQLite3 connection manager & schema initializer
│   │   └── schema.sql              # Relational database DDL
│   ├── models/
│   │   └── repository.py           # Business profiles, preferences, saved reports CRUD
│   ├── routes/
│   │   ├── router.py               # Pure-Python regex WSGI router, CORS, error handler
│   │   └── api.py                  # REST API endpoints for all modules
│   ├── services/
│   │   ├── ai_service.py           # Centralized Groq client, model verification, JSON mode
│   │   ├── campaign_service.py     # Module 2: Campaign generation & versioning
│   │   ├── sales_service.py        # Module 3: Sales pitch generation & history
│   │   ├── lead_service.py         # Module 4: Lead scoring, CSV import, AI follow-ups
│   │   ├── analytics_service.py    # Module 5: KPI math, OLS forecasts, Groq briefings
│   │   ├── rag_service.py          # Module 6: Chunking, HF embeddings, ChromaDB RAG
│   │   └── dashboard_service.py    # Module 1: Real SQLite dashboard aggregations
│   ├── utils/
│   │   ├── errors.py               # Structured HTTP exception classes
│   │   ├── http.py                 # WSGI request/multipart parser & JSON responses
│   │   └── validation.py           # Input & security validators
│   └── tests/
│       └── test_marketmind.py      # Unit & integration test suite
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js              # Vite + Tailwind v4 + /api dev proxy
│   ├── vercel.json                 # Vercel SPA rewrite configuration
│   ├── .env.example
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       ├── styles/index.css
│       ├── services/api.js
│       ├── hooks/
│       │   ├── useToast.jsx
│       │   └── useWorkspace.jsx
│       ├── layouts/AppLayout.jsx
│       ├── components/
│       │   ├── UI.jsx
│       │   └── Charts.jsx
│       └── pages/
│           ├── DashboardPage.jsx
│           ├── CampaignGeneratorPage.jsx
│           ├── SalesPitchGeneratorPage.jsx
│           ├── LeadIntelligencePage.jsx
│           ├── MarketingAnalyticsPage.jsx
│           ├── KnowledgeAssistantPage.jsx
│           ├── SavedReportsPage.jsx
│           └── SettingsPage.jsx
├── .gitignore
├── README.md
└── PROJECT_DOCUMENTATION.md
```

---

## Local Installation & Running Instructions

### 1. Backend Setup (Python)

```powershell
# From the MarketMind root folder:
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Configure environment variables:
```powershell
copy backend\.env.example backend\.env
```
Edit `backend\.env` and supply your Groq API key from [console.groq.com/keys](https://console.groq.com/keys):
```env
GROQ_API_KEY=gsk_your_actual_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
HF_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

Start the Python backend server:
```powershell
.\backend\.venv\Scripts\python.exe backend\main.py
```
The API will listen on `http://127.0.0.1:8000` and automatically create `backend/data/marketmind.db`.

### 2. Frontend Setup (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Environment Variables Reference

### Backend (`backend/.env`)
| Variable | Default | Description |
| --- | --- | --- |
| `HOST` | `127.0.0.1` | Local dev server bind host |
| `PORT` | `8000` | Backend HTTP port |
| `DEBUG` | `false` | Enables verbose stack error details if `true` |
| `ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated CORS origins (add your Vercel URL in production) |
| `DATABASE_PATH` | `data/marketmind.db` | SQLite3 file path |
| `CHROMA_PERSIST_DIR` | `data/chroma_db` | ChromaDB persistence directory |
| `GROQ_API_KEY` | *(required for AI)* | Groq Cloud API key (never committed or stored in SQLite) |
| `GROQ_MODEL` | `llama-3.3-70b-versatile` | Default Groq chat model (validated against live `/models` API) |
| `HF_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face SentenceTransformer model ID |
| `HF_TOKEN` | *(optional)* | Hugging Face Hub token for faster/authenticated downloads |
| `MAX_UPLOAD_SIZE_MB` | `10` | Maximum CSV / RAG document upload size |

### Frontend (`frontend/.env`)
| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | *(empty in dev)* | Full base URL of your deployed Gunicorn backend (e.g. `https://api.example.com`) |

---

## Testing

### Backend Unit & Integration Tests
```powershell
.\backend\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```
Tests cover:
- SQLite schema initialization, foreign keys, and preference credential-storage blocking.
- Dashboard empty-state integrity and live metric updates.
- Lead scoring transparency, CSV bulk import (including malformed row skipping), and filtering.
- Marketing analytics calculations (CPL, CAC, ROAS), underperforming channel flagging, and insufficient-data forecasting guard.
- Campaign 15-section generation, versioning, version comparison, and Sales Pitch 10-section generation.
- Real Hugging Face (`all-MiniLM-L6-v2`) embedding generation, ChromaDB vector search, business-level isolation, and document deletion.

### Frontend Production Build Verification
```powershell
cd frontend
npm run build
```

---

## API Documentation Summary

All endpoints accept/return JSON (except CSV & document upload endpoints, which accept `multipart/form-data`):

- **System & Settings**
  - `GET /api/health` — Backend health, DB/vector store status, Groq key configuration boolean
  - `GET /api/ai/models` — Live list of available Groq models
  - `GET /api/preferences` | `PUT /api/preferences` — Non-sensitive workspace preferences
  - `GET/POST /api/businesses` | `GET/PUT/DELETE /api/businesses/{id}`
- **Module 1 (Dashboard)**
  - `GET /api/dashboard?business_id=&start_date=&end_date=`
- **Module 2 (Campaign Generator)**
  - `GET /api/campaigns`, `POST /api/campaigns/generate`, `GET/PUT/DELETE /api/campaigns/{id}`
  - `POST /api/campaigns/{id}/regenerate-section`, `GET /api/campaigns/{id}/compare?version_a=&version_b=`
- **Module 3 (Sales Pitch Generator)**
  - `GET /api/sales-pitches`, `POST /api/sales-pitches/generate`, `GET/PUT/DELETE /api/sales-pitches/{id}`
  - `POST /api/sales-pitches/{id}/regenerate-section`
- **Module 4 (Lead Intelligence)**
  - `GET/POST /api/leads`, `POST /api/leads/import-csv`, `GET/PUT/DELETE /api/leads/{id}`, `POST /api/leads/{id}/ai-followup`
- **Module 5 (Marketing Analytics)**
  - `GET /api/analytics`, `POST /api/analytics/records`, `POST /api/analytics/import-csv`, `DELETE /api/analytics/records/{id}`, `POST /api/analytics/explain`
- **Module 6 (Knowledge Assistant RAG)**
  - `GET/POST /api/rag/documents`, `DELETE /api/rag/documents/{id}`, `POST /api/rag/ask`
- **Saved Reports**
  - `GET/POST /api/reports`, `DELETE /api/reports/{id}`

---

## Deployment Notes

### Frontend (Vercel)
1. Import the repository into Vercel and set the **Root Directory** to `frontend`.
2. Build Command: `npm run build`, Output Directory: `dist`.
3. Add environment variable `VITE_API_BASE_URL` pointing to your hosted Python backend URL.
4. `frontend/vercel.json` is included for clean client-side routing.

### Backend (Gunicorn)
> **Important Hosting Note:** Gunicorn is a Python WSGI **application server**, not a cloud hosting provider. It runs the Python backend process on a Linux server, VM, or container host of your choice.

Run the backend in production on Linux with Gunicorn:
```bash
cd backend
gunicorn -c gunicorn.conf.py main:app
```
Ensure `ALLOWED_ORIGINS` in the backend environment includes your deployed Vercel domain and `DATABASE_PATH` / `CHROMA_PERSIST_DIR` point to persistent storage.
