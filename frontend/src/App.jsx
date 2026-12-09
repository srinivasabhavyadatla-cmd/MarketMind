import { useState } from 'react';
import { ToastProvider } from './hooks/useToast';
import { WorkspaceProvider, useWorkspace } from './hooks/useWorkspace';
import { AppLayout } from './layouts/AppLayout';
import { LoadingBlock } from './components/UI';
import { DashboardPage } from './pages/DashboardPage';
import { CampaignGeneratorPage } from './pages/CampaignGeneratorPage';
import { SalesPitchGeneratorPage } from './pages/SalesPitchGeneratorPage';
import { LeadIntelligencePage } from './pages/LeadIntelligencePage';
import { MarketingAnalyticsPage } from './pages/MarketingAnalyticsPage';
import { KnowledgeAssistantPage } from './pages/KnowledgeAssistantPage';
import { SavedReportsPage } from './pages/SavedReportsPage';
import { SettingsPage } from './pages/SettingsPage';

function DemoPasscodeGate({ authError, onSubmit, loading }) {
  const [passcode, setPasscode] = useState('');

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!passcode.trim() || loading) return;
    onSubmit(passcode.trim());
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100 p-4">
      <form
        onSubmit={handleSubmit}
        className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl space-y-4"
      >
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-sky-400">
            MarketMind Faculty Demo
          </p>
          <h1 className="text-xl font-bold mt-1">Enter Temporary Access Passcode</h1>
          <p className="text-sm text-slate-400 mt-1">
            Protected demo session running on isolated sample data. Destructive edits are disabled.
          </p>
        </div>

        {authError ? (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
            {authError}
          </div>
        ) : null}

        <div>
          <label htmlFor="demo-passcode" className="block text-xs font-medium text-slate-300 mb-1.5">
            Demo Passcode
          </label>
          <input
            id="demo-passcode"
            type="password"
            autoComplete="off"
            value={passcode}
            onChange={(e) => setPasscode(e.target.value)}
            placeholder="Enter passcode provided for this demo"
            className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-slate-100 focus:border-sky-500 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={!passcode.trim() || loading}
          className="w-full rounded-lg bg-sky-500 hover:bg-sky-400 disabled:opacity-50 px-4 py-2.5 text-sm font-semibold text-slate-950 transition"
        >
          {loading ? 'Verifying...' : 'Unlock Demo Workspace'}
        </button>
      </form>
    </div>
  );
}

function MarketMindShell() {
  const [currentPage, setCurrentPage] = useState('dashboard');
  const [settingsScrollTarget, setSettingsScrollTarget] = useState(null);
  const { loading, authRequired, authError, submitDemoPassword } = useWorkspace();

  if (authRequired) {
    return (
      <DemoPasscodeGate
        authError={authError}
        onSubmit={submitDemoPassword}
        loading={loading}
      />
    );
  }

  const handleNavigate = (page, options = {}) => {
    if (page === 'theme-studio') {
      setCurrentPage('settings');
      setSettingsScrollTarget({ section: 'theme-studio', nonce: Date.now() });
      return;
    }
    setCurrentPage(page);
    if (page === 'settings' && options?.section === 'theme-studio') {
      setSettingsScrollTarget({ section: 'theme-studio', nonce: Date.now() });
    } else if (page === 'settings') {
      setSettingsScrollTarget({ section: 'top', nonce: Date.now() });
    } else {
      setSettingsScrollTarget(null);
    }
  };

  const renderPage = () => {
    if (loading) {
      return <LoadingBlock message="Loading MarketMind workspace..." />;
    }
    switch (currentPage) {
      case 'dashboard':
        return <DashboardPage onNavigate={handleNavigate} />;
      case 'campaigns':
        return <CampaignGeneratorPage onNavigate={handleNavigate} />;
      case 'sales-pitch':
        return <SalesPitchGeneratorPage onNavigate={handleNavigate} />;
      case 'leads':
        return <LeadIntelligencePage onNavigate={handleNavigate} />;
      case 'analytics':
        return <MarketingAnalyticsPage onNavigate={handleNavigate} />;
      case 'knowledge':
        return <KnowledgeAssistantPage onNavigate={handleNavigate} />;
      case 'reports':
        return <SavedReportsPage onNavigate={handleNavigate} />;
      case 'settings':
        return <SettingsPage onNavigate={handleNavigate} scrollTarget={settingsScrollTarget} />;
      default:
        return <DashboardPage onNavigate={handleNavigate} />;
    }
  };

  return (
    <AppLayout currentPage={currentPage} onNavigate={handleNavigate}>
      {renderPage()}
    </AppLayout>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <WorkspaceProvider>
        <MarketMindShell />
      </WorkspaceProvider>
    </ToastProvider>
  );
}
