import { useCallback, useEffect, useState } from 'react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { AliasSuggestionResponse } from '../../types/api';
import { Button, StatusBadge } from '../../components/ui/Primitives';

export function AliasesPage() {
  const { aliasJumpLabel, setActiveTab, showError, pushToast } = useWorkbench();
  const [label, setLabel] = useState(aliasJumpLabel || '');
  const [source, setSource] = useState('');
  const [result, setResult] = useState<AliasSuggestionResponse | null>(null);
  const [ranking, setRanking] = useState(false);
  const [proposing, setProposing] = useState(false);

  const runRanker = useCallback(
    async (targetLabel: string, targetSource: string) => {
      const trimmed = targetLabel.trim();
      if (!trimmed) return;
      showError('');
      setRanking(true);
      try {
        const res = await api.suggestAlias(trimmed, targetSource || null);
        setResult(res);
      } catch (err) {
        showError(err instanceof Error ? err.message : 'Alias ranking failed');
      } finally {
        setRanking(false);
      }
    },
    [showError],
  );

  useEffect(() => {
    if (aliasJumpLabel) {
      setLabel(aliasJumpLabel);
      void runRanker(aliasJumpLabel, source);
    }
  }, [aliasJumpLabel, runRanker, source]);

  useEffect(() => {
    if (label.trim().length < 2) return;
    const t = setTimeout(() => {
      void runRanker(label, source);
    }, 320);
    return () => clearTimeout(t);
  }, [label, runRanker, source]);

  const handlePropose = async () => {
    if (!result?.recommended_field || !result.base_hash) return;
    showError('');
    setProposing(true);
    try {
      const res = await api.proposeAlias({
        label: result.label,
        field: result.recommended_field,
        base_hash: result.base_hash,
        source: result.source || null,
      });
      pushToast(`Alias proposal created (${res.proposal_id.slice(0, 10)})`, 'ok');
      setActiveTab('rules');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Alias proposal failed');
    } finally {
      setProposing(false);
    }
  };

  return (
    <section aria-labelledby="aliasesHeading">
      <header className="pb-4 mb-5 border-b border-hairline">
        <div className="font-mono text-[10.5px] font-semibold uppercase tracking-widest text-ink-muted mb-1">
          Schema Reconciliation · Offline TF-IDF
        </div>
        <h1 id="aliasesHeading" className="text-[18px] font-semibold tracking-tight text-ink">
          Alias Dictionary &amp; Ranker
        </h1>
        <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
          Evaluate unmapped source column headers against canonical field definitions using local character n-gram
          similarity. Ambiguous matches automatically abstain; confirmed mappings enter Rule Replay as human-reviewed
          proposals.
        </p>
      </header>

      {/* Full-Width Query Bar */}
      <div className="p-4 bg-surface border border-hairline rounded mb-5">
        <div className="grid grid-cols-1 md:grid-cols-[1.6fr_0.8fr_auto] gap-3 items-end">
          <div>
            <label htmlFor="reactAliasLabel" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Unmapped source header or label
            </label>
            <input
              id="reactAliasLabel"
              value={label}
              onChange={(e) => setLabel(e.target.value)}
              placeholder="Enter column header, e.g. Settlement Rtg…"
              className="w-full h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[13px]"
            />
          </div>
          <div>
            <label htmlFor="reactAliasSource" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Source namespace
            </label>
            <select
              id="reactAliasSource"
              value={source}
              onChange={(e) => setSource(e.target.value)}
              className="w-full h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[13px]"
            >
              <option value="">Global / Unscoped</option>
              <option value="request">request</option>
              <option value="change_log">change_log</option>
              <option value="request_header">request_header</option>
              <option value="evidence">evidence</option>
            </select>
          </div>
          <Button
            variant="primary"
            busy={ranking}
            busyLabel="Ranking…"
            onClick={() => void runRanker(label, source)}
            className="h-8"
          >
            Rank Candidates
          </Button>
        </div>

        <div className="flex items-center flex-wrap gap-1.5 mt-3">
          <span className="text-[11.5px] text-ink-muted mr-1">Test inputs:</span>
          {['Settlement Rtg', 'Settlement Method', 'ACH Hold Flag', 'Delivery Pref'].map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setLabel(sample);
                void runRanker(sample, source);
              }}
              className="h-6 px-2 border border-hairline rounded-xs bg-recessed hover:border-accent hover:text-accent-ink text-[12px]"
            >
              {sample}
            </button>
          ))}
        </div>
      </div>

      {/* Dictionary Match Analysis Sheet */}
      <div className="p-5 bg-surface border border-hairline rounded">
        {!result ? (
          <>
            <div className="text-[13.5px] font-semibold mb-1">Dictionary Match Analysis</div>
            <p className="text-[12.5px] text-ink-muted">
              Enter a source label above or select a test input to inspect cosine similarity scores, lead margins, and
              lexical overlap.
            </p>
          </>
        ) : (
          <>
            <div className="flex items-center justify-between flex-wrap gap-2 mb-2">
              <span className="text-[13.5px] font-semibold">
                Analysis for <code className="font-mono">{result.label}</code>
              </span>
              <StatusBadge status={result.status} />
            </div>
            <p className="text-[13px] text-ink-secondary mb-3">{result.reason}</p>

            {result.recommended_field && (
              <div
                className="mb-4 px-3.5 py-2.5 border rounded-sm flex items-center justify-between flex-wrap gap-2 text-[12.5px]"
                style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
              >
                <span>
                  Recommended field: <strong className="font-mono">{result.recommended_field}</strong>
                  {typeof result.score_margin === 'number' && ` (lead margin ${result.score_margin})`}
                </span>
                {result.can_propose && result.base_hash && (
                  <Button
                    variant="primary"
                    size="sm"
                    busy={proposing}
                    busyLabel="Proposing…"
                    onClick={() => void handlePropose()}
                  >
                    Propose Alias to Rule Replay →
                  </Button>
                )}
              </div>
            )}

            {result.candidates.length === 0 ? (
              <p className="text-[12.5px] text-ink-muted">No dictionary candidates scored above 0.</p>
            ) : (
              <div className="space-y-2.5">
                {result.candidates.map((cand) => (
                  <div key={cand.field} className="p-3 border border-hairline rounded-sm bg-recessed/40">
                    <div className="flex items-center justify-between text-[13px]">
                      <span>
                        <strong className="font-mono">{cand.field}</strong>{' '}
                        <span className="text-ink-muted text-[12px]">matched &ldquo;{cand.matched_label}&rdquo;</span>
                      </span>
                      <strong className="font-mono tabular-nums">{(cand.score * 100).toFixed(1)}%</strong>
                    </div>
                    <div className="h-1.5 mt-2 rounded-[2px] bg-recessed overflow-hidden">
                      <div
                        className="h-full bg-accent transition-all duration-300"
                        style={{ width: `${Math.round(cand.score * 100)}%` }}
                      />
                    </div>
                    {(cand.shared_words || []).length > 0 && (
                      <div className="flex items-center flex-wrap gap-1 mt-2">
                        <span className="text-[11px] text-ink-muted">Shared terms:</span>
                        {cand.shared_words!.map((w) => (
                          <span
                            key={w}
                            className="px-1.5 py-0.5 border border-hairline rounded-xs bg-surface font-mono text-[11px]"
                          >
                            {w}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </section>
  );
}
