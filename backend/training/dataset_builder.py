"""Generate a curated, balanced Lead Intent & Qualification benchmark dataset (Hot / Warm / Cold).

Strictly isolated from user CRM tables in backend/data/marketmind.db.
Designed with high lexical and industry diversity across SaaS, D2C Beauty, FinTech,
Healthcare, Logistics, EdTech, Retail, and B2B Services so held-out test evaluation
measures genuine generalization rather than exact string memorization.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

DATASET_DIR = Path(__file__).resolve().parent / "datasets"
DATASET_PATH = DATASET_DIR / "lead_intent_dataset.jsonl"

LABEL_TO_ID = {"Cold": 0, "Warm": 1, "Hot": 2}
ID_TO_LABEL = {v: k for k, v in LABEL_TO_ID.items()}

INDUSTRIES = [
    "B2B SaaS",
    "D2C Skincare",
    "FinTech",
    "EdTech",
    "Supply Chain Logistics",
    "HealthTech",
    "E-Commerce Retail",
    "Manufacturing",
    "Digital Agency",
    "Hospitality Tech",
]

PRODUCTS = [
    "Revenue Analytics Suite",
    "Automated CRM Copilot",
    "Daily Barrier Serum",
    "Invoice Reconciliation Platform",
    "Warehouse Telemetry Hub",
    "Patient Scheduling Portal",
    "Omnichannel Checkout API",
    "Predictive Maintenance AI",
    "Multi-Store POS System",
    "Customer Support Automation",
]

SOURCES = [
    "Inbound Demo Form",
    "LinkedIn Lead Gen",
    "Google Search Ads",
    "Instagram Reel DM",
    "Referral Partner",
    "Organic Blog Download",
    "Webinar Attendee",
    "Trade Expo Scan",
    "Email Newsletter",
    "Facebook Messenger",
]

HOT_BUDGETS = [
    "₹50,000 approved",
    "₹1,20,000 quarterly budget signed off",
    "$15,000 annual budget ready",
    "₹85,000 procurement approved",
    "Budget confirmed by CFO",
    "₹4,000 monthly skincare retail order confirmed",
    "Allocated ₹2,50,000 for Q1 rollout",
    "Enterprise tier budget pre-approved",
    "₹25,000 immediate pilot budget",
    "Purchase order budget ready",
]

HOT_INTERACTIONS = [
    "Completed live product walkthrough and requested final contract pricing.",
    "Attended executive demo yesterday and introduced procurement lead.",
    "Requested payment link and shipping timeline for immediate order.",
    "Completed 14-day trial with 18 active team seats and asked for annual invoice.",
    "Booked follow-up technical security review and asked about onboarding SLA.",
    "Replied twice within an hour asking how soon implementation can start.",
    "Asked for MSA redlines and volume discount schedule for 50 licenses.",
    "Shared exact SKU quantities needed before Friday launch.",
    "Compared two subscription tiers and asked for checkout link today.",
    "Confirmed stakeholder alignment after pricing call this morning.",
]

HOT_REQUIREMENTS = [
    "Needs live deployment this month across 3 regional sales desks.",
    "Looking to replace legacy spreadsheets before next board review in 2 weeks.",
    "Wants immediate first batch delivery and automated GST invoicing.",
    "Requires SSO, audit logs, and team onboarding by Monday.",
    "Actively migrating from competitor platform whose contract expires in 10 days.",
    "Seeking turnkey solution for urgent Q4 campaign attribution.",
    "Needs multi-brand workspace separation and daily analytics exports immediately.",
    "Ready to place initial order once delivery window is confirmed.",
    "Mandated by VP Sales to finalize vendor selection this week.",
    "Needs urgent API integration and dedicated onboarding specialist.",
]

WARM_BUDGETS = [
    "Estimating ₹25,000–₹40,000 pending manager review",
    "Evaluating budget for next quarter",
    "Flexible if ROI case holds",
    "Roughly ₹1,000–₹2,000 trial range",
    "Will request finance allocation next month",
    "Comparing pricing tiers against current tool",
    "Mid-tier package under consideration",
    "Target spend around ₹50,000 subject to approval",
    "Tentative budget set for Q2",
    "Exploring starter vs growth pricing",
]

WARM_INTERACTIONS = [
    "Downloaded product comparison sheet and replied to intro email with two questions.",
    "Attended half of Tuesday webinar and asked about integration timelines.",
    "Engaged with social reel and requested ingredient and usage overview.",
    "Had a brief 10-minute discovery chat; asked to reconnect next Tuesday.",
    "Opened pricing page three times and asked for customer case studies.",
    "Replied on WhatsApp asking how onboarding works for small teams.",
    "Requested product brochure to review with co-founder later this week.",
    "Commented on LinkedIn post asking about CRM sync capabilities.",
    "Signed up for sandbox account and explored dashboard metrics once.",
    "Asked about seasonal bundles and delivery coverage without committing yet.",
]

WARM_REQUIREMENTS = [
    "Exploring options to streamline campaign reporting over the next 2–3 months.",
    "Evaluating whether automated lead scoring fits a 6-person sales team.",
    "Interested in improving uneven ad attribution before next product launch.",
    "Looking for a clearer workflow to manage customer follow-ups next quarter.",
    "Comparing three vendors for ease of setup and training requirements.",
    "Wants to understand routine compatibility and formulation details before buying.",
    "Needs executive summary deck to justify switching tools to leadership.",
    "Considering upgrading once current annual software agreement renews in 60 days.",
    "Researching retention workflows for repeat D2C customers.",
    "Wants proof points and sample workflow walkthroughs before scheduling decision call.",
]

COLD_BUDGETS = [
    "No budget allocated",
    "Unknown",
    "Free tier only",
    "Not planning any spend this year",
    "Zero budget currently",
    "TBD — maybe next fiscal year",
    "Just looking at free resources",
    "No purchasing authority or budget",
    "N/A",
    "Strictly browsing without budget",
]

COLD_INTERACTIONS = [
    "Downloaded free PDF checklist 3 weeks ago; no email replies.",
    "Visited homepage briefly during generic search; bounced after 20 seconds.",
    "Left blank inquiry form with student email for college research.",
    "Unsubscribed from follow-up sequence after viewing free webinar.",
    "Clicked one social ad accidentally; never responded to DM.",
    "Automated bot/newsletter sign-up with no sales touchpoints.",
    "Asked only for a free giveaway sample without product interest.",
    "Attended general industry panel; stated they are not buying software.",
    "Single cold email bounce or auto-responder out-of-office.",
    "No prior interactions logged.",
]

COLD_REQUIREMENTS = [
    "Just researching industry trends for a personal blog post.",
    "Student working on an academic assignment; no commercial need.",
    "Curious about general pricing out of curiosity; no active project.",
    "Already signed a 3-year lock-in contract with an internal tool.",
    "No clear problem statement or timeline shared.",
    "Looking for free open-source templates rather than paid products.",
    "Company frozen all new software purchases until next year.",
    "Generic request with vague message 'send info'.",
    "Seeking employment/internship rather than buying a product.",
    "Outside target service region with incompatible technical stack.",
]


def _format_record_text(
    industry: str,
    product: str,
    source: str,
    intent_signal: str,
    engagement_signal: str,
    budget: str,
    interaction: str,
    requirement: str,
    rng: random.Random,
) -> str:
    """Format rich multi-field lead representation with varied natural phrasing."""
    style = rng.randint(0, 2)
    if style == 0:
        return (
            f"Industry: {industry} | Product Interest: {product} | Source: {source} | "
            f"Purchase Intent: {intent_signal} | Engagement: {engagement_signal} | "
            f"Budget: {budget} | Interactions: {interaction} | Requirements: {requirement}"
        )
    if style == 1:
        return (
            f"Lead from {source} in {industry} interested in {product}. "
            f"Budget status: {budget}. Engagement observed as {engagement_signal} with {intent_signal} purchase intent. "
            f"History: {interaction} Need summary: {requirement}"
        )
    return (
        f"[{industry} / {product}] Channel={source}; Intent={intent_signal}; Engagement={engagement_signal}; "
        f"Budget={budget}. Notes: {requirement} Touchpoints: {interaction}"
    )


def build_curated_dataset(
    samples_per_class: int = 120,
    seed: int = 42,
    output_path: Path = DATASET_PATH,
) -> list[dict[str, Any]]:
    """Build and persist a balanced curated JSONL dataset (default 360 samples)."""
    rng = random.Random(seed)
    records: list[dict[str, Any]] = []
    seen_texts: set[str] = set()

    configs = [
        ("Hot", ["High", "Urgent / Ready", "Immediate"], ["High", "Active / Responsive"], HOT_BUDGETS, HOT_INTERACTIONS, HOT_REQUIREMENTS),
        ("Warm", ["Medium", "Evaluating", "Considering"], ["Medium", "Moderate"], WARM_BUDGETS, WARM_INTERACTIONS, WARM_REQUIREMENTS),
        ("Cold", ["Low", "None / Passive", "Early"], ["Low", "Minimal"], COLD_BUDGETS, COLD_INTERACTIONS, COLD_REQUIREMENTS),
    ]

    for label, intents, engagements, budgets, interactions, reqs in configs:
        count = 0
        attempts = 0
        while count < samples_per_class and attempts < samples_per_class * 20:
            attempts += 1
            text = _format_record_text(
                industry=rng.choice(INDUSTRIES),
                product=rng.choice(PRODUCTS),
                source=rng.choice(SOURCES),
                intent_signal=rng.choice(intents),
                engagement_signal=rng.choice(engagements),
                budget=rng.choice(budgets),
                interaction=rng.choice(interactions),
                requirement=rng.choice(reqs),
                rng=rng,
            )
            if text in seen_texts:
                continue
            seen_texts.add(text)
            records.append(
                {
                    "id": len(records) + 1,
                    "text": text,
                    "label": LABEL_TO_ID[label],
                    "label_name": label,
                }
            )
            count += 1

    rng.shuffle(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return records


if __name__ == "__main__":
    rows = build_curated_dataset()
    print(f"Generated {len(rows)} curated lead-intent records at {DATASET_PATH}")
