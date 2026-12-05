import { useCallback, useEffect, useState } from 'react';
import { ArrowLeft, ChevronLeft, ChevronRight, Copy, Download, Printer, RotateCcw } from 'lucide-react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { CaseAliasesResponse, CaseView, ReplayResponse } from '../../types/api';
import { buildExceptionRows, classifyScenario } from '../../utils/scenario';
import { Badge, Button, StatusBadge, VerdictBadge } from '../../components/ui/Primitives';

export function CaseDetailView({ requestId }: { requestId: string }) {
  const {
    appState,
    cases,
    isPreview,
    setSelectedCaseId,
    setActiveTab,
    jumpToAlias,
    refreshAll,
    showError,
    pushToast,
  } = useWorkbench();

  const [detail, setDetail] = useState<CaseView | null>(
    () => cases.find((c) => c.request_id === requestId) || null,
  );
  const [fieldFilter, setFieldFilter] = useState<'ALL' | 'EXCEPTION' | 'PASS'>('ALL');
  const [showRaw, setShowRaw] = useState(true);
  const [submissionId, setSubmissionId] = useState('');
  const [decisionNote, setDecisionNote] = useState('');
  const [decisionErr, setDecisionErr] = useState('');
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [replayResult, setReplayResult] = useState<ReplayResponse | null>(null);
  const [caseAliases, setCaseAliases] = useState<CaseAliasesResponse | null>(null);

  const actor = appState?.actor;
  const canLive = !isPreview && Boolean(actor);
  const isOperator = actor?.role === 'operator';

  const makeDefaultSubmissionId = useCallback((id: string) => {
    const token =
      typeof crypto !== 'undefined' && 'randomUUID' in crypto
        ? crypto.randomUUID().slice(0, 8)
        : Date.now().toString().slice(-6);
    return `sub-${id.toLowerCase()}-${token}`;
  }, []);

  const loadDetail = useCallback(async () => {
    setReplayResult(null);
    setDecisionErr('');
    setSubmissionId(makeDefaultSubmissionId(requestId));
    const fallback = cases.find((c) => c.request_id === requestId) || null;
    if (!canLive) {
      setDetail(fallback);
      setCaseAliases(null);
      return;
    }
    try {
      const fresh = await api.getCase(requestId);
      setDetail(fresh);
    } catch {
      setDetail(fallback);
    }
    try {
      const al = await api.getCaseAliases(requestId);
      setCaseAliases(al.supported && al.suggestions.length > 0 ? al : null);
    } catch {
      setCaseAliases(null);
    }
  }, [canLive, cases, makeDefaultSubmissionId, requestId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  if (!detail) {
    return (
      <div className="p-8 bg-surface border border-hairline rounded text-center text-ink-muted">
        Case <code className="font-mono">{requestId}</code> not found.{' '}
        <button type="button" onClick={() => setSelectedCaseId(null)} className="underline text-accent-ink">
          Return to queue
        </button>
      </div>
    );
  }

  const r = detail.result;
  const s = r?.summary;
  const isException = r?.verdict === 'EXCEPTION';
  const canDecide =
    canLive &&
    (detail.can_decide ?? true) &&
    isOperator &&
    detail.status === 'Pending' &&
    (r?.verdict === 'PASS' || r?.verdict === 'EXCEPTION');

  const idx = cases.findIndex((x) => x.request_id === detail.request_id);
  const prevCase = idx > 0 ? cases[idx - 1] : null;
  const nextCase = idx >= 0 && idx < cases.length - 1 ? cases[idx + 1] : null;

  const exceptionRows = buildExceptionRows(r);
  const allFields = r?.fields || [];
  const shownFields = allFields.filter((f) => fieldFilter === 'ALL' || f.result === fieldFilter);

  const copyToClipboard = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      pushToast(`${label}: ${text.slice(0, 16)}…`, 'ok');
    } catch {
      pushToast('Clipboard copy failed', 'err');
    }
  };

  const handleExportPacket = async () => {
    setBusyAction('packet');
    try {
      const packet = canLive
        ? await api.getCasePacket(detail.request_id)
        : {
            packet_version: 1,
            label: 'SIMULATED_PREVIEW',
            generated_at: new Date().toISOString(),
            request_id: detail.request_id,
            customer_id_masked: detail.customer_id_masked || '••••',
            status: detail.status,
            result: { ...r, customer_id: undefined },
            decisions: [],
          };
      const blob = new Blob([JSON.stringify(packet, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `compliance-packet-${detail.request_id}.json`;
      a.click();
      URL.revokeObjectURL(url);
      pushToast(`Downloaded compliance-packet-${detail.request_id}.json`, 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Export failed');
    } finally {
      setBusyAction(null);
    }
  };

  const handleReplay = async () => {
    if (!detail.run_id) return;
    setBusyAction('replay');
    try {
      const res = await api.replayRun(detail.run_id);
      setReplayResult(res);
      pushToast(`Replay: ${res.status} (matches=${String(res.matches)})`, res.matches ? 'ok' : 'err');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Replay failed');
    } finally {
      setBusyAction(null);
    }
  };

  const handleSubmitCase = async () => {
    showError('');
    setBusyAction('submit');
    try {
      await api.submitCase(detail.request_id, submissionId.trim());
      pushToast(`Submitted ${detail.request_id}`, 'ok');
      await refreshAll();
      await loadDetail();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Submission failed');
    } finally {
      setBusyAction(null);
    }
  };

  const handleDecide = async (choice: 'Approve' | 'Investigate') => {
    if (!detail.run_id || !detail.result_hash) return;
    setDecisionErr('');
    showError('');
    setBusyAction(choice);
    try {
      await api.decideCase(detail.request_id, {
        run_id: detail.run_id,
        result_hash: detail.result_hash,
        choice,
        note: decisionNote.trim(),
      });
      pushToast(`Recorded decision: ${choice}`, 'ok');
      setDecisionNote('');
      await refreshAll();
      await loadDetail();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Decision refused';
      setDecisionErr(msg);
      showError(msg);
    } finally {
      setBusyAction(null);
    }
  };

  const handleProposeScopedAlias = async (label: string, field: string) => {
    if (!caseAliases?.run_id || !caseAliases?.result_hash) return;
    setBusyAction(`alias-${label}`);
    try {
      const res = await api.proposeCaseAlias(detail.request_id, {
        label,
        field,
        run_id: caseAliases.run_id,
        result_hash: caseAliases.result_hash,
      });
      pushToast(`Scoped alias proposal created (${res.proposal_id.slice(0, 10)})`, 'ok');
      setActiveTab('rules');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Proposal failed');
    } finally {
      setBusyAction(null);
    }
  };

  return (
    <div>
      {/* Scenario Quick-Jump Bar */}
      {cases.length > 0 && (
        <div className="no-print flex flex-wrap gap-1.5 mb-3.5">
          {cases.map((item) => {
            const active = item.request_id === detail.request_id;
            const vd = item.result?.verdict;
            const dot = vd === 'PASS' ? 'var(--pass)' : vd === 'EXCEPTION' ? 'var(--exc)' : 'var(--warn)';
            return (
              <button
                key={item.request_id}
                type="button"
                onClick={() => setSelectedCaseId(item.request_id)}
                className={`inline-flex items-center gap-1.5 h-6 px-2.5 border rounded-xs font-mono text-[11.5px] ${
                  active
                    ? 'border-accent bg-accent-soft text-accent-ink font-semibold'
                    : 'border-hairline bg-surface text-ink-secondary hover:border-hairline-strong'
                }`}
              >
                <span className="w-1.5 h-1.5 rounded-full" style={{ background: dot }} />
                <span>{item.request_id}</span>
              </button>
            );
          })}
        </div>
      )}

      {/* Navigation & Export Toolbar */}
      <div className="no-print flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-1.5">
          <Button size="sm" onClick={() => setSelectedCaseId(null)}>
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Queue (Esc)</span>
          </Button>
          <Button size="sm" disabled={!prevCase} onClick={() => prevCase && setSelectedCaseId(prevCase.request_id)}>
            <ChevronLeft className="w-3.5 h-3.5" />
            <span>Prev</span>
          </Button>
          <Button size="sm" disabled={!nextCase} onClick={() => nextCase && setSelectedCaseId(nextCase.request_id)}>
            <span>Next</span>
            <ChevronRight className="w-3.5 h-3.5" />
          </Button>
        </div>

        <div className="flex items-center flex-wrap gap-1.5">
          <Button
            size="sm"
            busy={busyAction === 'packet'}
            busyLabel="Exporting…"
            onClick={() => void handleExportPacket()}
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Audit Packet (.json)</span>
          </Button>
          <Button size="sm" onClick={() => window.print()}>
            <Printer className="w-3.5 h-3.5" />
            <span>Print Audit Slip</span>
          </Button>
          {detail.result_hash && (
            <Button size="sm" onClick={() => void copyToClipboard(detail.result_hash!, 'Result hash copied')}>
              <Copy className="w-3.5 h-3.5" />
              <span>Copy Result Hash</span>
            </Button>
          )}
          {canLive && detail.run_id && (
            <Button
              size="sm"
              busy={busyAction === 'replay'}
              busyLabel="Replaying…"
              onClick={() => void handleReplay()}
            >
              <RotateCcw className="w-3.5 h-3.5" />
              <span>Verify Replay</span>
            </Button>
          )}
        </div>
      </div>

      {/* Deterministic Replay Banner */}
      {replayResult && (
        <div
          className="mb-4 px-3.5 py-2.5 border border-l-[3px] rounded-sm flex items-center justify-between gap-3 text-[12.5px]"
          style={
            replayResult.matches
              ? {
                  background: 'var(--pass-bg)',
                  color: 'var(--pass-fg)',
                  borderColor: 'var(--pass-bd)',
                  borderLeftColor: 'var(--pass)',
                }
              : {
                  background: 'var(--exc-bg)',
                  color: 'var(--exc-fg)',
                  borderColor: 'var(--exc-bd)',
                  borderLeftColor: 'var(--exc)',
                }
          }
        >
          <div>
            <strong>Deterministic Replay: {replayResult.status.toUpperCase()}</strong>
            <span className="ml-2 font-mono">
              Run {replayResult.run_id.slice(0, 12)} · matches={String(replayResult.matches)}
            </span>
          </div>
          <Button size="sm" onClick={() => setReplayResult(null)}>
            Dismiss
          </Button>
        </div>
      )}

      {/* Editorial Case Dossier Header */}
      <div className="p-5 bg-surface border border-hairline rounded mb-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center flex-wrap gap-2">
              <h2 className="text-[20px] font-mono font-semibold tracking-tight">{detail.request_id}</h2>
              {classifyScenario(r).map((t) => (
                <Badge key={t} tone="info">
                  {t}
                </Badge>
              ))}
            </div>
            <div className="mt-1 font-mono text-[12px] text-ink-muted">
              Customer: {detail.customer_id_masked || '••••'} · Approvals: {detail.approvals} /{' '}
              {detail.required_checkers}
              {detail.run_id ? ` · Run: ${detail.run_id.slice(0, 12)}` : ''}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <VerdictBadge verdict={r?.verdict} />
            <StatusBadge status={detail.status} />
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 pt-3.5 mt-3.5 border-t border-hairline">
          <div className="sm:border-r border-hairline pr-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Requested</div>
            <div className="text-[18px] font-semibold tabular-nums mt-0.5">{s?.requested ?? 0}</div>
          </div>
          <div className="sm:border-r border-hairline pr-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Matched</div>
            <div className="text-[18px] font-semibold tabular-nums mt-0.5" style={{ color: 'var(--pass-fg)' }}>
              {s?.matched ?? 0}
            </div>
          </div>
          <div className="sm:border-r border-hairline pr-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Exceptions</div>
            <div
              className="text-[18px] font-semibold tabular-nums mt-0.5"
              style={{ color: (s?.exceptions ?? 0) > 0 ? 'var(--exc-fg)' : undefined }}
            >
              {s?.exceptions ?? 0}
            </div>
          </div>
          <div className="sm:border-r border-hairline pr-3">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Unrequested</div>
            <div className="text-[18px] font-semibold tabular-nums mt-0.5">{s?.unrequested ?? 0}</div>
          </div>
          <div>
            <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">Evidence Docs</div>
            <div className="text-[18px] font-semibold tabular-nums mt-0.5">{s?.documents ?? 0}</div>
          </div>
        </div>
      </div>

      {/* Two-Stage Maker Submission & Checker Decision Workbench */}
      {canLive && isOperator && (
        <div className="no-print grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div className="p-4 bg-surface border border-hairline rounded">
            <div className="text-[13.5px] font-semibold mb-1">01 · Maker Submission</div>
            <p className="text-[12.5px] text-ink-muted mb-3">
              Records your staff ID as the case submitter for Separation-of-Duty enforcement.
            </p>
            <div className="flex gap-2">
              <input
                value={submissionId}
                onChange={(e) => setSubmissionId(e.target.value)}
                aria-label="Submission ID"
                className="flex-1 h-[30px] px-2.5 border border-hairline-strong rounded-sm bg-surface font-mono text-[12px]"
              />
              <Button
                variant="primary"
                busy={busyAction === 'submit'}
                busyLabel="Submitting…"
                onClick={() => void handleSubmitCase()}
              >
                Submit Case
              </Button>
            </div>
          </div>

          <div className="p-4 bg-surface border border-hairline rounded">
            <div className="text-[13.5px] font-semibold mb-2">02 · Checker Decision</div>
            {decisionErr && (
              <div
                role="alert"
                className="mb-2.5 px-3 py-2 border rounded-sm text-[12px]"
                style={{ background: 'var(--exc-bg)', color: 'var(--exc-fg)', borderColor: 'var(--exc-bd)' }}
              >
                {decisionErr}
              </div>
            )}
            {canDecide ? (
              <>
                <div className="flex flex-wrap gap-1.5 mb-2.5">
                  <Badge tone="pass">Role: Operator</Badge>
                  <Badge tone="pass">Status: Pending</Badge>
                  <Badge tone={isException && !decisionNote.trim() ? 'warn' : 'pass'}>
                    {isException
                      ? decisionNote.trim()
                        ? 'Reason Provided'
                        : 'Reason Required for Exception'
                      : 'Reason Optional'}
                  </Badge>
                </div>
                <label className="block mb-1 text-[12px] font-semibold text-ink-secondary" htmlFor="reactDecisionNote">
                  Written Reason / Note{' '}
                  {isException && <span style={{ color: 'var(--exc-fg)' }}>(Required to approve an EXCEPTION)</span>}
                </label>
                <textarea
                  id="reactDecisionNote"
                  maxLength={2000}
                  value={decisionNote}
                  onChange={(e) => setDecisionNote(e.target.value)}
                  placeholder="Enter independent Checker rationale…"
                  className="w-full min-h-[72px] p-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px]"
                />
                <div className="flex items-center justify-between mt-1 mb-2 text-[11.5px] text-ink-muted">
                  <span>{decisionNote.length} / 2000 characters</span>
                </div>
                <div className="flex flex-wrap gap-1.5 mb-3">
                  {[
                    ['Verified vs letter', 'Verified against approved request and supporting letter.'],
                    ['Escalate discrepancy', 'Escalating discrepancy to operations for investigation.'],
                    ['Missing evidence', 'Missing required evidence document; held for follow-up.'],
                  ].map(([lbl, tmpl]) => (
                    <button
                      key={lbl}
                      type="button"
                      onClick={() => setDecisionNote(tmpl)}
                      className="h-6 px-2 border border-hairline rounded-xs bg-recessed hover:border-accent text-[11.5px]"
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="success"
                    disabled={isException && !decisionNote.trim()}
                    busy={busyAction === 'Approve'}
                    busyLabel="Saving…"
                    onClick={() => void handleDecide('Approve')}
                  >
                    Approve
                  </Button>
                  <Button
                    variant="danger"
                    busy={busyAction === 'Investigate'}
                    busyLabel="Saving…"
                    onClick={() => void handleDecide('Investigate')}
                  >
                    Investigate
                  </Button>
                </div>
              </>
            ) : (
              <p className="text-[12.5px] text-ink-muted">
                Decisions are available to an eligible independent Operator when case status is{' '}
                <strong>Pending</strong> and the case has been submitted.
              </p>
            )}
          </div>
        </div>
      )}

      {/* 5-Column Exception Explainability Summary */}
      {exceptionRows.length > 0 && (
        <div
          className="bg-surface border rounded overflow-hidden mb-4"
          style={{ borderColor: 'var(--exc-bd)' }}
        >
          <div className="px-4 py-3 border-b border-hairline flex items-center justify-between flex-wrap gap-2">
            <span className="text-[13.5px] font-semibold" style={{ color: 'var(--exc-fg)' }}>
              Exception Explainability Summary ({exceptionRows.length})
            </span>
            <Badge tone="exc">Expected · Actual · Rule Applied · Result · Reason</Badge>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] border-collapse text-[12.5px]">
              <thead>
                <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                  <th className="py-2 px-3.5 text-left font-semibold">Field</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Expected Value</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Actual Value</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Rule Applied</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Result</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Reason &amp; Detail</th>
                </tr>
              </thead>
              <tbody>
                {exceptionRows.map((ex, i) => (
                  <tr key={`${ex.field}-${i}`} className="border-b last:border-b-0 border-hairline">
                    <td className="py-2.5 px-3.5 font-mono font-semibold">{ex.field}</td>
                    <td className="py-2.5 px-3.5 font-mono">
                      <span
                        className="px-1.5 py-0.5 rounded-xs font-semibold"
                        style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)' }}
                      >
                        {ex.expected}
                      </span>
                    </td>
                    <td className="py-2.5 px-3.5 font-mono">
                      <span
                        className="px-1.5 py-0.5 rounded-xs font-semibold"
                        style={{ background: 'var(--exc-bg)', color: 'var(--exc-fg)' }}
                      >
                        {ex.actual}
                      </span>
                    </td>
                    <td className="py-2.5 px-3.5 font-mono">
                      <span className="px-1.5 py-0.5 border border-hairline rounded-xs bg-recessed text-[11px]">
                        {ex.rule}
                      </span>
                    </td>
                    <td className="py-2.5 px-3.5">
                      <VerdictBadge verdict={ex.result} />
                    </td>
                    <td className="py-2.5 px-3.5">
                      <div className="font-semibold" style={{ color: 'var(--exc-fg)' }}>
                        {ex.code}: {ex.reason}
                      </div>
                      {ex.detail && <div className="mt-0.5 font-mono text-[11.5px] text-ink-muted">{ex.detail}</div>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Case-Scoped ML Alias Assistant */}
      {caseAliases && (
        <div className="p-4 bg-surface border border-hairline rounded mb-4">
          <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
            <span className="text-[13.5px] font-semibold">
              Case-Scoped ML Alias Assistant (<code className="font-mono">change_log</code>)
            </span>
            <Badge tone="info">Human-Reviewed Proposal Only</Badge>
          </div>
          <div className="space-y-2">
            {caseAliases.suggestions.map((sug) => (
              <div key={sug.finding_label} className="p-3 border border-hairline rounded-sm bg-recessed/40">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <span className="text-[12.5px]">
                    Unmapped label: <strong className="font-mono">{sug.finding_label}</strong> →{' '}
                    {sug.recommended_field ? (
                      <strong className="font-mono" style={{ color: 'var(--pass-fg)' }}>
                        {sug.recommended_field}
                      </strong>
                    ) : (
                      <span className="text-ink-muted">Abstained</span>
                    )}
                  </span>
                  {sug.recommended_field ? (
                    <Button
                      variant="primary"
                      size="sm"
                      busy={busyAction === `alias-${sug.finding_label}`}
                      busyLabel="Proposing…"
                      onClick={() => void handleProposeScopedAlias(sug.finding_label, sug.recommended_field!)}
                    >
                      Propose Scoped Alias →
                    </Button>
                  ) : (
                    <StatusBadge status={sug.status} />
                  )}
                </div>
                <div className="mt-1 text-[12px] text-ink-muted">{sug.reason}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {canLive && detail.can_inspect_values === false && (
        <p className="mb-3 text-[12.5px] text-ink-muted">
          Field values are masked until reviewed by an eligible independent Checker after submission.
        </p>
      )}

      {/* Field-by-Field Diff & Normalization Pipeline Sheet */}
      <div className="bg-surface border border-hairline rounded overflow-hidden mb-4">
        <div className="px-4 py-3 border-b border-hairline flex items-center justify-between flex-wrap gap-2">
          <span className="text-[13.5px] font-semibold">
            Field-by-Field Diff, Rule Applied &amp; Normalization Trace ({shownFields.length}/{allFields.length})
          </span>
          <div className="no-print flex items-center flex-wrap gap-1.5">
            <Button size="sm" onClick={() => setShowRaw((v) => !v)}>
              {showRaw ? 'Hide Raw & Sources' : 'Show Raw & Sources'}
            </Button>
            {(['ALL', 'EXCEPTION', 'PASS'] as const).map((f) => (
              <Button
                key={f}
                size="sm"
                variant={fieldFilter === f ? 'primary' : 'default'}
                onClick={() => setFieldFilter(f)}
              >
                {f === 'ALL' ? 'All' : f === 'EXCEPTION' ? 'Exceptions' : 'Passed'}
              </Button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-[12.5px]">
            <thead>
              <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                <th className="py-2 px-3.5 text-left font-semibold">Field</th>
                <th className="py-2 px-3.5 text-left font-semibold">Result</th>
                <th className="py-2 px-3.5 text-left font-semibold">Expected (Request)</th>
                <th className="py-2 px-3.5 text-left font-semibold">Actual (Change Log)</th>
                <th className="py-2 px-3.5 text-left font-semibold">Rule Applied &amp; Pipeline</th>
                <th className="py-2 px-3.5 text-left font-semibold">Reason &amp; Evidence</th>
              </tr>
            </thead>
            <tbody>
              {shownFields.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-ink-muted">
                    No fields match the selected filter.
                  </td>
                </tr>
              ) : (
                shownFields.map((f, i) => {
                  const exp = f.expected || {};
                  const act = f.actual || {};
                  const isMatch = f.result === 'PASS';
                  const rules = [
                    ...new Set([
                      ...(f.findings || []).map((fn) => fn.rule).filter(Boolean),
                      ...(f.checks_run || []).map((chk) => `${f.field}.${chk}`),
                    ]),
                  ];
                  return (
                    <tr key={`${f.field}-${i}`} className="border-b last:border-b-0 border-hairline align-top">
                      <td className="py-2.5 px-3.5">
                        <strong className="font-mono">{f.field}</strong>
                        {(f.labels || []).length > 0 && (
                          <div className="flex flex-wrap gap-1 mt-1">
                            {f.labels!.map((lb) => (
                              <Badge key={lb} tone="warn">
                                {lb}
                              </Badge>
                            ))}
                          </div>
                        )}
                        {f.result === 'EXCEPTION' && (
                          <Button
                            size="sm"
                            className="no-print mt-1.5"
                            onClick={() => jumpToAlias(f.field)}
                          >
                            Suggest Alias →
                          </Button>
                        )}
                      </td>
                      <td className="py-2.5 px-3.5">
                        <VerdictBadge verdict={f.result} />
                      </td>
                      <td className="py-2.5 px-3.5 font-mono text-[12px]">
                        <span
                          className="px-1.5 py-0.5 rounded-xs font-semibold"
                          style={
                            isMatch
                              ? { background: 'var(--pass-bg)', color: 'var(--pass-fg)' }
                              : { background: 'var(--exc-bg)', color: 'var(--exc-fg)' }
                          }
                        >
                          {exp.normalised ?? '—'}
                        </span>
                        {showRaw && (
                          <div className="mt-1 text-[11.5px] text-ink-muted">
                            raw: {exp.raw ?? '—'}
                            {exp.source ? ` · ${exp.source}` : ''}
                          </div>
                        )}
                        {showRaw && exp.old && (
                          <div className="text-[11.5px] text-ink-muted">
                            old: {exp.old.normalised ?? ''} (raw: {exp.old.raw ?? ''})
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3.5 font-mono text-[12px]">
                        <span
                          className="px-1.5 py-0.5 rounded-xs font-semibold"
                          style={
                            isMatch
                              ? { background: 'var(--pass-bg)', color: 'var(--pass-fg)' }
                              : { background: 'var(--exc-bg)', color: 'var(--exc-fg)' }
                          }
                        >
                          {act.normalised ?? '—'}
                        </span>
                        {showRaw && (
                          <div className="mt-1 text-[11.5px] text-ink-muted">
                            raw: {act.raw ?? '—'}
                            {act.source ? ` · ${act.source}` : ''}
                          </div>
                        )}
                        {showRaw && act.old && (
                          <div className="text-[11.5px] text-ink-muted">
                            old: {act.old.normalised ?? ''} (raw: {act.old.raw ?? ''})
                          </div>
                        )}
                      </td>
                      <td className="py-2.5 px-3.5">
                        <div className="flex flex-wrap gap-1 mb-1">
                          {rules.map((rl) => (
                            <span
                              key={rl}
                              className="px-1.5 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]"
                            >
                              {rl}
                            </span>
                          ))}
                        </div>
                        <div className="flex flex-wrap items-center gap-1">
                          {(f.steps || []).length > 0 ? (
                            f.steps!.map((st, idxStep) => (
                              <span key={`${st}-${idxStep}`} className="inline-flex items-center gap-1">
                                {idxStep > 0 && <span className="text-ink-muted text-[11px]">→</span>}
                                <span className="px-1.5 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]">
                                  {st}
                                </span>
                              </span>
                            ))
                          ) : (
                            <span className="text-ink-muted text-[11.5px]">direct</span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3.5">
                        {(f.findings || []).length > 0 ? (
                          f.findings.map((fn, idxFn) => (
                            <div key={idxFn} className="mb-1 text-[12px]" style={{ color: 'var(--exc-fg)' }}>
                              <strong>{fn.code}</strong>: {fn.reason}
                              {fn.detail && <div className="font-mono text-[11px] text-ink-muted">{fn.detail}</div>}
                            </div>
                          ))
                        ) : (
                          <span className="text-ink-muted text-[12px]">Matched configured rules</span>
                        )}
                        {(f.evidence || []).map((ev, idxEv) => (
                          <div
                            key={idxEv}
                            className="mt-1.5 flex items-center flex-wrap gap-1.5 font-mono text-[11.5px]"
                          >
                            <Badge tone="warn">SIMULATED</Badge>
                            <span>{ev.document_ref}</span>
                            <Badge tone="neutral">{ev.status || 'checked'}</Badge>
                            {ev.document_sha256 && (
                              <button
                                type="button"
                                onClick={() => void copyToClipboard(ev.document_sha256!, 'SHA-256 copied')}
                                className="no-print px-1.5 py-0.5 border border-hairline rounded-xs bg-surface hover:border-accent text-[10.5px]"
                              >
                                SHA-256
                              </button>
                            )}
                          </div>
                        ))}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Cryptographic Seals & Decision History */}
      <div className="p-4 bg-surface border border-hairline rounded">
        <div className="text-[13.5px] font-semibold mb-2.5">Cryptographic Audit Seals &amp; Decision History</div>
        <div className="flex flex-wrap gap-1.5 mb-3">
          {detail.engine_hash && (
            <span className="px-2 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]">
              engine: {detail.engine_hash.slice(0, 12)}…
            </span>
          )}
          {detail.ruleset_hash && (
            <span className="px-2 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]">
              ruleset: {detail.ruleset_hash.slice(0, 12)}…
            </span>
          )}
          {detail.input_hash && (
            <span className="px-2 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]">
              input: {detail.input_hash.slice(0, 12)}…
            </span>
          )}
          {detail.result_hash && (
            <span className="px-2 py-0.5 border border-hairline rounded-xs bg-recessed font-mono text-[11px]">
              result: {detail.result_hash.slice(0, 12)}…
            </span>
          )}
        </div>

        {(detail.decisions || []).length === 0 ? (
          <p className="text-[12.5px] text-ink-muted">No Checker decisions recorded on this validation run yet.</p>
        ) : (
          <div className="divide-y divide-hairline">
            {detail.decisions.map((d, idxDec) => (
              <div key={idxDec} className="py-2.5 first:pt-0 last:pb-0">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[12.5px]">
                    <StatusBadge status={d.choice} /> by <strong className="font-mono">{d.actor}</strong>
                  </span>
                  <span className="font-mono text-[11.5px] text-ink-muted">{d.at}</span>
                </div>
                {d.note && <div className="mt-1 text-[12.5px] text-ink-secondary">{d.note}</div>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
