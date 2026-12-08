"""Core SQLite repositories for business profiles, preferences, saved reports, and activity."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from database.db import db_session, log_activity, utc_now_iso
from utils.errors import NotFoundError, ValidationError
from utils.validation import (
    ensure_safe_preference_key,
    optional_str,
    require_non_empty_str,
)


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


# ---------------------------------------------------------------------------
# Business Profiles
# ---------------------------------------------------------------------------

def list_businesses() -> list[dict[str, Any]]:
    with db_session() as conn:
        rows = conn.execute(
            "SELECT * FROM business_profiles ORDER BY id ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_business(business_id: int) -> dict[str, Any]:
    with db_session() as conn:
        row = conn.execute(
            "SELECT * FROM business_profiles WHERE id = ?",
            (business_id,),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Business profile #{business_id} not found.")
        return dict(row)


def create_business(data: dict[str, Any]) -> dict[str, Any]:
    name = require_non_empty_str(data, "name", "Business name", max_len=200)
    industry = optional_str(data, "industry", max_len=200)
    product_name = optional_str(data, "product_name", max_len=200)
    product_description = optional_str(data, "product_description", max_len=5000)
    product_features = optional_str(data, "product_features", max_len=5000)
    target_audience = optional_str(data, "target_audience", max_len=2000)
    value_proposition = optional_str(data, "value_proposition", max_len=2000)
    brand_tone = optional_str(data, "brand_tone", default="Professional", max_len=100) or "Professional"
    website = optional_str(data, "website", max_len=500)
    now = utc_now_iso()

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO business_profiles (
                name, industry, product_name, product_description, product_features,
                target_audience, value_proposition, brand_tone, website, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                industry,
                product_name,
                product_description,
                product_features,
                target_audience,
                value_proposition,
                brand_tone,
                website,
                now,
                now,
            ),
        )
        new_id = cur.lastrowid
        # Set as active business if none is set yet
        existing_active = conn.execute(
            "SELECT value FROM user_preferences WHERE key = 'active_business_id'"
        ).fetchone()
        if not existing_active:
            conn.execute(
                "INSERT INTO user_preferences (key, value, updated_at) VALUES ('active_business_id', ?, ?)",
                (str(new_id), now),
            )
        log_activity(
            conn,
            new_id,
            "settings",
            "business_created",
            f"Created business profile '{name}'.",
        )
        row = conn.execute(
            "SELECT * FROM business_profiles WHERE id = ?", (new_id,)
        ).fetchone()
        return dict(row)


def update_business(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    existing = get_business(business_id)
    name = (
        require_non_empty_str(data, "name", "Business name", max_len=200)
        if "name" in data
        else existing["name"]
    )
    fields = {
        "name": name,
        "industry": optional_str(data, "industry", existing["industry"], max_len=200),
        "product_name": optional_str(data, "product_name", existing["product_name"], max_len=200),
        "product_description": optional_str(
            data, "product_description", existing["product_description"], max_len=5000
        ),
        "product_features": optional_str(
            data, "product_features", existing["product_features"], max_len=5000
        ),
        "target_audience": optional_str(
            data, "target_audience", existing["target_audience"], max_len=2000
        ),
        "value_proposition": optional_str(
            data, "value_proposition", existing["value_proposition"], max_len=2000
        ),
        "brand_tone": optional_str(data, "brand_tone", existing["brand_tone"], max_len=100)
        or "Professional",
        "website": optional_str(data, "website", existing["website"], max_len=500),
        "updated_at": utc_now_iso(),
    }
    with db_session() as conn:
        conn.execute(
            """
            UPDATE business_profiles
            SET name = ?, industry = ?, product_name = ?, product_description = ?,
                product_features = ?, target_audience = ?, value_proposition = ?,
                brand_tone = ?, website = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                fields["name"],
                fields["industry"],
                fields["product_name"],
                fields["product_description"],
                fields["product_features"],
                fields["target_audience"],
                fields["value_proposition"],
                fields["brand_tone"],
                fields["website"],
                fields["updated_at"],
                business_id,
            ),
        )
        log_activity(
            conn,
            business_id,
            "settings",
            "business_updated",
            f"Updated business profile '{fields['name']}'.",
        )
        row = conn.execute(
            "SELECT * FROM business_profiles WHERE id = ?", (business_id,)
        ).fetchone()
        return dict(row)


def delete_business(business_id: int) -> None:
    existing = get_business(business_id)
    with db_session() as conn:
        conn.execute("DELETE FROM business_profiles WHERE id = ?", (business_id,))
        active = conn.execute(
            "SELECT value FROM user_preferences WHERE key = 'active_business_id'"
        ).fetchone()
        if active and active["value"] == str(business_id):
            next_biz = conn.execute(
                "SELECT id FROM business_profiles ORDER BY id ASC LIMIT 1"
            ).fetchone()
            if next_biz:
                conn.execute(
                    "UPDATE user_preferences SET value = ?, updated_at = ? WHERE key = 'active_business_id'",
                    (str(next_biz["id"]), utc_now_iso()),
                )
            else:
                conn.execute("DELETE FROM user_preferences WHERE key = 'active_business_id'")
    # Activity log cascades with business deletion; no dangling reference
    _ = existing


def resolve_business_id(raw_business_id: Any = None) -> int:
    """Resolve explicit business_id or fallback to active preference."""
    if raw_business_id is not None and str(raw_business_id).strip():
        try:
            biz_id = int(str(raw_business_id).strip())
        except ValueError as exc:
            raise ValidationError("business_id must be a valid integer.") from exc
        get_business(biz_id)
        return biz_id

    with db_session() as conn:
        pref = conn.execute(
            "SELECT value FROM user_preferences WHERE key = 'active_business_id'"
        ).fetchone()
        if pref and pref["value"]:
            biz_id = int(pref["value"])
            row = conn.execute(
                "SELECT id FROM business_profiles WHERE id = ?", (biz_id,)
            ).fetchone()
            if row:
                return biz_id
        first = conn.execute(
            "SELECT id FROM business_profiles ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if first:
            return int(first["id"])
    raise ValidationError(
        "No business profile found. Please create a business profile in Settings first."
    )


# ---------------------------------------------------------------------------
# User Preferences (non-sensitive only)
# ---------------------------------------------------------------------------

def get_preferences() -> dict[str, str]:
    with db_session() as conn:
        rows = conn.execute("SELECT key, value FROM user_preferences").fetchall()
        return {r["key"]: r["value"] for r in rows}


def update_preferences(updates: dict[str, Any]) -> dict[str, str]:
    if not isinstance(updates, dict) or not updates:
        raise ValidationError("Preferences payload must be a non-empty JSON object.")
    now = utc_now_iso()
    with db_session() as conn:
        for raw_key, raw_val in updates.items():
            key = ensure_safe_preference_key(str(raw_key))
            val = "" if raw_val is None else str(raw_val).strip()
            if key == "currency":
                val = (val or "INR").upper()
                if val not in {"INR", "USD", "EUR", "GBP"}:
                    raise ValidationError("Unsupported currency. Allowed values: INR, USD, EUR, GBP.")
            if key == "theme_preferences" and val:
                if len(val) > 50000:
                    raise ValidationError("Theme preferences payload exceeds maximum size.")
                try:
                    parsed_theme = json.loads(val)
                except json.JSONDecodeError as exc:
                    raise ValidationError("theme_preferences must be valid JSON.") from exc
                if not isinstance(parsed_theme, dict):
                    raise ValidationError("theme_preferences must be a JSON object.")
            if key == "active_business_id" and val:
                biz_id = int(val)
                exists = conn.execute(
                    "SELECT id FROM business_profiles WHERE id = ?", (biz_id,)
                ).fetchone()
                if not exists:
                    raise NotFoundError(f"Business profile #{biz_id} not found.")
            conn.execute(
                """
                INSERT INTO user_preferences (key, value, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (key, val, now),
            )
        rows = conn.execute("SELECT key, value FROM user_preferences").fetchall()
        return {r["key"]: r["value"] for r in rows}


# ---------------------------------------------------------------------------
# Saved Reports
# ---------------------------------------------------------------------------

ALLOWED_REPORT_TYPES = {"campaign", "pitch", "analytics", "lead_audit", "rag_summary"}


def list_reports(
    business_id: int,
    report_type: str = "",
    search: str = "",
    start_date: str = "",
    end_date: str = "",
) -> list[dict[str, Any]]:
    clauses = ["business_id = ?"]
    params: list[Any] = [business_id]

    if report_type:
        clauses.append("report_type = ?")
        params.append(report_type.strip().lower())
    if search.strip():
        q = f"%{search.strip().lower()}%"
        clauses.append("(LOWER(title) LIKE ? OR LOWER(summary) LIKE ? OR LOWER(payload_json) LIKE ?)")
        params.extend([q, q, q])
    if start_date.strip():
        clauses.append("substr(created_at, 1, 10) >= ?")
        params.append(start_date.strip())
    if end_date.strip():
        clauses.append("substr(created_at, 1, 10) <= ?")
        params.append(end_date.strip())

    where_sql = " AND ".join(clauses)
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM saved_reports
            WHERE {where_sql}
            ORDER BY created_at DESC, id DESC
            """,
            params,
        ).fetchall()
        results = []
        for r in rows:
            item = dict(r)
            item["payload"] = json.loads(item.pop("payload_json"))
            results.append(item)
        return results


def rename_report(report_id: int, business_id: int, title: str) -> dict[str, Any]:
    cleaned = title.strip()
    if not cleaned:
        raise ValidationError("Report title is required.")
    if len(cleaned) > 250:
        raise ValidationError("Report title exceeds maximum length of 250 characters.")
    with db_session() as conn:
        row = conn.execute(
            "SELECT id FROM saved_reports WHERE id = ? AND business_id = ?",
            (report_id, business_id),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Saved report #{report_id} not found.")
        conn.execute(
            "UPDATE saved_reports SET title = ? WHERE id = ? AND business_id = ?",
            (cleaned, report_id, business_id),
        )
        updated = conn.execute(
            "SELECT * FROM saved_reports WHERE id = ?", (report_id,)
        ).fetchone()
        item = dict(updated)
        item["payload"] = json.loads(item.pop("payload_json"))
        return item


def create_report(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    get_business(business_id)
    report_type = require_non_empty_str(data, "report_type", "Report type", max_len=50).lower()
    if report_type not in ALLOWED_REPORT_TYPES:
        raise ValidationError(
            f"Unsupported report_type '{report_type}'. Allowed: {sorted(ALLOWED_REPORT_TYPES)}"
        )
    title = require_non_empty_str(data, "title", "Report title", max_len=250)
    summary = optional_str(data, "summary", max_len=2000)
    payload = data.get("payload", {})
    if not isinstance(payload, (dict, list)):
        raise ValidationError("Report payload must be a JSON object or array.")
    now = utc_now_iso()

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_reports (business_id, report_type, title, summary, payload_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (business_id, report_type, title, summary, json.dumps(payload, ensure_ascii=False), now),
        )
        new_id = cur.lastrowid
        log_activity(
            conn,
            business_id,
            "reports",
            "report_saved",
            f"Saved {report_type} report '{title}'.",
        )
        row = conn.execute("SELECT * FROM saved_reports WHERE id = ?", (new_id,)).fetchone()
        item = dict(row)
        item["payload"] = json.loads(item.pop("payload_json"))
        return item


def delete_report(report_id: int, business_id: int | None = None) -> None:
    with db_session() as conn:
        if business_id is not None:
            row = conn.execute(
                "SELECT id FROM saved_reports WHERE id = ? AND business_id = ?",
                (report_id, business_id),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT id FROM saved_reports WHERE id = ?", (report_id,)
            ).fetchone()
        if not row:
            raise NotFoundError(f"Saved report #{report_id} not found.")
        conn.execute("DELETE FROM saved_reports WHERE id = ?", (report_id,))
