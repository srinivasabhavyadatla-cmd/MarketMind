import { useCallback, useEffect, useState } from 'react';
import {
  BookmarkPlus,
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Database,
  Eye,
  FileText,
  RefreshCw,
  Send,
  Sparkles,
  Trash2,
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
  Input,
  LoadingBlock,
  Modal,
} from '../components/UI';
import { RichContent, toReadablePlainText } from '../components/RichContent';

const SAMPLE_QUESTIONS = [
  'Summarize our core products, hero ingredients, and key customer benefits.',
  'What pricing, bundles, offers, or guarantees are documented?',
  'What are the top customer objections and recommended proof points?',
];

export function KnowledgeAssistantPage({ onNavigate }) {
  const { activeBusiness, activeBusinessId, preferences } = useWorkspace();
  const toast = useToast();

  const [documents, setDocuments] = useState([]);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [replaceExisting, setReplaceExisting] = useState(false);

  const [previewDoc, setPreviewDoc] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [reindexingId, setReindexingId] = useState(null);
  const [reindexingAll, setReindexingAll] = useState(false);

  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [qaHistory, setQaHistory] = useState([]);
  const [expandedSourcesMap, setExpandedSourcesMap] = useState({});
  const [copiedId, setCopiedId] = useState('');

  const loadDocuments = useCallback(async () => {
    if (!activeBusinessId) {
      setLoadingDocs(false);
      return;
    }
    setLoadingDocs(true);
    try {
      const res = await api.listDocuments(activeBusinessId);
      setDocuments(res.documents || []);
    } catch (err) {
      toast.error(err.message || 'Failed to load knowledge documents.');
    } finally {
      setLoadingDocs(false);
    }
  }, [activeBusinessId, toast]);

  useEffect(() => {
    setQaHistory([]);
    loadDocuments();
  }, [activeBusinessId]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file || !activeBusinessId) return;
    setUploading(true);
    try {
      await api.uploadDocument(
        activeBusinessId,
        file,
        preferences.hf_embedding_model || '',
        replaceExisting,
      );
      toast.success(`"${file.name}" embedded and indexed into ChromaDB.`);
      await loadDocuments();
    } catch (err) {
      toast.error(err.message || 'Failed to upload document.');
    } finally {
      setUploading(false);
    }
  };

  const handlePreview = async (docId) => {
    if (!activeBusinessId) return;
    setLoadingPreview(true);
    try {
      const res = await api.previewDocument(docId, activeBusinessId);
      setPreviewDoc(res.document);
    } catch (err) {
      toast.error(err.message || 'Failed to load document preview.');
    } finally {
      setLoadingPreview(false);
    }
  };

  const handleReindex = async (docId) => {
    if (!activeBusinessId) return;
    setReindexingId(docId);
    try {
      await api.reindexDocument(docId, activeBusinessId, preferences.hf_embedding_model || '');
      toast.success('Document re-indexed with current Hugging Face embedder.');
      await loadDocuments();
    } catch (err) {
      toast.error(err.message || 'Failed to re-index document.');
    } finally {
      setReindexingId(null);
    }
  };

  const handleReindexAll = async () => {
    if (!activeBusinessId) return;
    setReindexingAll(true);
    try {
      await api.reindexAllDocuments(activeBusinessId, preferences.hf_embedding_model || '');
      toast.success('All business documents re-indexed.');
      await loadDocuments();
    } catch (err) {
      toast.error(err.message || 'Failed to re-index all documents.');
    } finally {
      setReindexingAll(false);
    }
  };

  const handleDeleteDoc = async (docId) => {
    if (!activeBusinessId) return;
    try {
      await api.deleteDocument(docId, activeBusinessId);
      toast.success('Document removed from SQLite and ChromaDB.');
      await loadDocuments();
    } catch (err) {
      toast.error(err.message || 'Failed to remove document.');
    }
  };

  const submitQuestion = async (qText) => {
    const clean = String(qText || '').trim();
    if (!clean || !activeBusinessId) return;
    setAsking(true);
    setQuestion('');
    try {
      const compactHistory = qaHistory.slice(-4).map((h) => ({
        question: h.question,
        answer: h.answer,
      }));
      const res = await api.askRag(activeBusinessId, clean, 5, compactHistory);
      const entry = {
        id: `${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
        question: res.question || clean,
        answer: res.answer,
        sources: res.sources || [],
        grounded: Boolean(res.grounded),
        model_used: res.model_used,
      };
      setQaHistory((prev) => [...prev, entry]);
    } catch (err) {
      toast.error(err.message || 'Failed to query Knowledge Assistant.');
    } finally {
      setAsking(false);
    }
  };

  const handleAskSubmit = (e) => {
    e.preventDefault();
    submitQuestion(question);
  };

  const handleSaveQaReport = async (item) => {
    if (!activeBusinessId) return;
    try {
      const sourceCount = Array.isArray(item.sources) ? item.sources.length : 0;
      const matchLabel = item.grounded ? 'Grounded in Docs' : 'No Match';
      await api.createReport(activeBusinessId, {
        title: `RAG Insight: ${item.question.slice(0, 72)}`,
        report_type: 'rag_summary',
        summary: item.grounded
          ? `${sourceCount} grounded source passage(s)`
          : 'No Match — 0 retrieved source passages',
        payload: {
          question: item.question,
          answer: item.answer,
          grounded: Boolean(item.grounded),
          match_status: matchLabel,
          sources: (item.sources || []).map((s) => ({
            filename: s.filename,
            chunk_index: s.chunk_index,
            similarity: s.similarity,
            excerpt: s.content,
          })),
        },
      });
      toast.success('RAG Insight saved to Saved Reports.');
    } catch (err) {
      toast.error(err.message || 'Failed to save RAG Insight.');
    }
  };

  if (!activeBusiness) {
    return (
      <EmptyState
        icon={BookOpen}
        title="No Active Business"
        description="Select a business workspace in Settings to upload documents and query the RAG Knowledge Assistant."
        action={<Button onClick={() => onNavigate('settings')}>Open Settings</Button>}
      />
    );
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              AI Knowledge Assistant (RAG)
            </h1>
            <Badge variant="blue">{activeBusiness.name}</Badge>
            <Badge variant="neutral">
              Embedder: {(preferences.hf_embedding_model || 'all-MiniLM-L6-v2').split('/').pop()}
            </Badge>
          </div>
          <p className="text-sm text-slate-500 mt-1">
            Upload brand playbooks, FAQs, pricing sheets, or PDFs into ChromaDB and ask grounded Groq AI questions with verifiable source passages.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={handleReindexAll}
            loading={reindexingAll}
            disabled={documents.length === 0}
          >
            <RefreshCw className="w-4 h-4" /> Re-index All
          </Button>
          <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium cursor-pointer shadow-xs transition-colors">
            <Upload className="w-4 h-4" />
            <span>{uploading ? 'Indexing...' : 'Upload Document'}</span>
            <input
              type="file"
              accept=".txt,.md,.markdown,.csv,.docx,.pdf"
              disabled={uploading}
              onChange={handleFileUpload}
              className="hidden"
            />
          </label>
        </div>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Left: Knowledge Document Library */}
        <Card className="xl:col-span-4 p-5 space-y-4">
          <div className="flex items-center justify-between gap-2 pb-3 border-b border-slate-100">
            <div className="flex items-center gap-2">
              <Database className="w-4 h-4 text-blue-600" />
              <h2 className="text-sm font-semibold text-slate-900">
                Indexed Documents ({documents.length})
              </h2>
            </div>
            <label className="flex items-center gap-1.5 text-[11px] text-slate-600 cursor-pointer">
              <input
                type="checkbox"
                checked={replaceExisting}
                onChange={(e) => setReplaceExisting(e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
              Replace duplicate
            </label>
          </div>

          {loadingDocs ? (
            <LoadingBlock message="Loading indexed documents..." />
          ) : documents.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-6 text-center text-xs text-slate-500">
              No business documents uploaded yet. Upload TXT, Markdown, CSV, DOCX, or PDF files to ground AI answers.
            </div>
          ) : (
            <div className="space-y-2.5">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  className="rounded-xl border border-slate-200/90 bg-slate-50/60 p-3.5 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5">
                        <FileText className="w-3.5 h-3.5 text-blue-600 shrink-0" />
                        <span className="text-sm font-semibold text-slate-900 truncate">
                          {doc.filename}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 mt-0.5 font-mono">
                        {doc.chunk_count} chunk(s) · {Math.max(1, Math.round((doc.file_size_bytes || 0) / 1024))} KB
                      </p>
                    </div>
                    <Badge variant="neutral">{String(doc.file_type || 'doc').toUpperCase()}</Badge>
                  </div>

                  {doc.content_preview && (
                    <p className="text-xs text-slate-600 line-clamp-2 leading-relaxed">
                      {doc.content_preview}
                    </p>
                  )}

                  <div className="flex items-center justify-end gap-1 pt-1 border-t border-slate-200/60">
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handlePreview(doc.id)}
                      title="Preview extracted text"
                    >
                      <Eye className="w-3.5 h-3.5" /> Preview
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      loading={reindexingId === doc.id}
                      onClick={() => handleReindex(doc.id)}
                      title="Re-index chunks"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => handleDeleteDoc(doc.id)}
                      className="text-rose-600 hover:bg-rose-50"
                      title="Delete document"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Right: Structured Q&A Reading Workspace */}
        <Card className="xl:col-span-8 p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-blue-600" />
                Grounded Knowledge Q&A
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Answers are strictly grounded in retrieved chunks with expandable source passages.
              </p>
            </div>
            {qaHistory.length > 0 && (
              <Button size="sm" variant="ghost" onClick={() => setQaHistory([])}>
                Clear Thread
              </Button>
            )}
          </div>

          {qaHistory.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-200 bg-slate-50/60 p-6 sm:p-8 space-y-4">
              <div className="max-w-lg">
                <h3 className="text-sm font-semibold text-slate-900">
                  Ask anything about {activeBusiness.name}
                </h3>
                <p className="text-xs text-slate-500 mt-1">
                  Try one of these starter questions or write your own query below:
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {SAMPLE_QUESTIONS.map((sq) => (
                  <button
                    key={sq}
                    type="button"
                    disabled={asking || documents.length === 0}
                    onClick={() => submitQuestion(sq)}
                    className="text-left text-xs px-3.5 py-2 rounded-xl border border-slate-200 bg-white hover:border-blue-300 hover:bg-blue-50/60 text-slate-700 transition-colors cursor-pointer disabled:opacity-50"
                  >
                    {sq}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-6">
              {qaHistory.map((item) => {
                const sourcesExpanded = Boolean(expandedSourcesMap[item.id]);
                const uniqueFiles = Array.from(
                  new Set((item.sources || []).map((s) => s.filename).filter(Boolean)),
                );

                return (
                  <div
                    key={item.id}
                    className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-2xs"
                  >
                    {/* User Question Strip */}
                    <div className="px-5 py-3.5 bg-slate-900 text-white flex items-start justify-between gap-3">
                      <div>
                        <span className="text-[10px] font-mono uppercase tracking-wider text-blue-300">
                          Question
                        </span>
                        <p className="text-sm font-medium mt-0.5">{item.question}</p>
                      </div>
                      <Badge variant={item.grounded ? 'success' : 'warning'}>
                        {item.grounded ? 'Grounded in Docs' : 'No Match'}
                      </Badge>
                    </div>

                    {/* Structured Answer Body */}
                    <div className="p-6 space-y-5">
                      <div className="max-w-[75ch]">
                        <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-600 mb-2">
                          AI Answer & Key Information
                        </div>
                        <RichContent value={item.answer} />
                      </div>

                      {/* Key Source Summary & Actions Bar */}
                      <div className="pt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-medium text-slate-500 mr-1">
                            Sources:
                          </span>
                          {uniqueFiles.length > 0 ? (
                            uniqueFiles.map((fname) => (
                              <Badge key={fname} variant="neutral">
                                {fname}
                              </Badge>
                            ))
                          ) : (
                            <span className="text-xs text-slate-400">None retrieved</span>
                          )}
                        </div>

                        <div className="flex items-center gap-2">
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => {
                              navigator.clipboard.writeText(toReadablePlainText(item.answer));
                              setCopiedId(item.id);
                              setTimeout(() => setCopiedId(''), 1800);
                            }}
                          >
                            {copiedId === item.id ? (
                              <Check className="w-3.5 h-3.5 text-emerald-600" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                            {copiedId === item.id ? 'Copied' : 'Copy'}
                          </Button>
                          <Button
                            size="sm"
                            variant="ghost"
                            onClick={() => handleSaveQaReport(item)}
                          >
                            <BookmarkPlus className="w-3.5 h-3.5" /> Save
                          </Button>
                          {(item.sources || []).length > 0 && (
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() =>
                                setExpandedSourcesMap((prev) => ({
                                  ...prev,
                                  [item.id]: !prev[item.id],
                                }))
                              }
                            >
                              {sourcesExpanded ? (
                                <>
                                  <ChevronUp className="w-3.5 h-3.5" /> Hide Sources ({item.sources.length})
                                </>
                              ) : (
                                <>
                                  <ChevronDown className="w-3.5 h-3.5" /> View Source Passages ({item.sources.length})
                                </>
                              )}
                            </Button>
                          )}
                        </div>
                      </div>

                      {/* Expandable Source Passages */}
                      {sourcesExpanded && (item.sources || []).length > 0 && (
                        <div className="space-y-2.5 pt-2">
                          {item.sources.map((src, sIdx) => (
                            <div
                              key={`${src.document_id}-${src.chunk_index}-${sIdx}`}
                              className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                                <span className="font-semibold text-slate-800">
                                  {src.filename} · Chunk #{Number(src.chunk_index) + 1}
                                </span>
                                <Badge variant="blue">
                                  {Math.round((Number(src.similarity) || 0) * 100)}% relevance
                                </Badge>
                              </div>
                              <p className="text-xs text-slate-600 leading-relaxed whitespace-pre-wrap">
                                {src.content}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Question Input Form */}
          <form onSubmit={handleAskSubmit} className="pt-2 flex flex-col sm:flex-row gap-2.5">
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder={
                documents.length > 0
                  ? `Ask a grounded question about ${activeBusiness.name} docs...`
                  : 'Upload at least one document on the left to enable RAG Q&A...'
              }
              disabled={asking}
              className="flex-1"
            />
            <Button type="submit" loading={asking} disabled={!question.trim()}>
              <Send className="w-4 h-4" /> Ask Assistant
            </Button>
          </form>
        </Card>
      </div>

      {/* Document Preview Modal */}
      <Modal
        open={Boolean(previewDoc) || loadingPreview}
        onClose={() => setPreviewDoc(null)}
        title={previewDoc ? previewDoc.filename : 'Loading Preview...'}
        subtitle={
          previewDoc
            ? `${previewDoc.chunk_count} chunk(s) · Indexed with ${previewDoc.embedding_model}`
            : ''
        }
        maxWidth="max-w-3xl"
      >
        {loadingPreview ? (
          <LoadingBlock message="Reading extracted document content..." />
        ) : (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 max-h-[60vh] overflow-y-auto text-sm leading-relaxed text-slate-700 whitespace-pre-wrap">
            {previewDoc?.full_text || previewDoc?.content_preview || 'Empty document.'}
          </div>
        )}
      </Modal>
    </div>
  );
}
