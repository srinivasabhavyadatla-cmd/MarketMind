"""Module 3: AI Sales Pitch Generator service."""

from __future__ import annotations

import json
from typing import Any

from database.db import db_session, log_activity, utc_now_iso
from models.repository import get_business, get_preferences
from services.ai_service import generate_structured_json
from utils.errors import NotFoundError, ValidationError
from utils.validation import optional_str, require_non_empty_str

PITCH_SECTIONS = [
    "personalized_sales_pitch",
    "short_elevator_pitch",
    "detailed_product_pitch",
    "sales_email",
    "whatsapp_followup_message",
    "product_value_proposition",
    "customer_benefit_explanation",
    "objection_responses",
    "closing_statements",
    "followup_strategy",
]

PITCH_SECTION_LABELS = {
    "personalized_sales_pitch": "Personalized Sales Pitch",
    "short_elevator_pitch": "Short Elevator Pitch",
    "detailed_product_pitch": "Detailed Product Pitch",
    "sales_email": "Sales Email",
    "whatsapp_followup_message": "WhatsApp-Style Follow-Up Message",
    "product_value_proposition": "Product Value Proposition",
    "customer_benefit_explanation": "Customer Benefit Explanation",
    "objection_responses": "Responses to Common Objections",
    "closing_statements": "Suggested Closing Statements",
    "followup_strategy": "Follow-Up Strategy",
}


ALLOWED_CHANNELS = [
    "Email",
    "WhatsApp",
    "Discovery Call",
    "LinkedIn DM",
    "In-Person Meeting",
    "Instagram DM",
    "Facebook Messenger",
]

CHANNEL_MAP = {c.lower(): c for c in ALLOWED_CHANNELS}

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}

CHANNEL_GUIDANCE = {
    "Email": (
        "Email channel guidance: Include a crisp Subject line, personalized opening hook, structured value paragraphs, "
        "scannable bullet points, and a clear low-friction meeting/reply CTA."
    ),
    "WhatsApp": (
        "WhatsApp channel guidance: Direct, personal, mobile-friendly short paragraphs with clean line breaks, "
        "natural conversational warmth, and a low-friction reply CTA."
    ),
    "Discovery Call": (
        "Discovery Call channel guidance: Structure spoken-word talk tracks with a warm rapport opening, "
        "open-ended discovery questions to uncover customer needs, concise product explanation, live objection pivots, and clear next-step closing."
    ),
    "LinkedIn DM": (
        "LinkedIn DM channel guidance: Professional, concise, business-oriented message referencing their role/segment, "
        "clear relevance hook without spammy hype, and a soft curiosity-based CTA."
    ),
    "In-Person Meeting": (
        "In-Person Meeting channel guidance: Structured presentation flow, interactive discussion points, "
        "engaging live demonstration cues, collaborative objection handling, and decisive closing strategy."
    ),
    "Instagram DM": (
        "Instagram DM channel guidance: Short, punchy, scroll-stopping opening referencing interest/engagement, "
        "natural friendly conversational phrasing suitable for 1-3 quick DM bubbles, personalized product intro, "
        "zero stiff corporate jargon, and a light, non-pushy CTA (e.g., quick question or sample/link offer)."
    ),
    "Facebook Messenger": (
        "Facebook Messenger channel guidance: Friendly, approachable, conversational Messenger-native tone, "
        "personalized greeting, concise scannable sentences suited for mobile chat, natural value connection, "
        "and a helpful quick-reply CTA with gentle follow-up cadence."
    ),
}


def _normalize_channel(raw_channel: str) -> str:
    cleaned = (raw_channel or "Email").strip()
    canonical = CHANNEL_MAP.get(cleaned.lower())
    if not canonical:
        raise ValidationError(
            f"Unsupported communication channel '{cleaned}'. Allowed channels: {', '.join(ALLOWED_CHANNELS)}."
        )
    return canonical


def _normalize_pitch_input(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    biz = get_business(business_id)
    prefs = get_preferences()
    use_profile = bool(data.get("use_business_profile", True))

    product_name = optional_str(data, "product_name") or (biz["product_name"] if use_profile else "")
    product_description = optional_str(data, "product_description") or (
        biz["product_description"] if use_profile else ""
    )
    if not product_name:
        raise ValidationError("Product or service name is required.")
    if not product_description:
        raise ValidationError("Product description is required.")

    channel = _normalize_channel(optional_str(data, "channel", default="Email", max_len=150))
    currency = (optional_str(data, "currency") or prefs.get("currency") or "INR").upper()
    if currency not in CURRENCY_SYMBOLS:
        currency = "INR"

    return {
        "business_name": biz["name"],
        "product_name": product_name,
        "product_description": product_description,
        "customer_type": require_non_empty_str(
            data, "customer_type", "Customer type / segment", max_len=500
        ),
        "customer_requirements": require_non_empty_str(
            data, "customer_requirements", "Customer requirements", max_len=2000
        ),
        "customer_problems": optional_str(data, "customer_problems", max_len=2000)
        or "Efficiency and measurable ROI challenges",
        "sales_objective": require_non_empty_str(
            data, "sales_objective", "Sales objective", max_len=1000
        ),
        "channel": channel,
        "tone": optional_str(data, "tone", default="Consultative", max_len=100) or "Consultative",
        "currency": currency,
    }


def _sanitize_pitch_value(val: Any) -> Any:
    """Resolve raw mustache template tags cleanly so customer-facing copy never shows broken placeholders."""
    import re

    if isinstance(val, str):
        cleaned = re.sub(r"\{\{\s*(?:first_name|customer_name|name)\s*\}\}", "[Customer Name]", val, flags=re.IGNORECASE)
        cleaned = re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", r"[\1]", cleaned)
        return cleaned.strip()
    if isinstance(val, list):
        return [_sanitize_pitch_value(v) for v in val]
    if isinstance(val, dict):
        return {k: _sanitize_pitch_value(v) for k, v in val.items()}
    return val


def generate_sales_pitch(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Generate a 10-section personalized sales pitch suite via Groq and store in SQLite."""
    payload = _normalize_pitch_input(business_id, data)
    biz = get_business(business_id)
    prefs = get_preferences()
    model_pref = optional_str(data, "model") or prefs.get("groq_model")
    channel = payload["channel"]
    currency = payload["currency"]
    symbol = CURRENCY_SYMBOLS.get(currency, "₹")
    channel_rules = CHANNEL_GUIDANCE[channel]
    verified_website = str(biz.get("website") or "").strip()
    if verified_website.lower() in {"leave blank", "none", "n/a", "-"} or not verified_website.startswith(("http://", "https://")):
        verified_website = "[Company Website]"

    system_prompt = (
        "You are MarketMind, an enterprise B2B/B2C sales communication specialist. "
        "Create a clear, persuasive, honest sales communication kit tailored strictly to the verified product details, customer segment, and selected channel.\n"
        "STRICT GROUNDING & ANTI-HALLUCINATION RULES:\n"
        "- ONLY use product ingredients, features, and benefits explicitly stated in the verified Business & Product context. "
        "NEVER invent extra ingredients (e.g., hyaluronic acid, niacinamide, botanical extracts, percentages), certifications (cruelty-free, fragrance-free, non-comedogenic), or clinical claims.\n"
        "- NEVER invent prices, discounts, free shipping, free samples, or money-back guarantees (e.g., '30-day guarantee'). If price is not supplied, ask cleanly or use `[Price]` / `[Proposed Offer – Requires Approval]`.\n"
        "- NEVER fabricate contact emails (e.g., sales@...), phone numbers, URLs, or downloadable PDF/video attachments. Use clean single-bracket placeholders like `[Your Name]`, `[Your Email]`, `[Your Phone]`, `[Customer Name]`, or the verified website only.\n"
        "- NEVER output raw mustache template variables like `{{first_name}}`.\n"
        f"- Respect workspace currency STRICTLY: use ONLY {currency} ({symbol}) if any monetary example is needed. NEVER use USD '$' when currency is {currency}.\n"
        f"{channel_rules}\n"
        "Clearly tailor BOTH customer-facing messages AND internal salesperson guidance across all 10 required JSON keys:\n"
        + ", ".join(PITCH_SECTIONS)
        + ".\n"
        "Section expectations:\n"
        "- 'personalized_sales_pitch': Customer-ready main message optimized specifically for "
        f"{channel} (matching its length, opening style, formatting, and CTA).\n"
        "- 'short_elevator_pitch': 20-30 second concise pitch.\n"
        "- 'detailed_product_pitch': Comprehensive explanation of verified product capabilities mapped to customer requirements.\n"
        "- 'sales_email': Structured outreach email with Subject line and personalized body using placeholders `[Customer Name]` / `[Your Name]` (not `{{first_name}}`).\n"
        "- 'whatsapp_followup_message': Short, conversational mobile chat follow-up (adapted specifically for "
        f"{channel} when applicable).\n"
        "- 'product_value_proposition': Internal salesperson guide summarizing verified differentiation.\n"
        "- 'customer_benefit_explanation': How the verified product solves the customer's stated pain points.\n"
        "- 'objection_responses': 3-4 realistic objections tailored to this segment and channel with calm, honest responses.\n"
        "- 'closing_statements': 3-5 natural closing statements/CTAs appropriate for the channel.\n"
        "- 'followup_strategy': Actionable multi-touch follow-up cadence tailored strictly to "
        f"{channel}."
    )

    user_prompt = (
        f"Business: {payload['business_name']}\n"
        f"Verified Website: {verified_website}\n"
        f"Product / Service: {payload['product_name']}\n"
        f"Verified Product Description: {payload['product_description']}\n"
        f"Customer Type / Segment: {payload['customer_type']}\n"
        f"Customer Requirements: {payload['customer_requirements']}\n"
        f"Customer Problems / Pain Points: {payload['customer_problems']}\n"
        f"Sales Objective: {payload['sales_objective']}\n"
        f"Primary Communication Channel: {channel}\n"
        f"Preferred Tone: {payload['tone']}\n"
        f"Preferred Currency: {currency} ({symbol})\n"
        f"Budget / Offer Context: {payload.get('budget_or_price_sensitivity') or 'Not specified — do not invent prices or discounts'}"
    )

    ai_raw, model_used = generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        required_keys=PITCH_SECTIONS,
        model=model_pref,
        temperature=0.45,
        max_tokens=3200,
    )

    sections = {
        k: _sanitize_pitch_value(ai_raw.get(k) if isinstance(ai_raw.get(k), (list, dict)) else str(ai_raw.get(k, "")).strip())
        for k in PITCH_SECTIONS
    }
    title = optional_str(data, "title", max_len=240) or f"{payload['product_name']} — {payload['customer_type']}"
    now = utc_now_iso()

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO sales_pitches (
                business_id, title, product_name, customer_type, channel, tone,
                input_payload_json, output_sections_json, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                business_id,
                title,
                payload["product_name"],
                payload["customer_type"],
                payload["channel"],
                payload["tone"],
                json.dumps(payload, ensure_ascii=False),
                json.dumps(sections, ensure_ascii=False),
                model_used,
                now,
                now,
            ),
        )
        pitch_id = cur.lastrowid
        log_activity(
            conn,
            business_id,
            "sales_pitch",
            "pitch_generated",
            f"Generated sales pitch '{title}' ({payload['channel']}, {payload['tone']} tone).",
            is_ai_recommendation=True,
        )

    return get_sales_pitch(pitch_id, business_id)


def list_sales_pitches(business_id: int) -> list[dict[str, Any]]:
    get_business(business_id)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT * FROM sales_pitches
            WHERE business_id = ?
            ORDER BY updated_at DESC, id DESC
            """,
            (business_id,),
        ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            item["input_payload"] = json.loads(item.pop("input_payload_json"))
            item["sections"] = json.loads(item.pop("output_sections_json"))
            results.append(item)
        return results


def get_sales_pitch(pitch_id: int, business_id: int | None = None) -> dict[str, Any]:
    with db_session() as conn:
        if business_id is not None:
            row = conn.execute(
                "SELECT * FROM sales_pitches WHERE id = ? AND business_id = ?",
                (pitch_id, business_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT * FROM sales_pitches WHERE id = ?", (pitch_id,)
            ).fetchone()
        if not row:
            raise NotFoundError(f"Sales pitch #{pitch_id} not found.")
        item = dict(row)
        item["input_payload"] = json.loads(item.pop("input_payload_json"))
        item["sections"] = json.loads(item.pop("output_sections_json"))
        return item


def update_sales_pitch(
    pitch_id: int, business_id: int, data: dict[str, Any]
) -> dict[str, Any]:
    existing = get_sales_pitch(pitch_id, business_id)
    sections = data.get("sections")
    if not isinstance(sections, dict):
        raise ValidationError("sections must be a JSON object.")

    merged = dict(existing["sections"])
    for key in PITCH_SECTIONS:
        if key in sections:
            merged[key] = sections[key]

    title = optional_str(data, "title", default=existing["title"], max_len=240) or existing["title"]
    now = utc_now_iso()
    with db_session() as conn:
        conn.execute(
            """
            UPDATE sales_pitches
            SET title = ?, output_sections_json = ?, updated_at = ?
            WHERE id = ? AND business_id = ?
            """,
            (title, json.dumps(merged, ensure_ascii=False), now, pitch_id, business_id),
        )
        log_activity(
            conn,
            business_id,
            "sales_pitch",
            "pitch_edited",
            f"Updated sales pitch '{title}'.",
        )
    return get_sales_pitch(pitch_id, business_id)


def regenerate_pitch_section(
    pitch_id: int, business_id: int, section_key: str, instructions: str = ""
) -> dict[str, Any]:
    if section_key not in PITCH_SECTIONS:
        raise ValidationError(f"Unknown pitch section '{section_key}'.")

    existing = get_sales_pitch(pitch_id, business_id)
    prefs = get_preferences()
    label = PITCH_SECTION_LABELS[section_key]
    channel = existing.get("channel") or "Email"
    channel_rules = CHANNEL_GUIDANCE.get(channel, "")
    currency = (prefs.get("currency") or "INR").upper()
    symbol = CURRENCY_SYMBOLS.get(currency, "₹")

    system_prompt = (
        "You are MarketMind, an enterprise sales communication expert. "
        f"Regenerate ONLY the '{section_key}' ({label}) section based strictly on the verified sales context for channel '{channel}'. "
        f"{channel_rules} "
        f"Use ONLY workspace currency {currency} ({symbol}) if monetary values are referenced. "
        "NEVER invent unverified ingredients, certifications, prices, discounts, guarantees, URLs, emails, phone numbers, attachments, or raw `{{first_name}}` tags; use `[Customer Name]` / `[Your Name]` placeholders instead. "
        f'Return ONLY a JSON object with a single key "{section_key}".'
    )
    user_prompt = (
        f"Sales Context:\n{json.dumps(existing['input_payload'], ensure_ascii=False, indent=2)}\n\n"
        f"Previous '{section_key}':\n{json.dumps(existing['sections'].get(section_key, ''), ensure_ascii=False)}\n\n"
        f"Instructions: {instructions or 'Make it sharper, clearer, and more aligned with the customer tone.'}"
    )

    ai_raw, model_used = generate_structured_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        required_keys=[section_key],
        model=prefs.get("groq_model"),
        temperature=0.55,
        max_tokens=1400,
    )
    merged = dict(existing["sections"])
    merged[section_key] = _sanitize_pitch_value(ai_raw[section_key])

    now = utc_now_iso()
    with db_session() as conn:
        conn.execute(
            """
            UPDATE sales_pitches
            SET output_sections_json = ?, model_used = ?, updated_at = ?
            WHERE id = ? AND business_id = ?
            """,
            (json.dumps(merged, ensure_ascii=False), model_used, now, pitch_id, business_id),
        )
        log_activity(
            conn,
            business_id,
            "sales_pitch",
            "pitch_section_regenerated",
            f"Regenerated '{label}' for pitch '{existing['title']}'.",
            is_ai_recommendation=True,
        )
    return get_sales_pitch(pitch_id, business_id)


def delete_sales_pitch(pitch_id: int, business_id: int) -> None:
    get_sales_pitch(pitch_id, business_id)
    with db_session() as conn:
        conn.execute("DELETE FROM sales_pitches WHERE id = ? AND business_id = ?", (pitch_id, business_id))
