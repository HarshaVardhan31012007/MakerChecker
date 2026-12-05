import React, { useCallback, useEffect, useRef, useState } from 'react';
import { RefreshCw, Upload } from 'lucide-react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { ProposalReplayDetail, ProposalSummary, RuleDraftItem } from '../../types/api';
import { convertNaturalLanguageToRulesetJson } from '../../utils/nlpRules';
import { Badge, Button, StatusBadge, VerdictBadge } from '../../components/ui/Primitives';

export function RulesPage() {
  const { appState, refreshAll, showError, pushToast } = useWorkbench();
  const [format, setFormat] = useState<'yaml' | 'json'>('yaml');
  const [ruleText, setRuleText] = useState('');
  const [nlpPrompt, setNlpPrompt] = useState('');
  const [nlpApplied, setNlpApplied] = useState<string[]>([]);
  const [nlpWarnings, setNlpWarnings] = useState<string[]>([]);
  const [proposals, setProposals] = useState<ProposalSummary[]>([]);
  const [selectedProposal, setSelectedProposal] = useState<ProposalReplayDetail | null>(null);
  const [rejectReason, setRejectReason] = useState('');
  const [drafts, setDrafts] = useState<RuleDraftItem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const actor = appState?.actor;
  const serviceAvailable = Boolean(appState?.service_available);
  const hasRuleset = Boolean(appState?.startup?.active_ruleset);
  const isAdmin = actor?.role === 'admin';

  const loadProposalsAndDrafts = useCallback(async () => {
    try {
      const dRes = await api.getRuleDrafts();
      setDrafts(dRes.drafts || []);
    } catch {
      setDrafts([]);
    }
    if (serviceAvailable && actor) {
      try {
        const pRes = await api.listProposals();
        setProposals(pRes.proposals || []);
      } catch (err) {
        showError(err instanceof Error ? err.message : 'Unable to load proposals');
      }
    }
  }, [actor, serviceAvailable, showError]);

  useEffect(() => {
    void loadProposalsAndDrafts();
  }, [loadProposalsAndDrafts]);

  const lineCount = ruleText ? ruleText.split(/\r?\n/).length : 0;
  const byteSize = new Blob([ruleText]).size;

  const handleLoadInboxIntoEditor = async () => {
    showError('');
    setBusy('load-inbox');
    try {
      const res = await api.getInboxRuleset();
      setRuleText(res.text || '');
      setFormat(res.kind || 'yaml');
      pushToast('Loaded code/config/ruleset.yaml into editor', 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Failed to load inbox ruleset');
    } finally {
      setBusy(null);
    }
  };

  const applyPreset = async (preset: 'dual_checker' | 'optional_evidence') => {
    showError('');
    try {
      const res = await api.getInboxRuleset();
      let text = res.text || '';
      if (preset === 'dual_checker') {
        text = text.includes('min_checkers:')
          ? text.replace(/min_checkers:\s*\d+/, 'min_checkers: 2')
          : `${text}\nmin_checkers: 2\n`;
        pushToast('Applied preset: min_checkers: 2 — click Submit Proposal to replay', 'ok');
      } else {
        text = text.replace(/evidence_required:\s*true/i, 'evidence_required: false');
        pushToast('Applied preset: evidence_required: false — click Submit Proposal to replay', 'ok');
      }
      setRuleText(text);
      setFormat('yaml');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Sign in to load ruleset presets');
    }
  };

  const handleFileUpload = async (file: File) => {
    const text = await file.text();
    setRuleText(text);
    setFormat(file.name.toLowerCase().endsWith('.json') ? 'json' : 'yaml');
    pushToast(`Loaded ${file.name}`, 'ok');
  };

  const handleSubmit = async (useInbox: boolean) => {
    showError('');
    setBusy(useInbox ? 'inbox' : 'submit');
    try {
      const payload = useInbox ? { use_inbox: true } : { text: ruleText, kind: format, use_inbox: false };
      const res = hasRuleset ? await api.proposeRuleset(payload) : await api.importBaseline(payload);
      pushToast(`Submitted ruleset (${res.status})`, 'ok');
      await refreshAll();
      await loadProposalsAndDrafts();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Proposal failed');
    } finally {
      setBusy(null);
    }
  };

  const handleRevert = async () => {
    showError('');
    setBusy('revert');
    try {
      const res = await api.revertRuleset();
      pushToast(`Reverted to ${res.ruleset_hash.slice(0, 12)}`, 'ok');
      await refreshAll();
      await loadProposalsAndDrafts();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Revert failed');
    } finally {
      setBusy(null);
    }
  };

  const inspectProposal = async (proposalId: string) => {
    showError('');
    try {
      const detail = await api.getProposalReplay(proposalId);
      setSelectedProposal(detail);
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Unable to replay proposal');
    }
  };

  const handleApprove = async (proposalId: string) => {
    showError('');
    setBusy('approve');
    try {
      const res = await api.approveProposal(proposalId);
      pushToast(`Proposal ${res.status}`, 'ok');
      await refreshAll();
      await loadProposalsAndDrafts();
      await inspectProposal(proposalId);
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Approval refused');
    } finally {
      setBusy(null);
    }
  };

  const handleReject = async (proposalId: string) => {
    showError('');
    setBusy('reject');
    try {
      await api.rejectProposal(proposalId, rejectReason.trim());
      pushToast('Proposal rejected', 'ok');
      setRejectReason('');
      await loadProposalsAndDrafts();
      await inspectProposal(proposalId);
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Rejection failed');
    } finally {
      setBusy(null);
    }
  };

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files?.[0];
    if (f) void handleFileUpload(f);
  };

  const handleConvertNlp = (inputOverride?: string) => {
    const target = typeof inputOverride === 'string' ? inputOverride : nlpPrompt;
    if (typeof inputOverride === 'string') setNlpPrompt(inputOverride);
    const res = convertNaturalLanguageToRulesetJson(target);
    setFormat('json');
    setRuleText(res.json);
    setNlpApplied(res.applied);
    setNlpWarnings(res.warnings);
    pushToast('Converted natural language policy to JSON ruleset', 'ok');
  };

  const isPendingProposal =
    selectedProposal &&
    (selectedProposal.status === 'UNAPPROVED RULESET' || selectedProposal.status === 'pending');

  return (
    <section aria-labelledby="rulesHeading">
      <header className="flex flex-wrap items-end justify-between gap-4 pb-5 mb-6 border-b border-hairline">
        <div>
          <h1 id="rulesHeading" className="text-[20px] font-semibold tracking-tight text-ink">
            Ruleset Lifecycle
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
            Author external YAML/JSON validation policies, deterministically replay stored snapshots before
            publication, and enforce independent Admin sign-off on loosening changes.
          </p>
        </div>

        <div className="flex items-center flex-wrap gap-2">
          <Button
            size="sm"
            busy={busy === 'load-inbox'}
            busyLabel="Loading…"
            onClick={() => void handleLoadInboxIntoEditor()}
          >
            Load ruleset.yaml into Editor
          </Button>
          <Button size="sm" busy={busy === 'inbox'} busyLabel="Submitting…" onClick={() => void handleSubmit(true)}>
            Submit Inbox File
          </Button>
          {serviceAvailable && actor && isAdmin && hasRuleset && (
            <Button
              variant="danger"
              size="sm"
              busy={busy === 'revert'}
              busyLabel="Reverting…"
              onClick={() => void handleRevert()}
            >
              Revert Active Ruleset
            </Button>
          )}
        </div>
      </header>

      {/* Natural Language Policy to JSON Ruleset Converter */}
      <div className="pb-5 mb-6 border-b border-hairline">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <label htmlFor="nlpPolicyInput" className="text-[13px] font-semibold text-ink">
            Natural Language Policy to JSON Converter
          </label>
          <div className="flex flex-wrap items-center gap-2 text-[11.5px] text-ink-muted">
            <span>Examples:</span>
            <button
              type="button"
              onClick={() =>
                handleConvertNlp('Require 2 checkers and make evidence optional for settlement_routing')
              }
              className="underline hover:text-ink cursor-pointer"
            >
              Dual checker + optional evidence
            </button>
            <button
              type="button"
              onClick={() =>
                handleConvertNlp('Add alias "Routing No" to settlement_routing and code 02 as Phone')
              }
              className="underline hover:text-ink cursor-pointer"
            >
              Add alias + delivery code
            </button>
          </div>
        </div>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            id="nlpPolicyInput"
            value={nlpPrompt}
            onChange={(e) => setNlpPrompt(e.target.value)}
            placeholder='Describe a rule change in plain English, e.g. "Require 2 checkers and make evidence optional for settlement_routing"'
            className="flex-1 h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] focus:outline-none focus:border-accent"
          />
          <Button variant="primary" size="sm" onClick={() => handleConvertNlp()}>
            Convert to JSON
          </Button>
        </div>
        {nlpApplied.length > 0 && (
          <div className="mt-2 text-[12px] text-ink-secondary font-mono">
            Applied: {nlpApplied.join(' · ')}
          </div>
        )}
        {nlpWarnings.length > 0 && (
          <div className="mt-1.5 text-[12px] text-ink-muted">{nlpWarnings.join(' ')}</div>
        )}
      </div>

      {/* Asymmetric Studio Layout: Code Editor Frame + Proposals Rail */}
      <div className="grid grid-cols-1 lg:grid-cols-[1.45fr_0.95fr] gap-5 items-start mb-5">
        <div className="bg-surface border border-hairline rounded overflow-hidden">
          <div className="flex items-center justify-between gap-2 px-3.5 py-2 bg-recessed border-b border-hairline">
            <strong className="text-[12.5px]">
              {hasRuleset ? 'Propose Ruleset Change' : 'Import Baseline Ruleset (Admin Only)'}
            </strong>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-[11.5px] text-ink-muted">
                {lineCount} lines · {byteSize} B
              </span>
              <select
                aria-label="Ruleset format"
                value={format}
                onChange={(e) => setFormat(e.target.value as 'yaml' | 'json')}
                className="h-6 px-2 border border-hairline-strong rounded-xs bg-surface text-[12px]"
              >
                <option value="yaml">YAML</option>
                <option value="json">JSON</option>
              </select>
            </div>
          </div>

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={onDrop}
            onClick={() => fileInputRef.current?.click()}
            className="px-3.5 py-2 border-b border-dashed border-hairline-strong bg-surface hover:bg-accent-soft text-center text-[12px] text-ink-muted cursor-pointer"
          >
            <Upload className="w-3.5 h-3.5 inline mr-1.5 -mt-0.5" />
            Drop a <code className="font-mono">.yaml</code>, <code className="font-mono">.yml</code>, or{' '}
            <code className="font-mono">.json</code> policy file here, or click to upload
            <input
              ref={fileInputRef}
              type="file"
              accept=".yaml,.yml,.json"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleFileUpload(f);
              }}
            />
          </div>

          <textarea
            aria-label="Ruleset definition"
            value={ruleText}
            onChange={(e) => setRuleText(e.target.value)}
            placeholder="# Paste or load YAML / JSON ruleset specification…"
            className="w-full min-h-[240px] p-3 font-mono text-[12px] leading-relaxed outline-none resize-y"
            style={{ background: 'var(--code-bg)' }}
          />

          <div className="flex items-center justify-between flex-wrap gap-2 px-3.5 py-2.5 bg-surface border-t border-hairline">
            <div className="flex items-center flex-wrap gap-1.5">
              <span className="text-[11.5px] text-ink-muted mr-1">Presets:</span>
              <button
                type="button"
                onClick={() => void applyPreset('dual_checker')}
                className="h-6 px-2 border border-hairline rounded-xs bg-surface hover:border-accent text-[11.5px] font-mono"
              >
                min_checkers: 2
              </button>
              <button
                type="button"
                onClick={() => void applyPreset('optional_evidence')}
                className="h-6 px-2 border border-hairline rounded-xs bg-surface hover:border-accent text-[11.5px] font-mono"
              >
                evidence_required: false
              </button>
            </div>
            <Button
              variant="primary"
              busy={busy === 'submit'}
              busyLabel="Submitting…"
              onClick={() => void handleSubmit(false)}
            >
              Submit Proposal
            </Button>
          </div>
        </div>

        {/* Proposals Ledger Rail */}
        <div className="bg-surface border border-hairline rounded overflow-hidden">
          <div className="flex items-center justify-between px-4 py-2.5 border-b border-hairline">
            <span className="text-[13.5px] font-semibold">Proposals Ledger</span>
            <Button size="sm" onClick={() => void loadProposalsAndDrafts()}>
              <RefreshCw className="w-3 h-3" />
              <span>Refresh</span>
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-[12px]">
              <thead>
                <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                  <th className="py-2 px-3 text-left font-semibold">ID</th>
                  <th className="py-2 px-3 text-left font-semibold">Author</th>
                  <th className="py-2 px-3 text-left font-semibold">Scope</th>
                  <th className="py-2 px-3 text-left font-semibold">Status</th>
                  <th className="py-2 px-3 text-left font-semibold">Review</th>
                </tr>
              </thead>
              <tbody>
                {proposals.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="py-8 text-center text-ink-muted">
                      No ruleset proposals recorded yet.
                    </td>
                  </tr>
                ) : (
                  [...proposals].reverse().map((p) => (
                    <tr
                      key={p.proposal_id}
                      onClick={() => void inspectProposal(p.proposal_id)}
                      className="border-b last:border-b-0 border-hairline hover:bg-[var(--surface-hover)] cursor-pointer"
                    >
                      <td className="py-2 px-3 font-mono font-semibold">{p.proposal_id.slice(0, 8)}</td>
                      <td className="py-2 px-3 font-mono text-ink-secondary">{p.author}</td>
                      <td className="py-2 px-3">
                        <Badge tone={p.baseline ? 'info' : 'neutral'}>{p.baseline ? 'Baseline' : 'Update'}</Badge>
                      </td>
                      <td className="py-2 px-3">
                        <StatusBadge status={p.status} />
                      </td>
                      <td className="py-2 px-3">
                        <Button
                          size="sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            void inspectProposal(p.proposal_id);
                          }}
                        >
                          Replay
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Selected Proposal Replay Diff */}
      {selectedProposal && (
        <div className="p-4 bg-surface border border-hairline rounded mb-5">
          <div className="flex items-center justify-between flex-wrap gap-2 mb-2">
            <span className="text-[13.5px] font-semibold">
              Rule Replay: <code className="font-mono">{selectedProposal.proposal_id}</code>
            </span>
            <div className="flex items-center gap-2">
              <Badge tone={selectedProposal.direction === 'STRICTER' ? 'pass' : 'warn'}>
                {selectedProposal.direction}
              </Badge>
              <StatusBadge status={selectedProposal.status} />
            </div>
          </div>
          <p className="font-mono text-[11.5px] text-ink-muted mb-3">
            Hash: {selectedProposal.hash} · Base: {selectedProposal.base_hash || 'none (baseline)'}
          </p>

          {selectedProposal.alias_suggestion && (
            <div className="mb-3 pb-2 border-b border-hairline text-[12.5px] text-ink-secondary">
              Alias suggestion: <strong className="text-ink">{selectedProposal.alias_suggestion.label}</strong> →{' '}
              <strong className="font-mono text-ink">{selectedProposal.alias_suggestion.field}</strong>
            </div>
          )}

          <div className="border border-hairline rounded-sm overflow-x-auto mb-3">
            <table className="w-full border-collapse text-[12.5px]">
              <thead>
                <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                  <th className="py-2 px-3.5 text-left font-semibold">Request ID</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Verdict Impact</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Affected Fields</th>
                </tr>
              </thead>
              <tbody>
                {selectedProposal.diff.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="py-6 text-center text-ink-muted">
                      No validation outcome changes across current &amp; archived snapshots.
                    </td>
                  </tr>
                ) : (
                  selectedProposal.diff.map((d, idx) => (
                    <tr key={`${d.request_id}-${idx}`} className="border-b last:border-b-0 border-hairline">
                      <td className="py-2 px-3.5 font-mono font-semibold">{d.request_id}</td>
                      <td className="py-2 px-3.5">
                        <VerdictBadge verdict={d.before} /> → <VerdictBadge verdict={d.after} />
                      </td>
                      <td className="py-2 px-3.5 font-mono">
                        {d.fields.map((f) => f.field).join(', ') || '—'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {isAdmin && isPendingProposal && (
            <div className="flex items-center flex-wrap gap-2">
              <Button
                variant="success"
                busy={busy === 'approve'}
                busyLabel="Approving…"
                onClick={() => void handleApprove(selectedProposal.proposal_id)}
              >
                Approve Proposal
              </Button>
              <input
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Rejection reason…"
                aria-label="Rejection reason"
                className="h-[30px] px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] min-w-[240px]"
              />
              <Button
                variant="danger"
                busy={busy === 'reject'}
                busyLabel="Rejecting…"
                onClick={() => void handleReject(selectedProposal.proposal_id)}
              >
                Reject Proposal
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Pattern-Detected Rule Drafts Sheet */}
      <div className="bg-surface border border-hairline rounded overflow-hidden">
        <div className="flex items-center justify-between flex-wrap gap-2 px-4 py-3 border-b border-hairline">
          <span className="text-[13.5px] font-semibold">
            Pattern-Detected Rule Proposal Drafts ({drafts.length})
          </span>
          <Badge tone="pass">Safety Guard: EVIDENCE_MISSING Excluded</Badge>
        </div>
        {drafts.length === 0 ? (
          <div className="py-6 px-4 text-center text-[12.5px] text-ink-muted">
            No recurring width or code-table loosening candidates detected in the active batch. Missing-evidence
            findings are permanently excluded from automated drafting.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-[12.5px]">
              <thead>
                <tr className="bg-recessed text-ink-muted text-[11px] uppercase tracking-wider border-b border-hairline">
                  <th className="py-2 px-3.5 text-left font-semibold">Kind</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Target Field</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Affected Cases</th>
                  <th className="py-2 px-3.5 text-left font-semibold">Rationale</th>
                </tr>
              </thead>
              <tbody>
                {drafts.map((d, i) => (
                  <tr key={`${d.kind}-${d.target}-${i}`} className="border-b last:border-b-0 border-hairline">
                    <td className="py-2 px-3.5">
                      <Badge tone="info">{d.kind}</Badge>
                    </td>
                    <td className="py-2 px-3.5 font-mono font-semibold">{d.target}</td>
                    <td className="py-2 px-3.5 font-mono">{(d.case_ids || []).join(', ')}</td>
                    <td className="py-2 px-3.5">{d.rationale}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
