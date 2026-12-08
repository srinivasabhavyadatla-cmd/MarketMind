import { useCallback, useEffect, useState } from 'react';
import {
  Users,
  Plus,
  Upload,
  Search,
  Edit3,
  Trash2,
  Sparkles,
  Eye,
  Download,
  Building2,
  ShieldAlert,
  Copy,
  BookmarkPlus,
} from 'lucide-react';
import { api } from '../services/api';
import { useWorkspace } from '../hooks/useWorkspace';
import { useToast } from '../hooks/useToast';
import { RichContent, toReadablePlainText } from '../components/RichContent';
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
  formatStructuredValue,
} from '../components/UI';

const EMPTY_LEAD = {
  customer_name: '',
  email: '',
  contact_info: '',
  company: '',
  industry: '',
  customer_requirements: '',
  product_interest: '',
  budget_range: '',
  previous_interactions: '',
  engagement_level: 'Medium',
  lead_source: '',
  purchase_intention: 'Medium',
  follow_up_status: 'New',
};

export function LeadIntelligencePage({ onNavigate }) {
  const { activeBusinessId, currencySymbol } = useWorkspace();
  const toast = useToast();

  const [leads, setLeads] = useState([]);
  const [summary, setSummary] = useState({ total: 0, hot: 0, warm: 0, cold: 0, average_score: 0 });
  const [loading, setLoading] = useState(false);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('All');
  const [statusFilter, setStatusFilter] = useState('All');

  const [formOpen, setFormOpen] = useState(false);
  const [editingLead, setEditingLead] = useState(null);
  const [form, setForm] = useState(EMPTY_LEAD);
  const [saving, setSaving] = useState(false);

  const [csvOpen, setCsvOpen] = useState(false);
  const [csvFile, setCsvFile] = useState(null);
  const [importing, setImporting] = useState(false);

  const [inspectLead, setInspectLead] = useState(null);
  const [generatingFollowup, setGeneratingFollowup] = useState(false);

  const loadLeads = useCallback(async () => {
    if (!activeBusinessId) return;
    setLoading(true);
    try {
      const res = await api.listLeads(activeBusinessId, {
        search,
        category: categoryFilter,
        status: statusFilter,
      });
      setLeads(res.leads || []);
      setSummary(res.summary || { total: 0, hot: 0, warm: 0, cold: 0, average_score: 0 });
    } catch (err) {
      toast.error(err.message);
    } finally {
      setLoading(false);
    }
  }, [activeBusinessId, search, categoryFilter, statusFilter]);

  useEffect(() => {
    setInspectLead(null);
    setEditingLead(null);
    loadLeads();
  }, [loadLeads]);

  const openAdd = () => {
    setEditingLead(null);
    setForm(EMPTY_LEAD);
    setFormOpen(true);
  };

  const openEdit = (lead) => {
    setEditingLead(lead);
    setForm({
      customer_name: lead.customer_name || '',
      email: lead.email || '',
      contact_info: lead.contact_info || '',
      company: lead.company || '',
      industry: lead.industry || '',
      customer_requirements: lead.customer_requirements || '',
      product_interest: lead.product_interest || '',
      budget_range: lead.budget_range || '',
      previous_interactions: lead.previous_interactions || '',
      engagement_level: lead.engagement_level || 'Medium',
      lead_source: lead.lead_source || '',
      purchase_intention: lead.purchase_intention || 'Medium',
      follow_up_status: lead.follow_up_status || 'New',
    });
    setFormOpen(true);
  };

  const handleSaveLead = async (e) => {
    e.preventDefault();
    if (!form.customer_name.trim()) {
      toast.error('Customer name is required.');
      return;
    }
    setSaving(true);
    try {
      if (editingLead) {
        const res = await api.updateLead(editingLead.id, activeBusinessId, form);
        toast.success(`Updated '${res.lead.customer_name}' (Score: ${res.lead.lead_score}/100).`);
        if (inspectLead?.id === editingLead.id) setInspectLead(res.lead);
      } else {
        const res = await api.createLead(activeBusinessId, form);
        toast.success(`Added '${res.lead.customer_name}' (${res.lead.lead_category}, ${res.lead.lead_score}/100).`);
      }
      setFormOpen(false);
      loadLeads();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id, name = '') => {
    if (!window.confirm(`Delete lead '${name || '#' + id}'? This cannot be undone.`)) return;
    try {
      await api.deleteLead(id, activeBusinessId);
      toast.success('Lead deleted.');
      if (inspectLead?.id === id) setInspectLead(null);
      loadLeads();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleQuickStatusUpdate = async (lead, nextStatus) => {
    try {
      const res = await api.updateLead(lead.id, activeBusinessId, { follow_up_status: nextStatus });
      setInspectLead(res.lead);
      toast.success(`Updated status to '${nextStatus}'.`);
      loadLeads();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const handleImportCsv = async (e) => {
    e.preventDefault();
    if (!csvFile) {
      toast.error('Please select a CSV file.');
      return;
    }
    setImporting(true);
    try {
      const res = await api.importLeadsCsv(activeBusinessId, csvFile);
      const parts = [`Imported ${res.imported_count} leads`];
      if (res.duplicates_skipped) parts.push(`${res.duplicates_skipped} duplicates skipped`);
      if (res.skipped_count > (res.duplicates_skipped || 0)) {
        parts.push(`${res.skipped_count - (res.duplicates_skipped || 0)} invalid rows skipped`);
      }
      toast.success(parts.join(' · ') + '.');
      setCsvOpen(false);
      setCsvFile(null);
      loadLeads();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setImporting(false);
    }
  };

  const downloadCsvTemplate = () => {
    const csv =
      'customer_name,email,contact_info,company,industry,product_interest,budget_range,engagement_level,purchase_intention,previous_interactions,customer_requirements,lead_source,follow_up_status\n' +
      `Anita Sharma,anita@acme.io,+91-9876543210,Acme Tech,SaaS,Analytics Suite,${currencySymbol}12000 approved,High,High,Completed product demo,Need automated reporting for 25 reps,LinkedIn,Qualified\n`;
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'marketmind_leads_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleGenerateFollowup = async (leadId) => {
    setGeneratingFollowup(true);
    try {
      const res = await api.generateLeadFollowup(leadId, activeBusinessId);
      setInspectLead(res.lead);
      toast.success('AI follow-up recommendations generated.');
      loadLeads();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setGeneratingFollowup(false);
    }
  };

  const handleSaveLeadAuditReport = async (lead) => {
    if (!activeBusinessId || !lead) return;
    try {
      await api.createReport(activeBusinessId, {
        title: `Lead Audit: ${lead.customer_name} (${lead.lead_category} · ${lead.lead_score}/100)`,
        report_type: 'lead_audit',
        summary: `Product: ${lead.product_interest || 'N/A'} · Status: ${lead.follow_up_status}`,
        payload: {
          lead: {
            customer_name: lead.customer_name,
            email: lead.email,
            contact_info: lead.contact_info,
            product_interest: lead.product_interest,
            budget_range: lead.budget_range,
            engagement_level: lead.engagement_level,
            purchase_intention: lead.purchase_intention,
            follow_up_status: lead.follow_up_status,
            lead_score: lead.lead_score,
            lead_category: lead.lead_category,
          },
          score_breakdown: lead.score_breakdown,
          ai_followup: lead.ai_followup || {},
        },
      });
      toast.success('Lead audit archived to Saved Reports.');
    } catch (err) {
      toast.error(err.message || 'Failed to save lead audit report.');
    }
  };

  if (!activeBusinessId) {
    return (
      <EmptyState
        icon={Building2}
        title="No Active Business Profile"
        description="Select or create a business profile in Settings to manage and score leads."
        action={<Button onClick={() => onNavigate('settings')}>Go to Settings</Button>}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900">Lead Intelligence & Scoring</h2>
          <p className="text-sm text-slate-500 mt-0.5">
            Transparent rule-based 0–100 lead scoring, CSV bulk import, and evidence-grounded AI follow-ups.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setCsvOpen(true)}>
            <Upload className="w-4 h-4" />
            Import CSV
          </Button>
          <Button onClick={openAdd}>
            <Plus className="w-4 h-4" />
            Add Lead
          </Button>
        </div>
      </div>

      {/* Summary Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <Card className="p-4">
          <p className="text-xs text-slate-500">Total Leads</p>
          <p className="text-xl font-semibold font-mono text-slate-900 mt-1">{summary.total}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-rose-600 font-medium">Hot (75–100)</p>
          <p className="text-xl font-semibold font-mono text-slate-900 mt-1">{summary.hot}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-amber-600 font-medium">Warm (45–74)</p>
          <p className="text-xl font-semibold font-mono text-slate-900 mt-1">{summary.warm}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-sky-600 font-medium">Cold (0–44)</p>
          <p className="text-xl font-semibold font-mono text-slate-900 mt-1">{summary.cold}</p>
        </Card>
        <Card className="p-4 col-span-2 sm:col-span-1">
          <p className="text-xs text-slate-500">Average Score</p>
          <p className="text-xl font-semibold font-mono text-slate-900 mt-1">
            {summary.average_score}
          </p>
        </Card>
      </div>

      {/* Search & Filters */}
      <Card className="p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by customer name, email, company, or product interest..."
            className="pl-9"
          />
        </div>
        <div className="w-full sm:w-40">
          <Select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
            <option value="All">All Categories</option>
            <option value="Hot">Hot</option>
            <option value="Warm">Warm</option>
            <option value="Cold">Cold</option>
          </Select>
        </div>
        <div className="w-full sm:w-44">
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="All">All Statuses</option>
            <option value="New">New</option>
            <option value="Contacted">Contacted</option>
            <option value="Qualified">Qualified</option>
            <option value="Proposal Sent">Proposal Sent</option>
            <option value="Converted">Converted</option>
          </Select>
        </div>
      </Card>

      {/* Table */}
      {loading ? (
        <LoadingBlock message="Loading leads..." />
      ) : leads.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No Leads Match Your Filter"
          description="Add a lead manually or import a CSV spreadsheet to run transparent scoring and generate personalized follow-ups."
          action={<Button onClick={openAdd}>Add First Lead</Button>}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-3 px-4">Lead / Company</th>
                  <th className="py-3 px-4">Interest & Budget</th>
                  <th className="py-3 px-4">Intent / Engagement</th>
                  <th className="py-3 px-4">Rule Score</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {leads.map((lead) => (
                  <tr key={lead.id} className="hover:bg-slate-50/60">
                    <td className="py-3 px-4">
                      <p className="font-medium text-slate-900">{lead.customer_name}</p>
                      <p className="text-xs text-slate-500">
                        {[lead.company, lead.email].filter(Boolean).join(' · ') || 'No contact details'}
                      </p>
                    </td>
                    <td className="py-3 px-4">
                      <p className="text-slate-800 text-xs font-medium">
                        {lead.product_interest || 'Not specified'}
                      </p>
                      <p className="text-xs text-slate-500">
                        Budget: {lead.budget_range || 'Unknown'}
                      </p>
                    </td>
                    <td className="py-3 px-4 text-xs text-slate-600">
                      <div>Intent: {lead.purchase_intention}</div>
                      <div>Engagement: {lead.engagement_level}</div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-slate-900">
                          {lead.lead_score}
                        </span>
                        <Badge variant={lead.lead_category.toLowerCase()}>
                          {lead.lead_category}
                        </Badge>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <Badge variant="neutral">{lead.follow_up_status}</Badge>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => setInspectLead(lead)}
                        >
                          <Eye className="w-3.5 h-3.5" />
                          Analyze
                        </Button>
                        <button
                          type="button"
                          onClick={() => openEdit(lead)}
                          className="p-1.5 rounded-md text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
                          title="Edit lead"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(lead.id, lead.customer_name)}
                          className="p-1.5 rounded-md text-slate-400 hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                          title="Delete lead"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Add/Edit Lead Modal */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editingLead ? 'Edit Lead Record' : 'Add New Lead'}
        subtitle="Leads are automatically scored transparently across 6 weighted qualification factors."
      >
        <form onSubmit={handleSaveLead} className="space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Field label="Customer Name" required>
              <Input
                value={form.customer_name}
                onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                required
              />
            </Field>
            <Field label="Email">
              <Input
                type="email"
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="name@company.com"
              />
            </Field>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Field label="Phone / Contact Info">
              <Input
                value={form.contact_info}
                onChange={(e) => setForm({ ...form, contact_info: e.target.value })}
              />
            </Field>
            <Field label="Company">
              <Input
                value={form.company}
                onChange={(e) => setForm({ ...form, company: e.target.value })}
              />
            </Field>
            <Field label="Industry">
              <Input
                value={form.industry}
                onChange={(e) => setForm({ ...form, industry: e.target.value })}
              />
            </Field>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Field label="Product Interest">
              <Input
                value={form.product_interest}
                onChange={(e) => setForm({ ...form, product_interest: e.target.value })}
              />
            </Field>
            <Field label="Budget Range">
              <Input
                value={form.budget_range}
                onChange={(e) => setForm({ ...form, budget_range: e.target.value })}
                placeholder={`e.g., ${currencySymbol}10,000 approved`}
              />
            </Field>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <Field label="Purchase Intent">
              <Select
                value={form.purchase_intention}
                onChange={(e) => setForm({ ...form, purchase_intention: e.target.value })}
              >
                <option>High</option>
                <option>Medium</option>
                <option>Low</option>
              </Select>
            </Field>
            <Field label="Engagement">
              <Select
                value={form.engagement_level}
                onChange={(e) => setForm({ ...form, engagement_level: e.target.value })}
              >
                <option>High</option>
                <option>Medium</option>
                <option>Low</option>
              </Select>
            </Field>
            <Field label="Lead Source">
              <Input
                value={form.lead_source}
                onChange={(e) => setForm({ ...form, lead_source: e.target.value })}
                placeholder="LinkedIn, Inbound..."
              />
            </Field>
            <Field label="Follow-Up Status">
              <Select
                value={form.follow_up_status}
                onChange={(e) => setForm({ ...form, follow_up_status: e.target.value })}
              >
                <option>New</option>
                <option>Contacted</option>
                <option>Qualified</option>
                <option>Proposal Sent</option>
                <option>Negotiating</option>
                <option>Converted</option>
                <option>Lost</option>
              </Select>
            </Field>
          </div>
          <Field label="Customer Requirements">
            <Textarea
              rows={2}
              value={form.customer_requirements}
              onChange={(e) => setForm({ ...form, customer_requirements: e.target.value })}
            />
          </Field>
          <Field label="Previous Interactions">
            <Textarea
              rows={2}
              value={form.previous_interactions}
              onChange={(e) => setForm({ ...form, previous_interactions: e.target.value })}
              placeholder="Demo attended, pricing call, email reply..."
            />
          </Field>
          <div className="pt-2 flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setFormOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              {editingLead ? 'Save & Rescore' : 'Add & Score Lead'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* CSV Import Modal */}
      <Modal
        open={csvOpen}
        onClose={() => setCsvOpen(false)}
        title="Import Leads via CSV"
        subtitle="Upload a UTF-8 CSV file with lead records. Each valid row is automatically scored."
      >
        <form onSubmit={handleImportCsv} className="space-y-4">
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 text-xs text-slate-600 flex items-center justify-between gap-3">
            <span>Need the exact column format? Download our starter template.</span>
            <Button type="button" size="sm" variant="secondary" onClick={downloadCsvTemplate}>
              <Download className="w-3.5 h-3.5" />
              Template CSV
            </Button>
          </div>
          <Field label="Select CSV File" required>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-slate-600 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setCsvOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={importing}>
              Import & Score Leads
            </Button>
          </div>
        </form>
      </Modal>

      {/* Lead Analysis & AI Follow-Up Modal */}
      <Modal
        open={Boolean(inspectLead)}
        onClose={() => setInspectLead(null)}
        title={inspectLead ? `${inspectLead.customer_name} — Lead Intelligence` : ''}
        subtitle={
          inspectLead
            ? `${inspectLead.company || 'Independent'} · Rule Score: ${inspectLead.lead_score}/100 (${inspectLead.lead_category})`
            : ''
        }
        maxWidth="max-w-3xl"
      >
        {inspectLead && (
          <div className="space-y-6">
            {/* 1. Observed Information */}
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                1. Observed CRM Information
              </h4>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5 text-xs bg-slate-50 p-3.5 rounded-xl border border-slate-200">
                <div><span className="text-slate-400 block">Email</span>{inspectLead.email || '—'}</div>
                <div><span className="text-slate-400 block">Phone</span>{inspectLead.contact_info || '—'}</div>
                <div><span className="text-slate-400 block">Source</span>{inspectLead.lead_source || '—'}</div>
                <div><span className="text-slate-400 block">Product Interest</span>{inspectLead.product_interest || '—'}</div>
                <div><span className="text-slate-400 block">Budget</span>{inspectLead.budget_range || '—'}</div>
                <div>
                  <span className="text-slate-400 block mb-0.5">Follow-Up Status</span>
                  <Select
                    value={inspectLead.follow_up_status}
                    onChange={(e) => handleQuickStatusUpdate(inspectLead, e.target.value)}
                    className="!py-1 !px-2 !text-xs"
                  >
                    <option>New</option>
                    <option>Contacted</option>
                    <option>Qualified</option>
                    <option>Proposal Sent</option>
                    <option>Negotiating</option>
                    <option>Converted</option>
                    <option>Lost</option>
                  </Select>
                </div>
                <div className="col-span-2 sm:col-span-3">
                  <span className="text-slate-400 block">Requirements</span>
                  {inspectLead.customer_requirements || 'Not specified'}
                </div>
                <div className="col-span-2 sm:col-span-3">
                  <span className="text-slate-400 block">Previous Interactions</span>
                  {inspectLead.previous_interactions || 'None recorded'}
                </div>
              </div>
            </div>

            {/* 2. Deterministic Rule-Based Score Breakdown */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  2. Transparent Rule-Based Score Breakdown
                </h4>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-bold text-slate-900">
                    {inspectLead.lead_score} / 100
                  </span>
                  <Badge variant={inspectLead.lead_category.toLowerCase()}>
                    {inspectLead.lead_category}
                  </Badge>
                </div>
              </div>
              <div className="border border-slate-200 rounded-xl overflow-hidden">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 px-3">Factor</th>
                      <th className="py-2 px-3">Points</th>
                      <th className="py-2 px-3">Reason</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {(inspectLead.score_breakdown || []).map((row, idx) => (
                      <tr key={idx}>
                        <td className="py-2 px-3 font-medium text-slate-800">{row.factor}</td>
                        <td className="py-2 px-3 font-mono text-slate-700">
                          {row.points}/{row.max_points}
                        </td>
                        <td className="py-2 px-3 text-slate-600">{row.reason}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-2.5 text-xs bg-blue-50/70 border border-blue-100 text-blue-900 p-3 rounded-lg">
                <span className="font-semibold">Rule-Based Next Action:</span>{' '}
                {inspectLead.suggested_next_action}
              </p>
            </div>

            {/* 3. AI-Generated Follow-Up Recommendations */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  3. AI-Generated Follow-Up Recommendations (Groq)
                </h4>
                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleSaveLeadAuditReport(inspectLead)}
                  >
                    <BookmarkPlus className="w-3.5 h-3.5" />
                    Save Report
                  </Button>
                  <Button
                    size="sm"
                    onClick={() => handleGenerateFollowup(inspectLead.id)}
                    loading={generatingFollowup}
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {inspectLead.ai_followup?.recommended_followup_email
                      ? 'Regenerate AI Follow-Up'
                      : 'Generate AI Follow-Up'}
                  </Button>
                </div>
              </div>

              {inspectLead.ai_followup?.recommended_followup_email ? (
                <div className="space-y-3">
                  <div className="flex items-start gap-2 text-[11px] text-amber-800 bg-amber-50 border border-amber-200 p-2.5 rounded-lg">
                    <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                    <span>{inspectLead.ai_followup.disclaimer}</span>
                  </div>
                  {[
                    ['Quality Assessment', inspectLead.ai_followup.quality_assessment, false],
                    ['Qualification Gaps', inspectLead.ai_followup.qualification_gaps, false],
                    ['Recommended Email', inspectLead.ai_followup.recommended_followup_email, true],
                    ['Recommended WhatsApp Message', inspectLead.ai_followup.recommended_whatsapp_message, true],
                    ['Next Steps', inspectLead.ai_followup.next_steps, false],
                  ].map(([title, val, copyable]) => (
                    <div key={title} className="p-4 rounded-xl border border-slate-200 bg-white">
                      <div className="flex items-center justify-between gap-2 pb-2 mb-2.5 border-b border-slate-100">
                        <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                          {title}
                        </p>
                        {copyable && val && (
                          <button
                            type="button"
                            onClick={() => {
                              navigator.clipboard.writeText(toReadablePlainText(val));
                              toast.success(`${title} copied.`);
                            }}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium text-slate-600 hover:bg-slate-100 cursor-pointer"
                          >
                            <Copy className="w-3 h-3" />
                            Copy
                          </button>
                        )}
                      </div>
                      <div className={copyable ? 'p-3 rounded-lg bg-slate-50 border border-slate-200/80' : ''}>
                        <RichContent value={val} />
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 border border-dashed border-slate-200 rounded-xl p-5 text-center">
                  Click "Generate AI Follow-Up" to draft personalized email & WhatsApp outreach grounded strictly in observed lead data.
                </p>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
