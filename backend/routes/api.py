"""HTTP API route definitions for all MarketMind modules."""

from __future__ import annotations

from typing import Any

from config import Settings
from models.repository import (
    create_business,
    create_report,
    delete_business,
    delete_report,
    get_business,
    get_preferences,
    list_businesses,
    list_reports,
    rename_report,
    resolve_business_id,
    update_business,
    update_preferences,
)
from routes.router import WSGIRouter
from services.ai_service import list_available_models, resolve_model
from services.analytics_service import (
    add_marketing_record,
    delete_marketing_record,
    explain_analytics_with_ai,
    get_analytics_summary,
    import_marketing_csv,
    update_marketing_record,
)
from services.campaign_service import (
    compare_campaign_versions,
    delete_campaign,
    generate_campaign,
    get_campaign,
    list_campaigns,
    regenerate_campaign_section,
    save_campaign_edits,
)
from services.dashboard_service import get_dashboard_overview
from services.lead_service import (
    create_lead,
    delete_lead,
    generate_ai_followup,
    get_lead,
    import_leads_csv,
    list_leads,
    update_lead,
)
from services.rag_service import (
    ask_knowledge_assistant,
    delete_document,
    get_document_preview,
    ingest_document,
    list_documents,
    reindex_all_documents,
    reindex_document,
)
from services.sales_service import (
    delete_sales_pitch,
    generate_sales_pitch,
    get_sales_pitch,
    list_sales_pitches,
    regenerate_pitch_section,
    update_sales_pitch,
)
from utils.errors import ValidationError
from utils.http import Request
from utils.validation import optional_int, optional_str, parse_positive_int

router = WSGIRouter()


def _biz_id_from_req(req: Request, body: dict[str, Any] | None = None) -> int:
    raw = (
        req.query_param("business_id")
        or req.headers.get("X_BUSINESS_ID", "")
        or (body.get("business_id") if body else None)
    )
    return resolve_business_id(raw)


# ---------------------------------------------------------------------------
# Health, Config Status & Preferences
# ---------------------------------------------------------------------------

@router.get("/api/health")
def health_check(_req: Request) -> tuple[int, dict[str, Any]]:
    prefs = get_preferences()
    configured = Settings.is_groq_configured()
    pref_model = prefs.get("groq_model") or Settings.GROQ_MODEL
    active_model = resolve_model(pref_model) if configured else pref_model
    return 200, {
        "status": "ok",
        "service": "MarketMind Backend API",
        "groq_configured": configured,
        "default_groq_model": active_model,
        "hf_embedding_model": prefs.get("hf_embedding_model") or Settings.HF_EMBEDDING_MODEL,
        "database_backend": "sqlite3",
        "vector_database": "chromadb",
    }


@router.get("/api/ai/models")
def get_ai_models(_req: Request) -> tuple[int, dict[str, Any]]:
    configured = Settings.is_groq_configured()
    models = list_available_models(raise_on_error=True) if configured else []
    default_model = resolve_model(Settings.GROQ_MODEL) if configured else Settings.GROQ_MODEL
    return 200, {
        "groq_configured": configured,
        "models": models,
        "default_model": default_model,
    }


@router.get("/api/preferences")
def handle_get_preferences(_req: Request) -> tuple[int, dict[str, Any]]:
    return 200, {"preferences": get_preferences()}


@router.put("/api/preferences")
def handle_update_preferences(req: Request) -> tuple[int, dict[str, Any]]:
    updated = update_preferences(req.json())
    return 200, {"preferences": updated}


# ---------------------------------------------------------------------------
# Business Profiles
# ---------------------------------------------------------------------------

@router.get("/api/businesses")
def handle_list_businesses(_req: Request) -> tuple[int, dict[str, Any]]:
    return 200, {"businesses": list_businesses()}


@router.post("/api/businesses")
def handle_create_business(req: Request) -> tuple[int, dict[str, Any]]:
    biz = create_business(req.json())
    return 201, {"business": biz}


@router.get("/api/businesses/{id}")
def handle_get_business(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = parse_positive_int(req.path_params.get("id"), "Business ID")
    return 200, {"business": get_business(biz_id)}


@router.put("/api/businesses/{id}")
def handle_update_business(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = parse_positive_int(req.path_params.get("id"), "Business ID")
    return 200, {"business": update_business(biz_id, req.json())}


@router.delete("/api/businesses/{id}")
def handle_delete_business(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = parse_positive_int(req.path_params.get("id"), "Business ID")
    delete_business(biz_id)
    return 200, {"deleted": True, "id": biz_id}


# ---------------------------------------------------------------------------
# Module 1: Dashboard
# ---------------------------------------------------------------------------

@router.get("/api/dashboard")
def handle_dashboard(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    start_date = req.query_param("start_date")
    end_date = req.query_param("end_date")
    return 200, get_dashboard_overview(biz_id, start_date=start_date, end_date=end_date)


# ---------------------------------------------------------------------------
# Module 2: AI Marketing Campaign Generator
# ---------------------------------------------------------------------------

@router.get("/api/campaigns")
def handle_list_campaigns(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    return 200, {"campaigns": list_campaigns(biz_id)}


@router.post("/api/campaigns/generate")
def handle_generate_campaign(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    campaign = generate_campaign(biz_id, body)
    return 201, {"campaign": campaign}


@router.get("/api/campaigns/{id}")
def handle_get_campaign(req: Request) -> tuple[int, dict[str, Any]]:
    campaign_id = parse_positive_int(req.path_params.get("id"), "Campaign ID")
    biz_id = _biz_id_from_req(req)
    return 200, {"campaign": get_campaign(campaign_id, biz_id)}


@router.put("/api/campaigns/{id}")
def handle_edit_campaign(req: Request) -> tuple[int, dict[str, Any]]:
    campaign_id = parse_positive_int(req.path_params.get("id"), "Campaign ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    campaign = save_campaign_edits(
        campaign_id=campaign_id,
        business_id=biz_id,
        sections=body.get("sections", {}),
        notes=optional_str(body, "notes", "Edited campaign content", max_len=300),
        create_new_version=bool(body.get("create_new_version", True)),
    )
    return 200, {"campaign": campaign}


@router.post("/api/campaigns/{id}/regenerate-section")
def handle_regen_campaign_section(req: Request) -> tuple[int, dict[str, Any]]:
    campaign_id = parse_positive_int(req.path_params.get("id"), "Campaign ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    section_key = optional_str(body, "section_key")
    instructions = optional_str(body, "instructions", max_len=1000)
    campaign = regenerate_campaign_section(campaign_id, biz_id, section_key, instructions)
    return 200, {"campaign": campaign}


@router.get("/api/campaigns/{id}/compare")
def handle_compare_campaigns(req: Request) -> tuple[int, dict[str, Any]]:
    campaign_id = parse_positive_int(req.path_params.get("id"), "Campaign ID")
    biz_id = _biz_id_from_req(req)
    va = parse_positive_int(req.query_param("version_a"), "version_a")
    vb = parse_positive_int(req.query_param("version_b"), "version_b")
    return 200, compare_campaign_versions(campaign_id, biz_id, va, vb)


@router.delete("/api/campaigns/{id}")
def handle_delete_campaign(req: Request) -> tuple[int, dict[str, Any]]:
    campaign_id = parse_positive_int(req.path_params.get("id"), "Campaign ID")
    biz_id = _biz_id_from_req(req)
    delete_campaign(campaign_id, biz_id)
    return 200, {"deleted": True, "id": campaign_id}


# ---------------------------------------------------------------------------
# Module 3: AI Sales Pitch Generator
# ---------------------------------------------------------------------------

@router.get("/api/sales-pitches")
def handle_list_pitches(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    return 200, {"pitches": list_sales_pitches(biz_id)}


@router.post("/api/sales-pitches/generate")
def handle_generate_pitch(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    pitch = generate_sales_pitch(biz_id, body)
    return 201, {"pitch": pitch}


@router.get("/api/sales-pitches/{id}")
def handle_get_pitch(req: Request) -> tuple[int, dict[str, Any]]:
    pitch_id = parse_positive_int(req.path_params.get("id"), "Pitch ID")
    biz_id = _biz_id_from_req(req)
    return 200, {"pitch": get_sales_pitch(pitch_id, biz_id)}


@router.put("/api/sales-pitches/{id}")
def handle_update_pitch(req: Request) -> tuple[int, dict[str, Any]]:
    pitch_id = parse_positive_int(req.path_params.get("id"), "Pitch ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"pitch": update_sales_pitch(pitch_id, biz_id, body)}


@router.post("/api/sales-pitches/{id}/regenerate-section")
def handle_regen_pitch_section(req: Request) -> tuple[int, dict[str, Any]]:
    pitch_id = parse_positive_int(req.path_params.get("id"), "Pitch ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    pitch = regenerate_pitch_section(
        pitch_id,
        biz_id,
        optional_str(body, "section_key"),
        optional_str(body, "instructions", max_len=1000),
    )
    return 200, {"pitch": pitch}


@router.delete("/api/sales-pitches/{id}")
def handle_delete_pitch(req: Request) -> tuple[int, dict[str, Any]]:
    pitch_id = parse_positive_int(req.path_params.get("id"), "Pitch ID")
    biz_id = _biz_id_from_req(req)
    delete_sales_pitch(pitch_id, biz_id)
    return 200, {"deleted": True, "id": pitch_id}


# ---------------------------------------------------------------------------
# Module 4: Lead Intelligence
# ---------------------------------------------------------------------------

@router.get("/api/leads")
def handle_list_leads(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    return 200, list_leads(
        biz_id,
        search=req.query_param("search"),
        category=req.query_param("category"),
        status=req.query_param("status"),
    )


@router.post("/api/leads")
def handle_create_lead(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 201, {"lead": create_lead(biz_id, body)}


@router.post("/api/leads/import-csv")
def handle_import_leads_csv(req: Request) -> tuple[int, dict[str, Any]]:
    fields, files = req.multipart()
    biz_id = _biz_id_from_req(req, fields)
    uploaded = files.get("file") or next(iter(files.values()), None)
    if not uploaded:
        raise ValidationError("Please attach a CSV file under form field 'file'.")
    result = import_leads_csv(biz_id, uploaded.data)
    return 200, result


@router.get("/api/leads/{id}")
def handle_get_lead(req: Request) -> tuple[int, dict[str, Any]]:
    lead_id = parse_positive_int(req.path_params.get("id"), "Lead ID")
    biz_id = _biz_id_from_req(req)
    return 200, {"lead": get_lead(lead_id, biz_id)}


@router.put("/api/leads/{id}")
def handle_update_lead(req: Request) -> tuple[int, dict[str, Any]]:
    lead_id = parse_positive_int(req.path_params.get("id"), "Lead ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"lead": update_lead(lead_id, biz_id, body)}


@router.delete("/api/leads/{id}")
def handle_delete_lead(req: Request) -> tuple[int, dict[str, Any]]:
    lead_id = parse_positive_int(req.path_params.get("id"), "Lead ID")
    biz_id = _biz_id_from_req(req)
    delete_lead(lead_id, biz_id)
    return 200, {"deleted": True, "id": lead_id}


@router.post("/api/leads/{id}/ai-followup")
def handle_lead_ai_followup(req: Request) -> tuple[int, dict[str, Any]]:
    lead_id = parse_positive_int(req.path_params.get("id"), "Lead ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"lead": generate_ai_followup(lead_id, biz_id)}


# ---------------------------------------------------------------------------
# Module 5: Marketing Intelligence & Predictive Analysis
# ---------------------------------------------------------------------------

@router.get("/api/analytics")
def handle_get_analytics(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    horizon_raw = req.query_param("horizon", "3")
    horizon = max(1, min(12, optional_int({"h": horizon_raw}, "h", 3, min_val=1)))
    return 200, get_analytics_summary(
        biz_id,
        start_date=req.query_param("start_date"),
        end_date=req.query_param("end_date"),
        channel=req.query_param("channel"),
        search=req.query_param("search"),
        forecast_horizon=horizon,
    )


@router.post("/api/analytics/records")
def handle_add_analytics_record(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 201, {"record": add_marketing_record(biz_id, body)}


@router.put("/api/analytics/records/{id}")
def handle_update_analytics_record(req: Request) -> tuple[int, dict[str, Any]]:
    record_id = parse_positive_int(req.path_params.get("id"), "Record ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"record": update_marketing_record(record_id, biz_id, body)}


@router.post("/api/analytics/import-csv")
def handle_import_analytics_csv(req: Request) -> tuple[int, dict[str, Any]]:
    fields, files = req.multipart()
    biz_id = _biz_id_from_req(req, fields)
    uploaded = files.get("file") or next(iter(files.values()), None)
    if not uploaded:
        raise ValidationError("Please attach a CSV file under form field 'file'.")
    return 200, import_marketing_csv(biz_id, uploaded.data)


@router.delete("/api/analytics/records/{id}")
def handle_delete_analytics_record(req: Request) -> tuple[int, dict[str, Any]]:
    record_id = parse_positive_int(req.path_params.get("id"), "Record ID")
    biz_id = _biz_id_from_req(req)
    delete_marketing_record(record_id, biz_id)
    return 200, {"deleted": True, "id": record_id}


@router.post("/api/analytics/explain")
def handle_explain_analytics(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, explain_analytics_with_ai(
        biz_id,
        start_date=optional_str(body, "start_date"),
        end_date=optional_str(body, "end_date"),
        channel=optional_str(body, "channel"),
    )


# ---------------------------------------------------------------------------
# Module 6: AI Knowledge Assistant (RAG)
# ---------------------------------------------------------------------------

@router.get("/api/rag/documents")
def handle_list_documents(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    return 200, {"documents": list_documents(biz_id)}


@router.post("/api/rag/documents")
def handle_upload_document(req: Request) -> tuple[int, dict[str, Any]]:
    fields, files = req.multipart()
    biz_id = _biz_id_from_req(req, fields)
    uploaded = files.get("file") or next(iter(files.values()), None)
    if not uploaded:
        raise ValidationError("Please attach a document (.txt, .md, .csv, .docx) under form field 'file'.")
    replace = str(fields.get("replace", "")).strip().lower() in ("1", "true", "yes")
    doc = ingest_document(
        biz_id,
        uploaded.filename,
        uploaded.data,
        embedding_model=fields.get("embedding_model"),
        replace=replace,
    )
    return 201, {"document": doc}


@router.get("/api/rag/documents/{id}/preview")
def handle_preview_document(req: Request) -> tuple[int, dict[str, Any]]:
    doc_id = parse_positive_int(req.path_params.get("id"), "Document ID")
    biz_id = _biz_id_from_req(req)
    return 200, {"document": get_document_preview(doc_id, biz_id)}


@router.post("/api/rag/documents/{id}/reindex")
def handle_reindex_document(req: Request) -> tuple[int, dict[str, Any]]:
    doc_id = parse_positive_int(req.path_params.get("id"), "Document ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"document": reindex_document(doc_id, biz_id, optional_str(body, "embedding_model") or None)}


@router.post("/api/rag/reindex-all")
def handle_reindex_all_documents(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, reindex_all_documents(biz_id, optional_str(body, "embedding_model") or None)


@router.delete("/api/rag/documents/{id}")
def handle_delete_document(req: Request) -> tuple[int, dict[str, Any]]:
    doc_id = parse_positive_int(req.path_params.get("id"), "Document ID")
    biz_id = _biz_id_from_req(req)
    delete_document(doc_id, biz_id)
    return 200, {"deleted": True, "id": doc_id}


@router.post("/api/rag/ask")
def handle_ask_rag(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    question = optional_str(body, "question", max_len=2000)
    top_k = max(1, min(10, optional_int(body, "top_k", 5, min_val=1)))
    history = body.get("history") if isinstance(body.get("history"), list) else None
    return 200, ask_knowledge_assistant(biz_id, question, top_k=top_k, history=history)


# ---------------------------------------------------------------------------
# Saved Reports
# ---------------------------------------------------------------------------

@router.get("/api/reports")
def handle_list_reports(req: Request) -> tuple[int, dict[str, Any]]:
    biz_id = _biz_id_from_req(req)
    return 200, {
        "reports": list_reports(
            biz_id,
            report_type=req.query_param("report_type"),
            search=req.query_param("search"),
            start_date=req.query_param("start_date"),
            end_date=req.query_param("end_date"),
        )
    }


@router.post("/api/reports")
def handle_create_report(req: Request) -> tuple[int, dict[str, Any]]:
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 201, {"report": create_report(biz_id, body)}


@router.put("/api/reports/{id}")
def handle_rename_report(req: Request) -> tuple[int, dict[str, Any]]:
    report_id = parse_positive_int(req.path_params.get("id"), "Report ID")
    body = req.json()
    biz_id = _biz_id_from_req(req, body)
    return 200, {"report": rename_report(report_id, biz_id, optional_str(body, "title", max_len=250))}


@router.delete("/api/reports/{id}")
def handle_delete_report(req: Request) -> tuple[int, dict[str, Any]]:
    report_id = parse_positive_int(req.path_params.get("id"), "Report ID")
    biz_id = _biz_id_from_req(req)
    delete_report(report_id, biz_id)
    return 200, {"deleted": True, "id": report_id}
