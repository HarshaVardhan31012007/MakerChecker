import { useEffect, useState } from 'react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { CheckerAnalytics, MakerAnalytics } from '../../types/api';
import { Badge, Button, StatusBadge, VerdictBadge } from '../../components/ui/Primitives';

export function AnalyticsPage() {
  const { setActiveTab, setSelectedCaseId, showError } = useWorkbench();
  const [view, setView] = useState<'maker' | 'checker'>('checker');
  const [makerData, setMakerData] = useState<MakerAnalytics | null>(null);
  const [checkerData, setCheckerData] = useState<CheckerAnalytics | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    if (view === 'maker') {
      api
        .getMakerAnalytics()
        .then((res) => {
          if (!cancelled) setMakerData(res);
        })
        .catch((err) => {
          if (!cancelled) showError(err instanceof Error ? err.message : 'Unable to load Maker analytics');
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    } else {
      api
        .getCheckerAnalytics()
        .then((res) => {
          if (!cancelled) setCheckerData(res);
        })
        .catch((err) => {
          if (!cancelled) showError(err instanceof Error ? err.message : 'Unable to load Checker analytics');
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }
    return () => {
      cancelled = true;
    };
  }, [showError, view]);

  const openCaseFromAnalytics = (requestId: string) => {
    setSelectedCaseId(requestId);
    setActiveTab('cases');
  };

  return (
    <section aria-labelledby="analyticsHeading">
      <header className="flex flex-wrap items-end justify-between gap-4 pb-4 mb-5 border-b border-hairline">
        <div>
          <div className="font-mono text-[10.5px] font-semibold uppercase tracking-widest text-ink-muted mb-1">
            Operational Telemetry · Role-Scoped
          </div>
          <h1 id="analyticsHeading" className="text-[18px] font-semibold tracking-tight text-ink">
            My Analytics
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
            Inspect personal Maker intake submissions or Separation-of-Duty filtered pending Checker obligations.
          </p>
        </div>

        <div role="group" aria-label="Analytics views" className="flex items-center gap-1.5">
          <Button
            variant={view === 'maker' ? 'primary' : 'default'}
            aria-pressed={view === 'maker'}
            onClick={() => setView('maker')}
          >
            Maker submissions
          </Button>
          <Button
            variant={view === 'checker' ? 'primary' : 'default'}
            aria-pressed={view === 'checker'}
            onClick={() => setView('checker')}
          >
            Checker queue
          </Button>
        </div>
      </header>

      {loading ? (
        <div className="p-8 bg-surface border border-hairline rounded text-center text-ink-muted">
          Loading telemetry…
        </div>
      ) : view === 'maker' && makerData ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 bg-surface border border-hairline rounded overflow-hidden">
            <div className="p-4 border-b sm:border-b-0 sm:border-r border-hairline">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Submitted Runs</div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{makerData.submitted_count}</div>
            </div>
            <div className="p-4 border-b sm:border-b-0 sm:border-r border-hairline">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Unique Cases</div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{makerData.unique_case_count}</div>
            </div>
            <div className="p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Intake Failures</div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{makerData.intake_failure_count}</div>
            </div>
          </div>

          <div className="bg-surface border border-hairline rounded overflow-hidden">
            <div className="px-4 py-3 border-b border-hairline font-semibold text-[13.5px]">
              My Submitted Cases ({makerData.submissions.length})
            </div>
            {makerData.submissions.length === 0 ? (
              <div className="p-8 text-center text-ink-muted">No cases submitted by your staff ID yet.</div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-[12.5px]">
                  <thead>
                    <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                      <th className="py-2 px-3.5 text-left font-semibold">Request ID</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Submission ID</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Verdict</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Status</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Submitted At</th>
                    </tr>
                  </thead>
                  <tbody>
                    {makerData.submissions.map((sub) => (
                      <tr
                        key={`${sub.submission_id}-${sub.submitted_at}`}
                        onClick={() => openCaseFromAnalytics(sub.request_id)}
                        className="border-b last:border-b-0 border-hairline hover:bg-[var(--surface-hover)] cursor-pointer"
                      >
                        <td className="py-2.5 px-3.5 font-mono font-semibold">{sub.request_id}</td>
                        <td className="py-2.5 px-3.5 font-mono text-ink-secondary">{sub.submission_id}</td>
                        <td className="py-2.5 px-3.5">
                          <VerdictBadge verdict={sub.verdict} />
                        </td>
                        <td className="py-2.5 px-3.5">
                          <StatusBadge status={sub.status} />
                        </td>
                        <td className="py-2.5 px-3.5 font-mono text-ink-muted">{sub.submitted_at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : view === 'checker' && checkerData ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-3 bg-surface border border-hairline rounded overflow-hidden">
            <div className="p-4 border-b sm:border-b-0 sm:border-r border-hairline">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                Eligible Pending Cases
              </div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{checkerData.pending_case_count}</div>
            </div>
            <div className="p-4 border-b sm:border-b-0 sm:border-r border-hairline">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Exception Cases</div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{checkerData.exception_case_count}</div>
            </div>
            <div className="p-4">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Active Findings</div>
              <div className="text-[22px] font-semibold tabular-nums mt-1">{checkerData.finding_count}</div>
            </div>
          </div>

          {checkerData.findings_by_reason.length > 0 && (
            <div className="p-4 bg-surface border border-hairline rounded">
              <div className="flex items-center justify-between mb-3">
                <span className="text-[13.5px] font-semibold">Findings by Reason Code</span>
                <Badge tone="neutral">Eligible Queue</Badge>
              </div>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={checkerData.findings_by_reason}>
                    <XAxis dataKey="reason" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="finding_count" fill="var(--primary)" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          <div className="bg-surface border border-hairline rounded overflow-hidden">
            <div className="px-4 py-3 border-b border-hairline flex items-center justify-between">
              <span className="font-semibold text-[13.5px]">Eligible Checker Queue ({checkerData.queue.length})</span>
              <Badge tone="pass">Separation-of-Duty Verified</Badge>
            </div>
            {checkerData.queue.length === 0 ? (
              <div className="p-8 text-center text-ink-muted">
                No eligible submitted cases are currently awaiting your Checker decision.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-[12.5px]">
                  <thead>
                    <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                      <th className="py-2 px-3.5 text-left font-semibold">Request ID</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Verdict</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Findings</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Approvals Needed</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Age (Hours)</th>
                      <th className="py-2 px-3.5 text-left font-semibold">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {checkerData.queue.map((q) => (
                      <tr key={q.request_id} className="border-b last:border-b-0 border-hairline">
                        <td className="py-2.5 px-3.5 font-mono font-semibold">{q.request_id}</td>
                        <td className="py-2.5 px-3.5">
                          <VerdictBadge verdict={q.verdict} />
                        </td>
                        <td className="py-2.5 px-3.5 font-mono tabular-nums">{q.finding_count}</td>
                        <td className="py-2.5 px-3.5 font-mono tabular-nums">{q.approvals_remaining}</td>
                        <td className="py-2.5 px-3.5 font-mono tabular-nums">{q.validation_age_hours}h</td>
                        <td className="py-2.5 px-3.5">
                          <Button size="sm" variant="primary" onClick={() => openCaseFromAnalytics(q.request_id)}>
                            Review Case
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      ) : null}
    </section>
  );
}
