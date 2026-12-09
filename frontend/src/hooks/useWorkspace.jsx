import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, clearDemoPassword, setDemoPassword, setOnAuthRequired } from '../services/api';
import { getCurrencySymbol, normalizeCurrency } from '../utils/currency';
import { getDefaultThemeState } from '../data/themes';
import { applyThemeToDocument } from '../utils/themeEngine';

const WorkspaceContext = createContext(null);
const THEME_STORAGE_KEY = 'marketmind_theme_cache_v1';

function parseThemeStore(rawJson) {
  const fallback = {
    defaultTheme: getDefaultThemeState(),
    profiles: {},
    customThemes: [],
  };
  if (!rawJson) return fallback;
  try {
    const parsed = typeof rawJson === 'string' ? JSON.parse(rawJson) : rawJson;
    if (!parsed || typeof parsed !== 'object') return fallback;
    return {
      defaultTheme: parsed.defaultTheme?.tokens ? parsed.defaultTheme : fallback.defaultTheme,
      profiles: parsed.profiles && typeof parsed.profiles === 'object' ? parsed.profiles : {},
      customThemes: Array.isArray(parsed.customThemes) ? parsed.customThemes : [],
    };
  } catch {
    return fallback;
  }
}

function readCachedThemeStore() {
  try {
    const raw = localStorage.getItem(THEME_STORAGE_KEY);
    return raw ? parseThemeStore(raw) : null;
  } catch {
    return null;
  }
}

function writeCachedThemeStore(store) {
  try {
    localStorage.setItem(THEME_STORAGE_KEY, JSON.stringify(store));
  } catch {
    // Ignore storage quota errors
  }
}

export function WorkspaceProvider({ children }) {
  const [businesses, setBusinesses] = useState([]);
  const [activeBusinessId, setActiveBusinessId] = useState(null);
  const [preferences, setPreferences] = useState({});
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [backendError, setBackendError] = useState('');
  const [authRequired, setAuthRequired] = useState(false);
  const [authError, setAuthError] = useState('');
  const [themeStore, setThemeStore] = useState(
    () => readCachedThemeStore() || parseThemeStore(null),
  );

  useEffect(() => {
    setOnAuthRequired((msg) => {
      setAuthRequired(true);
      setAuthError(msg || 'Demo passcode required.');
    });
    return () => setOnAuthRequired(null);
  }, []);

  const refreshWorkspace = useCallback(async () => {
    setLoading(true);
    setBackendError('');
    try {
      const [healthRes, bizRes, prefRes] = await Promise.all([
        api.getHealth(),
        api.listBusinesses(),
        api.getPreferences(),
      ]);
      setAuthRequired(false);
      setAuthError('');
      setHealth(healthRes);
      const bizList = bizRes.businesses || [];
      setBusinesses(bizList);
      const prefs = prefRes.preferences || {};
      setPreferences(prefs);

      if (prefs.theme_preferences) {
        const syncedStore = parseThemeStore(prefs.theme_preferences);
        setThemeStore(syncedStore);
        writeCachedThemeStore(syncedStore);
      }

      const prefId = prefs.active_business_id ? Number(prefs.active_business_id) : null;
      const validPref = bizList.find((b) => b.id === prefId);
      if (validPref) {
        setActiveBusinessId(validPref.id);
      } else if (bizList.length > 0) {
        setActiveBusinessId(bizList[0].id);
      } else {
        setActiveBusinessId(null);
      }
    } catch (err) {
      if (err?.status === 401) {
        setAuthRequired(true);
        setAuthError(err.message || 'Invalid demo passcode.');
      } else {
        setBackendError(err.message || 'Failed to connect to backend.');
      }
    } finally {
      setLoading(false);
    }
  }, []);

  const submitDemoPassword = useCallback(
    async (password) => {
      setDemoPassword(password);
      await refreshWorkspace();
    },
    [refreshWorkspace],
  );

  const lockDemoSession = useCallback(() => {
    clearDemoPassword();
    setAuthRequired(true);
    setAuthError('');
  }, []);

  useEffect(() => {
    refreshWorkspace();
  }, [refreshWorkspace]);

  const switchBusiness = useCallback(async (id) => {
    const numId = Number(id);
    setActiveBusinessId(numId);
    try {
      const res = await api.updatePreferences({ active_business_id: String(numId) });
      setPreferences(res.preferences || {});
    } catch {
      // Non-blocking preference sync
    }
  }, []);

  const persistThemeStore = useCallback(async (nextStore) => {
    setThemeStore(nextStore);
    writeCachedThemeStore(nextStore);
    try {
      const serialized = JSON.stringify(nextStore);
      const res = await api.updatePreferences({ theme_preferences: serialized });
      if (res.preferences) setPreferences(res.preferences);
    } catch {
      // Keep local state resilient even if request fails transiently
    }
  }, []);

  const activeTheme = useMemo(() => {
    const key = activeBusinessId ? String(activeBusinessId) : '';
    const bizTheme = key && themeStore.profiles?.[key];
    if (bizTheme && bizTheme.tokens) return bizTheme;
    return themeStore.defaultTheme || getDefaultThemeState();
  }, [activeBusinessId, themeStore]);

  useEffect(() => {
    applyThemeToDocument(activeTheme.tokens, activeTheme.mode || 'light');
  }, [activeTheme]);

  const applyTheme = useCallback(
    async (nextThemeState) => {
      const sanitized = {
        presetId: nextThemeState.presetId || 'custom',
        name: nextThemeState.name || 'Custom Theme',
        mode: nextThemeState.mode === 'dark' ? 'dark' : 'light',
        tokens: { ...nextThemeState.tokens },
        isCustom: Boolean(nextThemeState.isCustom),
        customId: nextThemeState.customId || null,
      };
      const key = activeBusinessId ? String(activeBusinessId) : null;
      const nextStore = {
        ...themeStore,
        defaultTheme: key ? themeStore.defaultTheme : sanitized,
        profiles: key
          ? { ...(themeStore.profiles || {}), [key]: sanitized }
          : themeStore.profiles || {},
      };
      await persistThemeStore(nextStore);
    },
    [activeBusinessId, persistThemeStore, themeStore],
  );

  const saveCustomTheme = useCallback(
    async ({ id, name, mode, tokens, applyImmediately = true }) => {
      const customId = id || `custom_${Date.now()}`;
      const entry = {
        id: customId,
        name: String(name || 'Custom Theme').trim().slice(0, 60),
        mode: mode === 'dark' ? 'dark' : 'light',
        tokens: { ...tokens },
        updatedAt: new Date().toISOString(),
      };
      const existing = themeStore.customThemes || [];
      const idx = existing.findIndex((c) => c.id === customId || c.name.toLowerCase() === entry.name.toLowerCase());
      const nextCustomThemes =
        idx >= 0
          ? existing.map((c, i) => (i === idx ? { ...entry, id: c.id } : c))
          : [entry, ...existing].slice(0, 24);
      const savedEntry = idx >= 0 ? { ...entry, id: existing[idx].id } : entry;

      const key = activeBusinessId ? String(activeBusinessId) : null;
      const appliedState = {
        presetId: savedEntry.id,
        name: savedEntry.name,
        mode: savedEntry.mode,
        tokens: { ...savedEntry.tokens },
        isCustom: true,
        customId: savedEntry.id,
      };
      const nextStore = {
        ...themeStore,
        customThemes: nextCustomThemes,
        ...(applyImmediately
          ? key
            ? { profiles: { ...(themeStore.profiles || {}), [key]: appliedState } }
            : { defaultTheme: appliedState }
          : {}),
      };
      await persistThemeStore(nextStore);
      return savedEntry;
    },
    [activeBusinessId, persistThemeStore, themeStore],
  );

  const deleteCustomTheme = useCallback(
    async (customId) => {
      const nextCustomThemes = (themeStore.customThemes || []).filter((c) => c.id !== customId);
      const nextStore = {
        ...themeStore,
        customThemes: nextCustomThemes,
      };
      await persistThemeStore(nextStore);
    },
    [persistThemeStore, themeStore],
  );

  const resetThemeToDefault = useCallback(async () => {
    const def = getDefaultThemeState();
    await applyTheme(def);
    return def;
  }, [applyTheme]);

  const activeBusiness = businesses.find((b) => b.id === activeBusinessId) || null;
  const currency = normalizeCurrency(preferences.currency || 'INR');
  const currencySymbol = getCurrencySymbol(currency);

  return (
    <WorkspaceContext.Provider
      value={{
        businesses,
        activeBusiness,
        activeBusinessId,
        preferences,
        currency,
        currencySymbol,
        health,
        loading,
        backendError,
        authRequired,
        authError,
        submitDemoPassword,
        lockDemoSession,
        refreshWorkspace,
        switchBusiness,
        activeTheme,
        customThemes: themeStore.customThemes || [],
        applyTheme,
        saveCustomTheme,
        deleteCustomTheme,
        resetThemeToDefault,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) throw new Error('useWorkspace must be used within WorkspaceProvider');
  return ctx;
}
