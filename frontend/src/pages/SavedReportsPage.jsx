import { useCallback, useEffect, useState } from 'react';
import {
  Check,
  Copy,
  Download,
  Edit3,
  FileDown,
  FolderArchive,
  RefreshCw,
  Search,
  Trash2,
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
} from '../components/UI';
import { RichContent, humanizeKey, toReadablePlainText } from '../components/RichContent';
import { formatCurrency } from '../utils/currency';
import { downloadReportAsPdf } from '../utils/pdfExport';

const REPORT_TYPE_LABELS = {
  campaign: 'Campaign Plan',
  pitch: 'Sales Pitch Kit',
  analytics: 'Analytics Report',
  lead_audit: 'Lead Audit',
  rag_summary: 'RAG Insight',
};

function ReportPayloadView({ payload, currency }) {
  if (!payload) {
    return <p className="text-sm text-slate-400 italic">This report contains no payload data.</p>;
  }

  if (typeof payload !== 'object' || Array.isArray(payload)) {
    return (
      <div className="max-w-[76ch]">
        <RichContent value={payload} />
      </div>
    );
  }

  const entries = Object.entries(payload).filter(
    ([, val]) => val !== null && val !== undefined && val !== '',
  );

  if (entries.length === 0) {
    return <p className="text-sm text-slate-400 italic">This report contains no payload sections.</p>;
  }

  return (
    <div className="space-y-4 max-w-[78ch]">
      {entries.map(([key, val]) => {
        if (key === 'overview' && typeof val === 'object' && !Array.isArray(val)) {
          return (
            <div
              key={key}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-3"
            >
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-600">
                Calculated Performance Snapshot ({currency})
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">Revenue</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {formatCurrency(val.revenue, currency, 0)}
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">Ad Spend</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {formatCurrency(val.ad_spend, currency, 0)}
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">ROAS</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {val.roas != null ? `${val.roas}x` : 'N/A'}
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">CAC</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {val.cac != null ? formatCurrency(val.cac, currency) : 'N/A'}
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">Leads</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {val.leads_generated ?? 0}
                  </div>
                </div>
                <div className="rounded-lg bg-white border border-slate-200/80 p-3">
                  <div className="text-[11px] text-slate-500">Conversions</div>
                  <div className="font-mono font-bold text-slate-900 mt-0.5">
                    {val.conversions ?? 0}
                  </div>
                </div>
              </div>
            </div>
          );
        }

        return (
          <div
            key={key}
            className="rounded-xl border border-slate-200/90 bg-white overflow-hidden"
          >
            <div className="px-5 py-3 bg-slate-50/80 border-b border-slate-100">
              <h3 className="text-sm font-semibold text-slate-900">{humanizeKey(key)}</h3>
            </div>
            <div className="px-5 py-4">
              <RichContent value={val} collapsible={false} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function SavedReportsPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, currency } = useWorkspace();
  const toast = useToast();

  const [reports, setReports] = useState([]);
  const [selectedReport, setSelectedReport] = useState(null);
  const [loading, setLoading] = useState(true);

  const [filters, setFilters] = useState({
    report_type: '',
    search: '',
    start_date: '',
    end_date: '',
  });

  const [renameOpen, setRenameOpen] = useState(false);
  const [renameTitle, setRenameTitle] = useState('');
  const [savingRename, setSavingRename] = useState(false);
  const [copied, setCopied] = useState(false);

  const loadReports = useCallback(
    async (activeFilters = filters) => {
      if (!activeBusinessId) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const res = await api.listReports(activeBusinessId, activeFilters);
        const list = res.reports || [];
        setReports(list);
        if (list.length > 0) {
          setSelectedReport((prev) =>
            prev ? list.find((r) => r.id === prev.id) || list[0] : list[0],
          );
        } else {
          setSelectedReport(null);
        }
      } catch (err) {
        toast.error(err.message || 'Failed to load saved reports.');
      } finally {
        setLoading(false);
      }
    },
    [activeBusinessId, filters, toast],
  );

  useEffect(() => {
    setSelectedReport(null);
    loadReports(filters);
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleRenameSubmit = async (e) => {
    e.preventDefault();
    if (!selectedReport || !activeBusinessId || !renameTitle.trim()) return;
    setSavingRename(true);
    try {
      const res = await api.renameReport(selectedReport.id, activeBusinessId, renameTitle.trim());
      const updated = res.report;
      setSelectedReport(updated);
      setReports((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      setRenameOpen(false);
      toast.success('Report renamed.');
    } catch (err) {
      toast.error(err.message || 'Failed to rename report.');
    } finally {
      setSavingRename(false);
    }
  };

  const handleDelete = async (id) => {
    if (!activeBusinessId) return;
    try {
      await api.deleteReport(id, activeBusinessId);
      toast.success('Report deleted.');
      await loadReports(filters);
    } catch (err) {
      toast.error(err.message || 'Failed to delete report.');
    }
  };

  const handleExportJson = (report) => {
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(report.title || 'report').replace(/[^a-z0-9-_]+/gi, '_')}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={FolderArchive}
        title="No Active Business"
        description="Select a business workspace in Settings to browse saved reports."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Saved Reports Archive
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">Currency: {currency}</Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Reopen, search, rename, print/PDF export, or download archived campaigns, sales kits, analytics snapshots, and RAG insights.
          </p>
        </div>
      </div>

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="flex-1 min-w-[200px]">
            <Field label="Search Reports">
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                <Input
                  value={filters.search}
                  onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value }))}
                  placeholder="Search title or summary..."
                  className="pl-9"
                />
              </div>
            </Field>
          </div>
          <div className="w-44">
            <Field label="Report Type">
              <Select
                value={filters.report_type}
                onChange={(e) => setFilters((f) => ({ ...f, report_type: e.target.value }))}
              >
                <option value="">All Types</option>
                {Object.entries(REPORT_TYPE_LABELS).map(([k, lbl]) => (
                  <option key={k} value={k}>
                    {lbl}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
          <div className="w-36">
            <Field label="From">
              <Input
                type="date"
                value={filters.start_date}
                onChange={(e) => setFilters((f) => ({ ...f, start_date: e.target.value }))}
              />
            </Field>
          </div>
          <div className="w-36">
            <Field label="To">
              <Input
                type="date"
                value={filters.end_date}
                onChange={(e) => setFilters((f) => ({ ...f, end_date: e.target.value }))}
              />
            </Field>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" onClick={() => loadReports(filters)} loading={loading}>
              Filter
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                const reset = { report_type: '', search: '', start_date: '', end_date: '' };
                setFilters(reset);
                loadReports(reset);
              }}
            >
              <RefreshCw className="w-3.5 h-3.5" /> Reset
            </Button>
          </div>
        </div>
      </Card>

      {loading && reports.length === 0 ? (
        <LoadingBlock message="Loading archived reports..." />
      ) : reports.length === 0 ? (
        <EmptyState
          icon={FolderArchive}
          title="No Saved Reports Found"
          description="Use the Save Report action in Campaign Generator, Sales Pitch Generator, Marketing Analytics, or Knowledge Assistant to archive items here."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Left: Report Archive List */}
          <Card className="lg:col-span-4 p-4 space-y-2.5">
            <div className="px-1 pb-2 border-b border-slate-100 flex items-center justify-between text-xs font-semibold text-slate-500 uppercase tracking-wider">
              <span>Archived ({reports.length})</span>
            </div>
            <div className="space-y-2 max-h-[68vh] overflow-y-auto pr-1">
              {reports.map((rep) => {
                const isSelected = selectedReport?.id === rep.id;
                return (
                  <button
                    key={rep.id}
                    type="button"
                    onClick={() => setSelectedReport(rep)}
                    className={`w-full text-left rounded-xl border p-3.5 transition-colors cursor-pointer ${
                      isSelected
                        ? 'border-blue-500 bg-blue-50/70'
                        : 'border-slate-200/80 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <Badge variant={isSelected ? 'blue' : 'neutral'}>
                        {REPORT_TYPE_LABELS[rep.report_type] || rep.report_type}
                      </Badge>
                      <span className="text-[11px] font-mono text-slate-400">
                        {String(rep.created_at || '').slice(0, 10)}
                      </span>
                    </div>
                    <p className="text-sm font-semibold text-slate-900 line-clamp-1">
                      {rep.title}
                    </p>
                    {rep.summary && (
                      <p className="text-xs text-slate-500 line-clamp-2 mt-1">{rep.summary}</p>
                    )}
                  </button>
                );
              })}
            </div>
          </Card>

          {/* Right: Structured Report Reader */}
          {selectedReport && (
            <Card className="lg:col-span-8 p-6 space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-slate-100">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant="blue">
                      {REPORT_TYPE_LABELS[selectedReport.report_type] || selectedReport.report_type}
                    </Badge>
                    <span className="text-xs font-mono text-slate-400">
                      Saved {String(selectedReport.created_at || '').slice(0, 19).replace('T', ' ')}
                    </span>
                  </div>
                  <h2 className="text-xl font-bold text-slate-900 mt-2">
                    {selectedReport.title}
                  </h2>
                  {selectedReport.summary && (
                    <p className="text-sm text-slate-500 mt-1">{selectedReport.summary}</p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      navigator.clipboard.writeText(toReadablePlainText(selectedReport.payload));
                      setCopied(true);
                      setTimeout(() => setCopied(false), 1800);
                    }}
                  >
                    {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
                    {copied ? 'Copied' : 'Copy'}
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setRenameTitle(selectedReport.title || '');
                      setRenameOpen(true);
                    }}
                  >
                    <Edit3 className="w-3.5 h-3.5" /> Rename
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() =>
                      downloadReportAsPdf(selectedReport, {
                        businessName: activeBusiness?.name || '',
                        currency,
                      })
                    }
                  >
                    <FileDown className="w-3.5 h-3.5" /> Download PDF
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleExportJson(selectedReport)}
                  >
                    <Download className="w-3.5 h-3.5" /> JSON
                  </Button>
                  <Button
                    size="sm"
                    variant="outlineDanger"
                    onClick={() => handleDelete(selectedReport.id)}
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
              </div>

              <ReportPayloadView payload={selectedReport.payload} currency={currency} />
            </Card>
          )}
        </div>
      )}

      {/* Rename Modal */}
      <Modal
        open={renameOpen}
        onClose={() => setRenameOpen(false)}
        title="Rename Saved Report"
        maxWidth="max-w-md"
      >
        <form onSubmit={handleRenameSubmit} className="space-y-4">
          <Field label="Report Title" required>
            <Input
              required
              value={renameTitle}
              onChange={(e) => setRenameTitle(e.target.value)}
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setRenameOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={savingRename}>
              Save Title
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
