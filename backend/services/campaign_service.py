"""Module 2: AI Marketing Campaign Generator service."""

from __future__ import annotations

import json
from typing import Any

from database.db import db_session, log_activity, utc_now_iso
from models.repository import get_business, get_preferences
from services.ai_service import generate_structured_json
from utils.errors import NotFoundError, ValidationError
from utils.validation import optional_float, optional_str, require_non_empty_str

CAMPAIGN_SECTIONS = [
    "campaign_name",
    "campaign_concept",
    "campaign_objective",
    "target_audience_recommendations",
    "customer_pain_points",
    "unique_selling_proposition",
    "marketing_strategy",
    "campaign_messaging",
    "advertising_headlines",
    "social_media_captions",
    "promotional_content",
    "call_to_action_suggestions",
    "content_calendar",
    "budget_allocation_suggestions",
    "campaign_success_metrics",
]

SECTION_LABELS = {
    "campaign_name": "Campaign Name",
    "campaign_concept": "Campaign Concept",
    "campaign_objective": "Campaign Objective",
    "target_audience_recommendations": "Target Audience Recommendations",
    "customer_pain_points": "Customer Pain Points",
    "unique_selling_proposition": "Unique Selling Proposition",
    "marketing_strategy": "Marketing Strategy",
    "campaign_messaging": "Campaign Messaging",
    "advertising_headlines": "Advertising Headlines",
    "social_media_captions": "Social Media Captions",
    "promotional_content": "Promotional Content",
    "call_to_action_suggestions": "Call-to-Action Suggestions",
    "content_calendar": "Content Calendar",
    "budget_allocation_suggestions": "Budget Allocation Suggestions",
    "campaign_success_metrics": "Campaign Success Metrics",
}


CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}


def _normalize_campaign_input(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    biz = get_business(business_id)
    prefs = get_preferences()
    use_profile = bool(data.get("use_business_profile", True))

    business_name = optional_str(data, "business_name") or (biz["name"] if use_profile else "")
    product_name = optional_str(data, "product_name") or (biz["product_name"] if use_profile else "")
    product_description = optional_str(data, "product_description") or (
        biz["product_description"] if use_profile else ""
    )
    product_features = optional_str(data, "product_features") or (
        biz["product_features"] if use_profile else ""
    )
    target_audience = optional_str(data, "target_audience") or (
        biz["target_audience"] if use_profile else ""
    )

    if not business_name:
        raise ValidationError("Business name is required.")
    if not product_name:
        raise ValidationError("Product or service name is required.")
    if not product_description:
        raise ValidationError("Product description is required.")

    currency = (optional_str(data, "currency") or prefs.get("currency") or "INR").upper()
    if currency not in CURRENCY_SYMBOLS:
        currency = "INR"

    return {
        "business_name": business_name,
        "product_name": product_name,
        "product_description": product_description,
        "product_features": product_features or "Not specified",
        "target_audience": target_audience or "General B2B/B2C prospects",
        "customer_demographics": optional_str(data, "customer_demographics") or "All relevant segments",
        "marketing_objective": require_non_empty_str(
            data, "marketing_objective", "Marketing objective", max_len=1000
        ),
        "budget": optional_float(data, "budget", default=0.0, min_val=0.0),
        "currency": currency,
        "duration": optional_str(data, "duration", default="4 weeks", max_len=200) or "4 weeks",
        "platform": optional_str(data, "platform", default="Instagram", max_len=200) or "Instagram",
        "tone": optional_str(data, "tone", default=biz.get("brand_tone") or "Professional", max_len=100)
        or "Professional",
        "additional_instructions": optional_str(data, "additional_instructions", max_len=2000),
    }


def _build_campaign_prompt(payload: dict[str, Any]) -> tuple[str, str]:
    currency = payload.get("currency", "INR")
    symbol = CURRENCY_SYMBOLS.get(currency, "₹")
    system_prompt = (
        "You are MarketMind, a senior B2B/B2C marketing strategist. "
        "Generate an actionable, non-generic marketing campaign plan strictly grounded in the verified product and business constraints provided below.\n"
        "STRICT GROUNDING & ANTI-HALLUCINATION RULES:\n"
        "- ONLY use verified product details, ingredients, features, and business facts from the input. NEVER invent ingredients, concentrations, certifications, clinical results, 'in seconds' promises, or 'salon-standard' claims.\n"
        "- NEVER invent unverified pricing, discount percentages, 'Buy 2 Get 1', 'free minis', or giveaway promises. If proposing a promotional mechanic, explicitly prefix it with '[Proposed Offer – Requires Approval]' without fabricating discount numbers.\n"
        "- NEVER invent historical sales metrics. Any reach, engagement, or KPI targets in 'campaign_success_metrics' MUST be labeled '[Proposed Target]' with brief basis/assumptions.\n"
        "- Use current Instagram terminology ('link sticker' in Stories, NOT outdated 'swipe-up'; 'UGC', NOT 'UGU').\n"
        "Return ONLY a valid JSON object containing all 15 required keys:\n"
        + ", ".join(CAMPAIGN_SECTIONS)
        + ".\n"
        "Formatting guidance:\n"
        "- Strings should be crisp, scannable, and practical (use bullet points with '-' or numbered items inside strings where helpful).\n"
        "- 'advertising_headlines', 'social_media_captions', 'call_to_action_suggestions', and 'campaign_success_metrics' may be arrays of concise strings or formatted multi-line strings.\n"
        "- 'content_calendar' should organize deliverables across the requested campaign duration.\n"
        f"- 'budget_allocation_suggestions' must align realistically with the stated budget, express all monetary amounts in {currency} ({symbol}) (or recommend percentage splits if budget is 0), and state allocation assumptions clearly."
    )

    user_prompt = (
        f"Business Name: {payload['business_name']}\n"
        f"Product / Service: {payload['product_name']}\n"
        f"Product Description: {payload['product_description']}\n"
        f"Key Features: {payload['product_features']}\n"
        f"Target Audience: {payload['target_audience']}\n"
        f"Customer Demographics: {payload['customer_demographics']}\n"
        f"Marketing Objective: {payload['marketing_objective']}\n"
        f"Campaign Budget: {symbol}{payload['budget']} ({currency})\n"
        f"Campaign Duration: {payload['duration']}\n"
        f"Preferred Platform(s): {payload['platform']}\n"
        f"Campaign Tone: {payload['tone']}\n"
        f"Additional Instructions: {payload['additional_instructions'] or 'None'}"
    )
    return system_prompt, user_prompt


def _sanitize_campaign_value(val: Any) -> Any:
    """Fix common generative terminology slips recursively without altering meaning."""
    import re

    if isinstance(val, str):
        cleaned = re.sub(r"\bUGU\b", "UGC", val)
        cleaned = re.sub(r"\bswipe[\s-]+ups?\b", "link sticker", cleaned, flags=re.IGNORECASE)
        return cleaned.strip()
    if isinstance(val, list):
        return [_sanitize_campaign_value(item) for item in val]
    if isinstance(val, dict):
        return {k: _sanitize_campaign_value(v) for k, v in val.items()}
    return val


def _format_sections(raw: dict[str, Any]) -> dict[str, Any]:
    normalized: dict[str, Any] = {}
    for key in CAMPAIGN_SECTIONS:
        val = raw.get(key, "")
        if isinstance(val, (list, dict)):
            normalized[key] = _sanitize_campaign_value(val)
        else:
            normalized[key] = _sanitize_campaign_value(str(val).strip())
    return normalized


def generate_campaign(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Generate a full 15-section marketing campaign via Groq and persist v1 in SQLite."""
    payload = _normalize_campaign_input(business_id, data)
    prefs = get_preferences()
    model_pref = optional_str(data, "model") or prefs.get("groq_model")

    system_prompt, user_prompt = _build_campaign_prompt(payload)
    ai_raw, model_used = generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        required_keys=CAMPAIGN_SECTIONS,
        model=model_pref,
        temperature=0.45,
        max_tokens=3600,
    )
    sections = _format_sections(ai_raw)
    title = str(sections.get("campaign_name") or f"{payload['product_name']} Campaign")[:240]

    now = utc_now_iso()
    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO campaigns (
                business_id, title, product_name, platform, objective, budget, duration, tone,
                status, current_version_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Active', NULL, ?, ?)
            """,
            (
                business_id,
                title,
                payload["product_name"],
                payload["platform"],
                payload["marketing_objective"],
                payload["budget"],
                payload["duration"],
                payload["tone"],
                now,
                now,
            ),
        )
        campaign_id = cur.lastrowid
        v_cur = conn.execute(
            """
            INSERT INTO campaign_versions (
                campaign_id, version_number, input_payload_json, output_sections_json,
                model_used, notes, created_at
            ) VALUES (?, 1, ?, ?, ?, 'Initial AI generation', ?)
            """,
            (
                campaign_id,
                json.dumps(payload, ensure_ascii=False),
                json.dumps(sections, ensure_ascii=False),
                model_used,
                now,
            ),
        )
        version_id = v_cur.lastrowid
        conn.execute(
            "UPDATE campaigns SET current_version_id = ? WHERE id = ?",
            (version_id, campaign_id),
        )
        log_activity(
            conn,
            business_id,
            "campaigns",
            "campaign_generated",
            f"Generated marketing campaign '{title}' for {payload['platform']} using {model_used}.",
            is_ai_recommendation=True,
        )

    return get_campaign(campaign_id, business_id)


def list_campaigns(business_id: int) -> list[dict[str, Any]]:
    get_business(business_id)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT c.*, cv.version_number AS current_version_number, cv.model_used
            FROM campaigns c
            LEFT JOIN campaign_versions cv ON cv.id = c.current_version_id
            WHERE c.business_id = ?
            ORDER BY c.updated_at DESC, c.id DESC
            """,
            (business_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def get_campaign(campaign_id: int, business_id: int | None = None) -> dict[str, Any]:
    with db_session() as conn:
        if business_id is not None:
            row = conn.execute(
                "SELECT * FROM campaigns WHERE id = ? AND business_id = ?",
                (campaign_id, business_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM campaigns WHERE id = ?", (campaign_id,)
            ).fetchone()
        if not row:
            raise NotFoundError(f"Campaign #{campaign_id} not found.")
        campaign = dict(row)

        versions_rows = conn.execute(
            """
            SELECT * FROM campaign_versions
            WHERE campaign_id = ?
            ORDER BY version_number DESC
            """,
            (campaign_id,),
        ).fetchall()
        versions = []
        for vr in versions_rows:
            v = dict(vr)
            v["input_payload"] = json.loads(v.pop("input_payload_json"))
            v["sections"] = json.loads(v.pop("output_sections_json"))
            versions.append(v)

        campaign["versions"] = versions
        campaign["current_version"] = next(
            (v for v in versions if v["id"] == campaign["current_version_id"]),
            versions[0] if versions else None,
        )
        return campaign


def save_campaign_edits(
    campaign_id: int,
    business_id: int,
    sections: dict[str, Any],
    notes: str = "Edited campaign content",
    create_new_version: bool = True,
) -> dict[str, Any]:
    """Persist user edits either as a new version (default for history/compare) or in-place."""
    if not isinstance(sections, dict):
        raise ValidationError("sections must be a JSON object.")
    campaign = get_campaign(campaign_id, business_id)
    current = campaign.get("current_version")
    if not current:
        raise NotFoundError("No version exists for this campaign.")

    merged = dict(current["sections"])
    for key in CAMPAIGN_SECTIONS:
        if key in sections:
            merged[key] = sections[key]

    new_title = str(merged.get("campaign_name") or campaign["title"]).strip()[:240]
    now = utc_now_iso()

    with db_session() as conn:
        if create_new_version:
            max_ver = conn.execute(
                "SELECT COALESCE(MAX(version_number), 0) AS mv FROM campaign_versions WHERE campaign_id = ?",
                (campaign_id,),
            ).fetchone()["mv"]
            cur = conn.execute(
                """
                INSERT INTO campaign_versions (
                    campaign_id, version_number, input_payload_json, output_sections_json,
                    model_used, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    campaign_id,
                    int(max_ver) + 1,
                    json.dumps(current["input_payload"], ensure_ascii=False),
                    json.dumps(merged, ensure_ascii=False),
                    current.get("model_used", ""),
                    notes[:300],
                    now,
                ),
            )
            new_vid = cur.lastrowid
            conn.execute(
                """
                UPDATE campaigns
                SET title = ?, current_version_id = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_title, new_vid, now, campaign_id),
            )
        else:
            conn.execute(
                "UPDATE campaign_versions SET output_sections_json = ?, notes = ? WHERE id = ?",
                (json.dumps(merged, ensure_ascii=False), notes[:300], current["id"]),
            )
            conn.execute(
                "UPDATE campaigns SET title = ?, updated_at = ? WHERE id = ?",
                (new_title, now, campaign_id),
            )
        log_activity(
            conn,
            business_id,
            "campaigns",
            "campaign_edited",
            f"Saved edits to campaign '{new_title}'.",
        )

    return get_campaign(campaign_id, business_id)


def regenerate_campaign_section(
    campaign_id: int,
    business_id: int,
    section_key: str,
    instructions: str = "",
) -> dict[str, Any]:
    """Regenerate a single section of a campaign using Groq and save as a new version."""
    if section_key not in CAMPAIGN_SECTIONS:
        raise ValidationError(f"Unknown campaign section '{section_key}'.")

    campaign = get_campaign(campaign_id, business_id)
    current = campaign.get("current_version")
    if not current:
        raise NotFoundError("No campaign version found to regenerate.")

    prefs = get_preferences()
    currency = (prefs.get("currency") or "INR").upper()
    symbol = CURRENCY_SYMBOLS.get(currency, "₹")
    input_payload = current["input_payload"]
    label = SECTION_LABELS[section_key]

    system_prompt = (
        "You are MarketMind, a senior marketing strategist. "
        f"Regenerate ONLY the '{section_key}' ({label}) section for this campaign. "
        f"Keep it strictly grounded in the verified product details, platform, budget ({currency} {symbol}), and tone. "
        "NEVER invent unverified ingredients, clinical claims, discounts, giveaways, fake historical metrics, or outdated 'swipe-up' / 'UGU' wording. "
        "Label any unapproved offer or target estimate clearly as '[Proposed Offer – Requires Approval]' or '[Proposed Target]'. "
        f'Return ONLY a JSON object with a single key "{section_key}".'
    )
    user_prompt = (
        f"Campaign Context:\n{json.dumps(input_payload, ensure_ascii=False, indent=2)}\n\n"
        f"Previous value of '{section_key}':\n{json.dumps(current['sections'].get(section_key, ''), ensure_ascii=False)}\n\n"
        f"Refinement Instructions: {instructions or 'Provide a sharper, higher-converting alternative.'}"
    )

    ai_raw, model_used = generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        required_keys=[section_key],
        model=prefs.get("groq_model"),
        temperature=0.55,
        max_tokens=1400,
    )

    updated_sections = dict(current["sections"])
    updated_sections[section_key] = _sanitize_campaign_value(ai_raw[section_key])

    now = utc_now_iso()
    with db_session() as conn:
        max_ver = conn.execute(
            "SELECT COALESCE(MAX(version_number), 0) AS mv FROM campaign_versions WHERE campaign_id = ?",
            (campaign_id,),
        ).fetchone()["mv"]
        cur = conn.execute(
            """
            INSERT INTO campaign_versions (
                campaign_id, version_number, input_payload_json, output_sections_json,
                model_used, notes, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                campaign_id,
                int(max_ver) + 1,
                json.dumps(input_payload, ensure_ascii=False),
                json.dumps(updated_sections, ensure_ascii=False),
                model_used,
                f"Regenerated section: {label}",
                now,
            ),
        )
        new_vid = cur.lastrowid
        new_title = str(updated_sections.get("campaign_name") or campaign["title"]).strip()[:240]
        conn.execute(
            "UPDATE campaigns SET title = ?, current_version_id = ?, updated_at = ? WHERE id = ?",
            (new_title, new_vid, now, campaign_id),
        )
        log_activity(
            conn,
            business_id,
            "campaigns",
            "section_regenerated",
            f"Regenerated '{label}' for campaign '{new_title}'.",
            is_ai_recommendation=True,
        )

    return get_campaign(campaign_id, business_id)


def compare_campaign_versions(
    campaign_id: int, business_id: int, version_a_id: int, version_b_id: int
) -> dict[str, Any]:
    """Compare two saved versions of the same campaign section by section."""
    campaign = get_campaign(campaign_id, business_id)
    versions_by_id = {v["id"]: v for v in campaign["versions"]}
    if version_a_id not in versions_by_id or version_b_id not in versions_by_id:
        raise NotFoundError("One or both requested campaign versions were not found.")

    va = versions_by_id[version_a_id]
    vb = versions_by_id[version_b_id]
    diffs = []
    for key in CAMPAIGN_SECTIONS:
        val_a = va["sections"].get(key, "")
        val_b = vb["sections"].get(key, "")
        diffs.append(
            {
                "section_key": key,
                "label": SECTION_LABELS[key],
                "version_a_value": val_a,
                "version_b_value": val_b,
                "changed": val_a != val_b,
            }
        )
    return {
        "campaign_id": campaign_id,
        "version_a": {"id": va["id"], "version_number": va["version_number"], "created_at": va["created_at"], "notes": va["notes"]},
        "version_b": {"id": vb["id"], "version_number": vb["version_number"], "created_at": vb["created_at"], "notes": vb["notes"]},
        "comparisons": diffs,
    }


def delete_campaign(campaign_id: int, business_id: int) -> None:
    get_campaign(campaign_id, business_id)
    with db_session() as conn:
        conn.execute("DELETE FROM campaigns WHERE id = ? AND business_id = ?", (campaign_id, business_id))
