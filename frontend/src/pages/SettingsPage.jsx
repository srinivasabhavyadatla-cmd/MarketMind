import { useEffect, useRef, useState } from 'react';
import { Building2, Plus, Trash2, Check, ShieldCheck, Cpu, RefreshCw, Edit3 } from 'lucide-react';
import { api } from '../services/api';
import { useWorkspace } from '../hooks/useWorkspace';
import { useToast } from '../hooks/useToast';
import { ThemeStudio } from '../components/ThemeStudio';
import {
  Badge,
  Button,
  Card,
  Field,
  Input,
  Modal,
  Select,
  Textarea,
} from '../components/UI';

const EMPTY_BIZ = {
  name: '',
  industry: '',
  product_name: '',
  product_description: '',
  product_features: '',
  target_audience: '',
  value_proposition: '',
  brand_tone: 'Professional',
  website: '',
};

const EMBEDDING_OPTIONS = [
  {
    id: 'sentence-transformers/all-MiniLM-L6-v2',
    label: 'sentence-transformers/all-MiniLM-L6-v2 (Fast, 384-dim)',
    note: 'Best balance of CPU speed and general semantic search accuracy.',
  },
  {
    id: 'BAAI/bge-small-en-v1.5',
    label: 'BAAI/bge-small-en-v1.5 (High Precision, 384-dim)',
    note: 'Strong retrieval precision on product specs and dense factual Q&A.',
  },
  {
    id: 'sentence-transformers/all-mpnet-base-v2',
    label: 'sentence-transformers/all-mpnet-base-v2 (Deep Semantic, 768-dim)',
    note: 'Higher dimensionality for nuanced queries; slower on CPU.',
  },
];

export function SettingsPage({ scrollTarget }) {
  const themeStudioRef = useRef(null);
  const {
    businesses,
    activeBusiness,
    activeBusinessId,
    preferences,
    health,
    refreshWorkspace,
    switchBusiness,
  } = useWorkspace();
  const toast = useToast();

  const [form, setForm] = useState(EMPTY_BIZ);
  const [editModalOpen, setEditModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm] = useState(EMPTY_BIZ);
  const [savingBiz, setSavingBiz] = useState(false);
  const [savingEdit, setSavingEdit] = useState(false);

  const [prefForm, setPrefForm] = useState({
    preferred_tone: 'Professional',
    groq_model: 'openai/gpt-oss-120b',
    hf_embedding_model: 'sentence-transformers/all-MiniLM-L6-v2',
    currency: 'INR',
  });
  const [availableModels, setAvailableModels] = useState([]);
  const [savingPrefs, setSavingPrefs] = useState(false);
  const [reindexing, setReindexing] = useState(false);

  useEffect(() => {
    setPrefForm({
      preferred_tone: preferences.preferred_tone || 'Professional',
      groq_model:
        (availableModels.length > 0 && availableModels.includes(preferences.groq_model))
          ? preferences.groq_model
          : health?.default_groq_model || preferences.groq_model || 'openai/gpt-oss-120b',
      hf_embedding_model:
        preferences.hf_embedding_model ||
        health?.hf_embedding_model ||
        'sentence-transformers/all-MiniLM-L6-v2',
      currency: preferences.currency || 'INR',
    });
  }, [preferences, health, availableModels]);

  useEffect(() => {
    api
      .getAiModels()
      .then((res) => setAvailableModels(res.models || []))
      .catch(() => setAvailableModels([]));
  }, [health?.groq_configured]);

  useEffect(() => {
    if (!scrollTarget) return;
    if (scrollTarget.section === 'theme-studio') {
      const timer = setTimeout(() => {
        themeStudioRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }, 60);
      return () => clearTimeout(timer);
    }
    if (scrollTarget.section === 'top') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [scrollTarget]);

  const handleCreateBusiness = async (e) => {
    e.preventDefault();
    if (!form.name.trim()) {
      toast.error('Business name is required.');
      return;
    }
    setSavingBiz(true);
    try {
      const res = await api.createBusiness(form);
      toast.success(`Created new business profile '${res.business.name}' (all existing profiles preserved).`);
      setForm(EMPTY_BIZ);
      await switchBusiness(res.business.id);
      await refreshWorkspace();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSavingBiz(false);
    }
  };

  const handleUpdateBusiness = async (e) => {
    e.preventDefault();
    if (!editingId || !editForm.name.trim()) {
      toast.error('Business name is required.');
      return;
    }
    setSavingEdit(true);
    try {
      await api.updateBusiness(editingId, editForm);
      toast.success(`Updated business profile '${editForm.name}'.`);
      setEditModalOpen(false);
      setEditingId(null);
      await refreshWorkspace();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleDeleteBusiness = async (biz) => {
    if (!window.confirm(`Delete '${biz.name}' and all its campaigns, leads, and documents?`)) {
      return;
    }
    try {
      await api.deleteBusiness(biz.id);
      toast.success(`Deleted '${biz.name}'.`);
      await refreshWorkspace();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleSavePreferences = async (e) => {
    e.preventDefault();
    setSavingPrefs(true);
    try {
      await api.updatePreferences(prefForm);
      toast.success('Workspace preferences saved and applied.');
      await refreshWorkspace();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSavingPrefs(false);
    }
  };

  const handleReindexAll = async () => {
    if (!activeBusinessId) return;
    setReindexing(true);
    try {
      const res = await api.reindexAllDocuments(activeBusinessId, prefForm.hf_embedding_model);
      toast.success(
        `Re-indexed ${res.reindexed_count} document(s) for ${activeBusiness?.name} using ${prefForm.hf_embedding_model}.`,
      );
    } catch (err) {
      toast.error(err.message);
    } finally {
      setReindexing(false);
    }
  };

  const selectedEmbMeta = EMBEDDING_OPTIONS.find((o) => o.id === prefForm.hf_embedding_model);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-900">Workspace & AI Settings</h2>
        <p className="text-sm text-slate-500 mt-0.5">
          Manage isolated business profiles, default AI models, embeddings, and currency preferences.
        </p>
      </div>

      {/* System Status & Security Notice */}
      <Card className="p-5">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="p-2.5 rounded-lg bg-slate-100 text-slate-700">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Backend Environment & API Key Status
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                API keys are strictly managed via backend environment variables (`backend/.env`) and
                are never stored in SQLite or exposed in browser JavaScript.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={health?.groq_configured ? 'success' : 'warning'}>
              Groq API: {health?.groq_configured ? 'Configured' : 'Missing GROQ_API_KEY'}
            </Badge>
            <Badge variant="neutral">DB: SQLite3</Badge>
            <Badge variant="blue">Vector DB: ChromaDB</Badge>
          </div>
        </div>
        {!health?.groq_configured && (
          <div className="mt-4 p-3.5 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
            <p className="font-semibold">How to enable Groq Generative AI:</p>
            <p>
              1. Copy <code className="font-mono bg-amber-100 px-1 rounded">backend/.env.example</code>{' '}
              to <code className="font-mono bg-amber-100 px-1 rounded">backend/.env</code>.
            </p>
            <p>
              2. Set <code className="font-mono bg-amber-100 px-1 rounded">GROQ_API_KEY=your_key</code>{' '}
              from console.groq.com and restart the Python backend server.
            </p>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
        {/* Create New Business Profile Form (strictly creates a new isolated profile) */}
        <Card className="p-5 lg:col-span-3">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Building2 className="w-4 h-4 text-blue-600" />
              <div>
                <h3 className="text-sm font-semibold text-slate-900">
                  Create New Business Profile
                </h3>
                <p className="text-xs text-slate-500">
                  Adds a new isolated workspace without modifying existing saved businesses.
                </p>
              </div>
            </div>
          </div>

          <form onSubmit={handleCreateBusiness} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field label="Business Name" required>
                <Input
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g., NovaPulse SaaS"
                  required
                />
              </Field>
              <Field label="Industry">
                <Input
                  value={form.industry}
                  onChange={(e) => setForm({ ...form, industry: e.target.value })}
                  placeholder="e.g., B2B Analytics, Skincare, FinTech"
                />
              </Field>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field label="Primary Product / Service Name">
                <Input
                  value={form.product_name}
                  onChange={(e) => setForm({ ...form, product_name: e.target.value })}
                  placeholder="e.g., Vitamin C Serum"
                />
              </Field>
              <Field label="Brand Tone">
                <Select
                  value={form.brand_tone}
                  onChange={(e) => setForm({ ...form, brand_tone: e.target.value })}
                >
                  <option>Professional</option>
                  <option>Consultative</option>
                  <option>Bold & Disruptive</option>
                  <option>Friendly & Approachable</option>
                  <option>Executive & Data-Driven</option>
                </Select>
              </Field>
            </div>

            <Field label="Product Description">
              <Textarea
                rows={2}
                value={form.product_description}
                onChange={(e) => setForm({ ...form, product_description: e.target.value })}
                placeholder="Describe what your product does and the core value it delivers..."
              />
            </Field>

            <Field label="Key Features & Differentiators">
              <Textarea
                rows={2}
                value={form.product_features}
                onChange={(e) => setForm({ ...form, product_features: e.target.value })}
                placeholder="Comma-separated features or capabilities..."
              />
            </Field>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Field label="Target Audience">
                <Input
                  value={form.target_audience}
                  onChange={(e) => setForm({ ...form, target_audience: e.target.value })}
                  placeholder="e.g., Young adults interested in skincare"
                />
              </Field>
              <Field label="Website">
                <Input
                  value={form.website}
                  onChange={(e) => setForm({ ...form, website: e.target.value })}
                  placeholder="https://example.com"
                />
              </Field>
            </div>

            <div className="pt-2 flex justify-end">
              <Button type="submit" loading={savingBiz}>
                <Plus className="w-4 h-4" />
                Create Business Profile
              </Button>
            </div>
          </form>
        </Card>

        {/* Right Column: Saved Businesses & Model Preferences */}
        <div className="lg:col-span-2 space-y-6">
          <Card className="p-5">
            <h3 className="text-sm font-semibold text-slate-900 mb-3">
              Saved Business Profiles ({businesses.length})
            </h3>
            {businesses.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">
                No business profiles yet. Create one using the form.
              </p>
            ) : (
              <div className="space-y-2.5">
                {businesses.map((b) => {
                  const isActive = b.id === activeBusinessId;
                  return (
                    <div
                      key={b.id}
                      className={`p-3 rounded-xl border transition-colors ${
                        isActive
                          ? 'border-blue-300 bg-blue-50/50'
                          : 'border-slate-200 bg-white'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold text-slate-900 truncate">
                            {b.name}
                          </p>
                          <p className="text-xs text-slate-500 truncate">
                            {b.industry || 'General'} · {b.product_name || 'No product set'}
                          </p>
                        </div>
                        {isActive && <Badge variant="blue">Active</Badge>}
                      </div>
                      <div className="mt-2.5 flex items-center gap-2">
                        {!isActive && (
                          <Button
                            size="sm"
                            variant="secondary"
                            onClick={() => switchBusiness(b.id)}
                          >
                            <Check className="w-3.5 h-3.5" />
                            Activate
                          </Button>
                        )}
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setEditingId(b.id);
                            setEditForm({
                              name: b.name || '',
                              industry: b.industry || '',
                              product_name: b.product_name || '',
                              product_description: b.product_description || '',
                              product_features: b.product_features || '',
                              target_audience: b.target_audience || '',
                              value_proposition: b.value_proposition || '',
                              brand_tone: b.brand_tone || 'Professional',
                              website: b.website || '',
                            });
                            setEditModalOpen(true);
                          }}
                        >
                          <Edit3 className="w-3.5 h-3.5" />
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          className="text-rose-600 hover:bg-rose-50"
                          onClick={() => handleDeleteBusiness(b)}
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </Card>

          <Card className="p-5">
            <div className="flex items-center gap-2 mb-4">
              <Cpu className="w-4 h-4 text-blue-600" />
              <h3 className="text-sm font-semibold text-slate-900">AI & Embedding Preferences</h3>
            </div>
            <form onSubmit={handleSavePreferences} className="space-y-3.5">
              <Field
                label="Groq Chat Model"
                hint={
                  availableModels.length > 0
                    ? `${availableModels.length} verified models fetched from Groq Cloud`
                    : 'Set GROQ_API_KEY in backend/.env to fetch live model list'
                }
              >
                {availableModels.length > 0 ? (
                  <Select
                    value={prefForm.groq_model}
                    onChange={(e) => setPrefForm({ ...prefForm, groq_model: e.target.value })}
                  >
                    {availableModels.map((m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ))}
                  </Select>
                ) : (
                  <Input
                    value={prefForm.groq_model}
                    onChange={(e) => setPrefForm({ ...prefForm, groq_model: e.target.value })}
                  />
                )}
              </Field>

              <Field
                label="Hugging Face Embedding Model"
                hint={selectedEmbMeta?.note || 'Configurable SentenceTransformer model for ChromaDB'}
              >
                <Select
                  value={prefForm.hf_embedding_model}
                  onChange={(e) =>
                    setPrefForm({ ...prefForm, hf_embedding_model: e.target.value })
                  }
                >
                  {EMBEDDING_OPTIONS.map((opt) => (
                    <option key={opt.id} value={opt.id}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              </Field>

              {activeBusinessId && (
                <div className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                  <span className="text-slate-600">
                    Changed embedding model? Re-index {activeBusiness?.name} docs safely:
                  </span>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    loading={reindexing}
                    onClick={handleReindexAll}
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    Re-index Docs
                  </Button>
                </div>
              )}

              <div className="grid grid-cols-2 gap-3">
                <Field label="Default Tone">
                  <Select
                    value={prefForm.preferred_tone}
                    onChange={(e) => setPrefForm({ ...prefForm, preferred_tone: e.target.value })}
                  >
                    <option>Professional</option>
                    <option>Consultative</option>
                    <option>Persuasive</option>
                    <option>Executive</option>
                  </Select>
                </Field>
                <Field
                  label="Currency"
                  hint="Updates display symbol across all modules without converting stored numbers."
                >
                  <Select
                    value={prefForm.currency}
                    onChange={(e) => setPrefForm({ ...prefForm, currency: e.target.value })}
                  >
                    <option value="INR">INR (₹)</option>
                    <option value="USD">USD ($)</option>
                    <option value="EUR">EUR (€)</option>
                    <option value="GBP">GBP (£)</option>
                  </Select>
                </Field>
              </div>

              <div className="pt-1 flex justify-end">
                <Button type="submit" loading={savingPrefs}>
                  Save Preferences
                </Button>
              </div>
            </form>
          </Card>
        </div>
      </div>

      {/* Dedicated Edit Business Profile Modal (Prevents accidental overwrite on create) */}
      <Modal
        open={editModalOpen}
        onClose={() => {
          setEditModalOpen(false);
          setEditingId(null);
        }}
        title={`Edit Business Profile${editForm.name ? `: ${editForm.name}` : ''}`}
        subtitle="Changes apply only to this business profile."
      >
        <form onSubmit={handleUpdateBusiness} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field label="Business Name" required>
              <Input
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                required
              />
            </Field>
            <Field label="Industry">
              <Input
                value={editForm.industry}
                onChange={(e) => setEditForm({ ...editForm, industry: e.target.value })}
              />
            </Field>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field label="Primary Product / Service Name">
              <Input
                value={editForm.product_name}
                onChange={(e) => setEditForm({ ...editForm, product_name: e.target.value })}
              />
            </Field>
            <Field label="Brand Tone">
              <Select
                value={editForm.brand_tone}
                onChange={(e) => setEditForm({ ...editForm, brand_tone: e.target.value })}
              >
                <option>Professional</option>
                <option>Consultative</option>
                <option>Bold & Disruptive</option>
                <option>Friendly & Approachable</option>
                <option>Executive & Data-Driven</option>
              </Select>
            </Field>
          </div>
          <Field label="Product Description">
            <Textarea
              rows={2}
              value={editForm.product_description}
              onChange={(e) => setEditForm({ ...editForm, product_description: e.target.value })}
            />
          </Field>
          <Field label="Key Features & Differentiators">
            <Textarea
              rows={2}
              value={editForm.product_features}
              onChange={(e) => setEditForm({ ...editForm, product_features: e.target.value })}
            />
          </Field>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <Field label="Target Audience">
              <Input
                value={editForm.target_audience}
                onChange={(e) => setEditForm({ ...editForm, target_audience: e.target.value })}
              />
            </Field>
            <Field label="Website">
              <Input
                value={editForm.website}
                onChange={(e) => setEditForm({ ...editForm, website: e.target.value })}
              />
            </Field>
          </div>
          <div className="pt-2 flex justify-end gap-2">
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setEditModalOpen(false);
                setEditingId(null);
              }}
            >
              Cancel
            </Button>
            <Button type="submit" loading={savingEdit}>
              Save Profile Changes
            </Button>
          </div>
        </form>
      </Modal>

      {/* Dedicated Appearance & Theme Studio Section */}
      <div ref={themeStudioRef} id="theme-studio-section" className="scroll-mt-20">
        <ThemeStudio />
      </div>
    </div>
  );
}
