import { useCallback, useEffect, useState } from 'react';
import {
  BookmarkPlus,
  CalendarDays,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Edit3,
  GitCompare,
  Layers,
  Megaphone,
  Plus,
  RefreshCw,
  Save,
  Sparkles,
  Target,
  Trash2,
  X,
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
  Textarea,
} from '../components/UI';
import { RichContent, toReadablePlainText } from '../components/RichContent';

const CAMPAIGN_SECTIONS = [
  {
    key: 'campaign_name',
    label: 'Campaign Name',
    subtitle: 'Memorable, positioning-aligned campaign title.',
    group: 'strategy',
  },
  {
    key: 'campaign_concept',
    label: 'Campaign Concept',
    subtitle: 'Core creative idea and strategic narrative hook.',
    group: 'strategy',
  },
  {
    key: 'campaign_objective',
    label: 'Campaign Objective',
    subtitle: 'Measurable business outcome and funnel focus.',
    group: 'strategy',
  },
  {
    key: 'target_audience_recommendations',
    label: 'Target Audience Recommendations',
    subtitle: 'Priority buyer segments, demographics, and intent signals.',
    group: 'strategy',
  },
  {
    key: 'customer_pain_points',
    label: 'Customer Pain Points',
    subtitle: 'Core customer frictions this campaign directly solves.',
    group: 'strategy',
  },
  {
    key: 'unique_selling_proposition',
    label: 'Unique Selling Proposition',
    subtitle: 'Differentiated value promise over competing alternatives.',
    group: 'strategy',
  },
  {
    key: 'marketing_strategy',
    label: 'Marketing Strategy',
    subtitle: 'Channel mix, funnel flow, and phased execution logic.',
    group: 'strategy',
  },
  {
    key: 'campaign_messaging',
    label: 'Campaign Messaging',
    subtitle: 'Primary brand voice pillars and persuasion angles.',
    group: 'creative',
  },
  {
    key: 'advertising_headlines',
    label: 'Advertising Headlines',
    subtitle: 'High-CTR ad headline hooks ready to split-test.',
    group: 'creative',
  },
  {
    key: 'social_media_captions',
    label: 'Social Media Captions',
    subtitle: 'Publish-ready captions tailored to your selected platforms.',
    group: 'creative',
  },
  {
    key: 'promotional_content',
    label: 'Promotional Content',
    subtitle: 'Offer framing, hero promo copy, and value-led body text.',
    group: 'creative',
  },
  {
    key: 'call_to_action_suggestions',
    label: 'Call-to-Action Suggestions',
    subtitle: 'Action-driven CTAs matched to buyer readiness.',
    group: 'creative',
  },
  {
    key: 'content_calendar',
    label: 'Content Calendar',
    subtitle: 'Structured rollout cadence across weeks and days.',
    group: 'execution',
  },
  {
    key: 'budget_allocation_suggestions',
    label: 'Budget Allocation Suggestions',
    subtitle: 'Recommended budget distribution across channels and stages.',
    group: 'execution',
  },
  {
    key: 'campaign_success_metrics',
    label: 'Campaign Success Metrics',
    subtitle: 'Primary KPIs and benchmarks to monitor performance.',
    group: 'execution',
  },
];

const GROUP_META = {
  strategy: {
    title: '1. Strategy & Positioning',
    description: 'Who you are targeting, why they care, and the strategic angle.',
    badge: 'Strategy',
    accent: 'border-l-4 border-l-blue-500',
    icon: Target,
  },
  creative: {
    title: '2. Messaging & Creative Assets',
    description: 'Copywriting, hooks, social captions, and calls to action.',
    badge: 'Creative',
    accent: 'border-l-4 border-l-indigo-500',
    icon: Sparkles,
  },
  execution: {
    title: '3. Rollout, Budget & KPIs',
    description: 'Publishing cadence, budget split, and performance benchmarks.',
    badge: 'Execution',
    accent: 'border-l-4 border-l-emerald-500',
    icon: CalendarDays,
  },
};

const PLATFORM_OPTIONS = [
  'Instagram',
  'Meta / Facebook',
  'Google Search',
  'YouTube',
  'LinkedIn',
  'WhatsApp',
  'Email Newsletter',
];

const OBJECTIVE_OPTIONS = [
  'Brand Awareness & Reach',
  'Lead Generation',
  'Direct Sales & Conversions',
  'Product Launch',
  'Customer Retention & Repeat Orders',
];

const TONE_OPTIONS = [
  'Professional & Trustworthy',
  'Warm & Conversational',
  'Bold & Persuasive',
  'Luxury & Aspirational',
  'Educational & Value-First',
];

export function CampaignGeneratorPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, currency, currencySymbol } = useWorkspace();
  const toast = useToast();

  const [campaigns, setCampaigns] = useState([]);
  const [selectedCampaign, setSelectedCampaign] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [briefOpen, setBriefOpen] = useState(false);
  const [activeGroupTab, setActiveGroupTab] = useState('all');

  const [form, setForm] = useState({
    use_business_profile: true,
    product_name: '',
    product_description: '',
    target_audience: '',
    campaign_objective: OBJECTIVE_OPTIONS[2],
    platforms: ['Instagram', 'Meta / Facebook'],
    budget: '',
    duration: '4 Weeks',
    tone: TONE_OPTIONS[0],
    extra_context: '',
  });

  const [editingKey, setEditingKey] = useState(null);
  const [editDraft, setEditDraft] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);

  const [regenKey, setRegenKey] = useState(null);
  const [regenHint, setRegenHint] = useState('');
  const [copiedKey, setCopiedKey] = useState('');

  const [selectedVersionNo, setSelectedVersionNo] = useState(null);
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareResult, setCompareResult] = useState(null);
  const [compareVersions, setCompareVersions] = useState({ a: '', b: '' });

  const loadCampaigns = useCallback(
    async (preferId = null) => {
      if (!activeBusinessId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const res = await api.listCampaigns(activeBusinessId);
        const list = res.campaigns || [];
        setCampaigns(list);
        if (list.length > 0) {
          const targetId = preferId || selectedCampaign?.id || list[0].id;
          const detail = await api.getCampaign(targetId, activeBusinessId);
          setSelectedCampaign(detail.campaign);
          const curVer =
            detail.campaign?.current_version ||
            detail.campaign?.versions?.[detail.campaign.versions.length - 1];
          setSelectedVersionNo(curVer?.version_number || null);
          setBriefOpen(false);
        } else {
          setSelectedCampaign(null);
          setBriefOpen(true);
        }
      } catch (err) {
        toast.error(err.message || 'Failed to load campaigns.');
      } finally {
        setLoading(false);
      }
    },
    [activeBusinessId, selectedCampaign?.id, toast],
  );

  useEffect(() => {
    setSelectedCampaign(null);
    loadCampaigns();
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (activeBusiness && form.use_business_profile) {
      setForm((prev) => ({
        ...prev,
        product_name: activeBusiness.product_name || '',
        product_description: activeBusiness.product_description || '',
        target_audience: activeBusiness.target_audience || '',
      }));
    }
  }, [activeBusiness, form.use_business_profile]);

  const handleSelectCampaign = async (id) => {
    if (!activeBusinessId) return;
    try {
      const detail = await api.getCampaign(id, activeBusinessId);
      setSelectedCampaign(detail.campaign);
      const curVer =
        detail.campaign?.current_version ||
        detail.campaign?.versions?.[detail.campaign.versions.length - 1];
      setSelectedVersionNo(curVer?.version_number || null);
      setEditingKey(null);
      setBriefOpen(false);
    } catch (err) {
      toast.error(err.message || 'Failed to load campaign.');
    }
  };

  const togglePlatform = (p) => {
    setForm((prev) => {
      const exists = prev.platforms.includes(p);
      const next = exists ? prev.platforms.filter((x) => x !== p) : [...prev.platforms, p];
      return { ...prev, platforms: next.length > 0 ? next : prev.platforms };
    });
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!activeBusinessId) return;
    setGenerating(true);
    try {
      const payload = {
        use_business_profile: form.use_business_profile,
        product_name: form.product_name,
        product_description: form.product_description,
        target_audience: form.target_audience,
        marketing_objective: form.campaign_objective,
        platform: form.platforms.join(', '),
        budget: form.budget ? Number(form.budget) : 0,
        duration: form.duration,
        tone: form.tone,
        additional_instructions: form.extra_context,
      };
      const res = await api.generateCampaign(activeBusinessId, payload);
      toast.success('Complete 15-section AI campaign generated.');
      await loadCampaigns(res.campaign?.id);
    } catch (err) {
      toast.error(err.message || 'Failed to generate campaign.');
    } finally {
      setGenerating(false);
    }
  };

  const activeVersionObj =
    selectedCampaign?.versions?.find((v) => v.version_number === selectedVersionNo) ||
    selectedCampaign?.current_version ||
    selectedCampaign?.versions?.[selectedCampaign.versions.length - 1];
  const activeSections = activeVersionObj?.sections || {};

  const startEdit = (key) => {
    setEditingKey(key);
    setEditDraft(toReadablePlainText(activeSections[key]));
  };

  const handleSaveEdit = async (key) => {
    if (!selectedCampaign || !activeBusinessId) return;
    setSavingEdit(true);
    try {
      const updatedSections = { ...activeSections, [key]: editDraft };
      const res = await api.saveCampaignEdits(selectedCampaign.id, activeBusinessId, {
        sections: updatedSections,
      });
      setSelectedCampaign(res.campaign);
      const curVer =
        res.campaign?.current_version ||
        res.campaign?.versions?.[res.campaign.versions.length - 1];
      setSelectedVersionNo(curVer?.version_number || null);
      setEditingKey(null);
      toast.success('Campaign section saved as new version.');
    } catch (err) {
      toast.error(err.message || 'Failed to save edits.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRegenerateSection = async (key) => {
    if (!selectedCampaign || !activeBusinessId) return;
    setRegenKey(key);
    try {
      const res = await api.regenerateCampaignSection(
        selectedCampaign.id,
        activeBusinessId,
        key,
        regenHint,
      );
      setSelectedCampaign(res.campaign);
      const curVer =
        res.campaign?.current_version ||
        res.campaign?.versions?.[res.campaign.versions.length - 1];
      setSelectedVersionNo(curVer?.version_number || null);
      setRegenHint('');
      toast.success(`Regenerated "${CAMPAIGN_SECTIONS.find((s) => s.key === key)?.label}".`);
    } catch (err) {
      toast.error(err.message || 'Failed to regenerate section.');
    } finally {
      setRegenKey(null);
    }
  };

  const handleCopy = (key, val) => {
    navigator.clipboard.writeText(toReadablePlainText(val));
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(''), 1800);
  };

  const handleSaveReport = async () => {
    if (!selectedCampaign || !activeBusinessId) return;
    try {
      await api.createReport(activeBusinessId, {
        title: selectedCampaign.title || activeSections.campaign_name || 'AI Marketing Campaign',
        report_type: 'campaign',
        summary: `${selectedCampaign.objective || 'Campaign'} · ${activeBusiness?.name || ''}`,
        payload: activeSections,
      });
      toast.success('Campaign archived to Saved Reports.');
    } catch (err) {
      toast.error(err.message || 'Failed to save report.');
    }
  };

  const handleDeleteCampaign = async (id) => {
    if (!activeBusinessId) return;
    try {
      await api.deleteCampaign(id, activeBusinessId);
      toast.success('Campaign deleted.');
      await loadCampaigns();
    } catch (err) {
      toast.error(err.message || 'Failed to delete campaign.');
    }
  };

  const handleRunCompare = async () => {
    if (!selectedCampaign || !compareVersions.a || !compareVersions.b) return;
    try {
      const res = await api.compareCampaignVersions(
        selectedCampaign.id,
        activeBusinessId,
        compareVersions.a,
        compareVersions.b,
      );
      setCompareResult(res);
    } catch (err) {
      toast.error(err.message || 'Failed to compare versions.');
    }
  };

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={Megaphone}
        title="No Active Business"
        description="Configure your business profile in Settings to generate tailored AI marketing campaigns."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  const visibleGroups =
    activeGroupTab === 'all' ? ['strategy', 'creative', 'execution'] : [activeGroupTab];

  return (
    <div className="space-y-6">
      {/* Header & Top Action Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              AI Marketing Campaign Generator
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">Currency: {currency}</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Structured 15-section campaign playbooks generated with Groq AI and versioned in SQLite.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={briefOpen ? 'secondary' : 'primary'}
            size="sm"
            onClick={() => setBriefOpen((p) => !p)}
          >
            {briefOpen ? <ChevronUp className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            {briefOpen ? 'Hide Campaign Brief' : 'New Campaign Brief'}
          </Button>
          {selectedCampaign && (
            <>
              <Button variant="secondary" size="sm" onClick={handleSaveReport}>
                <BookmarkPlus className="w-4 h-4" /> Save Report
              </Button>
              {selectedCampaign.versions?.length > 1 && (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    const vs = selectedCampaign.versions;
                    setCompareVersions({
                      a: String(vs[vs.length - 2]?.id || vs[0]?.id || ''),
                      b: String(vs[vs.length - 1]?.id || ''),
                    });
                    setCompareResult(null);
                    setCompareOpen(true);
                  }}
                >
                  <GitCompare className="w-4 h-4" /> Compare Versions
                </Button>
              )}
            </>
          )}
        </div>
      </div>

      {/* Collapsible New Campaign Brief Drawer */}
      {briefOpen && (
        <Card className="p-6 border-blue-200 bg-white">
          <div className="flex items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Create New AI Campaign Brief
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                All budgets use {currency} ({currencySymbol}) without conversion.
              </p>
            </div>
            <label className="flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={form.use_business_profile}
                onChange={(e) =>
                  setForm((f) => ({ ...f, use_business_profile: e.target.checked }))
                }
                className="rounded border-slate-300 text-blue-600"
              />
              Pre-fill from {activeBusiness.name} profile
            </label>
          </div>

          <form onSubmit={handleGenerate} className="mt-5 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Field label="Product or Offer Name" required>
                <Input
                  required
                  value={form.product_name}
                  onChange={(e) => setForm((f) => ({ ...f, product_name: e.target.value }))}
                  placeholder="e.g. GlowSkin Vitamin C Barrier Serum"
                />
              </Field>
              <Field label="Target Audience" required>
                <Input
                  required
                  value={form.target_audience}
                  onChange={(e) => setForm((f) => ({ ...f, target_audience: e.target.value }))}
                  placeholder="e.g. Urban skincare buyers aged 22–38"
                />
              </Field>
            </div>

            <Field label="Product Description & Key Benefits" required>
              <Textarea
                rows={3}
                required
                value={form.product_description}
                onChange={(e) => setForm((f) => ({ ...f, product_description: e.target.value }))}
              />
            </Field>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Field label="Campaign Objective">
                <Select
                  value={form.campaign_objective}
                  onChange={(e) => setForm((f) => ({ ...f, campaign_objective: e.target.value }))}
                >
                  {OBJECTIVE_OPTIONS.map((o) => (
                    <option key={o} value={o}>
                      {o}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label={`Total Budget (${currencySymbol} ${currency})`}>
                <Input
                  type="number"
                  min="0"
                  placeholder={`e.g. 25000`}
                  value={form.budget}
                  onChange={(e) => setForm((f) => ({ ...f, budget: e.target.value }))}
                />
              </Field>
              <Field label="Duration">
                <Input
                  value={form.duration}
                  onChange={(e) => setForm((f) => ({ ...f, duration: e.target.value }))}
                  placeholder="e.g. 4 Weeks"
                />
              </Field>
              <Field label="Brand Tone">
                <Select
                  value={form.tone}
                  onChange={(e) => setForm((f) => ({ ...f, tone: e.target.value }))}
                >
                  {TONE_OPTIONS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>

            <Field label="Target Platforms">
              <div className="flex flex-wrap gap-2 pt-1">
                {PLATFORM_OPTIONS.map((p) => {
                  const active = form.platforms.includes(p);
                  return (
                    <button
                      key={p}
                      type="button"
                      onClick={() => togglePlatform(p)}
                      className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                        active
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
                      }`}
                    >
                      {p}
                    </button>
                  );
                })}
              </div>
            </Field>

            <Field label="Additional Creative Notes or Seasonal Hook (Optional)">
              <Textarea
                rows={2}
                value={form.extra_context}
                onChange={(e) => setForm((f) => ({ ...f, extra_context: e.target.value }))}
                placeholder="e.g. Focus on sensitive skin trust proof, bundle discount, festive gifting..."
              />
            </Field>

            <div className="flex justify-end gap-2">
              {selectedCampaign && (
                <Button type="button" variant="secondary" onClick={() => setBriefOpen(false)}>
                  Cancel
                </Button>
              )}
              <Button type="submit" loading={generating}>
                <Sparkles className="w-4 h-4" /> Generate 15-Section Campaign
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Campaign Library Selector Bar + Full-Width Strategy Reader */}
      {loading && !selectedCampaign ? (
        <LoadingBlock message="Loading saved campaigns..." />
      ) : campaigns.length === 0 && !briefOpen ? (
        <EmptyState
          icon={Megaphone}
          title="No Campaigns Generated Yet"
          description="Fill out the campaign brief above to generate a complete 15-section AI marketing playbook."
          action={
            <Button onClick={() => setBriefOpen(true)}>
              <Plus className="w-4 h-4" /> Create First Campaign
            </Button>
          }
        />
      ) : selectedCampaign ? (
        <div className="space-y-6">
          {/* Active Campaign Control & Switcher Strip */}
          <Card className="p-4 sm:p-5">
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-3 min-w-0">
                <div className="min-w-[240px] flex-1 sm:flex-none">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    Saved Campaigns ({campaigns.length})
                  </label>
                  <Select
                    value={selectedCampaign.id}
                    onChange={(e) => handleSelectCampaign(Number(e.target.value))}
                  >
                    {campaigns.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title}
                      </option>
                    ))}
                  </Select>
                </div>

                {selectedCampaign.versions?.length > 0 && (
                  <div className="w-36">
                    <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                      Version
                    </label>
                    <Select
                      value={selectedVersionNo || ''}
                      onChange={(e) => setSelectedVersionNo(Number(e.target.value))}
                    >
                      {selectedCampaign.versions.map((v) => (
                        <option key={v.id} value={v.version_number}>
                          Version {v.version_number}
                        </option>
                      ))}
                    </Select>
                  </div>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="flex items-center gap-1 bg-slate-100 rounded-xl p-1 text-xs">
                  {[
                    { id: 'all', label: 'All 15 Sections' },
                    { id: 'strategy', label: 'Strategy' },
                    { id: 'creative', label: 'Creative' },
                    { id: 'execution', label: 'Execution' },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setActiveGroupTab(tab.id)}
                      className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                        activeGroupTab === tab.id
                          ? 'bg-white text-slate-900 shadow-xs'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                <Button
                  variant="outlineDanger"
                  size="sm"
                  onClick={() => handleDeleteCampaign(selectedCampaign.id)}
                  title="Delete campaign"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </Button>
              </div>
            </div>

            {/* Regeneration Instruction Input */}
            <div className="mt-4 pt-3 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center gap-2 text-xs">
              <span className="font-medium text-slate-500 shrink-0">
                Optional instruction when regenerating a section:
              </span>
              <Input
                value={regenHint}
                onChange={(e) => setRegenHint(e.target.value)}
                placeholder="e.g. Make headlines punchier, focus on sensitive skin trust, keep budget in INR..."
                className="text-xs py-1.5"
              />
            </div>
          </Card>

          {/* Spacious, Well-Separated Campaign Section Groups */}
          <div className="space-y-8 max-w-5xl">
            {visibleGroups.map((groupKey) => {
              const gMeta = GROUP_META[groupKey];
              const GroupIcon = gMeta.icon;
              const groupSections = CAMPAIGN_SECTIONS.filter((s) => s.group === groupKey);

              return (
                <section key={groupKey} className="space-y-4">
                  <div className="flex items-center justify-between gap-3 px-1">
                    <div className="flex items-center gap-2.5">
                      <div className="w-8 h-8 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center text-blue-600">
                        <GroupIcon className="w-4 h-4" />
                      </div>
                      <div>
                        <h2 className="text-lg font-semibold text-slate-900">{gMeta.title}</h2>
                        <p className="text-xs text-slate-500">{gMeta.description}</p>
                      </div>
                    </div>
                    <Badge variant="neutral">{groupSections.length} sections</Badge>
                  </div>

                  <div className="space-y-4">
                    {groupSections.map((sec, idx) => {
                      const rawVal = activeSections[sec.key];
                      const isEditing = editingKey === sec.key;
                      const isRegen = regenKey === sec.key;

                      return (
                        <Card
                          key={sec.key}
                          className={`overflow-hidden ${gMeta.accent}`}
                        >
                          <div className="px-6 py-4 bg-slate-50/60 border-b border-slate-100 flex flex-wrap items-start justify-between gap-3">
                            <div>
                              <div className="flex items-center gap-2">
                                <span className="text-[11px] font-mono font-semibold text-slate-400">
                                  #{idx + 1}
                                </span>
                                <h3 className="text-base font-semibold text-slate-900">
                                  {sec.label}
                                </h3>
                              </div>
                              <p className="text-xs text-slate-500 mt-0.5">{sec.subtitle}</p>
                            </div>

                            <div className="flex items-center gap-1.5">
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => handleCopy(sec.key, rawVal)}
                                title="Copy plain text"
                              >
                                {copiedKey === sec.key ? (
                                  <Check className="w-3.5 h-3.5 text-emerald-600" />
                                ) : (
                                  <Copy className="w-3.5 h-3.5" />
                                )}
                                {copiedKey === sec.key ? 'Copied' : 'Copy'}
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() =>
                                  isEditing ? setEditingKey(null) : startEdit(sec.key)
                                }
                              >
                                {isEditing ? (
                                  <>
                                    <X className="w-3.5 h-3.5" /> Cancel
                                  </>
                                ) : (
                                  <>
                                    <Edit3 className="w-3.5 h-3.5" /> Edit
                                  </>
                                )}
                              </Button>
                              <Button
                                size="sm"
                                variant="secondary"
                                loading={isRegen}
                                onClick={() => handleRegenerateSection(sec.key)}
                              >
                                <RefreshCw className="w-3.5 h-3.5" /> Regenerate
                              </Button>
                            </div>
                          </div>

                          <div className="px-6 py-5 max-w-[78ch]">
                            {isEditing ? (
                              <div className="space-y-3">
                                <Textarea
                                  rows={6}
                                  value={editDraft}
                                  onChange={(e) => setEditDraft(e.target.value)}
                                />
                                <div className="flex justify-end gap-2">
                                  <Button
                                    size="sm"
                                    variant="secondary"
                                    onClick={() => setEditingKey(null)}
                                  >
                                    Cancel
                                  </Button>
                                  <Button
                                    size="sm"
                                    loading={savingEdit}
                                    onClick={() => handleSaveEdit(sec.key)}
                                  >
                                    <Save className="w-3.5 h-3.5" /> Save New Version
                                  </Button>
                                </div>
                              </div>
                            ) : (
                              <RichContent value={rawVal} collapsible={false} />
                            )}
                          </div>
                        </Card>
                      );
                    })}
                  </div>
                </section>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* Version Compare Modal */}
      <Modal
        open={compareOpen}
        onClose={() => setCompareOpen(false)}
        title="Compare Campaign Versions"
        maxWidth="max-w-4xl"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
            <Field label="Version A">
              <Select
                value={compareVersions.a}
                onChange={(e) => setCompareVersions((p) => ({ ...p, a: e.target.value }))}
              >
                {(selectedCampaign?.versions || []).map((v) => (
                  <option key={v.id} value={v.id}>
                    Version {v.version_number}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Version B">
              <Select
                value={compareVersions.b}
                onChange={(e) => setCompareVersions((p) => ({ ...p, b: e.target.value }))}
              >
                {(selectedCampaign?.versions || []).map((v) => (
                  <option key={v.id} value={v.id}>
                    Version {v.version_number}
                  </option>
                ))}
              </Select>
            </Field>
            <Button onClick={handleRunCompare}>
              <Layers className="w-4 h-4" /> Compare Diffs
            </Button>
          </div>

          {compareResult && (
            <div className="space-y-3 max-h-[55vh] overflow-y-auto pr-1">
              {(compareResult.comparisons || []).filter((c) => c.changed).length === 0 ? (
                <p className="text-sm text-slate-500">No section differences between these versions.</p>
              ) : (
                (compareResult.comparisons || [])
                  .filter((c) => c.changed)
                  .map((c) => (
                    <Card key={c.section_key} className="p-4 space-y-2">
                      <div className="text-xs font-semibold uppercase tracking-wider text-blue-700">
                        {c.label || c.section_key}
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                        <div className="rounded-lg bg-rose-50/60 border border-rose-200 p-3">
                          <div className="font-semibold text-rose-800 mb-1">
                            Version {compareResult.version_a?.version_number || 'A'}
                          </div>
                          <RichContent value={c.version_a_value} />
                        </div>
                        <div className="rounded-lg bg-emerald-50/60 border border-emerald-200 p-3">
                          <div className="font-semibold text-emerald-800 mb-1">
                            Version {compareResult.version_b?.version_number || 'B'}
                          </div>
                          <RichContent value={c.version_b_value} />
                        </div>
                      </div>
                    </Card>
                  ))
              )}
            </div>
          )}
        </div>
      </Modal>
    </div>
  );
}
