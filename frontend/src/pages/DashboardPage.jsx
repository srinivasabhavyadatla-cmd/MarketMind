import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  Calendar,
  DollarSign,
  Flame,
  IndianRupee,
  Megaphone,
  MessageSquareQuote,
  RefreshCw,
  Sparkles,
  Target,
  TrendingUp,
  Users,
} from 'lucide-react';
import { api } from '../services/api';
import { useWorkspace } from '../hooks/useWorkspace';
import { useToast } from '../hooks/useToast';
import { Badge, Button, Card, EmptyState, LoadingBlock, Modal, StatCard } from '../components/UI';
import {
  GroupedComparisonBarChart,
  LeadDonutChart,
  RevenueSpendLineChart,
  SingleMetricTrendChart,
} from '../components/Charts';
import { formatCurrency } from '../utils/currency';

const LEAD_BADGE_VARIANT = {
  Hot: 'hot',
  Warm: 'warm',
  Cold: 'cold',
};

function computePresetRange(preset) {
  if (!preset || preset === 'all') return { start_date: '', end_date: '' };
  const days = Number(preset);
  if (!days) return { start_date: '', end_date: '' };
  const end = new Date();
  const start = new Date();
  start.setDate(end.getDate() - days);
  return {
    start_date: start.toISOString().slice(0, 10),
    end_date: end.toISOString().slice(0, 10),
  };
}

export function DashboardPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, currency } = useWorkspace();
  const toast = useToast();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [preset, setPreset] = useState('all');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');

  const [selectedLead, setSelectedLead] = useState(null);
  const [selectedCampaign, setSelectedCampaign] = useState(null);

  const loadDashboard = useCallback(
    async (sDate = startDate, eDate = endDate) => {
      if (!activeBusinessId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      setError('');
      try {
        const filters = {};
        if (sDate) filters.start_date = sDate;
        if (eDate) filters.end_date = eDate;
        const res = await api.getDashboard(activeBusinessId, filters);
        setData(res);
      } catch (err) {
        setError(err.message || 'Failed to load dashboard overview.');
        toast.error(err.message || 'Failed to load dashboard overview.');
      } finally {
        setLoading(false);
      }
    },
    [activeBusinessId, startDate, endDate, toast],
  );

  useEffect(() => {
    setSelectedLead(null);
    setSelectedCampaign(null);
    loadDashboard();
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handlePresetChange = (nextPreset) => {
    setPreset(nextPreset);
    const range = computePresetRange(nextPreset);
    setStartDate(range.start_date);
    setEndDate(range.end_date);
    loadDashboard(range.start_date, range.end_date);
  };

  const applyCustomRange = () => {
    setPreset('custom');
    loadDashboard(startDate, endDate);
  };

  const clearRange = () => {
    setPreset('all');
    setStartDate('');
    setEndDate('');
    loadDashboard('', '');
  };

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={Target}
        title="No Business Workspace Selected"
        description="Create or select a business profile in Settings to view executive intelligence."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  if (loading && !data) {
    return <LoadingBlock message="Loading live SQLite intelligence..." />;
  }

  if (error && !data) {
    return (
      <EmptyState
        icon={Activity}
        title="Dashboard Unavailable"
        description={error}
        action={<Button onClick={() => loadDashboard()}>Retry</Button>}
      />
    );
  }

  const kpis = data?.kpis || {};
  const trends = data?.performance_trends || [];
  const leadDist = data?.lead_distribution || [];
  const campaigns = data?.campaign_performance_overview || [];
  const topLeads = data?.top_leads || [];
  const aiRecs = data?.recent_ai_recommendations || [];
  const activities = data?.recent_activities || [];

  const CurrencyIcon = currency === 'INR' ? IndianRupee : DollarSign;

  return (
    <div className="space-y-6">
      {/* Executive Header + Date Filter Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Executive Overview
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">Currency: {currency}</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Live SQLite metrics across campaigns, leads, and revenue performance for {activeBusiness.industry || 'your business'}.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 bg-white border border-slate-200 rounded-xl px-3 py-2 shadow-xs">
          <Calendar className="w-4 h-4 text-slate-400 shrink-0" />
          <div className="flex items-center gap-1">
            {[
              { id: 'all', label: 'All Time' },
              { id: '7', label: '7D' },
              { id: '30', label: '30D' },
              { id: '90', label: '90D' },
            ].map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => handlePresetChange(p.id)}
                className={`px-2.5 py-1 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                  preset === p.id
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {p.label}
              </button>
            ))}
          </div>
          <div className="h-4 w-px bg-slate-200 hidden sm:block" />
          <div className="flex items-center gap-1.5">
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              aria-label="Filter start date"
              className="rounded-lg border border-slate-200 px-2 py-1 text-xs text-slate-700"
            />
            <span className="text-xs text-slate-400">to</span>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              aria-label="Filter end date"
              className="rounded-lg border border-slate-200 px-2 py-1 text-xs text-slate-700"
            />
            <Button size="sm" variant="secondary" onClick={applyCustomRange}>
              Apply
            </Button>
            {(startDate || endDate) && (
              <Button size="sm" variant="ghost" onClick={clearRange}>
                Reset
              </Button>
            )}
          </div>
          <Button
            size="sm"
            variant="ghost"
            onClick={() => loadDashboard()}
            loading={loading}
            title="Refresh dashboard"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </Button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Total Revenue"
          value={formatCurrency(kpis.total_revenue ?? 0, currency, 0)}
          subtitle={`ROAS: ${kpis.roas !== null && kpis.roas !== undefined ? `${kpis.roas}x` : 'N/A'} · Conversions: ${kpis.total_conversions ?? 0}`}
          icon={CurrencyIcon}
          accent="emerald"
        />
        <StatCard
          label="Advertising Spend"
          value={formatCurrency(kpis.total_ad_spend ?? 0, currency, 0)}
          subtitle={`CAC: ${kpis.cac !== null && kpis.cac !== undefined ? formatCurrency(kpis.cac, currency) : 'N/A'} · Conv Rate: ${kpis.lead_conversion_rate_percent ?? 0}%`}
          icon={TrendingUp}
          accent="amber"
        />
        <StatCard
          label="CRM Pipeline Leads"
          value={Number(kpis.total_leads ?? 0).toLocaleString()}
          subtitle={`From CRM · Hot: ${kpis.hot_leads ?? 0} · Warm: ${kpis.warm_leads ?? 0} · Avg Score: ${kpis.average_lead_score ?? 0}`}
          icon={Users}
          accent="blue"
        />
        <StatCard
          label="Active Assets"
          value={`${kpis.total_campaigns ?? 0} Campaigns`}
          subtitle={`${kpis.total_sales_pitches ?? 0} Sales Pitches · ${kpis.total_documents ?? 0} Knowledge Docs`}
          icon={Megaphone}
          accent="slate"
        />
      </div>

      {/* 4 Interactive Dashboard Charts (A, B, C, D) */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* A. Revenue vs Advertising Spend */}
        <Card className="xl:col-span-8 p-6">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Revenue vs Advertising Spend
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Date-series comparison of attributed revenue and ad spend ({currency}).
              </p>
            </div>
            <Button size="sm" variant="secondary" onClick={() => onNavigate('analytics')}>
              Full Analytics <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          </div>
          <RevenueSpendLineChart data={trends} currency={currency} />
        </Card>

        {/* B. Lead Quality Distribution Donut */}
        <Card className="xl:col-span-4 p-6">
          <div className="flex items-start justify-between gap-3 mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Lead Quality Distribution
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Transparent Hot, Warm & Cold pipeline segmentation.
              </p>
            </div>
            <Button size="sm" variant="ghost" onClick={() => onNavigate('leads')}>
              Leads
            </Button>
          </div>
          <LeadDonutChart distribution={leadDist} />
        </Card>

        {/* C. Campaign Performance Comparison + Clickable Details */}
        <Card className="xl:col-span-7 p-6">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Campaign Performance
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Revenue vs Ad Spend across tracked campaigns ({currency}). Click a bar or row to inspect full metrics.
              </p>
            </div>
            <Button size="sm" variant="ghost" onClick={() => onNavigate('analytics')}>
              Manage Records
            </Button>
          </div>

          <GroupedComparisonBarChart
            data={campaigns}
            labelKey="campaign_name"
            currency={currency}
            onItemClick={(item) => item && setSelectedCampaign(item)}
          />

          {campaigns.length > 0 && (
            <div className="mt-5 pt-4 border-t border-slate-100 space-y-2">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                Campaign Breakdown (Click for Details)
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {campaigns.map((camp) => (
                  <button
                    key={camp.campaign_name}
                    type="button"
                    onClick={() => setSelectedCampaign(camp)}
                    className="text-left rounded-xl border border-slate-200/90 bg-slate-50/70 hover:bg-blue-50/50 hover:border-blue-300 px-3.5 py-2.5 transition-colors cursor-pointer"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold text-slate-900 truncate">
                        {camp.campaign_name}
                      </span>
                      <Badge variant={Number(camp.roas) >= 2 ? 'success' : 'blue'}>
                        {camp.roas !== null && camp.roas !== undefined ? `${camp.roas}x ROAS` : 'N/A'}
                      </Badge>
                    </div>
                    <div className="mt-1.5 flex items-center justify-between text-xs text-slate-600 font-mono">
                      <span>Rev: {formatCurrency(camp.revenue, currency, 0)}</span>
                      <span>Spend: {formatCurrency(camp.ad_spend, currency, 0)}</span>
                      <span>{camp.conversions ?? 0} conv</span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </Card>

        {/* D. Conversion Performance */}
        <Card className="xl:col-span-5 p-6">
          <div className="flex items-start justify-between gap-3 mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Conversion Performance
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Total customer conversions recorded per reporting period.
              </p>
            </div>
            <Badge variant="success">
              {kpis.total_conversions ?? 0} Total
            </Badge>
          </div>
          <SingleMetricTrendChart
            data={trends}
            dataKey="conversions"
            label="Conversions"
            currency={currency}
            isCurrency={false}
            color="#10b981"
            variant="bar"
          />
          {trends.length > 0 && (
            <div className="mt-4 pt-3 border-t border-slate-100 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg bg-slate-50 px-2.5 py-2">
                <div className="text-[11px] text-slate-500">Ad-Attributed Leads</div>
                <div className="text-sm font-bold font-mono text-slate-900 mt-0.5">
                  {trends.reduce((acc, r) => acc + Number(r.leads_generated || 0), 0)}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 px-2.5 py-2">
                <div className="text-[11px] text-slate-500">Conversions</div>
                <div className="text-sm font-bold font-mono text-emerald-700 mt-0.5">
                  {trends.reduce((acc, r) => acc + Number(r.conversions || 0), 0)}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 px-2.5 py-2">
                <div className="text-[11px] text-slate-500">Lead Conv Rate</div>
                <div className="text-sm font-bold font-mono text-blue-700 mt-0.5">
                  {kpis.lead_conversion_rate_percent ?? 0}%
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Priority Leads + Recent AI Insights + Quick Actions */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        <Card className="xl:col-span-6 p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                <Flame className="w-4 h-4 text-rose-500" />
                Priority Leads
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Click any lead to inspect its transparent scoring breakdown.
              </p>
            </div>
            <Button size="sm" variant="secondary" onClick={() => onNavigate('leads')}>
              Open CRM
            </Button>
          </div>

          {topLeads.length === 0 ? (
            <div className="text-sm text-slate-500 py-8 text-center bg-slate-50/70 rounded-xl border border-dashed border-slate-200">
              No leads added yet. Add leads in Lead Intelligence to score prospects.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {topLeads.map((lead) => (
                <button
                  key={lead.id}
                  type="button"
                  onClick={() => setSelectedLead(lead)}
                  className="w-full py-3 px-2 rounded-lg flex items-center justify-between gap-4 hover:bg-slate-50 transition-colors text-left cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm text-slate-900 truncate">
                        {lead.customer_name || lead.name || 'Unnamed Lead'}
                      </span>
                      <Badge variant={LEAD_BADGE_VARIANT[lead.lead_category] || 'neutral'}>
                        {lead.lead_category}
                      </Badge>
                    </div>
                    <p className="text-xs text-slate-500 truncate mt-0.5">
                      {lead.company || 'Individual Customer'} · {lead.lead_source || lead.source || 'Organic'} · {lead.follow_up_status || lead.status || 'New'}
                    </p>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="font-mono font-bold text-sm text-slate-900">
                      {lead.lead_score}/100
                    </div>
                    <div className="text-[11px] text-blue-600">Inspect →</div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </Card>

        <Card className="xl:col-span-6 p-6 space-y-5">
          <div>
            <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-blue-600" />
              AI Workspace Highlights & Quick Launch
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Jump directly into AI workflows or review recent recommendations.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
            {[
              { label: 'New Campaign', icon: Megaphone, page: 'campaigns' },
              { label: 'Sales Pitch', icon: MessageSquareQuote, page: 'sales-pitch' },
              { label: 'Add Metric', icon: BarChart3, page: 'analytics' },
              { label: 'Ask Knowledge', icon: BookOpen, page: 'knowledge' },
            ].map((q) => {
              const Icon = q.icon;
              return (
                <button
                  key={q.page}
                  type="button"
                  onClick={() => onNavigate(q.page)}
                  className="flex flex-col items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50/70 hover:bg-blue-50 hover:border-blue-300 px-3 py-3 text-xs font-medium text-slate-700 transition-colors cursor-pointer"
                >
                  <Icon className="w-4 h-4 text-blue-600" />
                  <span>{q.label}</span>
                </button>
              );
            })}
          </div>

          <div className="space-y-2">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Recent AI Outputs
            </p>
            {aiRecs.length === 0 ? (
              <p className="text-xs text-slate-500">No recent AI outputs recorded yet.</p>
            ) : (
              aiRecs.slice(0, 4).map((rec) => (
                <div
                  key={rec.id}
                  className="flex items-start justify-between gap-3 rounded-xl border border-slate-100 bg-slate-50/60 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <span className="text-xs font-semibold text-slate-800 capitalize">
                      {rec.module}: {rec.action}
                    </span>
                    <p className="text-xs text-slate-600 truncate mt-0.5">{rec.description}</p>
                  </div>
                  <span className="text-[11px] font-mono text-slate-400 shrink-0">
                    {String(rec.created_at || '').slice(0, 10)}
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>

      {/* Recent Activity Strip */}
      {activities.length > 0 && (
        <Card className="p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Recent Workspace Activity</h3>
            <span className="text-xs text-slate-400">{activities.length} recent events</span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2.5">
            {activities.slice(0, 6).map((act) => (
              <div
                key={act.id}
                className="rounded-xl border border-slate-100 bg-slate-50/60 px-3.5 py-2.5 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="neutral">{act.module}</Badge>
                  <span className="font-mono text-[11px] text-slate-400">
                    {String(act.created_at || '').slice(0, 10)}
                  </span>
                </div>
                <p className="mt-1.5 font-medium text-slate-800 truncate">{act.description}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Lead Detail Modal */}
      <Modal
        open={Boolean(selectedLead)}
        onClose={() => setSelectedLead(null)}
        title={selectedLead ? `${selectedLead.customer_name || selectedLead.name || 'Lead'} — Lead Intelligence` : ''}
        subtitle={
          selectedLead
            ? `${selectedLead.company || 'Individual Customer'} · Score ${selectedLead.lead_score}/100 (${selectedLead.lead_category})`
            : ''
        }
      >
        {selectedLead && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-500">Email / Contact</span>
                <p className="font-medium text-slate-900 mt-0.5 break-all">
                  {selectedLead.email || selectedLead.contact_info || '—'}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-500">Source</span>
                <p className="font-medium text-slate-900 mt-0.5">
                  {selectedLead.lead_source || selectedLead.source || '—'}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <span className="text-slate-500">Status</span>
                <p className="font-medium text-slate-900 mt-0.5">
                  {selectedLead.follow_up_status || selectedLead.status || 'New'}
                </p>
              </div>
            </div>

            {selectedLead.score_breakdown && (
              <div className="rounded-xl border border-slate-200 p-4 space-y-2.5">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Transparent Lead Score Breakdown
                </p>
                {(Array.isArray(selectedLead.score_breakdown)
                  ? selectedLead.score_breakdown.map((item, idx) => ({
                      key: item.factor || `Factor ${idx + 1}`,
                      pts: item.points ?? item.score ?? 0,
                      maxPts: item.max_points ?? item.max ?? null,
                      reason: item.reason || item.observed_value || '',
                    }))
                  : Object.entries(selectedLead.score_breakdown).map(([factor, info]) => ({
                      key: factor.replace(/_/g, ' '),
                      pts: typeof info === 'object' ? (info.points ?? info.score ?? 0) : info,
                      maxPts: typeof info === 'object' ? (info.max_points ?? info.max ?? null) : null,
                      reason: typeof info === 'object' ? (info.reason || '') : '',
                    }))
                ).map((row) => (
                  <div
                    key={row.key}
                    className="flex items-start justify-between gap-3 text-xs border-b border-slate-100 pb-2 last:border-b-0 last:pb-0"
                  >
                    <div>
                      <span className="font-semibold text-slate-800">{row.key}</span>
                      {row.reason && <p className="text-slate-500 mt-0.5">{row.reason}</p>}
                    </div>
                    <span className="font-mono font-semibold text-blue-700 shrink-0">
                      {row.pts}
                      {row.maxPts ? `/${row.maxPts}` : ' pts'}
                    </span>
                  </div>
                ))}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setSelectedLead(null)}>
                Close
              </Button>
              <Button
                onClick={() => {
                  setSelectedLead(null);
                  onNavigate('leads');
                }}
              >
                Open in Lead Intelligence
              </Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Campaign Performance Detail Modal */}
      <Modal
        open={Boolean(selectedCampaign)}
        onClose={() => setSelectedCampaign(null)}
        title={selectedCampaign ? `${selectedCampaign.campaign_name}` : ''}
        subtitle={
          selectedCampaign
            ? `Channels: ${(selectedCampaign.channels || [selectedCampaign.channel]).filter(Boolean).join(', ')} · ${selectedCampaign.records_count ?? 1} record(s)`
            : ''
        }
      >
        {selectedCampaign && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {[
                { label: 'Revenue', val: formatCurrency(selectedCampaign.revenue, currency) },
                { label: 'Ad Spend', val: formatCurrency(selectedCampaign.ad_spend, currency) },
                { label: 'ROAS', val: selectedCampaign.roas != null ? `${selectedCampaign.roas}x` : 'N/A' },
                { label: 'Conversions', val: Number(selectedCampaign.conversions ?? 0).toLocaleString() },
                { label: 'Leads Generated', val: Number(selectedCampaign.leads_generated ?? 0).toLocaleString() },
                { label: 'CAC', val: selectedCampaign.cac != null ? formatCurrency(selectedCampaign.cac, currency) : 'N/A' },
                { label: 'Impressions', val: Number(selectedCampaign.impressions ?? 0).toLocaleString() },
                { label: 'Clicks', val: Number(selectedCampaign.clicks ?? 0).toLocaleString() },
                { label: 'CTR / Lead Conv', val: `${selectedCampaign.ctr_percent ?? 0}% / ${selectedCampaign.lead_conversion_rate_percent ?? 0}%` },
              ].map((m) => (
                <div key={m.label} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                  <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                    {m.label}
                  </div>
                  <div className="mt-1 text-base font-bold font-mono text-slate-900">{m.val}</div>
                </div>
              ))}
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setSelectedCampaign(null)}>
                Close
              </Button>
              <Button
                onClick={() => {
                  setSelectedCampaign(null);
                  onNavigate('analytics');
                }}
              >
                View in Marketing Analytics
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
