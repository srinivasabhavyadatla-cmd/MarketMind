import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  BookmarkPlus,
  Edit3,
  Filter,
  Lightbulb,
  LineChart as LineChartIcon,
  PieChart,
  Plus,
  RefreshCw,
  Sparkles,
  Target,
  Trash2,
  TrendingUp,
  Upload,
} from 'lucide-react';
import { api } from '../services/api';
import { useWorkspace } from '../hooks/useWorkspace';
import { useToast } from '../hooks/useToast';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Field,
  Input,
  LoadingBlock,
  Modal,
  Select,
  StatCard,
} from '../components/UI';
import {
  GroupedComparisonBarChart,
  RatesComparisonChart,
  RoasBarChart,
  SingleMetricTrendChart,
} from '../components/Charts';
import { RichContent, toReadablePlainText } from '../components/RichContent';
import { formatCurrency } from '../utils/currency';

const EMPTY_RECORD = {
  date: new Date().toISOString().slice(0, 10),
  campaign_name: '',
  channel: 'Instagram',
  ad_spend: '',
  impressions: '',
  clicks: '',
  leads_generated: '',
  conversions: '',
  revenue: '',
};

const CHANNEL_SUGGESTIONS = [
  'Instagram',
  'Meta Ads',
  'Google Ads',
  'LinkedIn',
  'Email',
  'YouTube',
  'SEO / Organic',
  'WhatsApp',
];

const ANALYTICS_CARD_META = [
  {
    canonical: 'Performance Summary',
    aliases: ['performance summary', 'executive summary', 'overview', 'summary'],
    badge: 'Executive Read',
    badgeVariant: 'blue',
    border: 'border-blue-200/80',
    headerBg: 'bg-blue-50/70',
    icon: BarChart3,
    iconColor: 'text-blue-600',
  },
  {
    canonical: "What's Working",
    aliases: ["what's working", 'whats working', 'positive observations', 'strengths', 'wins'],
    badge: 'Strengths',
    badgeVariant: 'success',
    border: 'border-emerald-200/80',
    headerBg: 'bg-emerald-50/70',
    icon: TrendingUp,
    iconColor: 'text-emerald-600',
  },
  {
    canonical: 'Areas to Improve',
    aliases: ['areas to improve', 'areas for improvement', 'risks', 'weaknesses', 'underperformance'],
    badge: 'Attention Needed',
    badgeVariant: 'warning',
    border: 'border-amber-200/80',
    headerBg: 'bg-amber-50/70',
    icon: AlertTriangle,
    iconColor: 'text-amber-600',
  },
  {
    canonical: 'Opportunities',
    aliases: ['opportunities', 'marketing opportunities', 'growth opportunities', 'upside'],
    badge: 'Growth',
    badgeVariant: 'blue',
    border: 'border-indigo-200/80',
    headerBg: 'bg-indigo-50/70',
    icon: Target,
    iconColor: 'text-indigo-600',
  },
  {
    canonical: 'Recommended Experiments',
    aliases: ['recommended experiments', 'experiments', 'tests', 'a/b tests'],
    badge: 'Next Tests',
    badgeVariant: 'neutral',
    border: 'border-slate-200',
    headerBg: 'bg-slate-50',
    icon: Lightbulb,
    iconColor: 'text-amber-500',
  },
  {
    canonical: 'Budget Recommendations',
    aliases: ['budget recommendations', 'budget suggestions', 'budget allocation', 'budget'],
    badge: 'Allocation',
    badgeVariant: 'success',
    border: 'border-teal-200/80',
    headerBg: 'bg-teal-50/70',
    icon: PieChart,
    iconColor: 'text-teal-600',
  },
];

function splitAnalyticsSections(markdownText) {
  const raw = String(markdownText || '').trim();
  if (!raw) return [];
  const lines = raw.split(/\r?\n/);
  const sections = [];
  let current = null;

  for (const line of lines) {
    const match = line.trim().match(/^#{1,3}\s+(.+)$/);
    if (match) {
      if (current) sections.push(current);
      const rawTitle = match[1].replace(/\*\*/g, '').trim();
      const lower = rawTitle.toLowerCase();
      const matched = ANALYTICS_CARD_META.find((m) =>
        m.aliases.some((alias) => lower.includes(alias)),
      );
      current = {
        title: matched ? matched.canonical : rawTitle,
        meta: matched || null,
        bodyLines: [],
      };
    } else if (current) {
      current.bodyLines.push(line);
    } else if (line.trim()) {
      current = {
        title: 'Performance Summary',
        meta: ANALYTICS_CARD_META[0],
        bodyLines: [line],
      };
    }
  }
  if (current) sections.push(current);
  return sections.filter((s) => s.bodyLines.some((l) => l.trim()));
}

export function MarketingAnalyticsPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, currency } = useWorkspace();
  const toast = useToast();

  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState({ start_date: '', end_date: '', channel: '', campaign_name: '' });

  const [roasScope, setRoasScope] = useState('channel');
  const [ratesScope, setRatesScope] = useState('channel');

  const [recordModalOpen, setRecordModalOpen] = useState(false);
  const [editingRecord, setEditingRecord] = useState(null);
  const [recordForm, setRecordForm] = useState(EMPTY_RECORD);
  const [savingRecord, setSavingRecord] = useState(false);

  const [csvModalOpen, setCsvModalOpen] = useState(false);
  const [csvFile, setCsvFile] = useState(null);
  const [importingCsv, setImportingCsv] = useState(false);

  const [aiBriefing, setAiBriefing] = useState(null);
  const [explainingAi, setExplainingAi] = useState(false);

  const loadAnalytics = useCallback(
    async (activeFilters = filters) => {
      if (!activeBusinessId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const res = await api.getAnalytics(activeBusinessId, activeFilters);
        setAnalytics(res);
      } catch (err) {
        toast.error(err.message || 'Failed to load marketing analytics.');
      } finally {
        setLoading(false);
      }
    },
    [activeBusinessId, filters, toast],
  );

  useEffect(() => {
    setAiBriefing(null);
    setAnalytics(null);
    loadAnalytics(filters);
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  const openAddModal = () => {
    setEditingRecord(null);
    setRecordForm({
      ...EMPTY_RECORD,
      date: new Date().toISOString().slice(0, 10),
    });
    setRecordModalOpen(true);
  };

  const openEditModal = (rec) => {
    setEditingRecord(rec);
    setRecordForm({
      date: rec.record_date || rec.date || '',
      campaign_name: rec.campaign_name || '',
      channel: rec.channel || 'Instagram',
      ad_spend: String(rec.ad_spend ?? 0),
      impressions: String(rec.impressions ?? 0),
      clicks: String(rec.clicks ?? 0),
      leads_generated: String(rec.leads_generated ?? 0),
      conversions: String(rec.conversions ?? 0),
      revenue: String(rec.revenue ?? 0),
    });
    setRecordModalOpen(true);
  };

  const handleSaveRecord = async (e) => {
    e.preventDefault();
    if (!activeBusinessId) return;
    setSavingRecord(true);
    try {
      const payload = {
        record_date: recordForm.date,
        campaign_name: recordForm.campaign_name.trim(),
        channel: recordForm.channel.trim(),
        ad_spend: Number(recordForm.ad_spend || 0),
        impressions: Number(recordForm.impressions || 0),
        clicks: Number(recordForm.clicks || 0),
        leads_generated: Number(recordForm.leads_generated || 0),
        conversions: Number(recordForm.conversions || 0),
        revenue: Number(recordForm.revenue || 0),
      };
      if (editingRecord) {
        await api.updateAnalyticsRecord(editingRecord.id, activeBusinessId, payload);
        toast.success('Analytics record updated.');
      } else {
        await api.addAnalyticsRecord(activeBusinessId, payload);
        toast.success('Analytics record added.');
      }
      setRecordModalOpen(false);
      await loadAnalytics(filters);
    } catch (err) {
      toast.error(err.message || 'Failed to save analytics record.');
    } finally {
      setSavingRecord(false);
    }
  };

  const handleDeleteRecord = async (id) => {
    if (!activeBusinessId) return;
    try {
      await api.deleteAnalyticsRecord(id, activeBusinessId);
      toast.success('Record deleted.');
      await loadAnalytics(filters);
    } catch (err) {
      toast.error(err.message || 'Failed to delete record.');
    }
  };

  const handleImportCsv = async (e) => {
    e.preventDefault();
    if (!csvFile || !activeBusinessId) return;
    setImportingCsv(true);
    try {
      const res = await api.importAnalyticsCsv(activeBusinessId, csvFile);
      toast.success(`Imported ${res.inserted_count ?? res.imported_count ?? 0} analytics rows.`);
      setCsvModalOpen(false);
      setCsvFile(null);
      await loadAnalytics(filters);
    } catch (err) {
      toast.error(err.message || 'Failed to import CSV.');
    } finally {
      setImportingCsv(false);
    }
  };

  const handleExplainAi = async () => {
    if (!activeBusinessId) return;
    setExplainingAi(true);
    try {
      const res = await api.explainAnalytics(activeBusinessId, filters);
      setAiBriefing(res);
      toast.success('Groq AI performance briefing generated.');
    } catch (err) {
      toast.error(err.message || 'Failed to generate AI analytics explanation.');
    } finally {
      setExplainingAi(false);
    }
  };

  const handleSaveReport = async () => {
    if (!activeBusinessId || !analytics) return;
    try {
      await api.createReport(activeBusinessId, {
        title: `${activeBusiness?.name || 'Business'} Analytics Snapshot (${new Date().toISOString().slice(0, 10)})`,
        report_type: 'analytics',
        summary: `Revenue ${formatCurrency(analytics.overview?.revenue, currency, 0)} · Spend ${formatCurrency(analytics.overview?.ad_spend, currency, 0)} · ROAS ${analytics.overview?.roas ?? 'N/A'}x`,
        payload: {
          overview: analytics.overview,
          by_channel: analytics.by_channel,
          by_campaign: analytics.by_campaign,
          predictions: analytics.predictions,
          ai_explanation: aiBriefing?.explanation || '',
        },
      });
      toast.success('Analytics report archived to Saved Reports.');
    } catch (err) {
      toast.error(err.message || 'Failed to save analytics report.');
    }
  };

  const parsedAiSections = useMemo(
    () => splitAnalyticsSections(aiBriefing?.explanation),
    [aiBriefing],
  );

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={TrendingUp}
        title="No Active Business"
        description="Select or create a business profile in Settings before tracking marketing analytics."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  if (loading && !analytics) {
    return <LoadingBlock message="Loading marketing performance analytics..." />;
  }

  const overview = analytics?.overview || {};
  const records = analytics?.records || [];
  const timeSeries = analytics?.time_series || [];
  const byChannel = analytics?.by_channel || [];
  const byCampaign = analytics?.by_campaign || [];
  const underperforming = analytics?.underperforming_channels || [];
  const predictions = analytics?.predictions || {};

  const uniqueChannels = Array.from(new Set(records.map((r) => r.channel).filter(Boolean)));
  const uniqueCampaigns = Array.from(new Set(records.map((r) => r.campaign_name).filter(Boolean)));

  return (
    <div className="space-y-6">
      {/* Page Header & Action Toolbar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Marketing Intelligence & Predictive Analytics
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">{currency}</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Real campaign metrics, multi-dimensional visual trends, statistical forecasts, and Groq AI strategic diagnosis.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => setCsvModalOpen(true)}>
            <Upload className="w-4 h-4" /> Import CSV
          </Button>
          <Button variant="secondary" size="sm" onClick={handleSaveReport} disabled={!analytics?.has_data}>
            <BookmarkPlus className="w-4 h-4" /> Save Report
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleExplainAi}
            loading={explainingAi}
            disabled={!analytics?.has_data}
          >
            <Sparkles className="w-4 h-4 text-blue-600" /> Explain with Groq AI
          </Button>
          <Button size="sm" onClick={openAddModal}>
            <Plus className="w-4 h-4" /> Add Record
          </Button>
        </div>
      </div>

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-500 pb-2 pr-1">
            <Filter className="w-3.5 h-3.5" /> Filters
          </div>
          <div className="w-36">
            <Field label="Start Date">
              <Input
                type="date"
                value={filters.start_date}
                onChange={(e) => setFilters((f) => ({ ...f, start_date: e.target.value }))}
              />
            </Field>
          </div>
          <div className="w-36">
            <Field label="End Date">
              <Input
                type="date"
                value={filters.end_date}
                onChange={(e) => setFilters((f) => ({ ...f, end_date: e.target.value }))}
              />
            </Field>
          </div>
          <div className="w-40">
            <Field label="Channel">
              <Select
                value={filters.channel}
                onChange={(e) => setFilters((f) => ({ ...f, channel: e.target.value }))}
              >
                <option value="">All Channels</option>
                {uniqueChannels.map((ch) => (
                  <option key={ch} value={ch}>
                    {ch}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <div className="w-48">
            <Field label="Campaign">
              <Select
                value={filters.campaign_name}
                onChange={(e) => setFilters((f) => ({ ...f, campaign_name: e.target.value }))}
              >
                <option value="">All Campaigns</option>
                {uniqueCampaigns.map((cp) => (
                  <option key={cp} value={cp}>
                    {cp}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={() => loadAnalytics(filters)} loading={loading}>
              Apply Filters
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                const cleared = { start_date: '', end_date: '', channel: '', campaign_name: '' };
                setFilters(cleared);
                loadAnalytics(cleared);
              }}
            >
              <RefreshCw className="w-3.5 h-3.5" /> Reset
            </Button>
          </div>
        </div>
      </Card>

      {/* Calculated Metrics KPI Row (Strictly separated from AI text) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Total Revenue"
          value={formatCurrency(overview.revenue ?? 0, currency, 0)}
          subtitle={`${overview.records_count ?? 0} performance record(s)`}
          icon={TrendingUp}
          accent="emerald"
        />
        <StatCard
          label="Advertising Spend"
          value={formatCurrency(overview.ad_spend ?? 0, currency, 0)}
          subtitle={`ROAS: ${overview.roas !== null && overview.roas !== undefined ? `${overview.roas}x` : 'N/A'}`}
          icon={LineChartIcon}
          accent="amber"
        />
        <StatCard
          label="CTR & Lead Conv. Rate"
          value={`${overview.ctr_percent ?? 0}% / ${overview.lead_conversion_rate_percent ?? 0}%`}
          subtitle={`${Number(overview.clicks ?? 0).toLocaleString()} clicks · ${overview.leads_generated ?? 0} leads`}
          icon={Target}
          accent="blue"
        />
        <StatCard
          label="Acquisition Cost (CAC)"
          value={overview.cac !== null && overview.cac !== undefined ? formatCurrency(overview.cac, currency) : 'N/A'}
          subtitle={`CPL: ${overview.cost_per_lead !== null && overview.cost_per_lead !== undefined ? formatCurrency(overview.cost_per_lead, currency) : 'N/A'} · ${overview.conversions ?? 0} conv`}
          icon={BarChart3}
          accent="slate"
        />
      </div>

      {/* Underperforming Channel Flag */}
      {underperforming.length > 0 && (
        <Card className="p-4 border-amber-200 bg-amber-50/70">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-amber-900">
                Underperforming Channel Alert ({underperforming.length})
              </p>
              <div className="text-xs text-amber-800 space-y-1">
                {underperforming.map((u) => (
                  <p key={u.channel}>
                    <strong>{u.channel}</strong>: ROAS {u.roas ?? 'N/A'}x · CTR {u.ctr_percent ?? 0}% · {u.reason || 'Below break-even efficiency threshold.'}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* ALL 7 REQUIRED VISUAL CHARTS */}
      <div className="space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Performance Visualizations</h2>
            <p className="text-xs text-slate-500">
              All graphs update dynamically from SQLite records and reflect your active date, channel, and currency settings.
            </p>
          </div>
          <Badge variant="neutral">{timeSeries.length} Date Bucket(s)</Badge>
        </div>

        {/* Row 1: A. Revenue Trend, B. Advertising Spend Trend, C. Conversion Trend */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card className="p-5">
            <div className="mb-3">
              <h3 className="text-sm font-semibold text-slate-900">Revenue Trend</h3>
              <p className="text-xs text-slate-500 mt-0.5">Revenue trajectory by reporting date ({currency}).</p>
            </div>
            <SingleMetricTrendChart
              data={timeSeries}
              dataKey="revenue"
              label="Revenue"
              currency={currency}
              isCurrency
              color="#2563eb"
              variant="line"
            />
          </Card>

          <Card className="p-5">
            <div className="mb-3">
              <h3 className="text-sm font-semibold text-slate-900">Advertising Spend Trend</h3>
              <p className="text-xs text-slate-500 mt-0.5">Ad spend trajectory by reporting date ({currency}).</p>
            </div>
            <SingleMetricTrendChart
              data={timeSeries}
              dataKey="ad_spend"
              label="Ad Spend"
              currency={currency}
              isCurrency
              color="#f59e0b"
              variant="line"
            />
          </Card>

          <Card className="p-5">
            <div className="mb-3">
              <h3 className="text-sm font-semibold text-slate-900">Conversion Trend</h3>
              <p className="text-xs text-slate-500 mt-0.5">Conversions achieved per reporting date.</p>
            </div>
            <SingleMetricTrendChart
              data={timeSeries}
              dataKey="conversions"
              label="Conversions"
              currency={currency}
              isCurrency={false}
              color="#10b981"
              variant="bar"
            />
          </Card>
        </div>

        {/* Row 2: D. Channel Performance Comparison & E. Campaign Performance Comparison */}
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card className="p-6">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Channel Performance Comparison
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Grouped comparison of Revenue vs Advertising Spend across marketing channels ({currency}).
              </p>
            </div>
            <GroupedComparisonBarChart
              data={byChannel}
              labelKey="channel"
              currency={currency}
            />
          </Card>

          <Card className="p-6">
            <div className="mb-4">
              <h3 className="text-base font-semibold text-slate-900">
                Campaign Performance Comparison
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Revenue vs Advertising Spend per campaign ({currency}).
              </p>
            </div>
            <GroupedComparisonBarChart
              data={byCampaign}
              labelKey="campaign_name"
              currency={currency}
            />
          </Card>
        </div>

        {/* Row 3: F. ROAS Comparison & G. CTR and Lead Conversion Rate */}
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <Card className="p-6">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">ROAS Comparison</h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Return on Ad Spend (x) relative to 1.0x break-even line.
                </p>
              </div>
              <div className="flex items-center gap-1 bg-slate-100 rounded-lg p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setRoasScope('channel')}
                  className={`px-2.5 py-1 rounded-md font-medium cursor-pointer ${
                    roasScope === 'channel' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  Channels
                </button>
                <button
                  type="button"
                  onClick={() => setRoasScope('campaign')}
                  className={`px-2.5 py-1 rounded-md font-medium cursor-pointer ${
                    roasScope === 'campaign' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  Campaigns
                </button>
              </div>
            </div>
            <RoasBarChart
              data={roasScope === 'channel' ? byChannel : byCampaign}
              labelKey={roasScope === 'channel' ? 'channel' : 'campaign_name'}
            />
          </Card>

          <Card className="p-6">
            <div className="flex items-start justify-between gap-3 mb-4">
              <div>
                <h3 className="text-base font-semibold text-slate-900">
                  CTR and Lead Conversion Rate
                </h3>
                <p className="text-xs text-slate-500 mt-0.5">
                  Side-by-side comparison of Click-Through Rate (%) and Lead Conversion Rate (%).
                </p>
              </div>
              <div className="flex items-center gap-1 bg-slate-100 rounded-lg p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setRatesScope('channel')}
                  className={`px-2.5 py-1 rounded-md font-medium cursor-pointer ${
                    ratesScope === 'channel' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  Channels
                </button>
                <button
                  type="button"
                  onClick={() => setRatesScope('campaign')}
                  className={`px-2.5 py-1 rounded-md font-medium cursor-pointer ${
                    ratesScope === 'campaign' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  Campaigns
                </button>
              </div>
            </div>
            <RatesComparisonChart
              data={ratesScope === 'channel' ? byChannel : byCampaign}
              labelKey={ratesScope === 'channel' ? 'channel' : 'campaign_name'}
            />
          </Card>
        </div>
      </div>

      {/* Predictive Forecasting Section */}
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Statistical Predictive Forecast (OLS Trend)
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Calculated from multi-period SQLite history without inventing synthetic data.
            </p>
          </div>
          <Badge variant={predictions.sufficient_data ? 'success' : 'warning'}>
            {predictions.sufficient_data ? 'Forecast Active' : 'More History Needed'}
          </Badge>
        </div>

        {!predictions.sufficient_data ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-4 text-sm text-slate-600">
            {predictions.message ||
              predictions.reason ||
              `At least ${predictions.minimum_periods_required || 3} distinct reporting dates are required to compute statistical revenue and conversion projections.`}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Projected Next Revenue</span>
                <span className="capitalize text-emerald-700 font-semibold">
                  {predictions.revenue_forecast?.trend_direction || ''}
                </span>
              </div>
              <div className="mt-1 text-xl font-bold font-mono text-slate-900">
                {formatCurrency(
                  predictions.revenue_forecast?.forecast_next_periods?.[0],
                  currency,
                  0,
                )}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                R²: {predictions.revenue_forecast?.r_squared ?? '—'} · Next 3:{' '}
                {(predictions.revenue_forecast?.forecast_next_periods || [])
                  .map((v) => formatCurrency(v, currency, 0))
                  .join(' → ')}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Projected Next Leads</span>
                <span className="capitalize text-blue-700 font-semibold">
                  {predictions.leads_forecast?.trend_direction || ''}
                </span>
              </div>
              <div className="mt-1 text-xl font-bold font-mono text-slate-900">
                {predictions.leads_forecast?.forecast_next_periods?.[0] ?? 'N/A'}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Next 3 periods:{' '}
                {(predictions.leads_forecast?.forecast_next_periods || []).join(' → ') || 'N/A'}
              </div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Projected Next Conversions</span>
                <span className="capitalize text-emerald-700 font-semibold">
                  {predictions.conversions_forecast?.trend_direction || ''}
                </span>
              </div>
              <div className="mt-1 text-xl font-bold font-mono text-slate-900">
                {predictions.conversions_forecast?.forecast_next_periods?.[0] ?? 'N/A'}
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                Next 3 periods:{' '}
                {(predictions.conversions_forecast?.forecast_next_periods || []).join(' → ') || 'N/A'}
              </div>
            </div>
          </div>
        )}
      </Card>

      {/* AI Analytics Explanation Cards (Visually separated from calculated metrics) */}
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-slate-100">
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-blue-600" />
              <h2 className="text-base font-semibold text-slate-900">
                AI Performance Diagnosis & Recommendations
              </h2>
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              Groq AI interprets your calculated SQLite metrics into structured action cards.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {aiBriefing?.explanation && (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  navigator.clipboard.writeText(toReadablePlainText(aiBriefing.explanation));
                  toast.success('Copied analytics explanation.');
                }}
              >
                Copy Summary
              </Button>
            )}
            <Button
              size="sm"
              onClick={handleExplainAi}
              loading={explainingAi}
              disabled={!analytics?.has_data}
            >
              <Sparkles className="w-4 h-4" />
              {aiBriefing ? 'Refresh AI Briefing' : 'Generate AI Briefing'}
            </Button>
          </div>
        </div>

        {!aiBriefing ? (
          <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/60 p-8 text-center">
            <p className="text-sm font-medium text-slate-700">
              No AI explanation generated yet for the current filter view.
            </p>
            <p className="text-xs text-slate-500 mt-1">
              Click <strong>Generate AI Briefing</strong> to receive structured observations, experiment ideas, and budget recommendations.
            </p>
          </div>
        ) : parsedAiSections.length > 0 ? (
          <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-4">
            {parsedAiSections.map((sec, idx) => {
              const Icon = sec.meta?.icon || Sparkles;
              return (
                <div
                  key={`${sec.title}-${idx}`}
                  className={`rounded-xl border ${sec.meta?.border || 'border-slate-200'} bg-white overflow-hidden shadow-2xs`}
                >
                  <div
                    className={`px-4 py-3 ${sec.meta?.headerBg || 'bg-slate-50'} border-b border-slate-100 flex items-center justify-between gap-2`}
                  >
                    <div className="flex items-center gap-2">
                      <Icon className={`w-4 h-4 ${sec.meta?.iconColor || 'text-blue-600'}`} />
                      <h3 className="text-sm font-semibold text-slate-900">{sec.title}</h3>
                    </div>
                    {sec.meta?.badge && (
                      <Badge variant={sec.meta.badgeVariant || 'neutral'}>{sec.meta.badge}</Badge>
                    )}
                  </div>
                  <div className="p-4">
                    <RichContent value={sec.bodyLines.join('\n')} />
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="mt-4">
            <RichContent value={aiBriefing.explanation} />
          </div>
        )}
      </Card>

      {/* Performance Records Data Table */}
      <Card className="p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">
              Performance Records ({records.length})
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Source SQLite analytics rows powering every chart and metric above.
            </p>
          </div>
          <Button size="sm" variant="secondary" onClick={openAddModal}>
            <Plus className="w-4 h-4" /> New Record
          </Button>
        </div>

        {records.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center text-sm text-slate-500">
            No performance records match the current filters. Add a record or import a CSV to get started.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider text-[11px]">
                <tr>
                  <th className="px-3.5 py-2.5">Date</th>
                  <th className="px-3.5 py-2.5">Campaign</th>
                  <th className="px-3.5 py-2.5">Channel</th>
                  <th className="px-3.5 py-2.5 text-right">Ad Spend</th>
                  <th className="px-3.5 py-2.5 text-right">Revenue</th>
                  <th className="px-3.5 py-2.5 text-right">Impr.</th>
                  <th className="px-3.5 py-2.5 text-right">Clicks</th>
                  <th className="px-3.5 py-2.5 text-right">Leads</th>
                  <th className="px-3.5 py-2.5 text-right">Conv.</th>
                  <th className="px-3.5 py-2.5 text-right">ROAS</th>
                  <th className="px-3.5 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {records.map((r) => {
                  const roas = Number(r.ad_spend) > 0 ? (Number(r.revenue) / Number(r.ad_spend)).toFixed(2) : null;
                  return (
                    <tr key={r.id} className="hover:bg-slate-50/80">
                      <td className="px-3.5 py-2.5 font-mono text-slate-700 whitespace-nowrap">{r.record_date || r.date}</td>
                      <td className="px-3.5 py-2.5 font-medium text-slate-900">{r.campaign_name}</td>
                      <td className="px-3.5 py-2.5">
                        <Badge variant="neutral">{r.channel}</Badge>
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-mono">{formatCurrency(r.ad_spend, currency, 0)}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono font-semibold text-emerald-700">
                        {formatCurrency(r.revenue, currency, 0)}
                      </td>
                      <td className="px-3.5 py-2.5 text-right font-mono">{Number(r.impressions).toLocaleString()}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono">{Number(r.clicks).toLocaleString()}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono">{r.leads_generated}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono font-semibold">{r.conversions}</td>
                      <td className="px-3.5 py-2.5 text-right font-mono">
                        {roas ? `${roas}x` : 'N/A'}
                      </td>
                      <td className="px-3.5 py-2.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => openEditModal(r)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-blue-600 hover:bg-blue-50 cursor-pointer"
                            title="Edit record"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteRecord(r.id)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                            title="Delete record"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add / Edit Record Modal */}
      <Modal
        open={recordModalOpen}
        onClose={() => setRecordModalOpen(false)}
        title={editingRecord ? 'Edit Performance Record' : 'Add Performance Record'}
        subtitle={`Metrics are stored in SQLite and displayed in ${currency}.`}
      >
        <form onSubmit={handleSaveRecord} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field label="Date" required>
              <Input
                type="date"
                required
                value={recordForm.date}
                onChange={(e) => setRecordForm((f) => ({ ...f, date: e.target.value }))}
              />
            </Field>
            <Field label="Channel" required>
              <Input
                list="mm-channels-list"
                required
                placeholder="e.g. Instagram"
                value={recordForm.channel}
                onChange={(e) => setRecordForm((f) => ({ ...f, channel: e.target.value }))}
              />
              <datalist id="mm-channels-list">
                {CHANNEL_SUGGESTIONS.map((c) => (
                  <option key={c} value={c} />
                ))}
              </datalist>
            </Field>
          </div>
          <Field label="Campaign Name" required>
            <Input
              required
              placeholder="e.g. Festive Glow Launch"
              value={recordForm.campaign_name}
              onChange={(e) => setRecordForm((f) => ({ ...f, campaign_name: e.target.value }))}
            />
          </Field>
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
            <Field label={`Ad Spend (${currency})`} required>
              <Input
                type="number"
                min="0"
                step="any"
                required
                value={recordForm.ad_spend}
                onChange={(e) => setRecordForm((f) => ({ ...f, ad_spend: e.target.value }))}
              />
            </Field>
            <Field label={`Revenue (${currency})`} required>
              <Input
                type="number"
                min="0"
                step="any"
                required
                value={recordForm.revenue}
                onChange={(e) => setRecordForm((f) => ({ ...f, revenue: e.target.value }))}
              />
            </Field>
            <Field label="Impressions" required>
              <Input
                type="number"
                min="0"
                required
                value={recordForm.impressions}
                onChange={(e) => setRecordForm((f) => ({ ...f, impressions: e.target.value }))}
              />
            </Field>
            <Field label="Clicks" required>
              <Input
                type="number"
                min="0"
                required
                value={recordForm.clicks}
                onChange={(e) => setRecordForm((f) => ({ ...f, clicks: e.target.value }))}
              />
            </Field>
            <Field label="Leads Generated" required>
              <Input
                type="number"
                min="0"
                required
                value={recordForm.leads_generated}
                onChange={(e) => setRecordForm((f) => ({ ...f, leads_generated: e.target.value }))}
              />
            </Field>
            <Field label="Conversions" required>
              <Input
                type="number"
                min="0"
                required
                value={recordForm.conversions}
                onChange={(e) => setRecordForm((f) => ({ ...f, conversions: e.target.value }))}
              />
            </Field>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="secondary" onClick={() => setRecordModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={savingRecord}>
              {editingRecord ? 'Update Record' : 'Add Record'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* Import CSV Modal */}
      <Modal
        open={csvModalOpen}
        onClose={() => setCsvModalOpen(false)}
        title="Import Marketing Analytics CSV"
        subtitle="Expected columns: date, campaign_name, channel, ad_spend, impressions, clicks, leads_generated, conversions, revenue"
      >
        <form onSubmit={handleImportCsv} className="space-y-4">
          <Field label="Select CSV File" required>
            <Input
              type="file"
              accept=".csv,text/csv"
              required
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCsvModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={importingCsv} disabled={!csvFile}>
              Import CSV
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
