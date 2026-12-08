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

function MarketMindShell() {
  const [currentPage, setCurrentPage] = useState('dashboard');
  const [settingsScrollTarget, setSettingsScrollTarget] = useState(null);
  const { loading } = useWorkspace();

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
