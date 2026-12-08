"""Module 4: Lead Intelligence — transparent rule-based scoring, CSV import, and AI follow-up."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from database.db import db_session, log_activity, utc_now_iso
from models.repository import get_business, get_preferences
from services.ai_service import generate_structured_json
from utils.errors import NotFoundError, ValidationError
from utils.validation import optional_str, require_non_empty_str, validate_email

ALLOWED_ENGAGEMENT = {"High", "Medium", "Low"}
ALLOWED_INTENT = {"High", "Medium", "Low"}
ALLOWED_STATUS = {"New", "Contacted", "Qualified", "Proposal Sent", "Negotiating", "Converted", "Lost"}


def compute_transparent_lead_score(lead: dict[str, Any], biz: dict[str, Any]) -> dict[str, Any]:
    """
    Transparent, deterministic rule-based lead scoring (0-100).
    Explicitly separates observed inputs from rule-based point allocations.
    """
    breakdown: list[dict[str, Any]] = []

    # 1. Purchase Intention (0 - 25 pts)
    intent_raw = (lead.get("purchase_intention") or "Medium").strip().lower()
    if intent_raw in ("high", "very high", "immediate", "urgent", "ready"):
        intent_pts = 25
        intent_reason = "Observed purchase intention is High."
    elif intent_raw in ("medium", "moderate", "evaluating", "considering"):
        intent_pts = 15
        intent_reason = "Observed purchase intention is Medium (evaluating)."
    else:
        intent_pts = 5
        intent_reason = "Observed purchase intention is Low or early-stage."
    breakdown.append(
        {
            "factor": "Purchase Intent",
            "observed_value": lead.get("purchase_intention") or "Not specified",
            "points": intent_pts,
            "max_points": 25,
            "reason": intent_reason,
        }
    )

    # 2. Budget Suitability (0 - 20 pts)
    budget_raw = (lead.get("budget_range") or "").strip().lower()
    if not budget_raw or budget_raw in ("unknown", "none", "tbd", "n/a"):
        budget_pts = 4
        budget_reason = "Budget range not yet confirmed."
    elif any(k in budget_raw for k in ("approved", "enterprise", "high", "flexible", "confirmed")) or any(
        ch.isdigit() for ch in budget_raw
    ):
        # Parse rough numeric budget if present
        digits = "".join(c for c in budget_raw if c.isdigit())
        if digits and int(digits) >= 5000:
            budget_pts = 20
            budget_reason = f"Declared budget ('{lead.get('budget_range')}') indicates strong purchasing capacity."
        elif digits and int(digits) >= 1000:
            budget_pts = 15
            budget_reason = f"Declared budget ('{lead.get('budget_range')}') indicates moderate suitability."
        elif "low" in budget_raw or "limited" in budget_raw or "tight" in budget_raw:
            budget_pts = 8
            budget_reason = f"Budget ('{lead.get('budget_range')}') appears constrained."
        else:
            budget_pts = 16
            budget_reason = f"Budget range specified ('{lead.get('budget_range')}')."
    elif any(k in budget_raw for k in ("low", "minimal", "limited", "small")):
        budget_pts = 7
        budget_reason = f"Budget ('{lead.get('budget_range')}') is marked low/limited."
    else:
        budget_pts = 12
        budget_reason = f"Budget range noted ('{lead.get('budget_range')}')."
    breakdown.append(
        {
            "factor": "Budget Suitability",
            "observed_value": lead.get("budget_range") or "Not specified",
            "points": budget_pts,
            "max_points": 20,
            "reason": budget_reason,
        }
    )

    # 3. Product Interest Alignment (0 - 15 pts)
    interest = (lead.get("product_interest") or "").strip()
    biz_product = (biz.get("product_name") or "").strip()
    generic_terms = {
        "serum", "cream", "cleanser", "moisturizer", "lotion", "oil", "gel", "toner",
        "mask", "kit", "combo", "product", "service", "platform", "software", "suite",
        "tool", "app", "solution", "system", "plan",
    }
    biz_specific_words = [
        w for w in biz_product.lower().split() if len(w) > 2 and w not in generic_terms
    ]
    interest_low = interest.lower()
    if not interest:
        interest_pts = 3
        interest_reason = "No specific product interest recorded."
    elif biz_product and (
        biz_product.lower() in interest_low
        or interest_low in biz_product.lower()
        or (biz_specific_words and all(w in interest_low for w in biz_specific_words))
    ):
        interest_pts = 15
        interest_reason = f"Product interest directly aligns with '{biz_product}'."
    elif len(interest) >= 8:
        interest_pts = 11
        interest_reason = (
            f"Recorded interest is '{interest}'"
            + (f" (distinct from primary business product '{biz_product}')." if biz_product else ".")
        )
    else:
        interest_pts = 7
        interest_reason = f"General product interest noted ('{interest}')."
    breakdown.append(
        {
            "factor": "Product Interest",
            "observed_value": interest or "Not specified",
            "points": interest_pts,
            "max_points": 15,
            "reason": interest_reason,
        }
    )

    # 4. Engagement Level (0 - 15 pts)
    eng_raw = (lead.get("engagement_level") or "Medium").strip().lower()
    if eng_raw in ("high", "very high", "active", "responsive"):
        eng_pts = 15
        eng_reason = "Observed engagement level is High."
    elif eng_raw in ("medium", "moderate"):
        eng_pts = 9
        eng_reason = "Observed engagement level is Medium."
    else:
        eng_pts = 3
        eng_reason = "Observed engagement level is Low."
    breakdown.append(
        {
            "factor": "Engagement Level",
            "observed_value": lead.get("engagement_level") or "Not specified",
            "points": eng_pts,
            "max_points": 15,
            "reason": eng_reason,
        }
    )

    # 5. Previous Interactions (0 - 15 pts)
    interactions = (lead.get("previous_interactions") or "").strip()
    if not interactions or interactions.lower() in ("none", "0", "no interactions"):
        inter_pts = 3
        inter_reason = "No prior sales interactions recorded yet."
    elif any(k in interactions.lower() for k in ("demo", "meeting", "call", "proposal", "trial", "replied")):
        inter_pts = 15
        inter_reason = "Substantive prior touchpoints (demo/call/trial/proposal) recorded."
    elif len(interactions) > 20:
        inter_pts = 11
        inter_reason = "Detailed interaction history logged."
    else:
        inter_pts = 8
        inter_reason = "Initial interaction history present."
    breakdown.append(
        {
            "factor": "Previous Interactions",
            "observed_value": interactions or "None recorded",
            "points": inter_pts,
            "max_points": 15,
            "reason": inter_reason,
        }
    )

    # 6. Customer Requirements Clarity (0 - 10 pts)
    reqs = (lead.get("customer_requirements") or "").strip()
    if not reqs:
        req_pts = 2
        req_reason = "Customer requirements not yet documented."
    elif len(reqs) >= 40:
        req_pts = 10
        req_reason = "Detailed, actionable customer requirements documented."
    else:
        req_pts = 6
        req_reason = "Brief customer requirements documented."
    breakdown.append(
        {
            "factor": "Customer Requirements",
            "observed_value": reqs or "Not specified",
            "points": req_pts,
            "max_points": 10,
            "reason": req_reason,
        }
    )

    total_score = sum(item["points"] for item in breakdown)
    if total_score >= 75:
        category = "Hot"
        next_action = (
            "Prioritize immediate outreach within 24 hours: schedule a tailored product demo or decision-maker proposal review."
        )
    elif total_score >= 45:
        category = "Warm"
        next_action = (
            "Nurture with targeted value proposition, clarify budget/timeline in a discovery call, and share relevant product proof points."
        )
    else:
        category = "Cold"
        next_action = (
            "Enroll in low-touch educational nurturing and gather missing qualification data (requirements, budget, timeline) before sales escalation."
        )

    return {
        "lead_score": total_score,
        "lead_category": category,
        "score_breakdown": breakdown,
        "suggested_next_action": next_action,
    }


def _normalize_level(val: str, allowed: set[str], field_label: str, default: str = "Medium", strict: bool = False) -> str:
    raw = (val or "").strip()
    if not raw:
        return default
    cleaned = raw.title()
    if cleaned in allowed:
        return cleaned
    if strict:
        raise ValidationError(f"{field_label} '{raw}' is invalid. Allowed values: {', '.join(sorted(allowed))}.")
    return default


def _normalize_status(val: str, default: str = "New", strict: bool = False) -> str:
    raw = (val or "").strip()
    if not raw:
        return default
    match_map = {s.lower(): s for s in ALLOWED_STATUS}
    canonical = match_map.get(raw.lower())
    if canonical:
        return canonical
    if strict:
        raise ValidationError(f"Follow-up status '{raw}' is invalid. Allowed values: {', '.join(sorted(ALLOWED_STATUS))}.")
    return default


def _format_lead_row(row: Any) -> dict[str, Any]:
    item = dict(row)
    item["score_breakdown"] = json.loads(item.pop("score_breakdown_json") or "[]")
    item["ai_followup"] = json.loads(item.pop("ai_followup_json") or "{}")
    return item


def _prepare_lead_fields(
    data: dict[str, Any],
    existing: dict[str, Any] | None = None,
    strict_enums: bool = False,
) -> dict[str, Any]:
    base = existing or {}
    customer_name = (
        require_non_empty_str(data, "customer_name", "Customer name", max_len=200)
        if ("customer_name" in data or not existing)
        else base["customer_name"]
    )
    email = validate_email(optional_str(data, "email", base.get("email", ""), max_len=200))
    return {
        "customer_name": customer_name,
        "email": email,
        "contact_info": optional_str(data, "contact_info", base.get("contact_info", ""), max_len=200),
        "company": optional_str(data, "company", base.get("company", ""), max_len=200),
        "industry": optional_str(data, "industry", base.get("industry", ""), max_len=200),
        "customer_requirements": optional_str(
            data, "customer_requirements", base.get("customer_requirements", ""), max_len=4000
        ),
        "product_interest": optional_str(
            data, "product_interest", base.get("product_interest", ""), max_len=500
        ),
        "budget_range": optional_str(data, "budget_range", base.get("budget_range", ""), max_len=200),
        "previous_interactions": optional_str(
            data, "previous_interactions", base.get("previous_interactions", ""), max_len=4000
        ),
        "engagement_level": _normalize_level(
            optional_str(data, "engagement_level", base.get("engagement_level", "Medium")),
            ALLOWED_ENGAGEMENT,
            "Engagement level",
            strict=strict_enums or ("engagement_level" in data and bool(str(data.get("engagement_level") or "").strip())),
        ),
        "lead_source": optional_str(data, "lead_source", base.get("lead_source", ""), max_len=200),
        "purchase_intention": _normalize_level(
            optional_str(data, "purchase_intention", base.get("purchase_intention", "Medium")),
            ALLOWED_INTENT,
            "Purchase intention",
            strict=strict_enums or ("purchase_intention" in data and bool(str(data.get("purchase_intention") or "").strip())),
        ),
        "follow_up_status": _normalize_status(
            optional_str(data, "follow_up_status", base.get("follow_up_status", "New"), max_len=100),
            strict=strict_enums or ("follow_up_status" in data and bool(str(data.get("follow_up_status") or "").strip())),
        ),
    }


def create_lead(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    biz = get_business(business_id)
    fields = _prepare_lead_fields(data)
    scoring = compute_transparent_lead_score(fields, biz)
    now = utc_now_iso()

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO leads (
                business_id, customer_name, email, contact_info, company, industry,
                customer_requirements, product_interest, budget_range, previous_interactions,
                engagement_level, lead_source, purchase_intention, follow_up_status,
                lead_score, lead_category, score_breakdown_json, suggested_next_action,
                ai_followup_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?, ?)
            """,
            (
                business_id,
                fields["customer_name"],
                fields["email"],
                fields["contact_info"],
                fields["company"],
                fields["industry"],
                fields["customer_requirements"],
                fields["product_interest"],
                fields["budget_range"],
                fields["previous_interactions"],
                fields["engagement_level"],
                fields["lead_source"],
                fields["purchase_intention"],
                fields["follow_up_status"],
                scoring["lead_score"],
                scoring["lead_category"],
                json.dumps(scoring["score_breakdown"], ensure_ascii=False),
                scoring["suggested_next_action"],
                now,
                now,
            ),
        )
        lead_id = cur.lastrowid
        log_activity(
            conn,
            business_id,
            "leads",
            "lead_created",
            f"Added lead '{fields['customer_name']}' — scored {scoring['lead_score']}/100 ({scoring['lead_category']}).",
        )
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return _format_lead_row(row)


def list_leads(
    business_id: int,
    search: str = "",
    category: str = "",
    status: str = "",
) -> dict[str, Any]:
    get_business(business_id)
    clauses = ["business_id = ?"]
    params: list[Any] = [business_id]

    if category and category.lower() != "all":
        clauses.append("LOWER(lead_category) = ?")
        params.append(category.strip().lower())
    if status and status.lower() != "all":
        clauses.append("LOWER(follow_up_status) = ?")
        params.append(status.strip().lower())
    if search.strip():
        q = f"%{search.strip().lower()}%"
        clauses.append(
            "(LOWER(customer_name) LIKE ? OR LOWER(email) LIKE ? OR LOWER(company) LIKE ? "
            "OR LOWER(industry) LIKE ? OR LOWER(product_interest) LIKE ?)"
        )
        params.extend([q, q, q, q, q])

    where_sql = " AND ".join(clauses)
    with db_session() as conn:
        rows = conn.execute(
            f"SELECT * FROM leads WHERE {where_sql} ORDER BY lead_score DESC, updated_at DESC",
            params,
        ).fetchall()
        all_counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN lead_category = 'Hot' THEN 1 ELSE 0 END) AS hot,
                SUM(CASE WHEN lead_category = 'Warm' THEN 1 ELSE 0 END) AS warm,
                SUM(CASE WHEN lead_category = 'Cold' THEN 1 ELSE 0 END) AS cold,
                COALESCE(AVG(lead_score), 0) AS avg_score
            FROM leads WHERE business_id = ?
            """,
            (business_id,),
        ).fetchone()
        return {
            "leads": [_format_lead_row(r) for r in rows],
            "summary": {
                "total": int(all_counts["total"] or 0),
                "hot": int(all_counts["hot"] or 0),
                "warm": int(all_counts["warm"] or 0),
                "cold": int(all_counts["cold"] or 0),
                "average_score": round(float(all_counts["avg_score"] or 0), 1),
            },
        }


def get_lead(lead_id: int, business_id: int | None = None) -> dict[str, Any]:
    with db_session() as conn:
        if business_id is not None:
            row = conn.execute(
                "SELECT * FROM leads WHERE id = ? AND business_id = ?",
                (lead_id, business_id),
            ).fetchone()
        else:
            row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        if not row:
            raise NotFoundError(f"Lead #{lead_id} not found.")
        return _format_lead_row(row)


def update_lead(lead_id: int, business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    biz = get_business(business_id)
    existing = get_lead(lead_id, business_id)
    fields = _prepare_lead_fields(data, existing=existing)
    scoring = compute_transparent_lead_score(fields, biz)
    now = utc_now_iso()

    with db_session() as conn:
        conn.execute(
            """
            UPDATE leads
            SET customer_name = ?, email = ?, contact_info = ?, company = ?, industry = ?,
                customer_requirements = ?, product_interest = ?, budget_range = ?,
                previous_interactions = ?, engagement_level = ?, lead_source = ?,
                purchase_intention = ?, follow_up_status = ?,
                lead_score = ?, lead_category = ?, score_breakdown_json = ?,
                suggested_next_action = ?, updated_at = ?
            WHERE id = ? AND business_id = ?
            """,
            (
                fields["customer_name"],
                fields["email"],
                fields["contact_info"],
                fields["company"],
                fields["industry"],
                fields["customer_requirements"],
                fields["product_interest"],
                fields["budget_range"],
                fields["previous_interactions"],
                fields["engagement_level"],
                fields["lead_source"],
                fields["purchase_intention"],
                fields["follow_up_status"],
                scoring["lead_score"],
                scoring["lead_category"],
                json.dumps(scoring["score_breakdown"], ensure_ascii=False),
                scoring["suggested_next_action"],
                now,
                lead_id,
                business_id,
            ),
        )
        log_activity(
            conn,
            business_id,
            "leads",
            "lead_updated",
            f"Updated lead '{fields['customer_name']}' — score {scoring['lead_score']}/100 ({scoring['lead_category']}).",
        )
        row = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
        return _format_lead_row(row)


def delete_lead(lead_id: int, business_id: int) -> None:
    get_lead(lead_id, business_id)
    with db_session() as conn:
        conn.execute("DELETE FROM leads WHERE id = ? AND business_id = ?", (lead_id, business_id))


def import_leads_csv(business_id: int, csv_bytes: bytes) -> dict[str, Any]:
    """Parse and import leads from a CSV upload, scoring each row transparently."""
    biz = get_business(business_id)
    try:
        text = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("CSV file has no header row.")

    alias_map = {
        "name": "customer_name",
        "customer": "customer_name",
        "customer_name": "customer_name",
        "email": "email",
        "phone": "contact_info",
        "contact": "contact_info",
        "contact_info": "contact_info",
        "contact_information": "contact_info",
        "company": "company",
        "organization": "company",
        "industry": "industry",
        "requirements": "customer_requirements",
        "customer_requirements": "customer_requirements",
        "product_interest": "product_interest",
        "interest": "product_interest",
        "budget": "budget_range",
        "budget_range": "budget_range",
        "previous_interactions": "previous_interactions",
        "interactions": "previous_interactions",
        "engagement": "engagement_level",
        "engagement_level": "engagement_level",
        "source": "lead_source",
        "lead_source": "lead_source",
        "purchase_intention": "purchase_intention",
        "purchase_intent": "purchase_intention",
        "intent": "purchase_intention",
        "follow_up_status": "follow_up_status",
        "status": "follow_up_status",
    }

    mapped_headers = {
        alias_map.get(h.strip().lower().replace(" ", "_"))
        for h in reader.fieldnames
        if h
    }
    if "customer_name" not in mapped_headers:
        raise ValidationError(
            "CSV must include a 'customer_name' (or 'name' / 'customer') column. "
            f"Found columns: {', '.join(h for h in reader.fieldnames if h)}"
        )

    imported = 0
    duplicates_skipped = 0
    blank_rows_skipped = 0
    errors: list[dict[str, Any]] = []
    now = utc_now_iso()

    with db_session() as conn:
        existing_rows = conn.execute(
            "SELECT LOWER(email) AS email, LOWER(customer_name) AS cname, LOWER(company) AS comp FROM leads WHERE business_id = ?",
            (business_id,),
        ).fetchall()
        seen_emails = {r["email"] for r in existing_rows if r["email"]}
        seen_name_company = {(r["cname"], r["comp"]) for r in existing_rows}

        for idx, raw_row in enumerate(reader, start=2):
            if all(not str(v or "").strip() for v in raw_row.values()):
                blank_rows_skipped += 1
                continue

            normalized: dict[str, Any] = {}
            raw_score = None
            for k, v in raw_row.items():
                if k is None:
                    continue
                norm_k = k.strip().lower().replace(" ", "_")
                if norm_k in ("lead_score", "score") and v is not None and str(v).strip():
                    raw_score = str(v).strip()
                    continue
                canonical = alias_map.get(norm_k)
                if canonical and v is not None:
                    normalized[canonical] = str(v).strip()

            try:
                if raw_score is not None:
                    try:
                        parsed_score = float(raw_score)
                    except ValueError as exc:
                        raise ValidationError(f"Invalid lead_score '{raw_score}': must be a number between 0 and 100.") from exc
                    if parsed_score < 0 or parsed_score > 100:
                        raise ValidationError(f"Invalid lead_score '{raw_score}': must be between 0 and 100.")
                fields = _prepare_lead_fields(normalized, strict_enums=True)
            except ValidationError as exc:
                errors.append({"row": idx, "error": exc.message})
                continue

            email_key = fields["email"].lower()
            nc_key = (fields["customer_name"].lower(), fields["company"].lower())
            if (email_key and email_key in seen_emails) or (not email_key and nc_key in seen_name_company):
                duplicates_skipped += 1
                errors.append(
                    {"row": idx, "error": f"Duplicate lead skipped ('{fields['customer_name']}')."}
                )
                continue

            scoring = compute_transparent_lead_score(fields, biz)
            conn.execute(
                """
                INSERT INTO leads (
                    business_id, customer_name, email, contact_info, company, industry,
                    customer_requirements, product_interest, budget_range, previous_interactions,
                    engagement_level, lead_source, purchase_intention, follow_up_status,
                    lead_score, lead_category, score_breakdown_json, suggested_next_action,
                    ai_followup_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '{}', ?, ?)
                """,
                (
                    business_id,
                    fields["customer_name"],
                    fields["email"],
                    fields["contact_info"],
                    fields["company"],
                    fields["industry"],
                    fields["customer_requirements"],
                    fields["product_interest"],
                    fields["budget_range"],
                    fields["previous_interactions"],
                    fields["engagement_level"],
                    fields["lead_source"],
                    fields["purchase_intention"],
                    fields["follow_up_status"],
                    scoring["lead_score"],
                    scoring["lead_category"],
                    json.dumps(scoring["score_breakdown"], ensure_ascii=False),
                    scoring["suggested_next_action"],
                    now,
                    now,
                ),
            )
            if email_key:
                seen_emails.add(email_key)
            seen_name_company.add(nc_key)
            imported += 1

        if imported > 0:
            log_activity(
                conn,
                business_id,
                "leads",
                "leads_csv_imported",
                f"Imported {imported} leads via CSV ({duplicates_skipped} duplicates, {len(errors) - duplicates_skipped} invalid rows skipped).",
            )

    if imported == 0 and errors and duplicates_skipped == 0:
        raise ValidationError(
            f"No valid leads imported. First error (row {errors[0]['row']}): {errors[0]['error']}"
        )

    return {
        "imported_count": imported,
        "duplicates_skipped": duplicates_skipped,
        "skipped_count": len(errors),
        "errors": errors[:25],
    }


def generate_ai_followup(lead_id: int, business_id: int) -> dict[str, Any]:
    """
    Generate personalized follow-up suggestions via Groq.
    Explicitly separates observed data and rule-based score from AI recommendations.
    """
    import re

    biz = get_business(business_id)
    lead = get_lead(lead_id, business_id)
    prefs = get_preferences()
    currency = (prefs.get("currency") or "INR").upper()
    symbol = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(currency, "₹")

    # Detect actual missing/incomplete fields deterministically before calling Groq
    observed_gaps: list[str] = []
    if not (lead.get("contact_info") or "").strip():
        observed_gaps.append("Phone / direct contact number is missing.")
    if not (lead.get("email") or "").strip():
        observed_gaps.append("Email address is missing.")
    if not (lead.get("budget_range") or "").strip() or (lead.get("budget_range") or "").strip().lower() in ("unknown", "none", "tbd", "n/a"):
        observed_gaps.append("Confirmed budget range is missing.")
    if not (lead.get("customer_requirements") or "").strip():
        observed_gaps.append("Detailed customer requirements are not yet documented.")
    if not (lead.get("lead_source") or "").strip():
        observed_gaps.append("Lead acquisition source is unrecorded.")
    if not (lead.get("previous_interactions") or "").strip():
        observed_gaps.append("Prior sales interaction history is not recorded.")
    if lead.get("product_interest") and biz.get("product_name") and lead["product_interest"].strip().lower() != biz["product_name"].strip().lower():
        observed_gaps.append(
            f"Lead requested '{lead['product_interest']}', whereas active business primary product is '{biz['product_name']}' — verify catalog fit before pitching."
        )

    observed_summary = {
        "customer_name": lead["customer_name"],
        "email": lead["email"] or "Missing",
        "contact_info": lead["contact_info"] or "Missing",
        "company": lead["company"] or "Not specified",
        "industry": lead["industry"] or "Not specified",
        "product_interest": lead["product_interest"] or "Not specified",
        "customer_requirements": lead["customer_requirements"] or "Not specified",
        "budget_range": lead["budget_range"] or "Not specified",
        "previous_interactions": lead["previous_interactions"] or "None recorded",
        "engagement_level": lead["engagement_level"],
        "lead_source": lead["lead_source"] or "Not specified",
        "purchase_intention": lead["purchase_intention"],
        "follow_up_status": lead["follow_up_status"],
    }

    system_prompt = (
        "You are MarketMind, an honest B2B/B2C sales intelligence assistant. "
        "Based strictly on the observed lead data, verified business profile, and deterministic rule-based score provided, "
        "suggest personalized follow-up steps.\n"
        "STRICT GROUNDING & ANTI-HALLUCINATION RULES:\n"
        "- Quote exact CRM field values accurately: NEVER call 'Medium' engagement 'strong' or 'High'; NEVER confuse the lead's requested product_interest with a different product name.\n"
        "- ONLY use verified product details from the Business Context. NEVER invent product prices (e.g., ₹850, ₹950), bundle discounts, free samples, extra ingredients, certifications, emails, phone numbers, URLs, or attachments.\n"
        "- NEVER propose offers or bundles exceeding the lead's recorded budget without explicitly noting the budget mismatch and marking it '[Proposed Offer – Requires Approval]'.\n"
        "- Allowed CRM follow-up statuses are ONLY: New, Contacted, Qualified, Proposal Sent, Negotiating, Converted, Lost. NEVER recommend invalid statuses like 'Opportunity'.\n"
        "- Respect workspace currency (" + f"{currency} {symbol}" + ") and do NOT leave raw template braces like `{{first_name}}`.\n"
        "- Use 'Observed Missing / Gap Fields' directly when populating 'qualification_gaps'. Distinguish missing fields from complete fields.\n"
        "Return ONLY a JSON object with keys: "
        "'quality_assessment', 'qualification_gaps', 'recommended_followup_email', 'recommended_whatsapp_message', 'next_steps'."
    )

    user_prompt = (
        f"Verified Business Profile: {biz['name']} | Primary Product: {biz['product_name'] or 'N/A'}\n"
        f"Verified Product Description: {biz.get('product_description') or 'Not specified'}\n"
        f"Verified Features: {biz.get('product_features') or 'Not specified'}\n"
        f"Workspace Currency: {currency} ({symbol})\n"
        f"Observed Lead Record:\n{json.dumps(observed_summary, ensure_ascii=False, indent=2)}\n\n"
        f"Observed Missing / Gap Fields:\n{json.dumps(observed_gaps, ensure_ascii=False, indent=2)}\n\n"
        f"Rule-Based Score: {lead['lead_score']}/100 ({lead['lead_category']})\n"
        f"Score Breakdown:\n{json.dumps(lead['score_breakdown'], ensure_ascii=False, indent=2)}"
    )

    ai_raw, model_used = generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        required_keys=[
            "quality_assessment",
            "qualification_gaps",
            "recommended_followup_email",
            "recommended_whatsapp_message",
            "next_steps",
        ],
        model=prefs.get("groq_model"),
        temperature=0.25,
        max_tokens=1600,
    )

    # Ensure real observed qualification gaps are never hidden behind "None"
    raw_gaps = ai_raw.get("qualification_gaps")
    if isinstance(raw_gaps, list):
        clean_gaps = [str(g).strip() for g in raw_gaps if str(g).strip() and str(g).strip().lower() not in ("none", "n/a")]
    elif isinstance(raw_gaps, str) and raw_gaps.strip() and not raw_gaps.strip().lower().startswith("none"):
        clean_gaps = [raw_gaps.strip()]
    else:
        clean_gaps = []

    for g in observed_gaps:
        if not any(g.split()[0].lower() in existing.lower() for existing in clean_gaps):
            clean_gaps.append(g)
    if not clean_gaps:
        clean_gaps = ["No critical CRM fields missing; confirm decision timeline during outreach."]

    def _clean_lead_text(val: Any) -> Any:
        if isinstance(val, str):
            val = re.sub(r"\{\{\s*(?:first_name|customer_name|name)\s*\}\}", lead["customer_name"], val, flags=re.IGNORECASE)
            val = re.sub(r"\bOpportunity\b", "Qualified", val)
            return val.strip()
        if isinstance(val, list):
            return [_clean_lead_text(x) for x in val]
        return val

    ai_payload = {
        "model_used": model_used,
        "generated_at": utc_now_iso(),
        "disclaimer": "AI-generated recommendation based solely on observed CRM fields and rule-based scoring; conversion is not guaranteed.",
        "quality_assessment": _clean_lead_text(ai_raw.get("quality_assessment", "")),
        "qualification_gaps": clean_gaps,
        "recommended_followup_email": _clean_lead_text(ai_raw.get("recommended_followup_email", "")),
        "recommended_whatsapp_message": _clean_lead_text(ai_raw.get("recommended_whatsapp_message", "")),
        "next_steps": _clean_lead_text(ai_raw.get("next_steps", [])),
    }

    with db_session() as conn:
        conn.execute(
            "UPDATE leads SET ai_followup_json = ?, updated_at = ? WHERE id = ? AND business_id = ?",
            (json.dumps(ai_payload, ensure_ascii=False), utc_now_iso(), lead_id, business_id),
        )
        log_activity(
            conn,
            business_id,
            "leads",
            "lead_ai_followup",
            f"Generated AI follow-up recommendation for lead '{lead['customer_name']}'.",
            is_ai_recommendation=True,
        )

    return get_lead(lead_id, business_id)
