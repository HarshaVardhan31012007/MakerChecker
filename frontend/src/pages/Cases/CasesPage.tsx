import { useEffect, useMemo, useState } from 'react';
import { Download, Play, Search } from 'lucide-react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { RoleAnalyticsResponse } from '../../types/api';
import { classifyScenario } from '../../utils/scenario';
import { cn } from '../../utils/cn';
import { Badge, Button, StatusBadge, VerdictBadge } from '../../components/ui/Primitives';
import { CaseDetailView } from './CaseDetailView';

export function CasesPage() {
  const {
    appState,
    cases,
    isPreview,
    loading,
    selectedCaseId,
    setSelectedCaseId,
    refreshAll,
    showError,
    pushToast,
  } = useWorkbench();

  const [query, setQuery] = useState('');
  const [verdictFilter, setVerdictFilter] = useState<string>('ALL');
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [kpiKey, setKpiKey] = useState<string | null>(null);
  const [sortBy, setSortBy] = useState<'request_id' | 'verdict' | 'status'>('request_id');
  const [sortDir, setSortDir] = useState<1 | -1>(1);
  const [runningAll, setRunningAll] = useState(false);
  const [submittingId, setSubmittingId] = useState<string | null>(null);
  const [roleAnalytics, setRoleAnalytics] = useState<RoleAnalyticsResponse | null>(null);

  const actor = appState?.actor;
  const hasRuleset = Boolean(appState?.startup?.active_ruleset);
  const isLive = Boolean(appState?.service_available && actor && hasRuleset);
  const canQuickSubmit = !isPreview && actor?.role === 'operator';

  useEffect(() => {
    if (!isLive) {
      setRoleAnalytics(null);
      return;
    }
    let cancelled = false;
    api
      .getRoleAnalytics()
      .then((res) => {
        if (!cancelled) setRoleAnalytics(res);
      })
      .catch(() => {
        if (!cancelled) setRoleAnalytics(null);
      });
    return () => {
      cancelled = true;
    };
  }, [isLive, cases.length]);

  const metrics = useMemo(() => {
    const total = cases.length;
    const pass = cases.filter((c) => c.result?.verdict === 'PASS').length;
    const exc = cases.filter((c) => c.result?.verdict === 'EXCEPTION').length;
    const inc = cases.filter((c) => c.result?.verdict === 'INCOMPLETE').length;
    const pending = cases.filter((c) => c.status === 'Pending').length;
    const approved = cases.filter((c) => c.status === 'Approved').length;

    let fMatched = 0;
    let fExc = 0;
    let fUnreq = 0;
    cases.forEach((c) => {
      const s = c.result?.summary;
      fMatched += s?.matched || 0;
      fExc += s?.exceptions || 0;
      fUnreq += s?.unrequested || 0;
    });
    const fTotal = fMatched + fExc + fUnreq;

    return { total, pass, exc, inc, pending, approved, fMatched, fExc, fUnreq, fTotal };
  }, [cases]);

  const applyKpi = (key: string) => {
    if (kpiKey === key || key === 'ALL') {
      setKpiKey(null);
      setVerdictFilter('ALL');
      setStatusFilter('ALL');
    } else {
      setKpiKey(key);
      if (key === 'PASS' || key === 'EXCEPTION' || key === 'INCOMPLETE') {
        setVerdictFilter(key);
        setStatusFilter('ALL');
      } else {
        setVerdictFilter('ALL');
        setStatusFilter(key);
      }
    }
  };

  const filteredRows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = cases.filter((c) => {
      const v = c.result?.verdict || '';
      if (verdictFilter !== 'ALL' && v !== verdictFilter) return false;
      if (statusFilter !== 'ALL' && c.status !== statusFilter) return false;
      if (q) {
        const hay = `${c.request_id} ${c.customer_id_masked || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    return [...list].sort((a, b) => {
      const va = sortBy === 'verdict' ? a.result?.verdict || '' : a[sortBy] || '';
      const vb = sortBy === 'verdict' ? b.result?.verdict || '' : b[sortBy] || '';
      return va.localeCompare(vb) * sortDir;
    });
  }, [cases, query, verdictFilter, statusFilter, sortBy, sortDir]);

  const toggleSort = (col: 'request_id' | 'verdict' | 'status') => {
    if (sortBy === col) setSortDir((d) => (d === 1 ? -1 : 1));
    else {
      setSortBy(col);
      setSortDir(1);
    }
  };

  const handleRunAll = async () => {
    showError('');
    setRunningAll(true);
    try {
      const res = await api.runAllCases();
      pushToast(`Validation run complete (${(res.results || []).length} cases)`, 'ok');
      await refreshAll();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Validation run failed');
    } finally {
      setRunningAll(false);
    }
  };

  const handleQuickSubmit = async (requestId: string) => {
    showError('');
    setSubmittingId(requestId);
    try {
      const suffix =
        typeof crypto !== 'undefined' && 'randomUUID' in crypto
          ? crypto.randomUUID().slice(0, 8)
          : Date.now().toString().slice(-6);
      await api.submitCase(requestId, `sub-${requestId.toLowerCase()}-${suffix}`);
      pushToast(`Submitted ${requestId}`, 'ok');
      await refreshAll();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Submission failed');
    } finally {
      setSubmittingId(null);
    }
  };

  if (selectedCaseId) {
    return <CaseDetailView requestId={selectedCaseId} />;
  }

  const kpiCells = [
    { key: 'ALL', label: 'Total Cases', value: metrics.total, sub: 'All queued requests', dot: '#8b909a' },
    {
      key: 'PASS',
      label: 'Passed',
      value: metrics.pass,
      sub: metrics.total ? `${Math.round((metrics.pass / metrics.total) * 100)}% clean` : '0%',
      dot: 'var(--pass)',
    },
    { key: 'EXCEPTION', label: 'Exceptions', value: metrics.exc, sub: 'Needs attention', dot: 'var(--exc)' },
    { key: 'INCOMPLETE', label: 'Incomplete', value: metrics.inc, sub: 'Data/input gaps', dot: 'var(--warn)' },
    { key: 'Pending', label: 'Pending Review', value: metrics.pending, sub: 'Awaiting Checker', dot: 'var(--primary)' },
    { key: 'Approved', label: 'Approved', value: metrics.approved, sub: 'Signed & sealed', dot: '#156c78' },
  ];

  const hasFilters = Boolean(query.trim()) || verdictFilter !== 'ALL' || statusFilter !== 'ALL';

  return (
    <section aria-labelledby="casesHeading">
      {/* Editorial Page Header */}
      <header className="flex flex-wrap items-end justify-between gap-4 pb-4 mb-5 border-b border-hairline">
        <div>
          <div className="font-mono text-[10.5px] font-semibold uppercase tracking-widest text-ink-muted mb-1">
            Operational Control · First-Pass Verification
          </div>
          <h1 id="casesHeading" className="text-[18px] font-semibold tracking-tight text-ink">
            Validation Queue
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
            Deterministic field-level reconciliation between approved maintenance requests and executed audit logs.
            Final disposition remains exclusively with an independent human Checker.
          </p>
        </div>

        {isLive && (
          <div className="flex items-center flex-wrap gap-2">
            <Button variant="primary" busy={runningAll} busyLabel="Running…" onClick={() => void handleRunAll()}>
              <Play className="w-3.5 h-3.5" />
              <span>Run All Validations</span>
            </Button>
            <a
              href="/api/results.json"
              download
              className="inline-flex items-center justify-center gap-1.5 h-[30px] px-3 border border-hairline-strong rounded-sm bg-surface hover:bg-recessed text-ink text-[12.5px] font-medium no-underline"
            >
              Results JSON
            </a>
            <a
              href="/api/export.csv"
              download
              className="inline-flex items-center justify-center gap-1.5 h-[30px] px-3 border border-hairline-strong rounded-sm bg-surface hover:bg-recessed text-ink text-[12.5px] font-medium no-underline"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </a>
          </div>
        )}
      </header>

      {/* Unified 6-Column Ledger Metric Strip + Attached Proportional Bar */}
      <div className="bg-surface border border-hairline rounded overflow-hidden mb-5">
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6">
          {kpiCells.map((cell, i) => {
            const active = kpiKey === cell.key;
            return (
              <button
                key={cell.key}
                type="button"
                onClick={() => applyKpi(cell.key)}
                className={cn(
                  'relative p-3.5 text-left transition-colors border-b lg:border-b-0 border-hairline',
                  i < kpiCells.length - 1 && 'border-r',
                  active ? 'bg-accent-soft' : 'hover:bg-[var(--surface-hover)]',
                )}
              >
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                  <span className="w-1.5 h-1.5 rounded-[1px]" style={{ background: cell.dot }} />
                  <span>{cell.label}</span>
                </div>
                <div className="mt-1.5 text-[22px] font-semibold tracking-tight tabular-nums text-ink">
                  {loading ? '—' : cell.value}
                </div>
                <div className="mt-0.5 text-[11.5px] text-ink-muted truncate">{cell.sub}</div>
                {active && <span className="absolute inset-x-0 bottom-0 h-[2px] bg-accent" />}
              </button>
            );
          })}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 px-4 py-2.5 bg-recessed border-t border-hairline text-[12px]">
          <div className="flex items-center gap-3 flex-wrap lg:pr-4 lg:border-r border-hairline">
            <span className="font-semibold text-ink-secondary">Verdict ratio</span>
            <div className="flex-1 min-w-[120px] h-1.5 rounded-[2px] bg-hairline overflow-hidden flex gap-[1px]">
              {metrics.total > 0 && (
                <>
                  <div
                    style={{ width: `${(metrics.pass / metrics.total) * 100}%`, background: 'var(--pass)' }}
                    title={`Pass: ${metrics.pass}`}
                  />
                  <div
                    style={{ width: `${(metrics.exc / metrics.total) * 100}%`, background: 'var(--exc)' }}
                    title={`Exception: ${metrics.exc}`}
                  />
                  <div
                    style={{ width: `${(metrics.inc / metrics.total) * 100}%`, background: 'var(--warn)' }}
                    title={`Incomplete: ${metrics.inc}`}
                  />
                </>
              )}
            </div>
            <span className="font-mono tabular-nums text-ink-muted">
              {metrics.total ? `${Math.round((metrics.pass / metrics.total) * 100)}% pass` : '—'}
            </span>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            <span className="font-semibold text-ink-secondary">Field accuracy</span>
            <div className="flex-1 min-w-[120px] h-1.5 rounded-[2px] bg-hairline overflow-hidden flex gap-[1px]">
              {metrics.fTotal > 0 && (
                <>
                  <div
                    style={{ width: `${(metrics.fMatched / metrics.fTotal) * 100}%`, background: 'var(--pass)' }}
                  />
                  <div style={{ width: `${(metrics.fExc / metrics.fTotal) * 100}%`, background: 'var(--exc)' }} />
                  <div style={{ width: `${(metrics.fUnreq / metrics.fTotal) * 100}%`, background: 'var(--warn)' }} />
                </>
              )}
            </div>
            <strong className="font-mono tabular-nums text-ink">
              {metrics.fTotal
                ? `${metrics.fMatched}/${metrics.fTotal} (${Math.round((metrics.fMatched / metrics.fTotal) * 100)}%)`
                : '—'}
            </strong>
          </div>
        </div>
      </div>

      {/* Role-Scoped Summary Strip (Live Mode) */}
      {roleAnalytics && (roleAnalytics.maker || roleAnalytics.checker) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-5">
          {roleAnalytics.maker && (
            <div className="p-4 bg-surface border border-hairline rounded">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[13px] font-semibold">My Maker Activity</span>
                <Badge tone="info">Role-Scoped</Badge>
              </div>
              <div className="flex gap-6 text-[12px]">
                <div>
                  <div className="text-ink-muted">Submitted</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.maker.submitted_count}</strong>
                </div>
                <div>
                  <div className="text-ink-muted">Unique Cases</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.maker.unique_case_count}</strong>
                </div>
                <div>
                  <div className="text-ink-muted">Intake Failures</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.maker.intake_failure_count}</strong>
                </div>
              </div>
            </div>
          )}

          {roleAnalytics.checker && (
            <div className="p-4 bg-surface border border-hairline rounded">
              <div className="flex items-center justify-between mb-2">
                <span className="text-[13px] font-semibold">My Eligible Checker Queue</span>
                <Badge tone="pass">SoD Filtered</Badge>
              </div>
              <div className="flex gap-6 text-[12px] mb-2">
                <div>
                  <div className="text-ink-muted">Eligible Pending</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.checker.pending_case_count}</strong>
                </div>
                <div>
                  <div className="text-ink-muted">With Exceptions</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.checker.exception_case_count}</strong>
                </div>
                <div>
                  <div className="text-ink-muted">Findings</div>
                  <strong className="text-[18px] tabular-nums">{roleAnalytics.checker.finding_count}</strong>
                </div>
              </div>
              {roleAnalytics.checker.queue.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {roleAnalytics.checker.queue.slice(0, 5).map((q) => (
                    <button
                      key={q.request_id}
                      type="button"
                      onClick={() => setSelectedCaseId(q.request_id)}
                      className="h-6 px-2 font-mono text-[11.5px] border border-hairline rounded-xs bg-recessed hover:border-accent hover:text-accent-ink"
                    >
                      {q.request_id} · {q.approvals_remaining} left
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Integrated Data Grid Sheet */}
      <div className="bg-surface border border-hairline rounded overflow-hidden">
        <div className="flex flex-wrap items-center gap-2 px-4 py-2.5 bg-recessed border-b border-hairline">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search className="w-3.5 h-3.5 text-ink-muted absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search request ID or customer…"
              aria-label="Search cases"
              className="w-full h-7 pl-8 pr-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] focus:outline-none focus:border-accent"
            />
          </div>

          <select
            aria-label="Filter by verdict"
            value={verdictFilter}
            onChange={(e) => {
              setKpiKey(null);
              setVerdictFilter(e.target.value);
            }}
            className="h-7 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] cursor-pointer focus:outline-none focus:border-accent"
          >
            <option value="ALL">Verdict: All</option>
            <option value="PASS">PASS</option>
            <option value="EXCEPTION">EXCEPTION</option>
            <option value="INCOMPLETE">INCOMPLETE</option>
          </select>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => {
              setKpiKey(null);
              setStatusFilter(e.target.value);
            }}
            className="h-7 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] cursor-pointer focus:outline-none focus:border-accent"
          >
            <option value="ALL">Status: All</option>
            <option value="Pending">Pending</option>
            <option value="Approved">Approved</option>
            <option value="Investigate">Investigate</option>
            <option value="Validation incomplete">Validation incomplete</option>
          </select>

          {hasFilters && (
            <Button
              size="sm"
              onClick={() => {
                setQuery('');
                applyKpi('ALL');
              }}
            >
              Reset
            </Button>
          )}

          <span className="ml-auto font-mono tabular-nums text-[12px] text-ink-muted">
            {filteredRows.length} shown
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[920px] border-collapse text-[12.5px]">
            <thead>
              <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                <th
                  onClick={() => toggleSort('request_id')}
                  className="py-2.5 px-3.5 text-left font-semibold cursor-pointer hover:text-ink"
                >
                  Request ID ↕
                </th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Customer</th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Classification</th>
                <th
                  onClick={() => toggleSort('verdict')}
                  className="py-2.5 px-3.5 text-left font-semibold cursor-pointer hover:text-ink"
                >
                  Verdict ↕
                </th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Fields (Match / Req / Exc)</th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Evidence</th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Sign-Offs</th>
                <th
                  onClick={() => toggleSort('status')}
                  className="py-2.5 px-3.5 text-left font-semibold cursor-pointer hover:text-ink"
                >
                  Status ↕
                </th>
                <th className="py-2.5 px-3.5 text-left font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredRows.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-ink-muted">
                    <strong className="block text-ink text-[13.5px] mb-1">No cases to display</strong>
                    No validation cases match the active filters.
                  </td>
                </tr>
              ) : (
                filteredRows.map((c) => {
                  const r = c.result;
                  const s = r?.summary;
                  const req = s?.requested || 0;
                  const mat = s?.matched || 0;
                  const exc = s?.exceptions || 0;
                  const totalF = Math.max(req + (s?.unrequested || 0), 1);
                  const reqC = c.required_checkers || 1;
                  const appC = c.approvals || 0;
                  const tags = classifyScenario(r);

                  return (
                    <tr
                      key={c.request_id}
                      tabIndex={0}
                      onClick={() => setSelectedCaseId(c.request_id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') setSelectedCaseId(c.request_id);
                      }}
                      className="border-b last:border-b-0 border-hairline hover:bg-[var(--surface-hover)] cursor-pointer transition-colors"
                    >
                      <td className="py-2.5 px-3.5 font-mono font-semibold text-ink">{c.request_id}</td>
                      <td className="py-2.5 px-3.5 font-mono text-ink-secondary">
                        {c.customer_id_masked || '••••'}
                      </td>
                      <td className="py-2.5 px-3.5">
                        <div className="flex flex-wrap gap-1">
                          {tags.map((t) => (
                            <span
                              key={t}
                              className="px-1.5 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px] text-ink-secondary"
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="py-2.5 px-3.5">
                        <VerdictBadge verdict={r?.verdict} />
                      </td>
                      <td className="py-2.5 px-3.5 font-mono tabular-nums">
                        <div>
                          {mat} / {req} <span className="text-ink-muted">({exc} exc)</span>
                        </div>
                        <div className="w-20 h-1 mt-1 rounded-[1px] bg-recessed overflow-hidden flex">
                          <div style={{ width: `${(mat / totalF) * 100}%`, background: 'var(--pass)' }} />
                          <div style={{ width: `${(exc / totalF) * 100}%`, background: 'var(--exc)' }} />
                        </div>
                      </td>
                      <td className="py-2.5 px-3.5 font-mono tabular-nums">{s?.documents ?? 0}</td>
                      <td className="py-2.5 px-3.5 font-mono tabular-nums">
                        <span className="inline-flex items-center gap-1 mr-1.5">
                          {Array.from({ length: reqC }).map((_, idx) => (
                            <span
                              key={idx}
                              className="w-2 h-2 rounded-[1px]"
                              style={{ background: idx < appC ? 'var(--pass)' : 'var(--border-strong)' }}
                            />
                          ))}
                        </span>
                        {appC} / {reqC}
                      </td>
                      <td className="py-2.5 px-3.5">
                        <StatusBadge status={c.status} />
                      </td>
                      <td
                        className="py-2.5 px-3.5"
                        onClick={(e) => {
                          e.stopPropagation();
                        }}
                      >
                        <div className="flex items-center gap-1.5">
                          {canQuickSubmit && c.status === 'Pending' && (
                            <Button
                              variant="primary"
                              size="sm"
                              busy={submittingId === c.request_id}
                              busyLabel="…"
                              onClick={() => void handleQuickSubmit(c.request_id)}
                            >
                              Submit
                            </Button>
                          )}
                          <Button size="sm" onClick={() => setSelectedCaseId(c.request_id)}>
                            Inspect
                          </Button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
