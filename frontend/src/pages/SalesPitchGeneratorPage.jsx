import { useCallback, useEffect, useState } from 'react';
import {
  AtSign,
  BookmarkPlus,
  Check,
  ChevronUp,
  Compass,
  Copy,
  Edit3,
  Mail,
  MessageCircle,
  MessageSquare,
  MessageSquareQuote,
  PhoneCall,
  Plus,
  RefreshCw,
  Save,
  Send,
  Sparkles,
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
  Select,
  Textarea,
} from '../components/UI';
import { RichContent, toReadablePlainText } from '../components/RichContent';

const CHANNELS = [
  'Email',
  'WhatsApp',
  'Instagram DM',
  'Facebook Messenger',
  'Discovery Call',
  'LinkedIn DM',
  'In-Person Meeting',
];

const CHANNEL_STYLE = {
  Email: {
    icon: Mail,
    bubble: 'bg-slate-50/90 border-slate-200',
    tag: 'Email Format',
  },
  WhatsApp: {
    icon: MessageCircle,
    bubble: 'bg-emerald-50/70 border-emerald-200/90',
    tag: 'WhatsApp Message',
  },
  'Instagram DM': {
    icon: AtSign,
    bubble: 'bg-fuchsia-50/60 border-fuchsia-200/80',
    tag: 'Instagram DM',
  },
  'Facebook Messenger': {
    icon: MessageSquare,
    bubble: 'bg-sky-50/70 border-sky-200/90',
    tag: 'Facebook Messenger',
  },
  'Discovery Call': {
    icon: PhoneCall,
    bubble: 'bg-indigo-50/60 border-indigo-200/80',
    tag: 'Call Talk Track',
  },
  'LinkedIn DM': {
    icon: Send,
    bubble: 'bg-blue-50/70 border-blue-200/80',
    tag: 'LinkedIn DM',
  },
  'In-Person Meeting': {
    icon: MessageSquareQuote,
    bubble: 'bg-amber-50/60 border-amber-200/80',
    tag: 'In-Person Script',
  },
};

const CUSTOMER_FACING_SECTIONS = [
  {
    key: 'personalized_sales_pitch',
    label: 'Primary Channel-Tailored Sales Pitch',
    subtitle: 'Ready-to-send opening message tailored specifically for the chosen communication channel.',
  },
  {
    key: 'short_elevator_pitch',
    label: 'Short Elevator Pitch (20–30 sec)',
    subtitle: 'Crisp hook when the buyer has limited attention or asks what makes your product different.',
  },
  {
    key: 'detailed_product_pitch',
    label: 'Detailed Product Pitch',
    subtitle: 'Full narrative pitch connecting product mechanism, social proof, and outcome.',
  },
  {
    key: 'sales_email',
    label: 'Structured Sales Email',
    subtitle: 'Subject line, personalized value paragraphs, and low-friction meeting or checkout CTA.',
  },
  {
    key: 'whatsapp_followup_message',
    label: 'Direct Message / WhatsApp Follow-Up',
    subtitle: 'Concise, friendly mobile check-in message with a natural reply prompt.',
  },
];

const INTERNAL_GUIDANCE_SECTIONS = [
  {
    key: 'product_value_proposition',
    label: 'Product Value Proposition',
    subtitle: 'Internal positioning anchor highlighting tangible ROI and trust proof.',
  },
  {
    key: 'customer_benefit_explanation',
    label: 'Customer Benefit Explanation',
    subtitle: 'How features translate into emotional and practical outcomes for this buyer.',
  },
  {
    key: 'objection_responses',
    label: 'Objection Responses',
    subtitle: 'Calm, credible answers to pricing, trust, timing, or competitor pushback.',
  },
  {
    key: 'closing_statements',
    label: 'Closing Statements',
    subtitle: 'Confident, low-pressure CTAs to move the prospect to the next step.',
  },
  {
    key: 'followup_strategy',
    label: 'Multi-Touch Follow-Up Strategy',
    subtitle: 'Recommended timing cadence and touchpoint progression if the prospect goes quiet.',
  },
];

const TONE_OPTIONS = [
  'Consultative & Warm',
  'Direct & Executive',
  'Friendly & Conversational',
  'Empathetic & Educational',
  'High-Conviction Closer',
];

export function SalesPitchGeneratorPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, currency, currencySymbol } = useWorkspace();
  const toast = useToast();

  const [pitches, setPitches] = useState([]);
  const [selectedPitch, setSelectedPitch] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  const [briefOpen, setBriefOpen] = useState(false);
  const [viewFilter, setViewFilter] = useState('all'); // all | customer | guidance

  const [form, setForm] = useState({
    use_business_profile: true,
    product_name: '',
    product_description: '',
    customer_type: '',
    channel: 'Instagram DM',
    pain_points: '',
    offer_price: '',
    tone: TONE_OPTIONS[0],
    extra_context: '',
  });

  const [editingKey, setEditingKey] = useState(null);
  const [editDraft, setEditDraft] = useState('');
  const [savingEdit, setSavingEdit] = useState(false);
  const [regenKey, setRegenKey] = useState(null);
  const [regenHint, setRegenHint] = useState('');
  const [copiedKey, setCopiedKey] = useState('');

  const loadPitches = useCallback(
    async (preferId = null) => {
      if (!activeBusinessId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const res = await api.listPitches(activeBusinessId);
        const list = res.sales_pitches || res.pitches || [];
        setPitches(list);
        if (list.length > 0) {
          const found = preferId ? list.find((p) => p.id === preferId) || list[0] : list[0];
          setSelectedPitch(found);
          setBriefOpen(false);
        } else {
          setSelectedPitch(null);
          setBriefOpen(true);
        }
      } catch (err) {
        toast.error(err.message || 'Failed to load sales pitches.');
      } finally {
        setLoading(false);
      }
    },
    [activeBusinessId, toast],
  );

  useEffect(() => {
    setSelectedPitch(null);
    setEditingKey(null);
    setCopiedKey('');
    setViewFilter('all');
    loadPitches();
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (activeBusiness && form.use_business_profile) {
      setForm((prev) => ({
        ...prev,
        product_name: activeBusiness.product_name || '',
        product_description: activeBusiness.product_description || '',
        customer_type: activeBusiness.target_audience || '',
      }));
    }
  }, [activeBusiness, form.use_business_profile]);

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!activeBusinessId) return;
    setGenerating(true);
    try {
      const payload = {
        use_business_profile: form.use_business_profile,
        product_name: form.product_name,
        product_description: form.product_description,
        customer_type: form.customer_type,
        customer_requirements: form.pain_points || 'Effective, clear product fit and trust proof',
        sales_objective: `Convert ${form.customer_type || 'prospect'} via ${form.channel}`,
        channel: form.channel,
        tone: form.tone,
        budget_or_price_sensitivity: form.offer_price
          ? `Offer price: ${currencySymbol}${form.offer_price} ${currency}`
          : '',
        additional_instructions: form.extra_context,
      };
      const res = await api.generatePitch(activeBusinessId, payload);
      const created = res.sales_pitch || res.pitch;
      setSelectedPitch(created);
      setViewFilter('all');
      setEditingKey(null);
      setBriefOpen(false);
      toast.success(`10-part ${form.channel} sales kit generated.`);
      await loadPitches(created?.id);
    } catch (err) {
      toast.error(err.message || 'Failed to generate sales pitch.');
    } finally {
      setGenerating(false);
    }
  };

  const sections = selectedPitch?.output_sections || selectedPitch?.sections || {};
  const activeChannel = selectedPitch?.channel || 'Email';
  const chMeta = CHANNEL_STYLE[activeChannel] || CHANNEL_STYLE.Email;
  const ChannelIcon = chMeta.icon;

  const handleCopy = (key, val) => {
    navigator.clipboard.writeText(toReadablePlainText(val));
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(''), 1800);
  };

  const handleSaveEdit = async (key) => {
    if (!selectedPitch || !activeBusinessId) return;
    setSavingEdit(true);
    try {
      const res = await api.updatePitch(selectedPitch.id, activeBusinessId, {
        sections: { ...sections, [key]: editDraft },
      });
      const updated = res.sales_pitch || res.pitch;
      setSelectedPitch(updated);
      setPitches((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setEditingKey(null);
      toast.success('Sales pitch section updated.');
    } catch (err) {
      toast.error(err.message || 'Failed to save changes.');
    } finally {
      setSavingEdit(false);
    }
  };

  const handleRegenerateSection = async (key) => {
    if (!selectedPitch || !activeBusinessId) return;
    setRegenKey(key);
    try {
      const res = await api.regeneratePitchSection(
        selectedPitch.id,
        activeBusinessId,
        key,
        regenHint,
      );
      const updated = res.sales_pitch || res.pitch;
      setSelectedPitch(updated);
      setPitches((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
      setRegenHint('');
      toast.success('Section regenerated.');
    } catch (err) {
      toast.error(err.message || 'Failed to regenerate section.');
    } finally {
      setRegenKey(null);
    }
  };

  const handleDeletePitch = async (id) => {
    if (!activeBusinessId) return;
    try {
      await api.deletePitch(id, activeBusinessId);
      toast.success('Sales kit deleted.');
      await loadPitches();
    } catch (err) {
      toast.error(err.message || 'Failed to delete sales pitch.');
    }
  };

  const handleSaveReport = async () => {
    if (!selectedPitch || !activeBusinessId) return;
    try {
      await api.createReport(activeBusinessId, {
        title: selectedPitch.title || `Sales Pitch — ${activeChannel}`,
        report_type: 'pitch',
        summary: `${activeChannel} · ${selectedPitch.customer_type || ''} · ${activeBusiness?.name || ''}`,
        payload: sections,
      });
      toast.success('Sales pitch kit saved to Saved Reports.');
    } catch (err) {
      toast.error(err.message || 'Failed to archive report.');
    }
  };

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={MessageSquareQuote}
        title="No Active Business"
        description="Configure your business workspace in Settings to build personalized AI sales pitches."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              AI Sales Pitch Generator
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">Currency: {currency}</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            10-part conversion sales kits with customer-ready DM, Email, WhatsApp & Call scripts plus internal objection playbooks.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant={briefOpen ? 'secondary' : 'primary'}
            size="sm"
            onClick={() => setBriefOpen((p) => !p)}
          >
            {briefOpen ? <ChevronUp className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            {briefOpen ? 'Hide Pitch Brief' : 'New Sales Pitch'}
          </Button>
          {selectedPitch && (
            <Button variant="secondary" size="sm" onClick={handleSaveReport}>
              <BookmarkPlus className="w-4 h-4" /> Save Report
            </Button>
          )}
        </div>
      </div>

      {/* Collapsible New Sales Pitch Form */}
      {briefOpen && (
        <Card className="p-6 border-blue-200 bg-white">
          <div className="flex items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Configure New 10-Part Sales Kit
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Supports Email, WhatsApp, Instagram DM, Facebook Messenger, Discovery Call, LinkedIn DM, and In-Person Meeting.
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
              Pre-fill from {activeBusiness.name}
            </label>
          </div>

          <form onSubmit={handleGenerate} className="mt-5 space-y-5">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
              <Field label="Product or Offer Name" required>
                <Input
                  required
                  value={form.product_name}
                  onChange={(e) => setForm((f) => ({ ...f, product_name: e.target.value }))}
                />
              </Field>
              <Field label="Target Customer Segment" required>
                <Input
                  required
                  value={form.customer_type}
                  onChange={(e) => setForm((f) => ({ ...f, customer_type: e.target.value }))}
                  placeholder="e.g. First-time skincare buyer"
                />
              </Field>
              <Field label="Outreach Channel" required>
                <Select
                  value={form.channel}
                  onChange={(e) => setForm((f) => ({ ...f, channel: e.target.value }))}
                >
                  {CHANNELS.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </Select>
              </Field>
              <Field label={`Offer Price (${currencySymbol} ${currency}, optional)`}>
                <Input
                  type="number"
                  min="0"
                  placeholder="e.g. 1499"
                  value={form.offer_price}
                  onChange={(e) => setForm((f) => ({ ...f, offer_price: e.target.value }))}
                />
              </Field>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Field label="Product Details & Proof" required>
                <Textarea
                  rows={3}
                  required
                  value={form.product_description}
                  onChange={(e) => setForm((f) => ({ ...f, product_description: e.target.value }))}
                />
              </Field>
              <Field label="Key Customer Pain Points & Tone">
                <div className="space-y-2.5">
                  <Input
                    value={form.pain_points}
                    onChange={(e) => setForm((f) => ({ ...f, pain_points: e.target.value }))}
                    placeholder="e.g. Dull skin, irritation from harsh actives, unsure where to start"
                  />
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
                </div>
              </Field>
            </div>

            <Field label="Specific Context or Objection to Preempt (Optional)">
              <Input
                value={form.extra_context}
                onChange={(e) => setForm((f) => ({ ...f, extra_context: e.target.value }))}
                placeholder="e.g. Prospect commented 'Looks pricey' on Instagram Reel..."
              />
            </Field>

            <div className="flex justify-end gap-2">
              {selectedPitch && (
                <Button type="button" variant="secondary" onClick={() => setBriefOpen(false)}>
                  Cancel
                </Button>
              )}
              <Button type="submit" loading={generating}>
                <Sparkles className="w-4 h-4" /> Generate 10-Part Sales Kit
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Main Content */}
      {loading && !selectedPitch ? (
        <LoadingBlock message="Loading saved sales kits..." />
      ) : pitches.length === 0 && !briefOpen ? (
        <EmptyState
          icon={MessageSquareQuote}
          title="No Sales Pitches Generated Yet"
          description="Choose a channel above (including Instagram DM or Facebook Messenger) to build your 10-part sales kit."
          action={
            <Button onClick={() => setBriefOpen(true)}>
              <Plus className="w-4 h-4" /> Create First Sales Kit
            </Button>
          }
        />
      ) : selectedPitch ? (
        <div className="space-y-6">
          {/* Kit Selector & Filter Strip */}
          <Card className="p-4 sm:p-5">
            <div className="flex flex-col xl:flex-row xl:items-end justify-between gap-4">
              <div className="flex flex-col sm:flex-row sm:items-end gap-3 min-w-0 flex-1">
                <div className="w-full sm:max-w-sm min-w-0">
                  <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                    Saved Sales Kits ({pitches.length})
                  </label>
                  <Select
                    className="w-full truncate"
                    value={selectedPitch.id}
                    onChange={(e) => {
                      const found = pitches.find((p) => p.id === Number(e.target.value));
                      if (found) {
                        setSelectedPitch(found);
                        setEditingKey(null);
                      }
                    }}
                  >
                    {pitches.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title} ({p.channel})
                      </option>
                    ))}
                  </Select>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0 pb-1">
                  <Badge variant="blue" className="gap-1.5">
                    <ChannelIcon className="w-3.5 h-3.5" />
                    {activeChannel}
                  </Badge>
                  {selectedPitch.tone && <Badge variant="neutral">{selectedPitch.tone}</Badge>}
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <div className="flex items-center gap-1 bg-slate-100 rounded-xl p-1 text-xs">
                  {[
                    { id: 'all', label: 'All 10 Sections' },
                    { id: 'customer', label: 'Customer Messages (5)' },
                    { id: 'guidance', label: 'Sales Guidance (5)' },
                  ].map((tab) => (
                    <button
                      key={tab.id}
                      type="button"
                      onClick={() => setViewFilter(tab.id)}
                      className={`px-3 py-1.5 rounded-lg font-medium transition-colors cursor-pointer ${
                        viewFilter === tab.id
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
                  onClick={() => handleDeletePitch(selectedPitch.id)}
                  title="Delete sales kit"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </Button>
              </div>
            </div>

            <div className="mt-4 pt-3 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center gap-2 text-xs">
              <span className="font-medium text-slate-500 shrink-0">
                Optional tweak before regenerating any card:
              </span>
              <Input
                value={regenHint}
                onChange={(e) => setRegenHint(e.target.value)}
                placeholder="e.g. Make opening warmer, shorten to 3 lines, include INR discount anchor..."
                className="text-xs py-1.5"
              />
            </div>
          </Card>

          <div className="space-y-10 max-w-5xl">
            {/* Band 1: Customer-Facing Messages (DM / Email / WhatsApp Card Styling) */}
            {(viewFilter === 'all' || viewFilter === 'customer') && (
              <section className="space-y-4">
                <div className="flex items-center justify-between gap-3 px-1">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-blue-600 text-white flex items-center justify-center">
                      <Send className="w-4 h-4" />
                    </div>
                    <div>
                      <h2 className="text-lg font-semibold text-slate-900">
                        Customer-Facing Messages
                      </h2>
                      <p className="text-xs text-slate-500">
                        Ready-to-send outreach copy tailored for <strong>{activeChannel}</strong>. Copy directly to your prospect thread.
                      </p>
                    </div>
                  </div>
                  <Badge variant="blue">Ready to Send</Badge>
                </div>

                <div className="space-y-4">
                  {CUSTOMER_FACING_SECTIONS.map((sec) => {
                    const rawVal = sections[sec.key];
                    const isEditing = editingKey === sec.key;
                    const isRegen = regenKey === sec.key;
                    const isEmailCard = sec.key === 'sales_email';
                    const isDirectMsgCard =
                      sec.key === 'personalized_sales_pitch' ||
                      sec.key === 'whatsapp_followup_message';

                    const frameStyle = isEmailCard
                      ? 'bg-slate-50/90 border-slate-200'
                      : isDirectMsgCard
                        ? chMeta.bubble
                        : 'bg-white border-slate-200';

                    return (
                      <Card key={sec.key} className="overflow-hidden border-l-4 border-l-blue-500">
                        <div className="px-6 py-4 bg-white border-b border-slate-100 flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex items-center gap-2 flex-wrap">
                              <h3 className="text-base font-semibold text-slate-900">
                                {sec.label}
                              </h3>
                              <Badge variant="blue">
                                {isEmailCard ? 'Email Card' : isDirectMsgCard ? chMeta.tag : 'Customer Copy'}
                              </Badge>
                            </div>
                            <p className="text-xs text-slate-500 mt-0.5">{sec.subtitle}</p>
                          </div>

                          <div className="flex items-center gap-1.5">
                            <Button
                              size="sm"
                              variant={copiedKey === sec.key ? 'secondary' : 'primary'}
                              onClick={() => handleCopy(sec.key, rawVal)}
                            >
                              {copiedKey === sec.key ? (
                                <Check className="w-3.5 h-3.5 text-emerald-600" />
                              ) : (
                                <Copy className="w-3.5 h-3.5" />
                              )}
                              {copiedKey === sec.key ? 'Copied' : 'Copy Message'}
                            </Button>
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => {
                                if (isEditing) {
                                  setEditingKey(null);
                                } else {
                                  setEditingKey(sec.key);
                                  setEditDraft(toReadablePlainText(rawVal));
                                }
                              }}
                            >
                              {isEditing ? <X className="w-3.5 h-3.5" /> : <Edit3 className="w-3.5 h-3.5" />}
                              {isEditing ? 'Cancel' : 'Edit'}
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

                        <div className="p-6">
                          {isEditing ? (
                            <div className="space-y-3 max-w-[76ch]">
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
                                  <Save className="w-3.5 h-3.5" /> Save
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <div className={`rounded-2xl border p-5 max-w-[76ch] ${frameStyle}`}>
                              {(isEmailCard || isDirectMsgCard) && (
                                <div className="mb-3 pb-2 border-b border-slate-200/70 flex items-center justify-between text-[11px] font-medium text-slate-500">
                                  <span className="flex items-center gap-1.5">
                                    <ChannelIcon className="w-3.5 h-3.5 text-blue-600" />
                                    {isEmailCard
                                      ? `From: ${activeBusiness.name} Sales Team`
                                      : `${activeChannel} · Prospect Message Preview`}
                                  </span>
                                  <span>{selectedPitch.customer_type || 'Prospect'}</span>
                                </div>
                              )}
                              <RichContent value={rawVal} />
                            </div>
                          )}
                        </div>
                      </Card>
                    );
                  })}
                </div>
              </section>
            )}

            {/* Band 2: Internal Sales Guidance & Follow-Up Cadence */}
            {(viewFilter === 'all' || viewFilter === 'guidance') && (
              <section className="space-y-4">
                <div className="flex items-center justify-between gap-3 px-1">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-slate-800 text-white flex items-center justify-center">
                      <Compass className="w-4 h-4" />
                    </div>
                    <div>
                      <h2 className="text-lg font-semibold text-slate-900">
                        Internal Sales Guidance & Playbook
                      </h2>
                      <p className="text-xs text-slate-500">
                        Rep coaching notes, objection handling, closing prompts, and multi-day follow-up sequencing.
                      </p>
                    </div>
                  </div>
                  <Badge variant="neutral">Internal Playbook</Badge>
                </div>

                <div className="space-y-4">
                  {INTERNAL_GUIDANCE_SECTIONS.map((sec) => {
                    const rawVal = sections[sec.key];
                    const isEditing = editingKey === sec.key;
                    const isRegen = regenKey === sec.key;

                    return (
                      <Card key={sec.key} className="overflow-hidden border-l-4 border-l-slate-700">
                        <div className="px-6 py-4 bg-slate-50/70 border-b border-slate-100 flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <h3 className="text-base font-semibold text-slate-900">{sec.label}</h3>
                            <p className="text-xs text-slate-500 mt-0.5">{sec.subtitle}</p>
                          </div>

                          <div className="flex items-center gap-1.5">
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleCopy(sec.key, rawVal)}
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
                              onClick={() => {
                                if (isEditing) {
                                  setEditingKey(null);
                                } else {
                                  setEditingKey(sec.key);
                                  setEditDraft(toReadablePlainText(rawVal));
                                }
                              }}
                            >
                              {isEditing ? <X className="w-3.5 h-3.5" /> : <Edit3 className="w-3.5 h-3.5" />}
                              {isEditing ? 'Cancel' : 'Edit'}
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

                        <div className="px-6 py-5 max-w-[76ch]">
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
                                  <Save className="w-3.5 h-3.5" /> Save
                                </Button>
                              </div>
                            </div>
                          ) : (
                            <RichContent value={rawVal} />
                          )}
                        </div>
                      </Card>
                    );
                  })}
                </div>
              </section>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}
