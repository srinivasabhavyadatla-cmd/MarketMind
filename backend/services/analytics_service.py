"""Module 5: Marketing Intelligence & Transparent Statistical Predictive Analysis."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from typing import Any

import numpy as np

from database.db import db_session, log_activity, utc_now_iso
from models.repository import get_business, get_preferences
from services.ai_service import generate_text
from utils.errors import NotFoundError, ValidationError
from utils.validation import (
    optional_float,
    optional_int,
    optional_str,
    require_non_empty_str,
    validate_date_iso,
)


def add_marketing_record(business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    get_business(business_id)
    record_date = validate_date_iso(optional_str(data, "record_date") or optional_str(data, "date"), "Record date")
    campaign_name = require_non_empty_str(data, "campaign_name", "Campaign name", max_len=200)
    channel = require_non_empty_str(data, "channel", "Marketing channel", max_len=150)
    ad_spend = optional_float(data, "ad_spend", 0.0, min_val=0.0)
    impressions = optional_int(data, "impressions", 0, min_val=0)
    clicks = optional_int(data, "clicks", 0, min_val=0)
    leads_generated = optional_int(data, "leads_generated", 0, min_val=0)
    conversions = optional_int(data, "conversions", 0, min_val=0)
    revenue = optional_float(data, "revenue", 0.0, min_val=0.0)
    now = utc_now_iso()

    with db_session() as conn:
        cur = conn.execute(
            """
            INSERT INTO marketing_performance_records (
                business_id, record_date, campaign_name, channel, ad_spend,
                impressions, clicks, leads_generated, conversions, revenue, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                business_id,
                record_date,
                campaign_name,
                channel,
                ad_spend,
                impressions,
                clicks,
                leads_generated,
                conversions,
                revenue,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM marketing_performance_records WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        log_activity(
            conn,
            business_id,
            "analytics",
            "marketing_record_added",
            f"Recorded marketing metrics for '{campaign_name}' ({channel}) on {record_date}.",
        )
        return dict(row)


def import_marketing_csv(business_id: int, csv_bytes: bytes) -> dict[str, Any]:
    """Import historical marketing & sales performance rows from CSV."""
    get_business(business_id)
    try:
        text = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationError("CSV file has no header row.")

    alias_map = {
        "date": "record_date",
        "record_date": "record_date",
        "campaign": "campaign_name",
        "campaign_name": "campaign_name",
        "channel": "channel",
        "marketing_channel": "channel",
        "ad_spend": "ad_spend",
        "advertising_expenditure": "ad_spend",
        "expenditure": "ad_spend",
        "spend": "ad_spend",
        "cost": "ad_spend",
        "impressions": "impressions",
        "clicks": "clicks",
        "leads": "leads_generated",
        "leads_generated": "leads_generated",
        "conversions": "conversions",
        "revenue": "revenue",
        "sales": "revenue",
    }

    imported = 0
    duplicates_skipped = 0
    errors: list[dict[str, Any]] = []
    now = utc_now_iso()

    with db_session() as conn:
        existing_rows = conn.execute(
            "SELECT record_date, LOWER(campaign_name) AS camp, LOWER(channel) AS ch FROM marketing_performance_records WHERE business_id = ?",
            (business_id,),
        ).fetchall()
        seen_keys = {(r["record_date"], r["camp"], r["ch"]) for r in existing_rows}

        for idx, raw_row in enumerate(reader, start=2):
            norm: dict[str, Any] = {}
            for k, v in raw_row.items():
                if k is None:
                    continue
                canonical = alias_map.get(k.strip().lower().replace(" ", "_"))
                if canonical and v is not None:
                    norm[canonical] = str(v).strip()

            try:
                record_date = validate_date_iso(norm.get("record_date", ""), "Date")
                campaign_name = require_non_empty_str(norm, "campaign_name", "Campaign name", max_len=200)
                channel = require_non_empty_str(norm, "channel", "Marketing channel", max_len=150)
                ad_spend = optional_float(norm, "ad_spend", 0.0, min_val=0.0)
                impressions = optional_int(norm, "impressions", 0, min_val=0)
                clicks = optional_int(norm, "clicks", 0, min_val=0)
                leads_generated = optional_int(norm, "leads_generated", 0, min_val=0)
                conversions = optional_int(norm, "conversions", 0, min_val=0)
                revenue = optional_float(norm, "revenue", 0.0, min_val=0.0)
            except ValidationError as exc:
                errors.append({"row": idx, "error": exc.message})
                continue

            dup_key = (record_date, campaign_name.lower(), channel.lower())
            if dup_key in seen_keys:
                duplicates_skipped += 1
                errors.append(
                    {
                        "row": idx,
                        "error": f"Duplicate record skipped ({record_date} / {campaign_name} / {channel}).",
                    }
                )
                continue

            conn.execute(
                """
                INSERT INTO marketing_performance_records (
                    business_id, record_date, campaign_name, channel, ad_spend,
                    impressions, clicks, leads_generated, conversions, revenue, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    business_id,
                    record_date,
                    campaign_name,
                    channel,
                    ad_spend,
                    impressions,
                    clicks,
                    leads_generated,
                    conversions,
                    revenue,
                    now,
                ),
            )
            seen_keys.add(dup_key)
            imported += 1

        if imported > 0:
            log_activity(
                conn,
                business_id,
                "analytics",
                "analytics_csv_imported",
                f"Imported {imported} historical performance records via CSV ({duplicates_skipped} duplicates skipped).",
            )

    if imported == 0 and errors and duplicates_skipped == 0:
        raise ValidationError(
            f"No valid performance rows imported. First error (row {errors[0]['row']}): {errors[0]['error']}"
        )

    return {
        "imported_count": imported,
        "duplicates_skipped": duplicates_skipped,
        "skipped_count": len(errors),
        "errors": errors[:25],
    }


def update_marketing_record(record_id: int, business_id: int, data: dict[str, Any]) -> dict[str, Any]:
    """Update an existing historical marketing performance record in SQLite."""
    get_business(business_id)
    with db_session() as conn:
        existing = conn.execute(
            "SELECT * FROM marketing_performance_records WHERE id = ? AND business_id = ?",
            (record_id, business_id),
        ).fetchone()
        if not existing:
            raise NotFoundError(f"Marketing performance record #{record_id} not found.")
        ex = dict(existing)

        record_date = validate_date_iso(
            optional_str(data, "record_date") or optional_str(data, "date") or ex["record_date"],
            "Record date",
        )
        campaign_name = (
            require_non_empty_str(data, "campaign_name", "Campaign name", max_len=200)
            if "campaign_name" in data
            else ex["campaign_name"]
        )
        channel = (
            require_non_empty_str(data, "channel", "Marketing channel", max_len=150)
            if "channel" in data
            else ex["channel"]
        )
        ad_spend = optional_float(data, "ad_spend", float(ex["ad_spend"]), min_val=0.0)
        impressions = optional_int(data, "impressions", int(ex["impressions"]), min_val=0)
        clicks = optional_int(data, "clicks", int(ex["clicks"]), min_val=0)
        leads_generated = optional_int(data, "leads_generated", int(ex["leads_generated"]), min_val=0)
        conversions = optional_int(data, "conversions", int(ex["conversions"]), min_val=0)
        revenue = optional_float(data, "revenue", float(ex["revenue"]), min_val=0.0)

        conn.execute(
            """
            UPDATE marketing_performance_records
            SET record_date = ?, campaign_name = ?, channel = ?, ad_spend = ?,
                impressions = ?, clicks = ?, leads_generated = ?, conversions = ?, revenue = ?
            WHERE id = ? AND business_id = ?
            """,
            (
                record_date,
                campaign_name,
                channel,
                ad_spend,
                impressions,
                clicks,
                leads_generated,
                conversions,
                revenue,
                record_id,
                business_id,
            ),
        )
        log_activity(
            conn,
            business_id,
            "analytics",
            "marketing_record_updated",
            f"Updated marketing metrics for '{campaign_name}' ({channel}) on {record_date}.",
        )
        updated = conn.execute(
            "SELECT * FROM marketing_performance_records WHERE id = ?", (record_id,)
        ).fetchone()
        return dict(updated)


def delete_marketing_record(record_id: int, business_id: int) -> None:
    with db_session() as conn:
        row = conn.execute(
            "SELECT id FROM marketing_performance_records WHERE id = ? AND business_id = ?",
            (record_id, business_id),
        ).fetchone()
        if not row:
            raise NotFoundError(f"Marketing performance record #{record_id} not found.")
        conn.execute(
            "DELETE FROM marketing_performance_records WHERE id = ? AND business_id = ?",
            (record_id, business_id),
        )


def _safe_div(num: float, den: float, scale: float = 1.0, decimals: int = 2) -> float | None:
    if den <= 0:
        return None
    return round((num / den) * scale, decimals)


def _compute_metrics_bucket(rows: list[dict[str, Any]]) -> dict[str, Any]:
    spend = sum(float(r["ad_spend"]) for r in rows)
    impressions = sum(int(r["impressions"]) for r in rows)
    clicks = sum(int(r["clicks"]) for r in rows)
    leads = sum(int(r["leads_generated"]) for r in rows)
    conversions = sum(int(r["conversions"]) for r in rows)
    revenue = sum(float(r["revenue"]) for r in rows)

    return {
        "records_count": len(rows),
        "ad_spend": round(spend, 2),
        "impressions": impressions,
        "clicks": clicks,
        "leads_generated": leads,
        "conversions": conversions,
        "revenue": round(revenue, 2),
        "ctr_percent": _safe_div(clicks, impressions, scale=100.0),
        "click_conversion_rate_percent": _safe_div(conversions, clicks, scale=100.0),
        "lead_conversion_rate_percent": _safe_div(conversions, leads, scale=100.0),
        "cost_per_lead": _safe_div(spend, leads),
        "cac": _safe_div(spend, conversions),
        "roas": _safe_div(revenue, spend),
    }


def _linear_forecast(values: list[float], horizon: int = 3) -> dict[str, Any]:
    """Ordinary least squares linear trend projection with R^2 transparency."""
    n = len(values)
    x = np.arange(n, dtype=float)
    y = np.array(values, dtype=float)

    slope, intercept = np.polyfit(x, y, 1)
    y_pred = slope * x + intercept
    ss_res = float(np.sum((y - y_pred) ** 2))
    ss_tot = float(np.sum((y - np.mean(y)) ** 2))
    r_squared = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 1.0
    r_squared = max(0.0, min(1.0, r_squared))

    future_values = [max(0.0, round(float(slope * (n + i) + intercept), 2)) for i in range(horizon)]

    half = max(1, n // 2)
    first_avg = float(np.mean(y[:half]))
    second_avg = float(np.mean(y[half:]))
    if first_avg > 0:
        pct_change = round(((second_avg - first_avg) / first_avg) * 100.0, 2)
    else:
        pct_change = None

    if slope > 1e-6:
        direction = "Growing"
    elif slope < -1e-6:
        direction = "Declining"
    else:
        direction = "Stable"

    return {
        "slope_per_period": round(float(slope), 2),
        "intercept": round(float(intercept), 2),
        "r_squared": round(r_squared, 3),
        "trend_direction": direction,
        "period_half_change_percent": pct_change,
        "forecast_next_periods": future_values,
    }


def get_analytics_summary(
    business_id: int,
    start_date: str = "",
    end_date: str = "",
    channel: str = "",
    search: str = "",
    forecast_horizon: int = 3,
) -> dict[str, Any]:
    """Compute real KPIs, campaign/channel comparisons, and transparent statistical predictions."""
    get_business(business_id)
    clauses = ["business_id = ?"]
    params: list[Any] = [business_id]

    if start_date.strip():
        clauses.append("record_date >= ?")
        params.append(validate_date_iso(start_date, "Start date"))
    if end_date.strip():
        clauses.append("record_date <= ?")
        params.append(validate_date_iso(end_date, "End date"))
    if channel.strip() and channel.strip().lower() != "all":
        clauses.append("LOWER(channel) = ?")
        params.append(channel.strip().lower())
    if search.strip():
        q = f"%{search.strip().lower()}%"
        clauses.append("(LOWER(campaign_name) LIKE ? OR LOWER(channel) LIKE ? OR record_date LIKE ?)")
        params.extend([q, q, q])

    where_sql = " AND ".join(clauses)
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT * FROM marketing_performance_records
            WHERE {where_sql}
            ORDER BY record_date ASC, id ASC
            """,
            params,
        ).fetchall()
        records = [dict(r) for r in rows]

    if not records:
        return {
            "has_data": False,
            "records": [],
            "overview": _compute_metrics_bucket([]),
            "metric_notes": {
                "cac": "No marketing performance data recorded yet.",
                "roas": "No marketing performance data recorded yet.",
            },
            "by_channel": [],
            "by_campaign": [],
            "underperforming_channels": [],
            "time_series": [],
            "predictions": {
                "sufficient_data": False,
                "minimum_periods_required": 3,
                "observed_periods": 0,
                "message": "Insufficient historical data for predictive modeling. Upload or enter at least 3 distinct date periods of marketing and sales performance data.",
                "assumptions": [],
                "limitations": [],
            },
        }

    overview = _compute_metrics_bucket(records)
    metric_notes = {
        "cac": (
            "Calculated as Total Ad Spend / Total Conversions."
            if overview["cac"] is not None
            else "CAC unavailable because total conversions is 0."
        ),
        "roas": (
            "Calculated as Total Revenue / Total Ad Spend."
            if overview["roas"] is not None
            else "ROAS unavailable because total ad spend is 0."
        ),
        "cost_per_lead": (
            "Calculated as Total Ad Spend / Total Leads Generated."
            if overview["cost_per_lead"] is not None
            else "Cost per lead unavailable because total leads generated is 0."
        ),
    }

    # Group by channel
    ch_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    camp_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    date_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for r in records:
        ch_groups[r["channel"]].append(r)
        camp_groups[r["campaign_name"]].append(r)
        date_groups[r["record_date"]].append(r)

    by_channel = []
    for ch_name, ch_rows in ch_groups.items():
        m = _compute_metrics_bucket(ch_rows)
        by_channel.append({"channel": ch_name, **m})
    by_channel.sort(key=lambda x: x["revenue"], reverse=True)

    # Identify underperforming channels transparently (e.g. ROAS < 1.0 or below average conversion rate)
    avg_conv = overview["lead_conversion_rate_percent"] or 0.0
    underperforming = []
    for ch in by_channel:
        reasons = []
        if ch["roas"] is not None and ch["roas"] < 1.0:
            reasons.append(f"ROAS is {ch['roas']}x (< 1.0x break-even)")
        if ch["lead_conversion_rate_percent"] is not None and avg_conv > 0 and ch["lead_conversion_rate_percent"] < (avg_conv * 0.7):
            reasons.append(
                f"Lead conversion rate ({ch['lead_conversion_rate_percent']}%) is >30% below portfolio average ({avg_conv}%)"
            )
        if ch["cost_per_lead"] is not None and overview["cost_per_lead"] is not None and ch["cost_per_lead"] > (overview["cost_per_lead"] * 1.4):
            reasons.append(
                f"Cost per lead ({ch['cost_per_lead']}) is >40% higher than portfolio average ({overview['cost_per_lead']})"
            )
        if reasons:
            underperforming.append({"channel": ch["channel"], "reasons": reasons})

    by_campaign = []
    for camp_name, camp_rows in camp_groups.items():
        m = _compute_metrics_bucket(camp_rows)
        channels = sorted({r["channel"] for r in camp_rows if r.get("channel")})
        by_campaign.append(
            {
                "campaign_name": camp_name,
                "channels": channels,
                "channel": ", ".join(channels) if channels else "—",
                **m,
            }
        )
    by_campaign.sort(key=lambda x: x["revenue"], reverse=True)

    sorted_dates = sorted(date_groups.keys())
    time_series = []
    for dt in sorted_dates:
        m = _compute_metrics_bucket(date_groups[dt])
        time_series.append({"date": dt, **m})

    # Transparent Statistical Predictions
    observed_periods = len(time_series)
    if observed_periods < 3:
        predictions: dict[str, Any] = {
            "sufficient_data": False,
            "minimum_periods_required": 3,
            "observed_periods": observed_periods,
            "message": (
                f"Insufficient historical data: found {observed_periods} distinct date period(s), "
                "but at least 3 distinct periods are required to compute a statistical trend forecast."
            ),
            "historical_data_used": {
                "date_range": f"{sorted_dates[0]} to {sorted_dates[-1]}",
                "periods_count": observed_periods,
                "records_count": len(records),
            },
            "assumptions": [],
            "limitations": [
                "Trend regression requires at least 3 chronological data points to avoid misleading extrapolations."
            ],
        }
    else:
        rev_series = [pt["revenue"] for pt in time_series]
        leads_series = [float(pt["leads_generated"]) for pt in time_series]
        conv_series = [float(pt["conversions"]) for pt in time_series]

        rev_fc = _linear_forecast(rev_series, horizon=forecast_horizon)
        leads_fc = _linear_forecast(leads_series, horizon=forecast_horizon)
        conv_fc = _linear_forecast(conv_series, horizon=forecast_horizon)

        limitations = [
            "Ordinary least-squares linear projection does not capture sudden seasonality, budget shifts, or market shocks.",
            "Forecast values are clamped at zero and reflect statistical continuation of past periods only.",
        ]
        if observed_periods < 6:
            limitations.append(
                f"Small sample warning: only {observed_periods} historical periods were available; prediction variance may be high."
            )
        if rev_fc["r_squared"] < 0.4:
            limitations.append(
                f"Low linear fit (R^2 = {rev_fc['r_squared']}) for revenue indicates high period-to-period volatility."
            )

        predictions = {
            "sufficient_data": True,
            "minimum_periods_required": 3,
            "observed_periods": observed_periods,
            "prediction_period": f"Next {forecast_horizon} chronological reporting periods after {sorted_dates[-1]}",
            "historical_data_used": {
                "date_range": f"{sorted_dates[0]} to {sorted_dates[-1]}",
                "periods_count": observed_periods,
                "records_count": len(records),
                "total_historical_revenue": overview["revenue"],
            },
            "revenue_forecast": rev_fc,
            "leads_forecast": leads_fc,
            "conversions_forecast": conv_fc,
            "assumptions": [
                "Historical campaign mix and advertising spend efficiency remain broadly consistent.",
                "Future periods follow the linear trajectory computed from observed chronological records.",
            ],
            "limitations": limitations,
        }

    return {
        "has_data": True,
        "records": records,
        "overview": overview,
        "metric_notes": metric_notes,
        "by_channel": by_channel,
        "by_campaign": by_campaign,
        "underperforming_channels": underperforming,
        "time_series": time_series,
        "predictions": predictions,
    }


def explain_analytics_with_ai(
    business_id: int,
    start_date: str = "",
    end_date: str = "",
    channel: str = "",
) -> dict[str, Any]:
    """Use Groq to translate verified Python statistical analytics into clear business recommendations."""
    summary = get_analytics_summary(
        business_id, start_date=start_date, end_date=end_date, channel=channel
    )
    if not summary["has_data"]:
        raise ValidationError(
            "Cannot generate AI analytical insights because no marketing performance records exist yet."
        )

    biz = get_business(business_id)
    prefs = get_preferences()

    compact_facts = {
        "business_name": biz["name"],
        "display_currency": (prefs.get("currency") or "INR").upper(),
        "overview": summary["overview"],
        "channel_performance": summary["by_channel"],
        "underperforming_channels": summary["underperforming_channels"],
        "predictions": summary["predictions"],
    }

    currency = compact_facts["display_currency"]
    symbol = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}.get(currency, "₹")
    system_prompt = (
        "You are MarketMind, a senior marketing analytics advisor. "
        "Explain the supplied verified metrics and statistical forecast in clear, executive business language. "
        f"Format all monetary values using {currency} ({symbol}) matching the numeric values exactly without converting currencies.\n"
        "Structure your response strictly using these Markdown headings so it renders as an executive report:\n"
        "## Performance Summary\n"
        "## Positive Observations\n"
        "## Areas for Improvement\n"
        "## Possible Reasons\n"
        "## Marketing Opportunities\n"
        "## Recommended Experiments\n"
        "## Budget Suggestions\n\n"
        "Use crisp bullet points under each heading.\n"
        "STRICT INTEGRITY & NEUTRAL LANGUAGE RULES:\n"
        "- Quote ONLY numbers present in the supplied JSON data.\n"
        "- NEVER invent industry benchmarks (e.g., never claim CTR or ROAS 'exceeds benchmarks' without supplied benchmark data).\n"
        "- NEVER label any standalone metric as 'high', 'low', 'relatively low', 'reasonable', 'solid', 'strong', 'good', 'poor', 'weak', or 'average' (including phrases like 'High click volume', 'low conversion', or 'reasonable cost') unless explicitly comparing two channels/campaigns within the supplied JSON dataset. When no benchmark or peer comparison exists, use strictly neutral numeric phrasing (e.g., 'Observed CTR is 5.0% (2,500 clicks from 50,000 impressions)'; '2,500 clicks resulted in 40 conversions (1.6% click-to-conversion rate)'; 'Observed CPL is ₹50 and CAC is ₹250').\n"
        "- MANDATORY IN '## Performance Summary': Explicitly state that ROAS measures gross ad-attributed revenue divided by ad spend and does NOT prove profitability because product COGS and operating costs are not provided.\n"
        "- When interpreting clicks vs conversions, calculate differences accurately (Clicks minus Conversions) and clarify that clicks do not strictly equal unique individuals or identical attribution windows.\n"
        "- In Budget Suggestions, explicitly distinguish Current Ad Spend, Incremental Spend, and Proposed Total Budget without contradictory or overlapping percentages.\n"
        "- Mark audience scaling tactics (such as lookalike or retargeting audiences) as '[Conditional Recommendation]' dependent on platform eligibility and minimum audience size.\n"
        "- Clearly state prediction limitations if sample size is small or sufficient_data is false."
    )
    user_prompt = f"Verified Marketing & Predictive Analytics Data:\n{compact_facts}"

    explanation, model_used = generate_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        model=prefs.get("groq_model"),
        temperature=0.25,
        max_tokens=1500,
    )

    # Ensure ROAS vs net profitability disclaimer is always present even if LLM omits it
    low_exp = explanation.lower()
    if "profit" not in low_exp and "cogs" not in low_exp and "operating" not in low_exp:
        disclaimer_bullet = (
            "\n- **ROAS vs Profitability Disclaimer:** ROAS reflects gross ad-attributed revenue divided by ad spend "
            "and does not prove net profitability because product COGS and operating costs are not included."
        )
        if "## Performance Summary" in explanation:
            explanation = explanation.replace(
                "## Performance Summary",
                f"## Performance Summary{disclaimer_bullet}",
                1,
            )
        else:
            explanation = f"{explanation.rstrip()}\n{disclaimer_bullet}"

    with db_session() as conn:
        log_activity(
            conn,
            business_id,
            "analytics",
            "analytics_ai_explained",
            f"Generated AI analytics briefing ({model_used}) covering {summary['overview']['records_count']} records.",
            is_ai_recommendation=True,
        )

    return {
        "model_used": model_used,
        "generated_at": utc_now_iso(),
        "explanation": explanation,
        "analytics_snapshot": summary,
    }
