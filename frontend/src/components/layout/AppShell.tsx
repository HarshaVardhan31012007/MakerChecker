import React, { useState } from 'react';
import {
  BarChart3,
  FileSpreadsheet,
  LayoutGrid,
  Lock,
  Moon,
  RefreshCw,
  Search,
  ShieldCheck,
  Sun,
  X,
} from 'lucide-react';
import { useWorkbench, type NavTab } from '../../app/providers';
import { Badge, Button } from '../ui/Primitives';
import { cn } from '../../utils/cn';

export function AppShell({ children }: { children: React.ReactNode }) {
  const {
    appState,
    cases,
    activeTab,
    setActiveTab,
    setSelectedCaseId,
    setLoginOpen,
    setCmdOpen,
    theme,
    toggleTheme,
    refreshAll,
    signOut,
    error,
    showError,
    pushToast,
    toasts,
    dismissToast,
  } = useWorkbench();

  const actor = appState?.actor;
  const health = appState?.health;
  const serviceAvailable = Boolean(appState?.service_available);
  const activeRuleset = appState?.startup?.active_ruleset;
  const isOperator = actor?.role === 'operator';

  const navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode; count?: number; show?: boolean }> = [
    { id: 'cases', label: 'Cases & Queue', icon: <LayoutGrid className="w-4 h-4" />, count: cases.length, show: true },
    { id: 'analytics', label: 'My Analytics', icon: <BarChart3 className="w-4 h-4" />, show: serviceAvailable && isOperator && Boolean(activeRuleset) },
    { id: 'rules', label: 'Ruleset Lifecycle', icon: <FileSpreadsheet className="w-4 h-4" />, show: true },
    { id: 'aliases', label: 'Alias Dictionary', icon: <Search className="w-4 h-4" />, show: true },
    { id: 'admin', label: 'Audit & Governance', icon: <Lock className="w-4 h-4" />, show: true },
  ];

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-canvas text-ink">
      <a
        href="#mainWorkspace"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-3 focus:z-50 focus:px-3 focus:py-1.5 focus:rounded-xs focus:bg-accent focus:text-white focus:font-semibold"
      >
        Skip to main workspace
      </a>

      {/* Sidebar Rail */}
      <aside
        aria-label="Application sidebar"
        className="no-print md:w-[228px] md:h-screen md:sticky md:top-0 shrink-0 flex md:flex-col items-center md:items-stretch justify-between px-3 py-2.5 md:py-4 border-b md:border-b-0 md:border-r border-hairline"
        style={{ background: 'var(--sidebar-bg)' }}
      >
        <div>
          <div className="flex items-center gap-2.5 px-2 md:pb-4 md:mb-3 md:border-b border-hairline">
            <div className="w-7 h-7 rounded-sm bg-ink text-surface flex items-center justify-center shrink-0">
              <ShieldCheck className="w-4 h-4" />
            </div>
            <div>
              <div className="text-[13.5px] font-semibold tracking-tight leading-tight">Maker–Checker</div>
              <div className="hidden md:block text-[11px] text-ink-muted">Validation Ledger</div>
            </div>
          </div>

          <div className="hidden md:block px-2 pb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-ink-muted">
            Operations
          </div>

          <nav aria-label="Primary" className="flex md:flex-col gap-1 overflow-x-auto">
            {navItems
              .filter((item) => item.show)
              .map((item) => {
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    aria-current={active ? 'page' : undefined}
                    onClick={() => {
                      setActiveTab(item.id);
                      if (item.id === 'cases') setSelectedCaseId(null);
                    }}
                    className={cn(
                      'flex items-center justify-between gap-2 h-8 px-2.5 rounded-sm text-[13px] whitespace-nowrap transition-colors',
                      active
                        ? 'bg-surface text-ink font-semibold shadow-[inset_0_0_0_1px_var(--border)]'
                        : 'text-ink-secondary hover:bg-[var(--sidebar-hover)] hover:text-ink',
                    )}
                  >
                    <span className="flex items-center gap-2">
                      <span className={cn(active ? 'text-accent-ink' : 'text-ink-muted')}>{item.icon}</span>
                      <span>{item.label}</span>
                    </span>
                    {typeof item.count === 'number' && (
                      <span className="text-[11px] font-mono tabular-nums text-ink-muted">{item.count}</span>
                    )}
                  </button>
                );
              })}
          </nav>
        </div>

        <div className="hidden md:flex flex-col gap-2 pt-3 border-t border-hairline text-[11.5px]">
          <div className="flex items-center gap-2 px-1 text-ink-secondary">
            <span
              className="w-2 h-2 rounded-full"
              style={{ background: serviceAvailable ? 'var(--pass)' : 'var(--warn)' }}
            />
            <span>
              Mode: <strong>{serviceAvailable ? 'Live Ledger' : 'Synthetic Preview'}</strong>
            </span>
          </div>
          <div
            className="px-2 py-1 rounded-xs border text-[10.5px] font-semibold tracking-wider"
            style={{ background: 'var(--warn-bg)', color: 'var(--warn-fg)', borderColor: 'var(--warn-bd)' }}
          >
            SIMULATED DATA &amp; ACCOUNTS
          </div>
          <div className="flex items-center justify-between px-1 text-ink-muted">
            <span>Command bar</span>
            <kbd className="px-1.5 py-0.5 font-mono text-[10.5px] border border-hairline-strong rounded-xs bg-surface">
              Ctrl K
            </kbd>
          </div>
        </div>
      </aside>

      {/* Main Content Shell */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="no-print sticky top-0 z-20 flex flex-wrap items-center justify-between gap-2 min-h-[48px] px-4 md:px-7 py-2 bg-surface border-b border-hairline">
          <div className="flex items-center flex-wrap gap-2">
            {health?.status === 'ok' ? (
              <Badge tone="pass">
                <span className="w-1.5 h-1.5 rounded-full bg-current" /> System Ready
              </Badge>
            ) : health?.status === 'baseline_pending' ? (
              <Badge tone="warn">Baseline Ruleset Pending</Badge>
            ) : health?.status === 'failed' ? (
              <Badge tone="exc">Startup Failed</Badge>
            ) : (
              <Badge tone="warn">Preview Mode</Badge>
            )}
            <Badge tone="warn" title="All requests, change logs, accounts, and evidence are synthetic/simulated">
              SIMULATED
            </Badge>
            {activeRuleset && (
              <Badge tone="neutral" className="font-mono">
                Ruleset {activeRuleset.slice(0, 12)}
              </Badge>
            )}
          </div>

          <div className="flex items-center flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              aria-label="Open command palette"
              className="inline-flex items-center justify-between gap-3 h-7 px-2.5 border border-hairline rounded-sm bg-canvas text-ink-muted hover:text-ink-secondary hover:border-hairline-strong text-[12px]"
            >
              <span className="flex items-center gap-1.5">
                <Search className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Jump to case or action…</span>
              </span>
              <kbd className="px-1 font-mono text-[10.5px] border border-hairline-strong rounded-xs bg-surface">
                Ctrl K
              </kbd>
            </button>

            <Button
              size="sm"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              title="Toggle light/dark appearance"
              className="px-2"
            >
              {theme === 'dark' ? <Sun className="w-3.5 h-3.5" /> : <Moon className="w-3.5 h-3.5" />}
            </Button>

            <Button
              size="sm"
              onClick={() => void refreshAll().then(() => pushToast('Workspace refreshed', 'ok'))}
            >
              <RefreshCw className="w-3.5 h-3.5" />
              <span>Refresh</span>
            </Button>

            {actor ? (
              <>
                <Badge tone="info">
                  {actor.user} ({actor.staff_id} · {actor.role})
                </Badge>
                <Button size="sm" onClick={() => void signOut()}>
                  Sign Out
                </Button>
              </>
            ) : (
              <>
                <Badge tone="neutral">Not signed in</Badge>
                <Button variant="primary" size="sm" onClick={() => setLoginOpen(true)}>
                  Sign In
                </Button>
              </>
            )}
          </div>
        </header>

        <main id="mainWorkspace" role="main" className="w-full max-w-[1360px] mx-auto px-4 md:px-7 py-6 pb-14">
          {/* Global Contextual Banner */}
          {appState && !serviceAvailable && (
            <div
              className="mb-4 px-3.5 py-2.5 border border-l-[3px] rounded-sm text-[12.5px]"
              style={{
                background: 'var(--warn-bg)',
                color: 'var(--warn-fg)',
                borderColor: 'var(--warn-bd)',
                borderLeftColor: 'var(--warn)',
              }}
            >
              <strong>Synthetic Preview Mode:</strong> Core/Data handoffs are pending. Displaying the 5 synthetic
              scenarios; Maker submissions and Checker decisions are disabled.
            </div>
          )}

          {appState && serviceAvailable && !activeRuleset && (
            <div
              className="mb-4 px-3.5 py-2.5 border border-l-[3px] rounded-sm text-[12.5px] flex items-center justify-between gap-3 flex-wrap"
              style={{
                background: 'var(--warn-bg)',
                color: 'var(--warn-fg)',
                borderColor: 'var(--warn-bd)',
                borderLeftColor: 'var(--warn)',
              }}
            >
              <span>
                <strong>Baseline Ruleset Pending:</strong> Import and approve a baseline ruleset (requires 2 Admins)
                before running live validations.
              </span>
              <Button size="sm" onClick={() => setActiveTab('rules')}>
                Open Ruleset Lifecycle
              </Button>
            </div>
          )}

          {appState && serviceAvailable && activeRuleset && !actor && (
            <div
              className="mb-4 px-3.5 py-2.5 border border-l-[3px] rounded-sm text-[12.5px] flex items-center justify-between gap-3 flex-wrap"
              style={{
                background: 'var(--info-bg)',
                color: 'var(--info-fg)',
                borderColor: 'var(--info-bd)',
                borderLeftColor: 'var(--primary)',
              }}
            >
              <span>
                <strong>Sign in for live operations:</strong> Showing synthetic preview below. Sign in to run
                validations, submit cases, record Checker decisions, or review rulesets.
              </span>
              <Button variant="primary" size="sm" onClick={() => setLoginOpen(true)}>
                Sign In
              </Button>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mb-4 px-3.5 py-2.5 border border-l-[3px] rounded-sm text-[12.5px] flex items-center justify-between gap-3"
              style={{
                background: 'var(--exc-bg)',
                color: 'var(--exc-fg)',
                borderColor: 'var(--exc-bd)',
                borderLeftColor: 'var(--exc)',
              }}
            >
              <span>{error}</span>
              <button type="button" onClick={() => showError('')} aria-label="Dismiss error">
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {children}
        </main>
      </div>

      {/* Toast Stack */}
      <div role="status" aria-live="polite" className="no-print fixed right-5 bottom-5 z-50 flex flex-col gap-2 max-w-sm">
        {toasts.map((t) => (
          <div
            key={t.id}
            className="flex items-start justify-between gap-3 px-3 py-2.5 bg-elevated text-ink border border-hairline-strong border-l-[3px] rounded-sm shadow-lg text-[12.5px]"
            style={{
              borderLeftColor:
                t.kind === 'ok' ? 'var(--pass)' : t.kind === 'err' ? 'var(--exc)' : 'var(--text-muted)',
            }}
          >
            <span>{t.message}</span>
            <button
              type="button"
              onClick={() => dismissToast(t.id)}
              aria-label="Close notification"
              className="text-ink-muted hover:text-ink"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

export function SignInModal() {
  const { appState, loginOpen, setLoginOpen, signIn } = useWorkbench();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [localError, setLocalError] = useState('');

  if (!loginOpen) return null;

  const allowedChips = new Set(['maker1', 'checker1', 'checker2', 'admin1', 'admin2', 'admin3']);
  const demoUsers = (appState?.demo_users || []).filter((u) => allowedChips.has(u.username));

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError('');
    setBusy(true);
    try {
      await signIn(username, password);
      setPassword('');
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : 'Sign-in failed');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="loginModalTitle"
      onClick={(e) => {
        if (e.target === e.currentTarget) setLoginOpen(false);
      }}
      className="no-print fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50"
    >
      <div className="w-full max-w-[420px] p-6 bg-elevated border border-hairline rounded shadow-xl">
        <div className="flex items-center justify-between gap-3 mb-1.5">
          <h2 id="loginModalTitle" className="text-[16px] font-semibold tracking-tight">
            Sign in to Workbench
          </h2>
          <Badge tone="warn">SIMULATED</Badge>
        </div>
        <p className="text-[12.5px] text-ink-muted mb-3.5">
          Sessions authenticate against Core&apos;s SIMULATED roster (<code className="font-mono">users.yaml</code>)
          using salted scrypt and <code className="font-mono">HttpOnly</code> cookies.
        </p>

        {appState && !appState.demo_password_configured && (
          <div
            className="mb-3 px-3 py-2 border rounded-sm text-[12px]"
            style={{ background: 'var(--warn-bg)', color: 'var(--warn-fg)', borderColor: 'var(--warn-bd)' }}
          >
            <code className="font-mono">DEMO_PASSWORD</code> is not set in the server environment. Sign-in is refused
            until configured.
          </div>
        )}

        {localError && (
          <div
            role="alert"
            className="mb-3 px-3 py-2 border rounded-sm text-[12px]"
            style={{ background: 'var(--exc-bg)', color: 'var(--exc-fg)', borderColor: 'var(--exc-bd)' }}
          >
            {localError}
          </div>
        )}

        <form onSubmit={(e) => void onSubmit(e)}>
          <div className="mb-3">
            <label htmlFor="reactLoginUser" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Username
            </label>
            <input
              id="reactLoginUser"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
              className="w-full h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-ink text-[13px]"
            />
            {demoUsers.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mt-2">
                {demoUsers.map((u) => (
                  <button
                    key={u.username}
                    type="button"
                    onClick={() => setUsername(u.username)}
                    className="h-6 px-2 border border-hairline rounded-xs bg-surface hover:border-accent hover:text-accent-ink text-[11.5px]"
                  >
                    {u.username} <span className="text-ink-muted">({u.role})</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="mb-4">
            <label htmlFor="reactLoginPass" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Password
            </label>
            <input
              id="reactLoginPass"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
              className="w-full h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-ink text-[13px]"
            />
          </div>

          <div className="flex justify-end gap-2">
            <Button onClick={() => setLoginOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary" busy={busy} busyLabel="Signing in…">
              Sign In
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function CommandPalette() {
  const {
    cmdOpen,
    setCmdOpen,
    cases,
    appState,
    isPreview,
    setActiveTab,
    setSelectedCaseId,
    toggleTheme,
    setLoginOpen,
    signOut,
    refreshAll,
  } = useWorkbench();
  const [query, setQuery] = useState('');

  if (!cmdOpen) return null;

  const commands: Array<{ cat: string; label: string; run: () => void }> = [
    {
      cat: 'Navigate',
      label: 'Cases & Validation Queue',
      run: () => {
        setActiveTab('cases');
        setSelectedCaseId(null);
      },
    },
    { cat: 'Navigate', label: 'Ruleset Lifecycle & Replay', run: () => setActiveTab('rules') },
    { cat: 'Navigate', label: 'Alias Dictionary & Ranker', run: () => setActiveTab('aliases') },
    { cat: 'Navigate', label: 'Audit & Governance', run: () => setActiveTab('admin') },
    { cat: 'Appearance', label: 'Toggle Light / Dark Theme', run: toggleTheme },
    {
      cat: 'Session',
      label: appState?.actor ? 'Sign Out' : 'Sign In to Workbench',
      run: () => (appState?.actor ? void signOut() : setLoginOpen(true)),
    },
    { cat: 'System', label: 'Refresh Workspace State', run: () => void refreshAll() },
  ];

  if (!isPreview && appState?.actor?.role === 'operator') {
    commands.push({ cat: 'Navigate', label: 'My Role-Scoped Analytics', run: () => setActiveTab('analytics') });
  }

  cases.forEach((c) => {
    commands.push({
      cat: 'Case',
      label: `Inspect ${c.request_id} (${c.result?.verdict || 'UNKNOWN'})`,
      run: () => {
        setActiveTab('cases');
        setSelectedCaseId(c.request_id);
      },
    });
  });

  const filtered = commands.filter(
    (c) =>
      !query.trim() ||
      c.label.toLowerCase().includes(query.toLowerCase()) ||
      c.cat.toLowerCase().includes(query.toLowerCase()),
  );

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Command Palette"
      onClick={(e) => {
        if (e.target === e.currentTarget) setCmdOpen(false);
      }}
      className="no-print fixed inset-0 z-50 flex items-start justify-center pt-[12vh] p-4 bg-black/50"
    >
      <div className="w-full max-w-[540px] bg-elevated border border-hairline rounded shadow-xl overflow-hidden">
        <div className="flex items-center gap-2.5 px-3.5 py-2.5 border-b border-hairline">
          <Search className="w-4 h-4 text-ink-muted" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search cases, views, or actions…"
            aria-label="Command search"
            className="w-full bg-transparent outline-none text-[13.5px] text-ink"
          />
          <kbd className="px-1.5 py-0.5 font-mono text-[10.5px] border border-hairline rounded-xs text-ink-muted">
            Esc
          </kbd>
        </div>
        <div className="max-h-[320px] overflow-y-auto p-1.5">
          {filtered.length === 0 ? (
            <div className="py-8 text-center text-ink-muted text-[12.5px]">No matching commands.</div>
          ) : (
            filtered.map((item, idx) => (
              <button
                key={`${item.cat}-${idx}`}
                type="button"
                onClick={() => {
                  setCmdOpen(false);
                  setQuery('');
                  item.run();
                }}
                className="w-full flex items-center justify-between px-2.5 py-2 rounded-xs text-left text-[13px] hover:bg-accent-soft hover:text-accent-ink"
              >
                <span>{item.label}</span>
                <span className="font-mono text-[10.5px] uppercase text-ink-muted">{item.cat}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
