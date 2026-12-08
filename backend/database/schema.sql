PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS business_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    industry TEXT NOT NULL DEFAULT '',
    product_name TEXT NOT NULL DEFAULT '',
    product_description TEXT NOT NULL DEFAULT '',
    product_features TEXT NOT NULL DEFAULT '',
    target_audience TEXT NOT NULL DEFAULT '',
    value_proposition TEXT NOT NULL DEFAULT '',
    brand_tone TEXT NOT NULL DEFAULT 'Professional',
    website TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_preferences (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS leads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    customer_name TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    contact_info TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    industry TEXT NOT NULL DEFAULT '',
    customer_requirements TEXT NOT NULL DEFAULT '',
    product_interest TEXT NOT NULL DEFAULT '',
    budget_range TEXT NOT NULL DEFAULT '',
    previous_interactions TEXT NOT NULL DEFAULT '',
    engagement_level TEXT NOT NULL DEFAULT 'Medium',
    lead_source TEXT NOT NULL DEFAULT '',
    purchase_intention TEXT NOT NULL DEFAULT 'Medium',
    follow_up_status TEXT NOT NULL DEFAULT 'New',
    lead_score INTEGER NOT NULL DEFAULT 0,
    lead_category TEXT NOT NULL DEFAULT 'Cold',
    score_breakdown_json TEXT NOT NULL DEFAULT '{}',
    suggested_next_action TEXT NOT NULL DEFAULT '',
    ai_followup_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_leads_business_id ON leads(business_id);
CREATE INDEX IF NOT EXISTS idx_leads_category ON leads(lead_category);
CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at);

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    product_name TEXT NOT NULL DEFAULT '',
    platform TEXT NOT NULL DEFAULT 'Multi-Channel',
    objective TEXT NOT NULL DEFAULT '',
    budget REAL NOT NULL DEFAULT 0,
    duration TEXT NOT NULL DEFAULT '',
    tone TEXT NOT NULL DEFAULT 'Professional',
    status TEXT NOT NULL DEFAULT 'Draft',
    current_version_id INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_campaigns_business_id ON campaigns(business_id);

CREATE TABLE IF NOT EXISTS campaign_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    campaign_id INTEGER NOT NULL,
    version_number INTEGER NOT NULL,
    input_payload_json TEXT NOT NULL,
    output_sections_json TEXT NOT NULL,
    model_used TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_campaign_versions_campaign_id ON campaign_versions(campaign_id);

CREATE TABLE IF NOT EXISTS sales_pitches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    product_name TEXT NOT NULL DEFAULT '',
    customer_type TEXT NOT NULL DEFAULT '',
    channel TEXT NOT NULL DEFAULT 'Email',
    tone TEXT NOT NULL DEFAULT 'Consultative',
    input_payload_json TEXT NOT NULL,
    output_sections_json TEXT NOT NULL,
    model_used TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sales_pitches_business_id ON sales_pitches(business_id);

CREATE TABLE IF NOT EXISTS marketing_performance_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    record_date TEXT NOT NULL,
    campaign_name TEXT NOT NULL,
    channel TEXT NOT NULL,
    ad_spend REAL NOT NULL DEFAULT 0,
    impressions INTEGER NOT NULL DEFAULT 0,
    clicks INTEGER NOT NULL DEFAULT 0,
    leads_generated INTEGER NOT NULL DEFAULT 0,
    conversions INTEGER NOT NULL DEFAULT 0,
    revenue REAL NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_mkt_perf_business_date ON marketing_performance_records(business_id, record_date);

CREATE TABLE IF NOT EXISTS historical_sales_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    record_date TEXT NOT NULL,
    product_or_segment TEXT NOT NULL DEFAULT 'General',
    channel TEXT NOT NULL DEFAULT 'Direct',
    units_sold INTEGER NOT NULL DEFAULT 0,
    revenue REAL NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_sales_hist_business_date ON historical_sales_records(business_id, record_date);

CREATE TABLE IF NOT EXISTS uploaded_documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    embedding_model TEXT NOT NULL,
    chroma_collection TEXT NOT NULL,
    content_preview TEXT NOT NULL DEFAULT '',
    raw_text TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_docs_business_id ON uploaded_documents(business_id);

CREATE TABLE IF NOT EXISTS saved_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER NOT NULL,
    report_type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL DEFAULT '',
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_reports_business_id ON saved_reports(business_id);

CREATE TABLE IF NOT EXISTS activity_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    business_id INTEGER,
    module TEXT NOT NULL,
    action TEXT NOT NULL,
    description TEXT NOT NULL,
    is_ai_recommendation INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (business_id) REFERENCES business_profiles(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_activity_business_date ON activity_logs(business_id, created_at);
