import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import { authService } from '../services/auth';
import type { AppStateResponse, CaseView } from '../types/api';

export type NavTab = 'cases' | 'batches' | 'analytics' | 'rules' | 'aliases' | 'admin';

export interface ToastItem {
  id: string;
  message: string;
  kind: 'info' | 'ok' | 'err';
}

interface WorkbenchContextValue {
  appState: AppStateResponse | null;
  cases: CaseView[];
  isPreview: boolean;
  loading: boolean;
  error: string;
  activeTab: NavTab;
  selectedCaseId: string | null;
  aliasJumpLabel: string;
  loginOpen: boolean;
  cmdOpen: boolean;
  theme: 'light' | 'dark';
  toasts: ToastItem[];
  setActiveTab: (tab: NavTab) => void;
  setSelectedCaseId: (requestId: string | null) => void;
  jumpToAlias: (label: string) => void;
  setLoginOpen: (open: boolean) => void;
  setCmdOpen: (open: boolean) => void;
  toggleTheme: () => void;
  showError: (msg: string) => void;
  pushToast: (message: string, kind?: ToastItem['kind']) => void;
  dismissToast: (id: string) => void;
  refreshAll: () => Promise<void>;
  signIn: (username: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
}

const WorkbenchContext = createContext<WorkbenchContextValue | null>(null);

export function WorkbenchProvider({ children }: { children: React.ReactNode }) {
  const [appState, setAppState] = useState<AppStateResponse | null>(null);
  const [cases, setCases] = useState<CaseView[]>([]);
  const [isPreview, setIsPreview] = useState<boolean>(true);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string>('');
  const [activeTab, setActiveTabState] = useState<NavTab>('cases');
  const [selectedCaseId, setSelectedCaseId] = useState<string | null>(null);
  const [aliasJumpLabel, setAliasJumpLabel] = useState<string>('');
  const [loginOpen, setLoginOpen] = useState<boolean>(false);
  const [cmdOpen, setCmdOpen] = useState<boolean>(false);
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try {
      return localStorage.getItem('mcv_theme') === 'dark' ? 'dark' : 'light';
    } catch {
      return 'light';
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme);
    try {
      localStorage.setItem('mcv_theme', theme);
    } catch {
      // Ignore storage quota errors in restricted sandboxes
    }
  }, [theme]);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (message: string, kind: ToastItem['kind'] = 'info') => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, message, kind }]);
      setTimeout(() => dismissToast(id), 4000);
    },
    [dismissToast],
  );

  const showError = useCallback(
    (msg: string) => {
      setError(msg);
      if (msg) pushToast(msg, 'err');
    },
    [pushToast],
  );

  const setActiveTab = useCallback((tab: NavTab) => {
    setActiveTabState(tab);
    setError('');
  }, []);

  const jumpToAlias = useCallback((label: string) => {
    setAliasJumpLabel(label);
    setActiveTabState('aliases');
    setError('');
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  }, []);

  const refreshAll = useCallback(async () => {
    setError('');
    try {
      const st = await api.getState();
      setAppState(st);
      const hasRuleset = Boolean(st.startup?.active_ruleset);
      if (st.service_available && st.actor && hasRuleset) {
        setIsPreview(false);
        const live = await api.listCases();
        setCases(live.cases || []);
      } else {
        setIsPreview(true);
        const prev = await api.getPreview();
        const mapped: CaseView[] = (prev.results || []).map((r) => ({
          request_id: r.request_id,
          run_id: null,
          result: r,
          customer_id_masked: r.customer_id_masked || r.customer_id,
          status: 'Preview Only',
          approvals: 0,
          required_checkers: r.required_checkers || 1,
          decisions: [],
        }));
        setCases(mapped);
      }
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Unable to load workbench state');
    } finally {
      setLoading(false);
    }
  }, [showError]);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setCmdOpen((v) => !v);
      } else if (e.key === 'Escape') {
        if (cmdOpen) setCmdOpen(false);
        else if (loginOpen) setLoginOpen(false);
        else if (selectedCaseId) setSelectedCaseId(null);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [cmdOpen, loginOpen, selectedCaseId]);

  const signIn = useCallback(
    async (username: string, password: string) => {
      await authService.signIn(username, password);
      setLoginOpen(false);
      pushToast('Signed in', 'ok');
      await refreshAll();
    },
    [pushToast, refreshAll],
  );

  const signOut = useCallback(async () => {
    await authService.signOut();
    setSelectedCaseId(null);
    if (activeTab === 'analytics') setActiveTabState('cases');
    pushToast('Signed out', 'info');
    await refreshAll();
  }, [activeTab, pushToast, refreshAll]);

  return (
    <WorkbenchContext.Provider
      value={{
        appState,
        cases,
        isPreview,
        loading,
        error,
        activeTab,
        selectedCaseId,
        aliasJumpLabel,
        loginOpen,
        cmdOpen,
        theme,
        toasts,
        setActiveTab,
        setSelectedCaseId,
        jumpToAlias,
        setLoginOpen,
        setCmdOpen,
        toggleTheme,
        showError,
        pushToast,
        dismissToast,
        refreshAll,
        signIn,
        signOut,
      }}
    >
      {children}
    </WorkbenchContext.Provider>
  );
}

export function useWorkbench(): WorkbenchContextValue {
  const ctx = useContext(WorkbenchContext);
  if (!ctx) throw new Error('useWorkbench must be used inside WorkbenchProvider');
  return ctx;
}
