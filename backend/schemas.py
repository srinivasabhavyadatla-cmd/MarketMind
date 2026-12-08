"""Pydantic v2 request and response schemas for MarketMind FastAPI OpenAPI contracts.

Every schema reflects the exact runtime payload fields and validation rules
implemented by `routes/api.py`, `models/repository.py`, and `services/*.py`
without inventing extra required fields or breaking existing response shapes.
"""

from __future__ import annotations

from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field


def _blank_to_none(val: Any) -> Any:
    if isinstance(val, str) and not val.strip():
        return None
    return val


OptionalFloatInput = Annotated[float | None, BeforeValidator(_blank_to_none)]
OptionalIntInput = Annotated[int | None, BeforeValidator(_blank_to_none)]


class _FlexibleModel(BaseModel):
    model_config = ConfigDict(extra="allow")


# ---------------------------------------------------------------------------
# Common & System Schemas
# ---------------------------------------------------------------------------


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(_FlexibleModel):
    status: str
    service: str
    groq_configured: bool
    default_groq_model: str
    hf_embedding_model: str
    database_backend: str
    vector_database: str


class ReadinessResponse(_FlexibleModel):
    status: str
    database: str
    checks: dict[str, Any] = Field(default_factory=dict)


class DeleteResponse(_FlexibleModel):
    deleted: bool
    id: int


class AiModelsResponse(_FlexibleModel):
    groq_configured: bool
    models: list[Any]
    default_model: str


class PreferencesResponse(_FlexibleModel):
    preferences: dict[str, Any]


class PreferencesUpdateRequest(_FlexibleModel):
    """Non-empty JSON object of allowed non-sensitive workspace/AI preferences."""

    active_business_id: OptionalIntInput = None
    preferred_tone: str | None = None
    currency: str | None = Field(default=None, description="INR, USD, EUR, or GBP")
    groq_model: str | None = None
    hf_embedding_model: str | None = None
    theme_preferences: str | None = None


class BusinessScopeRequest(_FlexibleModel):
    business_id: OptionalIntInput = None


# ---------------------------------------------------------------------------
# Business Profiles
# ---------------------------------------------------------------------------


class BusinessCreateRequest(_FlexibleModel):
    name: str = Field(..., description="Business name (required, max 200 chars)")
    industry: str | None = None
    product_name: str | None = None
    product_description: str | None = None
    product_features: str | None = None
    target_audience: str | None = None
    value_proposition: str | None = None
    brand_tone: str | None = "Professional"
    website: str | None = None


class BusinessUpdateRequest(_FlexibleModel):
    name: str | None = None
    industry: str | None = None
    product_name: str | None = None
    product_description: str | None = None
    product_features: str | None = None
    target_audience: str | None = None
    value_proposition: str | None = None
    brand_tone: str | None = None
    website: str | None = None


class BusinessesResponse(_FlexibleModel):
    businesses: list[dict[str, Any]]


class BusinessResponse(_FlexibleModel):
    business: dict[str, Any]


# ---------------------------------------------------------------------------
# Module 1: Dashboard
# ---------------------------------------------------------------------------


class DashboardResponse(_FlexibleModel):
    business: dict[str, Any]
    kpis: dict[str, Any]


# ---------------------------------------------------------------------------
# Module 2: Campaigns
# ---------------------------------------------------------------------------


class CampaignGenerateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    use_business_profile: bool = True
    business_name: str | None = None
    product_name: str | None = None
    product_description: str | None = None
    product_features: str | None = None
    target_audience: str | None = None
    customer_demographics: str | None = None
    marketing_objective: str = Field(..., description="Marketing objective (required, max 1000 chars)")
    budget: OptionalFloatInput = 0.0
    currency: str | None = None
    duration: str | None = "4 weeks"
    platform: str | None = "Instagram"
    tone: str | None = None
    additional_instructions: str | None = None


class CampaignEditRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    sections: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = "Edited campaign content"
    create_new_version: bool = True


class RegenerateSectionRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    section_key: str | None = None
    instructions: str | None = None


class CampaignsResponse(_FlexibleModel):
    campaigns: list[dict[str, Any]]


class CampaignResponse(_FlexibleModel):
    campaign: dict[str, Any]


class CampaignCompareResponse(_FlexibleModel):
    campaign_id: int


# ---------------------------------------------------------------------------
# Module 3: Sales Pitches
# ---------------------------------------------------------------------------


class SalesPitchGenerateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    use_business_profile: bool = True
    product_name: str | None = None
    product_description: str | None = None
    customer_type: str = Field(..., description="Target customer segment (required, max 500 chars)")
    customer_requirements: str = Field(..., description="Customer requirements (required, max 2000 chars)")
    customer_problems: str | None = None
    sales_objective: str = Field(..., description="Sales objective (required, max 1000 chars)")
    channel: str | None = "Email"
    tone: str | None = "Consultative"
    currency: str | None = None


class SalesPitchUpdateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    sections: dict[str, Any]
    title: str | None = None


class PitchesResponse(_FlexibleModel):
    pitches: list[dict[str, Any]]


class PitchResponse(_FlexibleModel):
    pitch: dict[str, Any]


# ---------------------------------------------------------------------------
# Module 4: Lead Intelligence
# ---------------------------------------------------------------------------


class LeadCreateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    customer_name: str = Field(..., description="Lead customer name (required, max 200 chars)")
    email: str | None = None
    contact_info: str | None = None
    company: str | None = None
    industry: str | None = None
    customer_requirements: str | None = None
    product_interest: str | None = None
    budget_range: str | None = None
    previous_interactions: str | None = None
    engagement_level: str | None = "Medium"
    lead_source: str | None = None
    purchase_intention: str | None = "Medium"
    follow_up_status: str | None = "New"


class LeadUpdateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    customer_name: str | None = None
    email: str | None = None
    contact_info: str | None = None
    company: str | None = None
    industry: str | None = None
    customer_requirements: str | None = None
    product_interest: str | None = None
    budget_range: str | None = None
    previous_interactions: str | None = None
    engagement_level: str | None = None
    lead_source: str | None = None
    purchase_intention: str | None = None
    follow_up_status: str | None = None


class LeadsResponse(_FlexibleModel):
    leads: list[dict[str, Any]]


class LeadResponse(_FlexibleModel):
    lead: dict[str, Any]


class CsvImportResponse(_FlexibleModel):
    imported_count: int
    duplicates_skipped: int = 0
    skipped_count: int = 0
    errors: list[dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Module 5: Marketing Analytics
# ---------------------------------------------------------------------------


class AnalyticsRecordCreateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    record_date: str | None = None
    date: str | None = None
    campaign_name: str = Field(..., description="Campaign name (required, max 200 chars)")
    channel: str = Field(..., description="Marketing channel (required, max 150 chars)")
    ad_spend: OptionalFloatInput = 0.0
    impressions: OptionalIntInput = 0
    clicks: OptionalIntInput = 0
    leads_generated: OptionalIntInput = 0
    conversions: OptionalIntInput = 0
    revenue: OptionalFloatInput = 0.0


class AnalyticsRecordUpdateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    record_date: str | None = None
    date: str | None = None
    campaign_name: str | None = None
    channel: str | None = None
    ad_spend: OptionalFloatInput = None
    impressions: OptionalIntInput = None
    clicks: OptionalIntInput = None
    leads_generated: OptionalIntInput = None
    conversions: OptionalIntInput = None
    revenue: OptionalFloatInput = None


class AnalyticsExplainRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    start_date: str | None = None
    end_date: str | None = None
    channel: str | None = None


class AnalyticsRecordResponse(_FlexibleModel):
    record: dict[str, Any]


class AnalyticsResponse(_FlexibleModel):
    has_data: bool
    overview: dict[str, Any] = Field(default_factory=dict)
    records: list[dict[str, Any]] = Field(default_factory=list)


class AnalyticsExplainResponse(_FlexibleModel):
    explanation: Any = None


# ---------------------------------------------------------------------------
# Module 6: RAG Knowledge Assistant
# ---------------------------------------------------------------------------


class RagReindexRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    embedding_model: str | None = None


class RagAskRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    question: str | None = None
    top_k: OptionalIntInput = 5
    history: list[dict[str, Any]] | None = None


class DocumentsResponse(_FlexibleModel):
    documents: list[dict[str, Any]]


class DocumentResponse(_FlexibleModel):
    document: dict[str, Any]


class ReindexAllResponse(_FlexibleModel):
    reindexed_count: int
    documents: list[dict[str, Any]] = Field(default_factory=list)


class RagAskResponse(_FlexibleModel):
    answer: str
    sources: list[dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Saved Reports
# ---------------------------------------------------------------------------


class ReportCreateRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    report_type: str = Field(..., description="campaign, pitch, analytics, lead_audit, or rag_summary")
    title: str = Field(..., description="Report title (required, max 250 chars)")
    summary: str | None = None
    payload: dict[str, Any] | list[Any] = Field(default_factory=dict)


class ReportRenameRequest(_FlexibleModel):
    business_id: OptionalIntInput = None
    title: str | None = None


class ReportsResponse(_FlexibleModel):
    reports: list[dict[str, Any]]


class ReportResponse(_FlexibleModel):
    report: dict[str, Any]
