"""Module 1: Business Intelligence Dashboard aggregations from real SQLite records."""

from __future__ import annotations

import json
from typing import Any

from database.db import db_session
from models.repository import get_business
from services.analytics_service import get_analytics_summary
from utils.validation import validate_date_iso


def get_dashboard_overview(
    business_id: int,
    start_date: str = "",
    end_date: str = "",
) -> dict[str, Any]:
    """Aggregate real database metrics for Module 1 without any fabricated statistics."""
    biz = get_business(business_id)
    start_iso = validate_date_iso(start_date, "Start date") if start_date.strip() else ""
    end_iso = validate_date_iso(end_date, "End date") if end_date.strip() else ""

    with db_session() as conn:
        # 1 & 2. Leads total and Hot/Warm/Cold distribution (date-filtered on created_at if specified)
        lead_clauses = ["business_id = ?"]
        lead_params: list[Any] = [business_id]
        if start_iso:
            lead_clauses.append("substr(created_at, 1, 10) >= ?")
            lead_params.append(start_iso)
        if end_iso:
            lead_clauses.append("substr(created_at, 1, 10) <= ?")
            lead_params.append(end_iso)

        lead_row = conn.execute(
            f"""
            SELECT
                COUNT(*) AS total_leads,
                SUM(CASE WHEN lead_category = 'Hot' THEN 1 ELSE 0 END) AS hot_leads,
                SUM(CASE WHEN lead_category = 'Warm' THEN 1 ELSE 0 END) AS warm_leads,
                SUM(CASE WHEN lead_category = 'Cold' THEN 1 ELSE 0 END) AS cold_leads,
                COALESCE(AVG(lead_score), 0) AS average_lead_score
            FROM leads
            WHERE {' AND '.join(lead_clauses)}
            """,
            lead_params,
        ).fetchone()

        # 3. Total campaigns created & pitches & documents
        camp_clauses = ["business_id = ?"]
        camp_params: list[Any] = [business_id]
        if start_iso:
            camp_clauses.append("substr(created_at, 1, 10) >= ?")
            camp_params.append(start_iso)
        if end_iso:
            camp_clauses.append("substr(created_at, 1, 10) <= ?")
            camp_params.append(end_iso)

        total_campaigns = conn.execute(
            f"SELECT COUNT(*) AS c FROM campaigns WHERE {' AND '.join(camp_clauses)}",
            camp_params,
        ).fetchone()["c"]

        total_pitches = conn.execute(
            f"SELECT COUNT(*) AS c FROM sales_pitches WHERE {' AND '.join(camp_clauses)}",
            camp_params,
        ).fetchone()["c"]

        total_documents = conn.execute(
            "SELECT COUNT(*) AS c FROM uploaded_documents WHERE business_id = ?",
            (business_id,),
        ).fetchone()["c"]

        # 6. Recent AI-generated recommendations
        ai_recs_rows = conn.execute(
            """
            SELECT id, module, action, description, created_at
            FROM activity_logs
            WHERE business_id = ? AND is_ai_recommendation = 1
            ORDER BY created_at DESC, id DESC
            LIMIT 8
            """,
            (business_id,),
        ).fetchall()

        # 7. Recent activities (all types)
        activity_rows = conn.execute(
            """
            SELECT id, module, action, description, is_ai_recommendation, created_at
            FROM activity_logs
            WHERE business_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 10
            """,
            (business_id,),
        ).fetchall()

        # Top hot/warm leads snapshot (with complete details for click-to-inspect)
        top_leads_rows = conn.execute(
            """
            SELECT id, customer_name, email, contact_info, company, industry,
                   customer_requirements, product_interest, budget_range, previous_interactions,
                   engagement_level, lead_source, purchase_intention, follow_up_status,
                   lead_score, lead_category, score_breakdown_json, suggested_next_action,
                   ai_followup_json, created_at, updated_at
            FROM leads
            WHERE business_id = ?
            ORDER BY lead_score DESC, updated_at DESC
            LIMIT 5
            """,
            (business_id,),
        ).fetchall()

        # Generated campaigns lookup to link performance rows when titles match
        camp_lookup_rows = conn.execute(
            "SELECT id, title, platform, objective, budget, duration, tone FROM campaigns WHERE business_id = ?",
            (business_id,),
        ).fetchall()
        camp_by_title = {r["title"].strip().lower(): dict(r) for r in camp_lookup_rows}

    # 4, 5, 8. Campaign performance overview, sales summary & business performance trends
    analytics = get_analytics_summary(
        business_id, start_date=start_iso, end_date=end_iso
    )

    top_leads = []
    for r in top_leads_rows:
        item = dict(r)
        item["score_breakdown"] = json.loads(item.pop("score_breakdown_json") or "[]")
        item["ai_followup"] = json.loads(item.pop("ai_followup_json") or "{}")
        top_leads.append(item)

    camp_overview = []
    for c in analytics["by_campaign"][:6]:
        matched = camp_by_title.get(c["campaign_name"].strip().lower())
        camp_overview.append(
            {
                **c,
                "linked_campaign_id": matched["id"] if matched else None,
            }
        )

    total_leads = int(lead_row["total_leads"] or 0)
    hot_leads = int(lead_row["hot_leads"] or 0)
    warm_leads = int(lead_row["warm_leads"] or 0)
    cold_leads = int(lead_row["cold_leads"] or 0)

    has_any_data = any(
        [
            total_leads > 0,
            int(total_campaigns) > 0,
            int(total_pitches) > 0,
            int(total_documents) > 0,
            analytics["has_data"],
        ]
    )

    return {
        "business": biz,
        "has_any_data": has_any_data,
        "date_filter": {"start_date": start_iso, "end_date": end_iso},
        "kpis": {
            "total_leads": total_leads,
            "hot_leads": hot_leads,
            "warm_leads": warm_leads,
            "cold_leads": cold_leads,
            "average_lead_score": round(float(lead_row["average_lead_score"] or 0), 1),
            "total_campaigns": int(total_campaigns),
            "total_sales_pitches": int(total_pitches),
            "total_documents": int(total_documents),
            "total_revenue": analytics["overview"]["revenue"],
            "total_ad_spend": analytics["overview"]["ad_spend"],
            "total_conversions": analytics["overview"]["conversions"],
            "roas": analytics["overview"]["roas"],
            "cac": analytics["overview"]["cac"],
            "lead_conversion_rate_percent": analytics["overview"]["lead_conversion_rate_percent"],
        },
        "lead_distribution": [
            {"category": "Hot", "count": hot_leads},
            {"category": "Warm", "count": warm_leads},
            {"category": "Cold", "count": cold_leads},
        ],
        "campaign_performance_overview": camp_overview,
        "channel_performance_overview": analytics["by_channel"][:6],
        "performance_trends": analytics["time_series"],
        "top_leads": top_leads,
        "recent_ai_recommendations": [dict(r) for r in ai_recs_rows],
        "recent_activities": [dict(r) for r in activity_rows],
    }
