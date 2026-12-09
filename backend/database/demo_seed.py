"""Synthetic demo workspace seed helper for ephemeral cloud deployments (Render Free).

Populates an *empty* SQLite database with 100% synthetic sample records ONLY when
`AUTO_SEED_DEMO_IF_EMPTY=true`. Never touches existing non-empty databases and
never copies records from any local database file.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from config import Settings
from database.db import db_session, init_db, log_activity, utc_now_iso
from services.lead_service import compute_transparent_lead_score

logger = logging.getLogger("marketmind.demo_seed")

SYNTHETIC_BUSINESS = {
    "name": "NovaCrest Desk Gear",
    "industry": "Ergonomic Office Hardware",
    "product_name": "AeroStand Pro Adjustable Riser",
    "product_description": (
        "Anodized aluminum laptop and monitor riser with integrated cable tray "
        "designed for hybrid engineering and design teams."
    ),
    "product_features": (
        "6-level height adjustment (8 cm to 19 cm); Brushed aluminum frame; "
        "Silicone anti-slip pads; Rear cable organizer channel; Supports laptops up to 17 inches"
    ),
    "target_audience": "Remote software engineers, IT procurement managers, and boutique coworking studios",
    "value_proposition": (
        "Tool-free posture alignment and clutter-free desk setup built for daily 8-hour laptop workflows."
    ),
    "brand_tone": "Consultative",
    "website": "https://example.invalid/novacrest",
}

SYNTHETIC_DOC_FILENAME = "AeroStand_Pro_Product_Brief.md"
SYNTHETIC_DOC_TEXT = """# NovaCrest Desk Gear — AeroStand Pro Adjustable Riser (Synthetic Demo Brief)

## Product Specifications
- Model: AeroStand Pro Adjustable Riser (Synthetic Demo Item)
- Material: CNC-finished anodized aluminum alloy with silicone contact pads
- Height Range: 6 tool-free locking positions from 8 cm to 19 cm
- Compatibility: Laptops and tablets from 11 inches to 17 inches (up to 6 kg load)
- Cable Management: Integrated rear pass-through tray for USB-C and power bricks
- Standard Retail Price (INR): ₹3,499 per unit (synthetic sample price for demo)

## Verified Support & Warranty Terms
- Standard 12-month limited hardware replacement warranty for manufacturing defects.
- Dispatch within 2 business days for in-stock team orders inside India.
- GST invoice available for B2B procurement orders of 5 units or more.

## Ideal Customer Segments
- Hybrid engineering teams upgrading home-office ergonomics.
- Design agencies outfitting shared studio hot-desks.
- IT onboarding kits for new remote hires.
"""


def _build_synthetic_campaign_sections() -> dict[str, str]:
    return {
        "campaign_name": "Work Comfortably Anywhere — AeroStand Pro Launch",
        "campaign_concept": (
            "Position AeroStand Pro as a durable, clutter-free desk upgrade for hybrid engineers and IT onboarding kits."
        ),
        "campaign_objective": "Generate qualified B2B team-kit inquiries and direct D2C product-page conversions.",
        "target_audience_recommendations": (
            "1. Remote software developers (24–40) experiencing neck strain on flat desks.\n"
            "2. Startup IT/People Ops buyers assembling standardized new-hire hardware kits."
        ),
        "customer_pain_points": (
            "- Neck and shoulder fatigue from low laptop screens.\n"
            "- Tangled USB-C and charger cables across compact home desks.\n"
            "- Wobbly plastic stands that bounce while typing."
        ),
        "unique_selling_proposition": (
            "Rigid anodized aluminum stability with 6 locking heights (8–19 cm) and built-in rear cable routing."
        ),
        "marketing_strategy": (
            "Pair LinkedIn carousel posts targeting IT/People Ops leaders with short Reels demonstrating desk transformations."
        ),
        "campaign_messaging": (
            "Raise your screen, clear your cables, and keep your laptop rock-steady through long build cycles."
        ),
        "advertising_headlines": (
            "- Stop Hunching Over Your Laptop\n"
            "- 6 Heights. Zero Desk Clutter. Built in Aluminum.\n"
            "- Upgrade Every Remote Onboarding Kit"
        ),
        "social_media_captions": (
            "Clean desk, clear focus. AeroStand Pro elevates your laptop up to 19 cm while tucking power bricks cleanly out of sight."
        ),
        "promotional_content": (
            "[Proposed Promotion — Requires Approval] Bundle pricing inquiry CTA for B2B team orders of 5+ units with GST invoicing."
        ),
        "call_to_action_suggestions": (
            "- Request a Team Hardware Quote\n"
            "- Explore the 6-Height Ergonomic Spec Sheet"
        ),
        "content_calendar": (
            "Week 1: Problem-focused ergonomics Reel.\n"
            "Week 2: Desk-setup before/after carousel.\n"
            "Week 3: People Ops team-kit checklist post.\n"
            "Week 4: Specification deep-dive & FAQ story stickers."
        ),
        "budget_allocation_suggestions": (
            "[Proposed Estimate] Allocate 50% to LinkedIn sponsored carousels, 35% to Instagram Reels, and 15% to retargeting visitors."
        ),
        "campaign_success_metrics": (
            "[Proposed Targets] Track CTR, cost per qualified team inquiry (CPL), and product-page conversion rate over a 30-day test."
        ),
    }


def _build_synthetic_pitch_sections() -> dict[str, str]:
    return {
        "personalized_sales_pitch": (
            "Hi [Prospect Name], noticed your engineering team is hiring remotely this quarter. "
            "If you include ergonomic accessories in onboarding kits, AeroStand Pro combines an aluminum laptop riser with built-in cable routing."
        ),
        "short_elevator_pitch": (
            "AeroStand Pro is an anodized aluminum laptop riser (8–19 cm, 6 heights) with rear cable management built for hybrid teams."
        ),
        "detailed_product_pitch": (
            "Unlike lightweight plastic risers that flex during external-keyboard or trackpad use, AeroStand Pro supports laptops up to 17 inches "
            "and 6 kg on a rigid frame with silicone pads, GST invoicing for orders of 5+ units, and a 12-month limited replacement warranty."
        ),
        "sales_email": (
            "Subject: Ergonomic laptop riser option for your remote onboarding kits\n\n"
            "Hi [Name],\n\nAre you finalizing hardware accessories for upcoming hires at [Company]? "
            "AeroStand Pro (₹3,499 standard retail; GST invoices available for 5+ unit team orders) adjusts across 6 heights (8–19 cm) and routes cables cleanly.\n\n"
            "Would a quick spec sheet help?\nBest regards,\nNovaCrest Desk Gear"
        ),
        "whatsapp_followup_message": (
            "Hi [Name], sharing a quick follow-up from NovaCrest Desk Gear—happy to send the AeroStand Pro spec sheet and GST order timeline whenever useful."
        ),
        "product_value_proposition": (
            "Rigid aluminum posture alignment + rear cable channel + 12-month limited warranty in one compact footprint."
        ),
        "customer_benefit_explanation": (
            "Brings laptop displays closer to eye level while freeing workspace underneath for notebooks or compact keyboards."
        ),
        "objection_responses": (
            "- 'Our team already uses external monitors': AeroStand Pro works cleanly alongside dual-screen setups up to 17 inches / 6 kg.\n"
            "- 'What about billing?': GST invoices are supported on team orders of 5 or more units."
        ),
        "closing_statements": (
            "Shall I send over the 1-page specification PDF and confirm estimated dispatch timelines for your team size?"
        ),
        "followup_strategy": (
            "Day 1: Send spec sheet. Day 4: Follow up on team headcount and GST billing details. Day 10: Check procurement timeline."
        ),
    }


def seed_demo_if_empty(db_path: Path | None = None) -> dict[str, Any]:
    """Populate a brand-new empty database with synthetic sample data if configured."""
    if not Settings.AUTO_SEED_DEMO_IF_EMPTY:
        return {"seeded": False, "reason": "auto_seed_disabled"}

    init_db(db_path)
    with db_session(db_path) as conn:
        existing_biz = conn.execute("SELECT COUNT(*) AS c FROM business_profiles").fetchone()["c"]
        if existing_biz > 0:
            return {"seeded": False, "reason": "database_not_empty"}

        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO business_profiles (
                name, industry, product_name, product_description, product_features,
                target_audience, value_proposition, brand_tone, website, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                SYNTHETIC_BUSINESS["name"],
                SYNTHETIC_BUSINESS["industry"],
                SYNTHETIC_BUSINESS["product_name"],
                SYNTHETIC_BUSINESS["product_description"],
                SYNTHETIC_BUSINESS["product_features"],
                SYNTHETIC_BUSINESS["target_audience"],
                SYNTHETIC_BUSINESS["value_proposition"],
                SYNTHETIC_BUSINESS["brand_tone"],
                SYNTHETIC_BUSINESS["website"],
                now,
                now,
            ),
        )
        biz_id = int(cur.lastrowid)
        biz_row = dict(conn.execute("SELECT * FROM business_profiles WHERE id = ?", (biz_id,)).fetchone())

        conn.execute(
            """
            INSERT INTO user_preferences (key, value, updated_at)
            VALUES ('active_business_id', ?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
            """,
            (str(biz_id), now),
        )

        # Synthetic Leads scored dynamically using MarketMind's real deterministic scorer
        sample_leads = [
            {
                "customer_name": "Aarav Mehta (Sample)",
                "email": "aarav.sample@example.invalid",
                "contact_info": "+91-90000-00001",
                "company": "Northstar Cloud Labs",
                "industry": "SaaS Engineering",
                "customer_requirements": "Needs 25 aluminum risers with GST invoice for new hybrid engineers joining next month.",
                "product_interest": "AeroStand Pro Adjustable Riser",
                "budget_range": "₹85,000 approved",
                "previous_interactions": "Completed product demo call and requested team quote",
                "engagement_level": "High",
                "lead_source": "LinkedIn",
                "purchase_intention": "High",
                "follow_up_status": "Qualified",
            },
            {
                "customer_name": "Priya Nair (Sample)",
                "email": "priya.sample@example.invalid",
                "contact_info": "+91-90000-00002",
                "company": "PixelCraft Studio",
                "industry": "Design Agency",
                "customer_requirements": "Evaluating ergonomic laptop stands for 8 studio hot-desks.",
                "product_interest": "AeroStand Pro Adjustable Riser",
                "budget_range": "₹25,000",
                "previous_interactions": "Replied to intro email asking about weight capacity",
                "engagement_level": "Medium",
                "lead_source": "Instagram",
                "purchase_intention": "Medium",
                "follow_up_status": "Contacted",
            },
            {
                "customer_name": "Rohan Kulkarni (Sample)",
                "email": "rohan.sample@example.invalid",
                "contact_info": "",
                "company": "Freelance Consultant",
                "industry": "Consulting",
                "customer_requirements": "Browsing home desk accessories.",
                "product_interest": "Desk setup accessories",
                "budget_range": "TBD",
                "previous_interactions": "None",
                "engagement_level": "Low",
                "lead_source": "Website",
                "purchase_intention": "Low",
                "follow_up_status": "New",
            },
        ]
        for lead in sample_leads:
            scored = compute_transparent_lead_score(lead, biz_row)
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
                    biz_id,
                    lead["customer_name"],
                    lead["email"],
                    lead["contact_info"],
                    lead["company"],
                    lead["industry"],
                    lead["customer_requirements"],
                    lead["product_interest"],
                    lead["budget_range"],
                    lead["previous_interactions"],
                    lead["engagement_level"],
                    lead["lead_source"],
                    lead["purchase_intention"],
                    lead["follow_up_status"],
                    scored["lead_score"],
                    scored["lead_category"],
                    json.dumps(scored["score_breakdown"]),
                    scored["suggested_next_action"],
                    now,
                    now,
                ),
            )

        # Synthetic Campaign + Version
        camp_cur = conn.execute(
            """
            INSERT INTO campaigns (
                business_id, title, product_name, platform, objective, budget, duration, tone, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Active', ?, ?)
            """,
            (
                biz_id,
                "Work Comfortably Anywhere — AeroStand Pro Launch",
                SYNTHETIC_BUSINESS["product_name"],
                "LinkedIn & Instagram",
                "B2B Team Inquiries & D2C Conversions",
                45000.0,
                "30 Days",
                "Consultative",
                now,
                now,
            ),
        )
        camp_id = int(camp_cur.lastrowid)
        sections = _build_synthetic_campaign_sections()
        ver_cur = conn.execute(
            """
            INSERT INTO campaign_versions (
                campaign_id, version_number, input_payload_json, output_sections_json, model_used, notes, created_at
            ) VALUES (?, 1, ?, ?, 'synthetic-demo-seed', 'Initial synthetic demo seed campaign', ?)
            """,
            (
                camp_id,
                json.dumps({"product_name": SYNTHETIC_BUSINESS["product_name"], "budget": 45000}),
                json.dumps(sections),
                now,
            ),
        )
        conn.execute("UPDATE campaigns SET current_version_id = ? WHERE id = ?", (ver_cur.lastrowid, camp_id))

        # Synthetic Sales Pitch
        pitch_sections = _build_synthetic_pitch_sections()
        conn.execute(
            """
            INSERT INTO sales_pitches (
                business_id, title, product_name, customer_type, channel, tone,
                input_payload_json, output_sections_json, model_used, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'Email', 'Consultative', ?, ?, 'synthetic-demo-seed', ?, ?)
            """,
            (
                biz_id,
                "Hybrid Team Hardware Onboarding Pitch",
                SYNTHETIC_BUSINESS["product_name"],
                "IT & People Ops Leads",
                json.dumps({"channel": "Email", "customer_type": "IT & People Ops Leads"}),
                json.dumps(pitch_sections),
                now,
                now,
            ),
        )

        # Synthetic Marketing Performance Records (4 periods so OLS regression & charts populate)
        perf_rows = [
            ("2026-11-10", "Ergonomic Launch Awareness", "Instagram", 10000.0, 42000, 1180, 36, 9, 31491.0),
            ("2026-11-17", "People Ops Carousel Push", "LinkedIn", 14000.0, 29000, 960, 44, 14, 48986.0),
            ("2026-11-24", "High-Intent Search Capture", "Google Search", 12000.0, 18500, 1020, 41, 13, 45487.0),
            ("2026-12-01", "Team Bundle Retargeting", "Email", 6000.0, 12000, 740, 29, 11, 38489.0),
        ]
        for rec in perf_rows:
            conn.execute(
                """
                INSERT INTO marketing_performance_records (
                    business_id, record_date, campaign_name, channel, ad_spend,
                    impressions, clicks, leads_generated, conversions, revenue, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (biz_id, *rec, now),
            )

        # Synthetic Uploaded Document row (chunks indexed lazily when Knowledge Assistant is queried)
        embed_model = Settings.HF_EMBEDDING_MODEL
        coll_suffix = "demo_seed"
        conn.execute(
            """
            INSERT INTO uploaded_documents (
                business_id, filename, file_type, file_size_bytes, chunk_count,
                embedding_model, chroma_collection, content_preview, raw_text, created_at
            ) VALUES (?, ?, 'md', ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                biz_id,
                SYNTHETIC_DOC_FILENAME,
                len(SYNTHETIC_DOC_TEXT.encode("utf-8")),
                embed_model,
                f"mm_biz_{biz_id}_{coll_suffix}",
                SYNTHETIC_DOC_TEXT[:500],
                SYNTHETIC_DOC_TEXT,
                now,
            ),
        )

        # Synthetic Saved Report
        conn.execute(
            """
            INSERT INTO saved_reports (
                business_id, report_type, title, summary, payload_json, created_at
            ) VALUES (?, 'campaign', ?, ?, ?, ?)
            """,
            (
                biz_id,
                "Sample Campaign Plan — AeroStand Pro Launch",
                "Synthetic demo campaign report showcasing formatted sections on ephemeral cloud hosting.",
                json.dumps({"sections": sections, "synthetic_demo": True}),
                now,
            ),
        )

        log_activity(
            conn,
            biz_id,
            "system",
            "demo_seeded",
            "Initialized ephemeral instance with synthetic sample workspace (NovaCrest Desk Gear).",
        )

    logger.info("Initialized empty database with synthetic demo seed (business_id=%s).", biz_id)
    return {"seeded": True, "business_id": biz_id, "business_name": SYNTHETIC_BUSINESS["name"]}
