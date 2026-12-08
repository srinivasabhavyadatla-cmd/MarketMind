import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BookmarkPlus,
  Check,
  CheckCircle2,
  Eye,
  LayoutDashboard,
  Megaphone,
  Moon,
  Palette,
  RotateCcw,
  Search,
  Sliders,
  Sparkles,
  Sun,
  Trash2,
  Users,
  Wand2,
  X,
} from 'lucide-react';
import { useWorkspace } from '../hooks/useWorkspace';
import { useToast } from '../hooks/useToast';
import {
  DEFAULT_THEME_ID,
  PRESET_THEMES,
  THEME_CATEGORIES,
  getDefaultThemeState,
  getPresetById,
} from '../data/themes';
import {
  THEME_TOKEN_DEFS,
  autoFixContrast,
  buildCssVariables,
  evaluateThemeContrast,
  isValidHex,
  normalizeHex,
} from '../utils/themeEngine';
import { Badge, Button, Card, Input, Modal, Select } from './UI';

const EDITOR_GROUPS = [
  { id: 'all', label: 'All (17)' },
  { id: 'surfaces', label: 'Surfaces' },
  { id: 'actions', label: 'Buttons & Accent' },
  { id: 'typography', label: 'Text & Borders' },
  { id: 'charts', label: 'Chart Palette' },
  { id: 'status', label: 'Status' },
];

function MiniThemeCard({ preset, mode, selected, onSelect, badgeLabel }) {
  const tokens = preset.variants ? preset.variants[mode] || preset.variants[preset.defaultMode] : preset.tokens;
  const vars = buildCssVariables(tokens, mode);
  const swatches = [tokens.pageBg, tokens.sidebarBg, tokens.cardBg, tokens.primaryBtn, tokens.accent];

  return (
    <button
      type="button"
      onClick={onSelect}
      style={{
        backgroundColor: vars['--mm-card'],
        borderColor: selected ? vars['--mm-primary'] : vars['--mm-border'],
        boxShadow: selected ? `0 0 0 2px ${vars['--mm-primary']}` : undefined,
      }}
      className="group text-left rounded-xl border p-3 transition-all hover:-translate-y-0.5 cursor-pointer flex flex-col gap-2.5"
    >
      {/* Mini UI Thumbnail */}
      <div
        className="w-full h-20 rounded-lg border overflow-hidden flex"
        style={{ backgroundColor: vars['--mm-bg'], borderColor: vars['--mm-border'] }}
      >
        {/* Mini sidebar */}
        <div
          className="w-7 h-full p-1.5 flex flex-col gap-1 shrink-0"
          style={{ backgroundColor: vars['--mm-sidebar'] }}
        >
          <div className="w-3.5 h-3.5 rounded-xs mb-1" style={{ backgroundColor: vars['--mm-primary'] }} />
          <div className="w-full h-1 rounded-full" style={{ backgroundColor: vars['--mm-sidebar-active-text'] }} />
          <div className="w-3/4 h-1 rounded-full opacity-45" style={{ backgroundColor: vars['--mm-sidebar-text'] }} />
          <div className="w-4/5 h-1 rounded-full opacity-45" style={{ backgroundColor: vars['--mm-sidebar-text'] }} />
        </div>
        {/* Mini content */}
        <div className="flex-1 p-2 flex flex-col justify-between gap-1.5 min-w-0">
          <div className="grid grid-cols-2 gap-1">
            <div
              className="rounded-xs p-1 border"
              style={{ backgroundColor: vars['--mm-card'], borderColor: vars['--mm-border'] }}
            >
              <div className="w-5 h-1 rounded-full opacity-50" style={{ backgroundColor: vars['--mm-text-muted'] }} />
              <div className="w-8 h-1.5 rounded-full mt-1" style={{ backgroundColor: vars['--mm-text'] }} />
            </div>
            <div
              className="rounded-xs p-1 border"
              style={{ backgroundColor: vars['--mm-card'], borderColor: vars['--mm-border'] }}
            >
              <div className="w-5 h-1 rounded-full opacity-50" style={{ backgroundColor: vars['--mm-text-muted'] }} />
              <div className="w-7 h-1.5 rounded-full mt-1" style={{ backgroundColor: vars['--mm-accent'] }} />
            </div>
          </div>
          <div className="flex items-end justify-between gap-1">
            <div className="flex items-end gap-1 h-4">
              <div className="w-1.5 h-2 rounded-t-xs" style={{ backgroundColor: vars['--mm-chart-1'] }} />
              <div className="w-1.5 h-3.5 rounded-t-xs" style={{ backgroundColor: vars['--mm-chart-2'] }} />
              <div className="w-1.5 h-4 rounded-t-xs" style={{ backgroundColor: vars['--mm-chart-3'] }} />
              <div className="w-1.5 h-2.5 rounded-t-xs" style={{ backgroundColor: vars['--mm-chart-4'] }} />
            </div>
            <div
              className="px-1.5 py-0.5 rounded-xs text-[7px] font-semibold"
              style={{ backgroundColor: vars['--mm-primary'], color: vars['--mm-primary-text'] }}
            >
              CTA
            </div>
          </div>
        </div>
      </div>

      {/* Card Meta */}
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold truncate" style={{ color: vars['--mm-text'] }}>
            {preset.name}
          </p>
          <p className="text-[10px] truncate mt-0.5" style={{ color: vars['--mm-text-muted'] }}>
            {badgeLabel || preset.category}
          </p>
        </div>
        {selected && (
          <span
            className="w-4 h-4 rounded-full flex items-center justify-center shrink-0"
            style={{ backgroundColor: vars['--mm-primary'], color: vars['--mm-primary-text'] }}
          >
            <Check className="w-2.5 h-2.5" />
          </span>
        )}
      </div>

      {/* Swatches & Light/Dark Availability */}
      <div className="flex items-center justify-between gap-2 pt-0.5">
        <div className="flex items-center gap-1">
          {swatches.map((hex, idx) => (
            <span
              key={idx}
              className="w-3.5 h-3.5 rounded-full border"
              style={{ backgroundColor: hex, borderColor: vars['--mm-border'] }}
              title={hex}
            />
          ))}
        </div>
        <span
          className="text-[9px] font-medium px-1.5 py-0.5 rounded border"
          style={{
            backgroundColor: vars['--mm-surface-muted'],
            color: vars['--mm-text-muted'],
            borderColor: vars['--mm-border'],
          }}
        >
          Light / Dark
        </span>
      </div>
    </button>
  );
}

function LiveThemePreview({ themeState }) {
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const v = useMemo(
    () => buildCssVariables(themeState.tokens, themeState.mode),
    [themeState.tokens, themeState.mode],
  );

  const sampleBars = [
    { label: 'IG', rev: 78, spend: 32 },
    { label: 'Meta', rev: 62, spend: 28 },
    { label: 'Google', rev: 90, spend: 44 },
  ];

  return (
    <div
      className="mm-preview-scope rounded-2xl border overflow-hidden shadow-sm transition-colors duration-150"
      style={{
        backgroundColor: v['--mm-bg'],
        borderColor: v['--mm-border'],
        color: v['--mm-text'],
      }}
    >
      {/* Window Chrome */}
      <div
        className="px-4 py-2.5 border-b flex items-center justify-between gap-2 text-xs"
        style={{
          backgroundColor: v['--mm-card'],
          borderColor: v['--mm-border'],
        }}
      >
        <div className="flex items-center gap-2">
          <Eye className="w-3.5 h-3.5" style={{ color: v['--mm-accent'] }} />
          <span className="font-semibold" style={{ color: v['--mm-text'] }}>
            Live Interactive Preview — {themeState.name} ({themeState.mode === 'dark' ? 'Dark' : 'Light'})
          </span>
        </div>
        <button
          type="button"
          onClick={() => setPreviewModalOpen((p) => !p)}
          className="px-2.5 py-1 rounded-md text-[11px] font-medium border cursor-pointer"
          style={{
            backgroundColor: v['--mm-secondary'],
            color: v['--mm-secondary-text'],
            borderColor: v['--mm-border'],
          }}
        >
          {previewModalOpen ? 'Hide Modal Example' : 'Preview Modal'}
        </button>
      </div>

      {/* App Shell Preview */}
      <div className="relative flex flex-col sm:flex-row min-h-[430px]">
        {/* Mini Sidebar */}
        <div
          className="sm:w-44 p-3 flex flex-col justify-between gap-4 border-b sm:border-b-0 sm:border-r shrink-0"
          style={{
            backgroundColor: v['--mm-sidebar'],
            borderColor: v['--mm-sidebar-border'],
            color: v['--mm-sidebar-text'],
          }}
        >
          <div className="space-y-3">
            <div className="flex items-center gap-2 px-1">
              <div
                className="w-6 h-6 rounded-md flex items-center justify-center text-xs font-bold"
                style={{ backgroundColor: v['--mm-primary'], color: v['--mm-primary-text'] }}
              >
                M
              </div>
              <span className="text-xs font-semibold">MarketMind</span>
            </div>
            <div className="space-y-1">
              {[
                { label: 'Dashboard', icon: LayoutDashboard, active: true },
                { label: 'Campaigns', icon: Megaphone, active: false },
                { label: 'Lead Intel', icon: Users, active: false },
              ].map((nav) => {
                const Icon = nav.icon;
                return (
                  <div
                    key={nav.label}
                    className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-[11px] font-medium border"
                    style={
                      nav.active
                        ? {
                            backgroundColor: v['--mm-sidebar-active-bg'],
                            color: v['--mm-sidebar-active-text'],
                            borderColor: v['--mm-accent'],
                          }
                        : {
                            color: v['--mm-sidebar-muted'],
                            borderColor: 'transparent',
                          }
                    }
                  >
                    <Icon className="w-3.5 h-3.5 shrink-0" />
                    <span>{nav.label}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <div
            className="pt-2 border-t text-[10px] flex items-center justify-between"
            style={{ borderColor: v['--mm-sidebar-border'], color: v['--mm-sidebar-muted'] }}
          >
            <span>Groq AI</span>
            <span style={{ color: v['--mm-success'] }}>Connected</span>
          </div>
        </div>

        {/* Main Workspace Preview */}
        <div className="flex-1 p-4 space-y-3.5 min-w-0">
          {/* KPI Row */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {[
              { label: 'Revenue', val: '₹40,000', sub: 'ROAS 4.00x', dot: v['--mm-chart-1'] },
              { label: 'Ad Spend', val: '₹10,000', sub: 'CAC ₹250', dot: v['--mm-chart-2'] },
              { label: 'Pipeline Leads', val: '3 Hot', sub: 'Avg Score 89', dot: v['--mm-chart-3'] },
            ].map((k) => (
              <div
                key={k.label}
                className="rounded-xl border p-3"
                style={{ backgroundColor: v['--mm-card'], borderColor: v['--mm-border'] }}
              >
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-medium uppercase tracking-wider" style={{ color: v['--mm-text-muted'] }}>
                    {k.label}
                  </span>
                  <span className="w-2 h-2 rounded-full" style={{ backgroundColor: k.dot }} />
                </div>
                <div className="text-base font-bold font-mono mt-1" style={{ color: v['--mm-text'] }}>
                  {k.val}
                </div>
                <div className="text-[10px] mt-0.5" style={{ color: v['--mm-text-muted'] }}>
                  {k.sub}
                </div>
              </div>
            ))}
          </div>

          {/* Chart + Form Sample */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            {/* Mini Bar Chart */}
            <div
              className="md:col-span-7 rounded-xl border p-3 space-y-2.5"
              style={{ backgroundColor: v['--mm-card'], borderColor: v['--mm-border'] }}
            >
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold" style={{ color: v['--mm-text'] }}>
                  Revenue vs Spend Preview
                </span>
                <div className="flex items-center gap-2 text-[10px]" style={{ color: v['--mm-text-muted'] }}>
                  <span className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: v['--mm-chart-1'] }} />
                    Rev
                  </span>
                  <span className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: v['--mm-chart-2'] }} />
                    Spend
                  </span>
                  <span className="flex items-center gap-1">
                    <span className="w-2 h-2 rounded-full" style={{ backgroundColor: v['--mm-chart-3'] }} />
                    Conv
                  </span>
                </div>
              </div>

              <div
                className="h-24 flex items-end justify-around gap-3 pt-2 border-b"
                style={{ borderColor: v['--mm-border'] }}
              >
                {sampleBars.map((b) => (
                  <div key={b.label} className="flex flex-col items-center gap-1 flex-1">
                    <div className="flex items-end gap-1 h-16">
                      <div
                        className="w-3 rounded-t-xs"
                        style={{ height: `${b.rev}%`, backgroundColor: v['--mm-chart-1'] }}
                      />
                      <div
                        className="w-3 rounded-t-xs"
                        style={{ height: `${b.spend}%`, backgroundColor: v['--mm-chart-2'] }}
                      />
                      <div
                        className="w-3 rounded-t-xs"
                        style={{ height: `${Math.round(b.rev * 0.55)}%`, backgroundColor: v['--mm-chart-3'] }}
                      />
                    </div>
                    <span className="text-[10px]" style={{ color: v['--mm-text-muted'] }}>
                      {b.label}
                    </span>
                  </div>
                ))}
              </div>

              {/* Status Badges Row */}
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                {[
                  { label: 'Success', bg: v['--mm-success-soft'], text: v['--mm-success-text'], border: v['--mm-success'] },
                  { label: 'Warning', bg: v['--mm-warning-soft'], text: v['--mm-warning-text'], border: v['--mm-warning'] },
                  { label: 'Hot / Error', bg: v['--mm-error-soft'], text: v['--mm-error-text'], border: v['--mm-error'] },
                  { label: 'Info', bg: v['--mm-info-soft'], text: v['--mm-info-text'], border: v['--mm-info'] },
                ].map((badge) => (
                  <span
                    key={badge.label}
                    className="px-2 py-0.5 rounded-full text-[10px] font-medium border"
                    style={{
                      backgroundColor: badge.bg,
                      color: badge.text,
                      borderColor: badge.border,
                    }}
                  >
                    {badge.label}
                  </span>
                ))}
              </div>
            </div>

            {/* Form & Buttons Preview */}
            <div
              className="md:col-span-5 rounded-xl border p-3 space-y-2.5"
              style={{ backgroundColor: v['--mm-card'], borderColor: v['--mm-border'] }}
            >
              <div className="text-[11px] font-semibold" style={{ color: v['--mm-text'] }}>
                Form & Actions
              </div>
              <div className="space-y-1.5">
                <div className="text-[10px]" style={{ color: v['--mm-text-muted'] }}>
                  Campaign Name
                </div>
                <div
                  className="px-2.5 py-1.5 rounded-lg border text-[11px]"
                  style={{
                    backgroundColor: v['--mm-surface-muted'],
                    borderColor: v['--mm-border'],
                    color: v['--mm-text'],
                  }}
                >
                  GlowSkin Serum Launch
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5 pt-1">
                <span
                  className="px-3 py-1.5 rounded-lg text-[11px] font-medium"
                  style={{ backgroundColor: v['--mm-primary'], color: v['--mm-primary-text'] }}
                >
                  Primary CTA
                </span>
                <span
                  className="px-3 py-1.5 rounded-lg text-[11px] font-medium border"
                  style={{
                    backgroundColor: v['--mm-secondary'],
                    color: v['--mm-secondary-text'],
                    borderColor: v['--mm-border'],
                  }}
                >
                  Secondary
                </span>
              </div>
            </div>
          </div>

          {/* Mini Table Sample */}
          <div
            className="rounded-xl border overflow-hidden"
            style={{ backgroundColor: v['--mm-card'], borderColor: v['--mm-border'] }}
          >
            <table className="w-full text-left text-[11px]">
              <thead
                className="border-b"
                style={{
                  backgroundColor: v['--mm-surface-muted'],
                  borderColor: v['--mm-border'],
                  color: v['--mm-text-muted'],
                }}
              >
                <tr>
                  <th className="px-3 py-1.5 font-semibold">Campaign</th>
                  <th className="px-3 py-1.5 font-semibold">Channel</th>
                  <th className="px-3 py-1.5 font-semibold text-right">ROAS</th>
                </tr>
              </thead>
              <tbody>
                <tr className="border-b" style={{ borderColor: v['--mm-border'] }}>
                  <td className="px-3 py-1.5 font-medium" style={{ color: v['--mm-text'] }}>
                    Vitamin C Launch
                  </td>
                  <td className="px-3 py-1.5" style={{ color: v['--mm-text-muted'] }}>
                    Instagram
                  </td>
                  <td className="px-3 py-1.5 text-right font-mono font-semibold" style={{ color: v['--mm-success-text'] }}>
                    4.00x
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        {/* Popup Modal Preview Overlay */}
        {previewModalOpen && (
          <div className="absolute inset-0 bg-slate-950/45 flex items-center justify-center p-4 z-10">
            <div
              className="w-full max-w-xs rounded-xl border p-4 shadow-xl space-y-3"
              style={{
                backgroundColor: v['--mm-card'],
                borderColor: v['--mm-border'],
                color: v['--mm-text'],
              }}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold">Modal Dialog Preview</span>
                <button
                  type="button"
                  onClick={() => setPreviewModalOpen(false)}
                  className="cursor-pointer"
                  style={{ color: v['--mm-text-muted'] }}
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <p className="text-[11px]" style={{ color: v['--mm-text-muted'] }}>
                Modals, lead drawers, and confirmation dialogs inherit your card surface, border, text, and button colours automatically.
              </p>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setPreviewModalOpen(false)}
                  className="px-2.5 py-1 rounded-md text-[11px] border cursor-pointer"
                  style={{
                    backgroundColor: v['--mm-secondary'],
                    color: v['--mm-secondary-text'],
                    borderColor: v['--mm-border'],
                  }}
                >
                  Close
                </button>
                <button
                  type="button"
                  onClick={() => setPreviewModalOpen(false)}
                  className="px-2.5 py-1 rounded-md text-[11px] font-medium cursor-pointer"
                  style={{
                    backgroundColor: v['--mm-primary'],
                    color: v['--mm-primary-text'],
                  }}
                >
                  Confirm
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function ThemeStudio() {
  const {
    activeBusiness,
    activeTheme,
    customThemes,
    applyTheme,
    saveCustomTheme,
    deleteCustomTheme,
    resetThemeToDefault,
  } = useWorkspace();
  const toast = useToast();

  const [draft, setDraft] = useState(() => ({
    ...activeTheme,
    tokens: { ...activeTheme.tokens },
  }));
  const [category, setCategory] = useState('All Themes');
  const [search, setSearch] = useState('');
  const [editorGroup, setEditorGroup] = useState('all');
  const [hexInputs, setHexInputs] = useState({});
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [customName, setCustomName] = useState('');
  const [mixSourceId, setMixSourceId] = useState(DEFAULT_THEME_ID);
  const [applying, setApplying] = useState(false);

  // Sync draft when user switches active business profile or applies/resets externally
  useEffect(() => {
    setDraft({
      ...activeTheme,
      tokens: { ...activeTheme.tokens },
    });
    setHexInputs({});
  }, [activeTheme]);

  const hasUnsavedChanges = useMemo(
    () =>
      draft.mode !== activeTheme.mode ||
      draft.presetId !== activeTheme.presetId ||
      JSON.stringify(draft.tokens) !== JSON.stringify(activeTheme.tokens),
    [draft, activeTheme],
  );

  const contrastReport = useMemo(() => evaluateThemeContrast(draft.tokens), [draft.tokens]);

  const filteredPresets = useMemo(() => {
    const q = search.trim().toLowerCase();
    return PRESET_THEMES.filter((p) => {
      if (category === 'Custom Themes') return false;
      if (category === 'Dark Themes' && p.defaultMode !== 'dark') return false;
      if (
        category !== 'All Themes' &&
        category !== 'Dark Themes' &&
        p.category !== category
      ) {
        return false;
      }
      if (!q) return true;
      return (
        p.name.toLowerCase().includes(q) ||
        p.description.toLowerCase().includes(q) ||
        p.category.toLowerCase().includes(q)
      );
    });
  }, [category, search]);

  const filteredCustomThemes = useMemo(() => {
    const q = search.trim().toLowerCase();
    return customThemes.filter((c) => {
      if (category !== 'All Themes' && category !== 'Custom Themes') return false;
      if (!q) return true;
      return c.name.toLowerCase().includes(q);
    });
  }, [customThemes, category, search]);

  const handleSelectPreset = (preset) => {
    const targetMode =
      category === 'Dark Themes' ? 'dark' : draft.mode || preset.defaultMode;
    const chosenVariant = preset.variants[targetMode] || preset.variants[preset.defaultMode];
    setDraft({
      presetId: preset.id,
      name: preset.name,
      mode: targetMode,
      tokens: { ...chosenVariant },
      isCustom: false,
      customId: null,
    });
    setHexInputs({});
  };

  const handleSelectCustom = (ct) => {
    setDraft({
      presetId: ct.id,
      name: ct.name,
      mode: ct.mode || 'light',
      tokens: { ...ct.tokens },
      isCustom: true,
      customId: ct.id,
    });
    setHexInputs({});
  };

  const handleModeChange = (nextMode) => {
    if (nextMode === draft.mode) return;
    const basePreset = !draft.isCustom ? getPresetById(draft.presetId) : null;
    if (basePreset && basePreset.variants?.[nextMode]) {
      setDraft((prev) => ({
        ...prev,
        mode: nextMode,
        tokens: { ...basePreset.variants[nextMode] },
      }));
    } else {
      const refTokens = getPresetById(DEFAULT_THEME_ID).variants[nextMode];
      setDraft((prev) => ({
        ...prev,
        mode: nextMode,
        tokens: {
          ...prev.tokens,
          pageBg: refTokens.pageBg,
          cardBg: refTokens.cardBg,
          textPrimary: refTokens.textPrimary,
          textMuted: refTokens.textMuted,
          border: refTokens.border,
          secondaryBtn: refTokens.secondaryBtn,
        },
      }));
    }
    setHexInputs({});
  };

  const handleTokenColorChange = (key, rawVal) => {
    setHexInputs((prev) => ({ ...prev, [key]: rawVal }));
    if (isValidHex(rawVal)) {
      const clean = normalizeHex(rawVal);
      setDraft((prev) => ({
        ...prev,
        isCustom: true,
        tokens: { ...prev.tokens, [key]: clean },
      }));
    }
  };

  const handleRestoreToken = (key) => {
    const base = getPresetById(draft.isCustom ? DEFAULT_THEME_ID : draft.presetId);
    const val = base.variants[draft.mode]?.[key] || getDefaultThemeState().tokens[key];
    setDraft((prev) => ({
      ...prev,
      tokens: { ...prev.tokens, [key]: val },
    }));
    setHexInputs((prev) => {
      const copy = { ...prev };
      delete copy[key];
      return copy;
    });
  };

  const handleMixPalette = (slice) => {
    const donor = getPresetById(mixSourceId)?.variants?.[draft.mode];
    if (!donor) return;
    const sliceKeys = {
      surfaces: ['pageBg', 'sidebarBg', 'cardBg', 'border', 'textPrimary', 'textMuted'],
      actions: ['primaryBtn', 'secondaryBtn', 'accent'],
      charts: ['chart1', 'chart2', 'chart3', 'chart4'],
      status: ['success', 'warning', 'error', 'info'],
    }[slice] || [];

    const patch = {};
    sliceKeys.forEach((k) => {
      patch[k] = donor[k];
    });
    setDraft((prev) => ({
      ...prev,
      isCustom: true,
      name: `${prev.name.replace(/ \(Mixed\)$/, '')} (Mixed)`,
      tokens: { ...prev.tokens, ...patch },
    }));
    setHexInputs({});
    toast.info(`Combined ${slice} palette from ${getPresetById(mixSourceId).name}.`);
  };

  const handleApply = async () => {
    setApplying(true);
    try {
      await applyTheme(draft);
      toast.success(
        `Applied '${draft.name}' (${draft.mode} mode)${activeBusiness ? ` to ${activeBusiness.name}` : ''}.`,
      );
    } finally {
      setApplying(false);
    }
  };

  const handleCancel = () => {
    setDraft({
      ...activeTheme,
      tokens: { ...activeTheme.tokens },
    });
    setHexInputs({});
    toast.info('Discarded unapplied preview changes.');
  };

  const handleReset = async () => {
    setApplying(true);
    try {
      const def = await resetThemeToDefault();
      setDraft(def);
      setHexInputs({});
      toast.success('Reset appearance to Classic Neutral default.');
    } finally {
      setApplying(false);
    }
  };

  const handleSaveCustomSubmit = async (e) => {
    e.preventDefault();
    if (!customName.trim()) {
      toast.error('Please enter a name for your custom theme.');
      return;
    }
    const saved = await saveCustomTheme({
      name: customName.trim(),
      mode: draft.mode,
      tokens: draft.tokens,
      applyImmediately: true,
    });
    setSaveModalOpen(false);
    setCustomName('');
    toast.success(`Saved and applied custom theme '${saved.name}'.`);
  };

  const visibleTokens = THEME_TOKEN_DEFS.filter(
    (def) => editorGroup === 'all' || def.group === editorGroup,
  );

  return (
    <Card className="p-6 space-y-6">
      {/* Studio Header & Primary Controls */}
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 pb-4 border-b border-slate-100">
        <div>
          <div className="flex items-center gap-2.5 flex-wrap">
            <Palette className="w-5 h-5 text-blue-600" />
            <h2 className="text-lg font-semibold text-slate-900">Appearance & Theme Studio</h2>
            <Badge variant="blue">Active: {activeTheme.name} ({activeTheme.mode})</Badge>
            {hasUnsavedChanges && <Badge variant="warning">Preview Modified (Unapplied)</Badge>}
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Browse 22 coordinated SaaS themes, switch Light/Dark modes, mix palettes, edit all 17 colour tokens with WCAG contrast checks, and preview live before applying.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Light / Dark Mode Switch */}
          <div className="inline-flex items-center rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            <button
              type="button"
              onClick={() => handleModeChange('light')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium cursor-pointer transition-colors ${
                draft.mode === 'light'
                  ? 'bg-white text-slate-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Sun className="w-3.5 h-3.5" /> Light
            </button>
            <button
              type="button"
              onClick={() => handleModeChange('dark')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium cursor-pointer transition-colors ${
                draft.mode === 'dark'
                  ? 'bg-white text-slate-900 shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Moon className="w-3.5 h-3.5" /> Dark
            </button>
          </div>

          <Button
            size="sm"
            variant="secondary"
            onClick={() => {
              setCustomName(draft.isCustom ? draft.name : `${draft.name} Custom`);
              setSaveModalOpen(true);
            }}
          >
            <BookmarkPlus className="w-3.5 h-3.5" /> Save Custom Theme
          </Button>
          <Button size="sm" variant="secondary" onClick={handleReset} disabled={applying}>
            <RotateCcw className="w-3.5 h-3.5" /> Reset to Default
          </Button>
          {hasUnsavedChanges && (
            <Button size="sm" variant="ghost" onClick={handleCancel}>
              Cancel
            </Button>
          )}
          <Button size="sm" onClick={handleApply} loading={applying}>
            <Check className="w-3.5 h-3.5" /> Apply Theme
          </Button>
        </div>
      </div>

      {/* Live Preview + Contrast Audit Banner */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        <div className="xl:col-span-7 space-y-3">
          <LiveThemePreview themeState={draft} />
        </div>

        {/* Accessibility & Custom Colour Editor Panel */}
        <div className="xl:col-span-5 space-y-4">
          {/* WCAG Contrast Health Card */}
          <div
            className={`rounded-xl border p-4 space-y-2.5 ${
              contrastReport.passes
                ? 'border-emerald-200 bg-emerald-50/70'
                : 'border-amber-200 bg-amber-50/70'
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                {contrastReport.passes ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                )}
                <span>
                  Accessibility & Contrast ({contrastReport.cardTextRatio}:1 Card · {contrastReport.mutedRatio}:1 Muted)
                </span>
              </div>
              {contrastReport.warnings.length > 0 && (
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setDraft((prev) => ({
                      ...prev,
                      isCustom: true,
                      tokens: autoFixContrast(prev.tokens),
                    }));
                    setHexInputs({});
                    toast.success('Adjusted foreground and border colours for WCAG AA readability.');
                  }}
                >
                  <Wand2 className="w-3.5 h-3.5" /> Auto-Fix
                </Button>
              )}
            </div>
            {contrastReport.warnings.length === 0 ? (
              <p className="text-xs text-emerald-800">
                All text, card surfaces, borders, and status colours meet readability contrast guidelines.
              </p>
            ) : (
              <ul className="space-y-1 text-xs text-amber-900">
                {contrastReport.warnings.map((w) => (
                  <li key={w.id}>• {w.message}</li>
                ))}
              </ul>
            )}
          </div>

          {/* Combine Palettes Box */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
            <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
              <Sparkles className="w-3.5 h-3.5 text-blue-600" />
              <span>Combine Colours from Any Preset</span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="flex-1 min-w-[160px]">
                <Select
                  value={mixSourceId}
                  onChange={(e) => setMixSourceId(e.target.value)}
                  className="!py-1.5 !text-xs"
                >
                  {PRESET_THEMES.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.category})
                    </option>
                  ))}
                </Select>
              </div>
              <Button size="sm" variant="secondary" onClick={() => handleMixPalette('actions')}>
                Use Buttons
              </Button>
              <Button size="sm" variant="secondary" onClick={() => handleMixPalette('surfaces')}>
                Use Surfaces
              </Button>
              <Button size="sm" variant="secondary" onClick={() => handleMixPalette('charts')}>
                Use Charts
              </Button>
            </div>
          </div>

          {/* Individual Colour Pickers */}
          <div className="rounded-xl border border-slate-200 bg-white overflow-hidden">
            <div className="px-4 py-3 bg-slate-50/80 border-b border-slate-100 space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-900">
                  <Sliders className="w-3.5 h-3.5 text-blue-600" />
                  <span>Custom Colour Editor</span>
                </div>
                <span className="text-[11px] text-slate-500">Pick visual or enter #HEX</span>
              </div>
              <div className="flex flex-wrap gap-1">
                {EDITOR_GROUPS.map((g) => (
                  <button
                    key={g.id}
                    type="button"
                    onClick={() => setEditorGroup(g.id)}
                    className={`px-2 py-1 rounded-md text-[11px] font-medium cursor-pointer transition-colors ${
                      editorGroup === g.id
                        ? 'bg-blue-600 text-white'
                        : 'bg-white border border-slate-200 text-slate-600 hover:bg-slate-100'
                    }`}
                  >
                    {g.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="p-3 space-y-2 max-h-[340px] overflow-y-auto">
              {visibleTokens.map((def) => {
                const currentHex = draft.tokens[def.key] || '#000000';
                const inputVal = hexInputs[def.key] !== undefined ? hexInputs[def.key] : currentHex;
                const hexValid = isValidHex(inputVal);
                return (
                  <div
                    key={def.key}
                    className="flex items-center justify-between gap-2 rounded-lg border border-slate-200/80 bg-slate-50/50 px-3 py-2"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-medium text-slate-900 truncate">{def.label}</p>
                      <p className="text-[10px] text-slate-500 truncate">{def.description}</p>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      <input
                        type="color"
                        aria-label={`${def.label} colour picker`}
                        value={normalizeHex(currentHex)}
                        onChange={(e) => handleTokenColorChange(def.key, e.target.value)}
                        className="w-8 h-7 rounded cursor-pointer border border-slate-200 bg-transparent p-0"
                      />
                      <input
                        type="text"
                        aria-label={`${def.label} hex code`}
                        value={inputVal}
                        onChange={(e) => handleTokenColorChange(def.key, e.target.value)}
                        className={`w-20 rounded-md border px-2 py-1 text-[11px] font-mono ${
                          hexValid ? 'border-slate-200' : 'border-rose-500'
                        }`}
                      />
                      <button
                        type="button"
                        onClick={() => handleRestoreToken(def.key)}
                        className="p-1 rounded text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer"
                        title={`Restore default ${def.label}`}
                      >
                        <RotateCcw className="w-3 h-3" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>

      {/* Curated Theme Gallery (22 Presets + Personal Custom Themes) */}
      <div className="space-y-4 pt-2 border-t border-slate-100">
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              Curated Theme Gallery ({PRESET_THEMES.length} Presets{customThemes.length > 0 ? ` · ${customThemes.length} Saved Custom` : ''})
            </h3>
            <p className="text-xs text-slate-500">
              Click any theme to preview immediately on the live studio board above, then click Apply Theme.
            </p>
          </div>
          <div className="relative w-full lg:w-64">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search themes..."
              className="pl-9 !py-1.5 !text-xs"
            />
          </div>
        </div>

        {/* Category Filter Tabs */}
        <div className="flex flex-wrap gap-1.5">
          {THEME_CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-3 py-1.5 rounded-full text-xs font-medium border transition-colors cursor-pointer ${
                category === cat
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100'
              }`}
            >
              {cat}
              {cat === 'Custom Themes' && customThemes.length > 0 ? ` (${customThemes.length})` : ''}
            </button>
          ))}
        </div>

        {/* Saved Custom Themes Row */}
        {filteredCustomThemes.length > 0 && (
          <div className="space-y-2.5">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Your Saved Custom Themes
            </p>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
              {filteredCustomThemes.map((ct) => (
                <div key={ct.id} className="relative">
                  <MiniThemeCard
                    preset={ct}
                    mode={ct.mode || 'light'}
                    selected={draft.isCustom && draft.customId === ct.id}
                    onSelect={() => handleSelectCustom(ct)}
                    badgeLabel={`Custom · ${ct.mode === 'dark' ? 'Dark' : 'Light'}`}
                  />
                  <button
                    type="button"
                    onClick={() => deleteCustomTheme(ct.id)}
                    className="absolute top-2 right-2 p-1 rounded-md bg-white/90 text-rose-600 hover:bg-rose-50 border border-slate-200 cursor-pointer"
                    title="Delete custom theme"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Preset Themes Grid */}
        {filteredPresets.length === 0 && filteredCustomThemes.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center text-xs text-slate-500">
            No themes match your current filter.
          </div>
        ) : (
          filteredPresets.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3.5">
              {filteredPresets.map((preset) => {
                const displayMode =
                  category === 'Dark Themes' ? 'dark' : draft.mode || preset.defaultMode;
                return (
                  <MiniThemeCard
                    key={preset.id}
                    preset={preset}
                    mode={displayMode}
                    selected={!draft.isCustom && draft.presetId === preset.id}
                    onSelect={() => handleSelectPreset(preset)}
                  />
                );
              })}
            </div>
          )
        )}
      </div>

      {/* Save Custom Theme Modal */}
      <Modal
        open={saveModalOpen}
        onClose={() => setSaveModalOpen(false)}
        title="Save Personal Custom Theme"
        subtitle="Saves your customized colours to SQLite preferences so you can reuse or switch anytime."
        maxWidth="max-w-md"
      >
        <form onSubmit={handleSaveCustomSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-slate-700">Custom Theme Name</label>
            <Input
              required
              value={customName}
              onChange={(e) => setCustomName(e.target.value)}
              placeholder="e.g. GlowSkin Studio Brand"
            />
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span>Swatches:</span>
            {[
              draft.tokens.pageBg,
              draft.tokens.sidebarBg,
              draft.tokens.cardBg,
              draft.tokens.primaryBtn,
              draft.tokens.accent,
            ].map((hex, i) => (
              <span
                key={i}
                className="w-4 h-4 rounded-full border border-slate-200"
                style={{ backgroundColor: hex }}
              />
            ))}
            <Badge variant="neutral">{draft.mode === 'dark' ? 'Dark' : 'Light'}</Badge>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setSaveModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">
              <BookmarkPlus className="w-3.5 h-3.5" /> Save & Apply Theme
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
