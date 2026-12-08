import { useState } from 'react';
import {
  LayoutDashboard,
  Megaphone,
  MessageSquareQuote,
  Users,
  TrendingUp,
  BookOpen,
  FolderArchive,
  Settings,
  Menu,
  X,
  Building2,
  Bell,
  Sparkles,
  AlertTriangle,
  Moon,
  Sun,
  Palette,
} from 'lucide-react';
import { useWorkspace } from '../hooks/useWorkspace';
import { getPresetById } from '../data/themes';

export const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'campaigns', label: 'Campaign Generator', icon: Megaphone },
  { id: 'sales-pitch', label: 'Sales Pitch Generator', icon: MessageSquareQuote },
  { id: 'leads', label: 'Lead Intelligence', icon: Users },
  { id: 'analytics', label: 'Marketing Analytics', icon: TrendingUp },
  { id: 'knowledge', label: 'Knowledge Assistant', icon: BookOpen },
  { id: 'reports', label: 'Saved Reports', icon: FolderArchive },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function AppLayout({ currentPage, onNavigate, children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const {
    businesses,
    activeBusinessId,
    switchBusiness,
    health,
    loading,
    backendError,
    activeTheme,
    applyTheme,
  } = useWorkspace();

  const currentMeta = NAV_ITEMS.find((n) => n.id === currentPage) || NAV_ITEMS[0];
  const isDark = activeTheme?.mode === 'dark';

  const handleQuickModeToggle = () => {
    const nextMode = isDark ? 'light' : 'dark';
    const preset = !activeTheme?.isCustom && activeTheme?.presetId ? getPresetById(activeTheme.presetId) : null;
    if (preset && preset.variants?.[nextMode]) {
      applyTheme({
        presetId: preset.id,
        name: preset.name,
        mode: nextMode,
        tokens: { ...preset.variants[nextMode] },
        isCustom: false,
        customId: null,
      });
    } else {
      const basePreset = getPresetById('classic-neutral').variants[nextMode];
      applyTheme({
        ...activeTheme,
        mode: nextMode,
        tokens: {
          ...activeTheme.tokens,
          pageBg: basePreset.pageBg,
          cardBg: basePreset.cardBg,
          textPrimary: basePreset.textPrimary,
          textMuted: basePreset.textMuted,
          border: basePreset.border,
          secondaryBtn: basePreset.secondaryBtn,
        },
      });
    }
  };

  const SidebarBody = () => (
    <div
      className="flex flex-col h-full w-64 transition-colors duration-200"
      style={{
        backgroundColor: 'var(--mm-sidebar)',
        color: 'var(--mm-sidebar-text)',
      }}
    >
      <div
        className="px-5 py-5 flex items-center justify-between border-b"
        style={{ borderColor: 'var(--mm-sidebar-border)' }}
      >
        <div className="flex items-center gap-2.5">
          <div
            className="w-8 h-8 rounded-lg flex items-center justify-center font-bold text-sm shadow-xs"
            style={{
              backgroundColor: 'var(--mm-primary)',
              color: 'var(--mm-primary-text)',
            }}
          >
            M
          </div>
          <div>
            <span
              className="font-semibold tracking-tight text-base block leading-none"
              style={{ color: 'var(--mm-sidebar-text)' }}
            >
              MarketMind
            </span>
            <span className="text-[11px]" style={{ color: 'var(--mm-sidebar-muted)' }}>
              Sales & Marketing AI
            </span>
          </div>
        </div>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="lg:hidden cursor-pointer"
          style={{ color: 'var(--mm-sidebar-muted)' }}
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = currentPage === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onNavigate(item.id);
                setMobileOpen(false);
              }}
              style={
                active
                  ? {
                      backgroundColor: 'var(--mm-sidebar-active-bg)',
                      color: 'var(--mm-sidebar-active-text)',
                      borderColor: 'var(--mm-accent)',
                    }
                  : {
                      color: 'var(--mm-sidebar-muted)',
                      borderColor: 'transparent',
                    }
              }
              className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors border cursor-pointer hover:opacity-95"
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div
        className="p-4 border-t text-xs space-y-2"
        style={{ borderColor: 'var(--mm-sidebar-border)' }}
      >
        <div className="flex items-center justify-between" style={{ color: 'var(--mm-sidebar-muted)' }}>
          <span>Theme</span>
          <button
            type="button"
            onClick={() => {
              onNavigate('settings', { section: 'theme-studio' });
              setMobileOpen(false);
            }}
            className="inline-flex items-center gap-1 font-medium cursor-pointer hover:underline"
            style={{ color: 'var(--mm-sidebar-text)' }}
          >
            <Palette className="w-3 h-3" />
            <span className="truncate max-w-[125px]">{activeTheme?.name || 'Classic Neutral'}</span>
          </button>
        </div>
        <div className="flex items-center justify-between" style={{ color: 'var(--mm-sidebar-muted)' }}>
          <span>Groq AI</span>
          {loading && !health ? (
            <span>Checking...</span>
          ) : health?.groq_configured ? (
            <span className="inline-flex items-center gap-1 font-medium" style={{ color: 'var(--mm-success)' }}>
              <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--mm-success)' }} />
              Connected
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 font-medium" style={{ color: 'var(--mm-warning)' }}>
              <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: 'var(--mm-warning)' }} />
              Key Needed
            </span>
          )}
        </div>
        <div className="flex items-center justify-between" style={{ color: 'var(--mm-sidebar-muted)' }}>
          <span>Vector Store</span>
          <span className="font-mono" style={{ color: 'var(--mm-sidebar-text)' }}>
            ChromaDB
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div
      data-mm-themed="true"
      className="min-h-screen flex transition-colors duration-200"
      style={{ backgroundColor: 'var(--mm-bg)', color: 'var(--mm-text)' }}
    >
      {/* Desktop sidebar */}
      <aside
        className="hidden lg:block shrink-0 border-r"
        style={{ borderColor: 'var(--mm-sidebar-border)' }}
      >
        <div className="sticky top-0 h-screen">
          <SidebarBody />
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="relative z-10">
            <SidebarBody />
          </div>
          <div
            className="flex-1 bg-slate-950/60"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header
          className="sticky top-0 z-30 backdrop-blur border-b px-4 sm:px-6 h-16 flex items-center justify-between gap-4 transition-colors duration-200"
          style={{
            backgroundColor: 'var(--mm-card)',
            borderColor: 'var(--mm-border)',
          }}
        >
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100 cursor-pointer"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-lg font-semibold text-slate-900 truncate">
                {currentMeta.label}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
            {/* Business Profile Switcher */}
            <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-200 rounded-lg px-2 sm:px-2.5 py-1.5">
              <Building2 className="w-4 h-4 text-slate-500 shrink-0" />
              {loading && businesses.length === 0 ? (
                <span className="text-xs text-slate-400 px-1">Loading...</span>
              ) : businesses.length > 0 ? (
                <select
                  value={activeBusinessId || ''}
                  onChange={(e) => switchBusiness(e.target.value)}
                  className="bg-transparent text-xs sm:text-sm font-medium text-slate-800 focus:outline-none max-w-[110px] sm:max-w-[200px] cursor-pointer"
                  aria-label="Active business profile"
                >
                  {businesses.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </select>
              ) : (
                <button
                  type="button"
                  onClick={() => onNavigate('settings')}
                  className="text-xs font-medium text-blue-600 hover:underline cursor-pointer"
                >
                  + Create Business Profile
                </button>
              )}
            </div>

            {health && (
              <button
                type="button"
                onClick={() => onNavigate('settings')}
                title={
                  health?.groq_configured
                    ? `Groq active (${health.default_groq_model})`
                    : 'GROQ_API_KEY not configured in backend/.env'
                }
                className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium border cursor-pointer ${
                  health?.groq_configured
                    ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                    : 'bg-amber-50 text-amber-700 border-amber-200'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>{health?.groq_configured ? 'Groq Ready' : 'Setup Groq'}</span>
              </button>
            )}

            <button
              type="button"
              onClick={handleQuickModeToggle}
              className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 cursor-pointer"
              title={`Switch to ${isDark ? 'Light' : 'Dark'} mode`}
              aria-label={`Switch to ${isDark ? 'Light' : 'Dark'} mode`}
            >
              {isDark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <button
              type="button"
              onClick={() => onNavigate('settings', { section: 'theme-studio' })}
              className="hidden sm:inline-flex p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 cursor-pointer"
              title="Open Appearance & Theme Studio"
              aria-label="Open Theme Studio"
            >
              <Palette className="w-4 h-4" />
            </button>

            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              className="p-2 rounded-lg text-slate-500 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
              title="View recent activity on Dashboard"
            >
              <Bell className="w-4 h-4" />
            </button>
          </div>
        </header>

        {backendError && (
          <div className="mx-4 sm:mx-6 mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 flex items-center gap-3 text-sm text-rose-800">
            <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0" />
            <span>{backendError}</span>
          </div>
        )}

        <main className="flex-1 p-4 sm:p-6 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
