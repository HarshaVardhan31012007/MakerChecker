import { useEffect, useMemo, useState } from 'react';
import { Download, Play, Search } from 'lucide-react';
import { Cell, Pie, PieChart, Tooltip } from 'recharts';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { RoleAnalyticsResponse } from '../../types/api';
import { classifyScenario } from '../../utils/scenario';
import { cn } from '../../utils/cn';
import { Button, StatusBadge, VerdictBadge } from '../../components/ui/Primitives';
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
    { key: 'ALL', label: 'Total Cases', value: metrics.total, sub: 'All queued requests' },
    {
      key: 'PASS',
      label: 'Passed',
      value: metrics.pass,
      sub: metrics.total ? `${Math.round((metrics.pass / metrics.total) * 100)}% clean` : '0%',
    },
    { key: 'EXCEPTION', label: 'Exceptions', value: metrics.exc, sub: 'Needs attention' },
    { key: 'INCOMPLETE', label: 'Incomplete', value: metrics.inc, sub: 'Data/input gaps' },
    { key: 'Pending', label: 'Pending Review', value: metrics.pending, sub: 'Awaiting Checker' },
    { key: 'Approved', label: 'Approved', value: metrics.approved, sub: 'Signed & sealed' },
  ];

  const hasFilters = Boolean(query.trim()) || verdictFilter !== 'ALL' || statusFilter !== 'ALL';

  return (
    <section aria-labelledby="casesHeading">
      {/* Page Header */}
      <header className="flex flex-wrap items-end justify-between gap-4 pb-5 mb-6 border-b border-hairline">
        <div>
          <h1 id="casesHeading" className="text-[20px] font-semibold tracking-tight text-ink">
            Validation Queue
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
            Deterministic field-level reconciliation between approved maintenance requests and executed audit logs.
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
              className="inline-flex items-center justify-center gap-1.5 h-[32px] px-3.5 border border-hairline-strong rounded-sm bg-surface hover:bg-[var(--surface-hover)] text-ink text-[12.5px] font-medium no-underline"
            >
              Results JSON
            </a>
            <a
              href="/api/export.csv"
              download
              className="inline-flex items-center justify-center gap-1.5 h-[32px] px-3.5 border border-hairline-strong rounded-sm bg-surface hover:bg-[var(--surface-hover)] text-ink text-[12.5px] font-medium no-underline"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </a>
          </div>
        )}
      </header>

      {/* Flat 6-Column Typographic Metric Strip (no outer/inner boxes) */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 pb-5 mb-6 border-b border-hairline gap-y-4">
        {kpiCells.map((cell, i) => {
          const active = kpiKey === cell.key;
          return (
            <button
              key={cell.key}
              type="button"
              onClick={() => applyKpi(cell.key)}
              className={cn(
                'relative py-1 pr-4 text-left transition-colors cursor-pointer',
                i > 0 && 'lg:pl-5 lg:border-l border-hairline',
              )}
            >
              <div className="text-[11.5px] font-medium text-ink-muted">{cell.label}</div>
              <div className="mt-1 text-[24px] font-semibold tracking-tight tabular-nums text-ink">
                {loading ? '—' : cell.value}
              </div>
              <div className="mt-0.5 text-[11.5px] text-ink-muted truncate">{cell.sub}</div>
              {active && <span className="absolute left-0 right-4 -bottom-5 h-[2px] bg-accent" />}
            </button>
          );
        })}
      </div>

      {/* Verdict Pie Chart & Field Accuracy Strip (flat, no nested boxes) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-8 pb-5 mb-6 border-b border-hairline items-center">
        <div className="flex items-center gap-5">
          <div className="w-[120px] h-[120px] shrink-0">
            <PieChart width={120} height={120}>
              <Pie
                data={[
                  { name: 'Pass', value: metrics.pass, color: '#157347' },
                  { name: 'Exception', value: metrics.exc, color: '#c02b2b' },
                  { name: 'Incomplete', value: metrics.inc, color: '#b26500' },
                ].filter((d) => d.value > 0)}
                dataKey="value"
                nameKey="name"
                cx="50%"
                cy="50%"
                innerRadius={34}
                outerRadius={54}
                paddingAngle={2}
                stroke="none"
              >
                {[
                  { name: 'Pass', value: metrics.pass, color: '#157347' },
                  { name: 'Exception', value: metrics.exc, color: '#c02b2b' },
                  { name: 'Incomplete', value: metrics.inc, color: '#b26500' },
                ]
                  .filter((d) => d.value > 0)
                  .map((entry) => (
                    <Cell key={entry.name} fill={entry.color} />
                  ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  background: 'var(--surface-elevated)',
                  border: '1px solid var(--border)',
                  borderRadius: '4px',
                  fontSize: '12px',
                }}
              />
            </PieChart>
          </div>
          <div className="space-y-1.5 text-[12.5px]">
            <div className="font-semibold text-ink mb-2">Verdict Breakdown</div>
            <div className="flex items-center gap-2 text-ink-secondary">
              <span className="w-2 h-2 rounded-full bg-[#157347]" />
              <span>Pass:</span>
              <strong className="font-mono tabular-nums text-ink">{metrics.pass}</strong>
            </div>
            <div className="flex items-center gap-2 text-ink-secondary">
              <span className="w-2 h-2 rounded-full bg-[#c02b2b]" />
              <span>Exception:</span>
              <strong className="font-mono tabular-nums text-ink">{metrics.exc}</strong>
            </div>
            <div className="flex items-center gap-2 text-ink-secondary">
              <span className="w-2 h-2 rounded-full bg-[#b26500]" />
              <span>Incomplete:</span>
              <strong className="font-mono tabular-nums text-ink">{metrics.inc}</strong>
            </div>
          </div>
        </div>

        <div className="md:pl-8 md:border-l border-hairline space-y-2.5 text-[12.5px]">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-ink">Field Reconciliation Accuracy</span>
            <strong className="font-mono tabular-nums text-ink">
              {metrics.fTotal
                ? `${metrics.fMatched}/${metrics.fTotal} (${Math.round((metrics.fMatched / metrics.fTotal) * 100)}%)`
                : '—'}
            </strong>
          </div>
          <div className="h-2 w-full rounded-[2px] bg-recessed overflow-hidden flex gap-[1px]">
            {metrics.fTotal > 0 && (
              <>
                <div style={{ width: `${(metrics.fMatched / metrics.fTotal) * 100}%`, background: '#157347' }} />
                <div style={{ width: `${(metrics.fExc / metrics.fTotal) * 100}%`, background: '#c02b2b' }} />
                <div style={{ width: `${(metrics.fUnreq / metrics.fTotal) * 100}%`, background: '#b26500' }} />
              </>
            )}
          </div>
          <div className="flex items-center gap-5 text-[12px] text-ink-muted">
            <span>Matched: <strong className="font-mono text-ink">{metrics.fMatched}</strong></span>
            <span>Exceptions: <strong className="font-mono text-ink">{metrics.fExc}</strong></span>
            <span>Unrequested: <strong className="font-mono text-ink">{metrics.fUnreq}</strong></span>
          </div>
        </div>
      </div>

      {/* Role-Scoped Summary (flat, no card boxes) */}
      {roleAnalytics && (roleAnalytics.maker || roleAnalytics.checker) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-8 pb-5 mb-6 border-b border-hairline">
          {roleAnalytics.maker && (
            <div>
              <div className="text-[12.5px] font-semibold text-ink mb-2">My Maker Activity</div>
              <div className="flex gap-8 text-[12px]">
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
            <div>
              <div className="text-[12.5px] font-semibold text-ink mb-2">My Eligible Checker Queue</div>
              <div className="flex gap-8 text-[12px] mb-2">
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
                <div className="flex flex-wrap gap-2 text-[12px]">
                  {roleAnalytics.checker.queue.slice(0, 5).map((q) => (
                    <button
                      key={q.request_id}
                      type="button"
                      onClick={() => setSelectedCaseId(q.request_id)}
                      className="font-mono text-accent-ink hover:underline cursor-pointer"
                    >
                      {q.request_id} ({q.approvals_remaining} left)
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Filter Toolbar + Clean Full-Bleed Table (no outer box) */}
      <div>
        <div className="flex flex-wrap items-center gap-2.5 pb-3">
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

        <div className="overflow-x-auto border-t border-b border-hairline">
          <table className="w-full min-w-[880px] border-collapse text-[12.5px]">
            <thead>
              <tr className="text-ink-muted text-[11.5px] border-b border-hairline">
                <th
                  onClick={() => toggleSort('request_id')}
                  className="py-2.5 pr-3 text-left font-medium cursor-pointer hover:text-ink"
                >
                  Request ID ↕
                </th>
                <th className="py-2.5 px-3 text-left font-medium">Customer</th>
                <th className="py-2.5 px-3 text-left font-medium">Classification</th>
                <th
                  onClick={() => toggleSort('verdict')}
                  className="py-2.5 px-3 text-left font-medium cursor-pointer hover:text-ink"
                >
                  Verdict ↕
                </th>
                <th className="py-2.5 px-3 text-left font-medium">Fields</th>
                <th className="py-2.5 px-3 text-left font-medium">Evidence</th>
                <th className="py-2.5 px-3 text-left font-medium">Sign-Offs</th>
                <th
                  onClick={() => toggleSort('status')}
                  className="py-2.5 px-3 text-left font-medium cursor-pointer hover:text-ink"
                >
                  Status ↕
                </th>
                <th className="py-2.5 pl-3 text-right font-medium">Actions</th>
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
                      <td className="py-3 pr-3 font-mono font-semibold text-ink">{c.request_id}</td>
                      <td className="py-3 px-3 font-mono text-ink-secondary">
                        {c.customer_id_masked || '••••'}
                      </td>
                      <td className="py-3 px-3 text-ink-secondary">{tags.join(', ')}</td>
                      <td className="py-3 px-3">
                        <VerdictBadge verdict={r?.verdict} />
                      </td>
                      <td className="py-3 px-3 font-mono tabular-nums text-ink-secondary">
                        {mat} / {req}
                        {exc > 0 && <span className="text-[var(--exc-fg)]"> · {exc} exc</span>}
                      </td>
                      <td className="py-3 px-3 font-mono tabular-nums text-ink-secondary">{s?.documents ?? 0}</td>
                      <td className="py-3 px-3 font-mono tabular-nums text-ink-secondary">
                        {appC} / {reqC}
                      </td>
                      <td className="py-3 px-3">
                        <StatusBadge status={c.status} />
                      </td>
                      <td
                        className="py-3 pl-3 text-right"
                        onClick={(e) => {
                          e.stopPropagation();
                        }}
                      >
                        <div className="inline-flex items-center justify-end gap-1.5">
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
