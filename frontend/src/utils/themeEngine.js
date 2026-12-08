/**
 * WCAG 2.1 contrast calculation, hex normalization, and CSS variable derivation
 * for MarketMind's Theme Studio.
 */

export const THEME_TOKEN_DEFS = [
  { key: 'pageBg', label: 'Main Page Background', group: 'surfaces', description: 'Canvas behind cards and modules' },
  { key: 'sidebarBg', label: 'Sidebar Background', group: 'surfaces', description: 'Left navigation rail surface' },
  { key: 'cardBg', label: 'Card & Surface Background', group: 'surfaces', description: 'Panels, forms, modals, and tables' },
  { key: 'primaryBtn', label: 'Primary Button Colour', group: 'actions', description: 'Main call-to-action buttons' },
  { key: 'secondaryBtn', label: 'Secondary Button Colour', group: 'actions', description: 'Secondary controls and surface buttons' },
  { key: 'accent', label: 'Accent Colour', group: 'actions', description: 'Active links, focus rings, and highlights' },
  { key: 'textPrimary', label: 'Primary Text', group: 'typography', description: 'Headings, KPI figures, and body copy' },
  { key: 'textMuted', label: 'Secondary & Muted Text', group: 'typography', description: 'Subtitles, labels, and metadata' },
  { key: 'border', label: 'Border Colour', group: 'typography', description: 'Card dividers, inputs, and table rules' },
  { key: 'chart1', label: 'Chart Series 1 (Revenue / Primary)', group: 'charts', description: 'Primary graph series' },
  { key: 'chart2', label: 'Chart Series 2 (Spend / Secondary)', group: 'charts', description: 'Comparison spend or rate series' },
  { key: 'chart3', label: 'Chart Series 3 (Conversions / Positive)', group: 'charts', description: 'Conversion bars and ROAS series' },
  { key: 'chart4', label: 'Chart Series 4 (Rates / Auxiliary)', group: 'charts', description: 'Auxiliary rates and categorical series' },
  { key: 'success', label: 'Success Colour', group: 'status', description: 'Configured, positive, and Active states' },
  { key: 'warning', label: 'Warning Colour', group: 'status', description: 'Warm leads, alerts, and thresholds' },
  { key: 'error', label: 'Error Colour', group: 'status', description: 'Hot/urgent flags and destructive actions' },
  { key: 'info', label: 'Information Colour', group: 'status', description: 'Cold leads, hints, and info banners' },
];

export function normalizeHex(hex, fallback = '#2563eb') {
  const raw = String(hex || '').trim();
  if (/^#[0-9a-fA-F]{6}$/.test(raw)) return raw.toLowerCase();
  if (/^#[0-9a-fA-F]{3}$/.test(raw)) {
    const r = raw[1];
    const g = raw[2];
    const b = raw[3];
    return `#${r}${r}${g}${g}${b}${b}`.toLowerCase();
  }
  return fallback;
}

export function isValidHex(hex) {
  return /^#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$/.test(String(hex || '').trim());
}

function hexToRgb(hex) {
  const clean = normalizeHex(hex, '#000000').slice(1);
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  };
}

function rgbToHex({ r, g, b }) {
  const clamp = (n) => Math.max(0, Math.min(255, Math.round(n)));
  return (
    '#' +
    [clamp(r), clamp(g), clamp(b)]
      .map((n) => n.toString(16).padStart(2, '0'))
      .join('')
  );
}

export function mixHex(hexA, hexB, weightA = 0.5) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  const w = Math.max(0, Math.min(1, weightA));
  return rgbToHex({
    r: a.r * w + b.r * (1 - w),
    g: a.g * w + b.g * (1 - w),
    b: a.b * w + b.b * (1 - w),
  });
}

export function hexWithAlpha(hex, alpha = 0.15) {
  const { r, g, b } = hexToRgb(hex);
  return `rgba(${r}, ${g}, ${b}, ${Math.max(0, Math.min(1, alpha))})`;
}

export function getRelativeLuminance(hex) {
  const { r, g, b } = hexToRgb(hex);
  const transform = (c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * transform(r) + 0.7152 * transform(g) + 0.0722 * transform(b);
}

export function getContrastRatio(hex1, hex2) {
  const l1 = getRelativeLuminance(hex1);
  const l2 = getRelativeLuminance(hex2);
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return Number(((lighter + 0.05) / (darker + 0.05)).toFixed(2));
}

export function isDarkColor(hex) {
  return getRelativeLuminance(hex) < 0.22;
}

export function pickReadableText(bgHex, lightCandidate = '#ffffff', darkCandidate = '#0f172a') {
  const cLight = getContrastRatio(bgHex, lightCandidate);
  const cDark = getContrastRatio(bgHex, darkCandidate);
  return cLight >= cDark ? lightCandidate : darkCandidate;
}

/**
 * Derive complete runtime CSS variable map from a theme token object.
 */
export function buildCssVariables(tokens, mode = 'light') {
  const isDark = mode === 'dark';
  const pageBg = normalizeHex(tokens.pageBg, isDark ? '#0f172a' : '#f8fafc');
  const sidebarBg = normalizeHex(tokens.sidebarBg, '#020617');
  const cardBg = normalizeHex(tokens.cardBg, isDark ? '#1e293b' : '#ffffff');
  const primaryBtn = normalizeHex(tokens.primaryBtn, '#2563eb');
  const secondaryBtn = normalizeHex(tokens.secondaryBtn, isDark ? '#1e293b' : '#ffffff');
  const accent = normalizeHex(tokens.accent, primaryBtn);
  const textPrimary = normalizeHex(tokens.textPrimary, pickReadableText(cardBg, '#f8fafc', '#0f172a'));
  const textMuted = normalizeHex(tokens.textMuted, isDark ? '#94a3b8' : '#64748b');
  const border = normalizeHex(tokens.border, isDark ? '#334155' : '#e2e8f0');

  const chart1 = normalizeHex(tokens.chart1, primaryBtn);
  const chart2 = normalizeHex(tokens.chart2, '#f59e0b');
  const chart3 = normalizeHex(tokens.chart3, '#10b981');
  const chart4 = normalizeHex(tokens.chart4, '#6366f1');

  const success = normalizeHex(tokens.success, '#10b981');
  const warning = normalizeHex(tokens.warning, '#f59e0b');
  const error = normalizeHex(tokens.error, '#ef4444');
  const info = normalizeHex(tokens.info, '#0ea5e9');

  const sidebarIsDark = isDarkColor(sidebarBg);
  const sidebarText = sidebarIsDark ? '#f1f5f9' : '#0f172a';
  const sidebarMuted = sidebarIsDark ? '#94a3b8' : '#475569';
  const sidebarBorder = sidebarIsDark
    ? mixHex('#ffffff', sidebarBg, 0.1)
    : mixHex('#000000', sidebarBg, 0.1);
  const sidebarHover = sidebarIsDark
    ? mixHex('#ffffff', sidebarBg, 0.08)
    : mixHex('#000000', sidebarBg, 0.06);
  const sidebarActiveBg = hexWithAlpha(accent, sidebarIsDark ? 0.22 : 0.14);
  const sidebarActiveText = sidebarIsDark
    ? mixHex('#ffffff', accent, 0.45)
    : mixHex('#000000', accent, 0.28);

  const surfaceMuted = isDarkColor(cardBg)
    ? mixHex('#ffffff', cardBg, 0.05)
    : mixHex(pageBg, cardBg, 0.65);

  const primaryText = pickReadableText(primaryBtn, '#ffffff', '#0f172a');
  const primaryHover = isDarkColor(primaryBtn)
    ? mixHex('#ffffff', primaryBtn, 0.12)
    : mixHex('#000000', primaryBtn, 0.14);
  const secondaryText = pickReadableText(secondaryBtn, '#f8fafc', '#1e293b');
  const secondaryHover = isDarkColor(secondaryBtn)
    ? mixHex('#ffffff', secondaryBtn, 0.08)
    : mixHex('#000000', secondaryBtn, 0.04);

  const softWeight = isDarkColor(cardBg) ? 0.2 : 0.13;

  return {
    '--mm-mode': isDark ? 'dark' : 'light',
    '--mm-bg': pageBg,
    '--mm-sidebar': sidebarBg,
    '--mm-sidebar-text': sidebarText,
    '--mm-sidebar-muted': sidebarMuted,
    '--mm-sidebar-border': sidebarBorder,
    '--mm-sidebar-hover': sidebarHover,
    '--mm-sidebar-active-bg': sidebarActiveBg,
    '--mm-sidebar-active-text': sidebarActiveText,
    '--mm-card': cardBg,
    '--mm-surface-muted': surfaceMuted,
    '--mm-primary': primaryBtn,
    '--mm-primary-hover': primaryHover,
    '--mm-primary-text': primaryText,
    '--mm-secondary': secondaryBtn,
    '--mm-secondary-hover': secondaryHover,
    '--mm-secondary-text': secondaryText,
    '--mm-accent': accent,
    '--mm-accent-soft': mixHex(accent, cardBg, softWeight),
    '--mm-accent-text': isDarkColor(cardBg) ? mixHex('#ffffff', accent, 0.45) : mixHex('#000000', accent, 0.22),
    '--mm-text': textPrimary,
    '--mm-text-muted': textMuted,
    '--mm-border': border,
    '--mm-chart-1': chart1,
    '--mm-chart-2': chart2,
    '--mm-chart-3': chart3,
    '--mm-chart-4': chart4,
    '--mm-success': success,
    '--mm-success-soft': mixHex(success, cardBg, softWeight),
    '--mm-success-text': isDarkColor(cardBg) ? mixHex('#ffffff', success, 0.45) : mixHex('#000000', success, 0.35),
    '--mm-warning': warning,
    '--mm-warning-soft': mixHex(warning, cardBg, softWeight),
    '--mm-warning-text': isDarkColor(cardBg) ? mixHex('#ffffff', warning, 0.45) : mixHex('#000000', warning, 0.42),
    '--mm-error': error,
    '--mm-error-soft': mixHex(error, cardBg, softWeight),
    '--mm-error-text': isDarkColor(cardBg) ? mixHex('#ffffff', error, 0.45) : mixHex('#000000', error, 0.3),
    '--mm-info': info,
    '--mm-info-soft': mixHex(info, cardBg, softWeight),
    '--mm-info-text': isDarkColor(cardBg) ? mixHex('#ffffff', info, 0.45) : mixHex('#000000', info, 0.32),
  };
}

/**
 * Audit contrast across key foreground/background combinations and return actionable warnings.
 */
export function evaluateThemeContrast(tokens) {
  const warnings = [];
  const cardTextRatio = getContrastRatio(tokens.textPrimary, tokens.cardBg);
  const pageTextRatio = getContrastRatio(tokens.textPrimary, tokens.pageBg);
  const mutedRatio = getContrastRatio(tokens.textMuted, tokens.cardBg);
  const accentRatio = getContrastRatio(tokens.accent, tokens.cardBg);
  const borderDiff = getContrastRatio(tokens.border, tokens.cardBg);

  if (cardTextRatio < 4.5) {
    warnings.push({
      id: 'card-text',
      severity: 'error',
      message: `Primary text on card background contrast is ${cardTextRatio}:1 (recommended ≥ 4.5:1).`,
    });
  }
  if (pageTextRatio < 4.5) {
    warnings.push({
      id: 'page-text',
      severity: 'error',
      message: `Primary text on page background contrast is ${pageTextRatio}:1 (recommended ≥ 4.5:1).`,
    });
  }
  if (mutedRatio < 3.0) {
    warnings.push({
      id: 'muted-text',
      severity: 'warning',
      message: `Muted text on card contrast is ${mutedRatio}:1 (recommended ≥ 3.0:1).`,
    });
  }
  if (accentRatio < 2.6) {
    warnings.push({
      id: 'accent',
      severity: 'warning',
      message: `Accent colour contrast against card is ${accentRatio}:1; links or focus rings may appear faint.`,
    });
  }
  if (borderDiff < 1.08) {
    warnings.push({
      id: 'border',
      severity: 'warning',
      message: 'Border colour is very close to card surface; subtle separation may look flat.',
    });
  }

  return {
    passes: warnings.filter((w) => w.severity === 'error').length === 0,
    cardTextRatio,
    pageTextRatio,
    mutedRatio,
    accentRatio,
    warnings,
  };
}

/**
 * Automatically adjust foreground/border colours to meet WCAG AA contrast while preserving user's surfaces & primary brand hue.
 */
export function autoFixContrast(tokens) {
  const cardDark = isDarkColor(tokens.cardBg);
  const fixedText = pickReadableText(tokens.cardBg, '#f8fafc', '#0f172a');
  const textRatioPage = getContrastRatio(fixedText, tokens.pageBg);
  const finalText = textRatioPage >= 4.5 ? fixedText : pickReadableText(tokens.pageBg, '#ffffff', '#09090b');

  const fixedMuted = cardDark
    ? mixHex('#cbd5e1', tokens.cardBg, 0.72)
    : mixHex('#334155', tokens.cardBg, 0.75);

  const fixedBorder = cardDark
    ? mixHex('#ffffff', tokens.cardBg, 0.16)
    : mixHex('#0f172a', tokens.cardBg, 0.14);

  let fixedAccent = tokens.accent;
  if (getContrastRatio(fixedAccent, tokens.cardBg) < 3.0) {
    fixedAccent = cardDark ? mixHex('#ffffff', tokens.accent, 0.45) : mixHex('#000000', tokens.accent, 0.35);
  }

  return {
    ...tokens,
    textPrimary: finalText,
    textMuted: fixedMuted,
    border: fixedBorder,
    accent: fixedAccent,
  };
}

/**
 * Apply CSS custom properties cleanly to the root document element.
 */
export function applyThemeToDocument(tokens, mode = 'light') {
  if (typeof document === 'undefined') return;
  const vars = buildCssVariables(tokens, mode);
  const root = document.documentElement;
  root.setAttribute('data-theme-mode', mode);
  root.style.colorScheme = mode === 'dark' ? 'dark' : 'light';
  Object.entries(vars).forEach(([k, v]) => {
    root.style.setProperty(k, v);
  });
}
