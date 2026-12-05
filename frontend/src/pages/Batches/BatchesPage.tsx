import { useCallback, useEffect, useState } from 'react';
import { Play, Upload } from 'lucide-react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { BatchCsvPreview, BatchDetail, BatchSummary } from '../../types/api';
import { Badge, Button, StatusBadge } from '../../components/ui/Primitives';

async function fileToBase64(file: File): Promise<string> {
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = '';
  for (let i = 0; i < bytes.length; i += 1) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary);
}

export function BatchesPage() {
  const { appState, showError, pushToast } = useWorkbench();
  const [batches, setBatches] = useState<BatchSummary[]>([]);
  const [selectedBatch, setSelectedBatch] = useState<BatchDetail | null>(null);
  const [submissionId, setSubmissionId] = useState(() => `batch-${Date.now().toString().slice(-6)}`);
  const [sourceFile, setSourceFile] = useState<File | null>(null);
  const [actualFile, setActualFile] = useState<File | null>(null);
  const [previewTables, setPreviewTables] = useState<BatchCsvPreview[] | null>(null);
  const [decisionNote, setDecisionNote] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  const actor = appState?.actor;
  const serviceAvailable = Boolean(appState?.service_available);
  const isOperator = actor?.role === 'operator';

  const loadBatches = useCallback(async () => {
    if (!serviceAvailable || !actor || !isOperator) {
      setBatches([]);
      return;
    }
    try {
      const list = await api.listBatches();
      setBatches(list || []);
    } catch {
      setBatches([]);
    }
  }, [actor, isOperator, serviceAvailable]);

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  const buildPayload = async () => {
    if (!sourceFile || !actualFile) {
      throw new Error('Select both a Source Requests CSV and an Actual Results CSV');
    }
    const [srcB64, actB64] = await Promise.all([fileToBase64(sourceFile), fileToBase64(actualFile)]);
    return {
      submission_id: submissionId.trim() || `batch-${Date.now().toString().slice(-6)}`,
      files: [
        { name: sourceFile.name, purpose: 'source_request' as const, content: srcB64 },
        { name: actualFile.name, purpose: 'actual_results' as const, content: actB64 },
      ],
    };
  };

  const handlePreview = async () => {
    showError('');
    setBusy('preview');
    try {
      const payload = await buildPayload();
      const tables = await api.previewBatch(payload);
      setPreviewTables(tables);
      pushToast('CSV files parsed and validated', 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Preview failed');
    } finally {
      setBusy(null);
    }
  };

  const handleSubmitBatch = async () => {
    showError('');
    setBusy('submit');
    try {
      const payload = await buildPayload();
      const created = await api.submitBatch(payload);
      pushToast(`Batch ${created.submission_id} submitted`, 'ok');
      setPreviewTables(null);
      setSubmissionId(`batch-${Date.now().toString().slice(-6)}`);
      await loadBatches();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Batch submission failed');
    } finally {
      setBusy(null);
    }
  };

  const openBatch = async (key: string) => {
    showError('');
    setBusy(`open-${key}`);
    try {
      const detail = await api.getBatch(key);
      setSelectedBatch(detail);
      setDecisionNote(detail.note || '');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Unable to load batch details');
    } finally {
      setBusy(null);
    }
  };

  const handleCompare = async (key: string) => {
    showError('');
    setBusy('compare');
    try {
      await api.compareBatch(key);
      pushToast('Batch comparison complete', 'ok');
      await openBatch(key);
      await loadBatches();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Comparison failed');
    } finally {
      setBusy(null);
    }
  };

  const handleDecision = async (key: string, status: 'Approved' | 'Needs correction') => {
    showError('');
    setBusy(`decide-${status}`);
    try {
      await api.decideBatch(key, status, decisionNote);
      pushToast(`Batch marked ${status}`, 'ok');
      await openBatch(key);
      await loadBatches();
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Decision refused');
    } finally {
      setBusy(null);
    }
  };

  return (
    <section aria-labelledby="batchesHeading">
      <header className="pb-5 mb-6 border-b border-hairline">
        <h1 id="batchesHeading" className="text-[20px] font-semibold tracking-tight text-ink">
          CSV Batch Comparison
        </h1>
        <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
          Submit paired Source Requests and Actual Results CSVs as a Maker, or run rule-based comparison and record a
          batch disposition as an independent Checker.
        </p>
      </header>

      {!actor || !isOperator ? (
        <div className="pb-5 mb-6 border-b border-hairline text-[13px] text-ink-secondary">
          Sign in as a Maker (<code className="font-mono">maker1</code> / <code className="font-mono">requestor101</code>)
          or Checker (<code className="font-mono">checker1</code> / <code className="font-mono">checker2</code>) to
          submit or review CSV batches.
        </div>
      ) : (
        <>
          {/* Maker Upload & Preview Section */}
          <div className="pb-6 mb-6 border-b border-hairline">
            <h2 className="text-[14px] font-semibold text-ink mb-3">Submit Two-CSV Batch</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end mb-3">
              <div>
                <label htmlFor="batchSubId" className="block mb-1 text-[12px] font-medium text-ink-secondary">
                  Batch Identifier
                </label>
                <input
                  id="batchSubId"
                  value={submissionId}
                  onChange={(e) => setSubmissionId(e.target.value)}
                  className="w-full h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] font-mono focus:outline-none focus:border-accent"
                />
              </div>
              <div>
                <label htmlFor="sourceCsv" className="block mb-1 text-[12px] font-medium text-ink-secondary">
                  Source Requests CSV
                </label>
                <input
                  id="sourceCsv"
                  type="file"
                  accept=".csv"
                  onChange={(e) => setSourceFile(e.target.files?.[0] || null)}
                  className="w-full text-[12px] text-ink-secondary"
                />
              </div>
              <div>
                <label htmlFor="actualCsv" className="block mb-1 text-[12px] font-medium text-ink-secondary">
                  Actual Results CSV
                </label>
                <input
                  id="actualCsv"
                  type="file"
                  accept=".csv"
                  onChange={(e) => setActualFile(e.target.files?.[0] || null)}
                  className="w-full text-[12px] text-ink-secondary"
                />
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" busy={busy === 'preview'} busyLabel="Inspecting…" onClick={() => void handlePreview()}>
                Preview CSVs
              </Button>
              <Button
                variant="primary"
                size="sm"
                busy={busy === 'submit'}
                busyLabel="Submitting…"
                onClick={() => void handleSubmitBatch()}
              >
                <Upload className="w-3.5 h-3.5" />
                <span>Submit Batch</span>
              </Button>
            </div>

            {previewTables && previewTables.length > 0 && (
              <div className="mt-4 grid grid-cols-1 lg:grid-cols-2 gap-6">
                {previewTables.map((tbl) => (
                  <div key={tbl.name} className="overflow-x-auto border-t border-b border-hairline py-2">
                    <div className="text-[12px] font-semibold mb-1.5 font-mono">{tbl.name}</div>
                    <table className="w-full border-collapse text-[12px]">
                      <thead>
                        <tr className="border-b border-hairline text-ink-muted">
                          {tbl.columns.map((c) => (
                            <th key={c} className="py-1.5 pr-3 text-left font-medium">
                              {c}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {tbl.rows.slice(0, 5).map((row, idx) => (
                          <tr key={idx} className="border-b last:border-b-0 border-hairline">
                            {row.map((cell, ci) => (
                              <td key={ci} className="py-1.5 pr-3 font-mono text-ink-secondary">
                                {cell}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Batch Queue */}
          <div className="pb-6 mb-6 border-b border-hairline">
            <h2 className="text-[14px] font-semibold text-ink mb-3">Batch Queue</h2>
            <div className="overflow-x-auto border-t border-b border-hairline">
              <table className="w-full border-collapse text-[12.5px]">
                <thead>
                  <tr className="text-ink-muted text-[11.5px] border-b border-hairline">
                    <th className="py-2 pr-3 text-left font-medium">Batch ID</th>
                    <th className="py-2 px-3 text-left font-medium">Submitted By</th>
                    <th className="py-2 px-3 text-left font-medium">Status</th>
                    <th className="py-2 px-3 text-left font-medium">Submitted At</th>
                    <th className="py-2 pl-3 text-right font-medium">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {batches.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="py-6 text-center text-ink-muted">
                        No CSV batches queued for your desk yet.
                      </td>
                    </tr>
                  ) : (
                    batches.map((b) => (
                      <tr
                        key={b.id}
                        onClick={() => void openBatch(b.id)}
                        className="border-b last:border-b-0 border-hairline hover:bg-[var(--surface-hover)] cursor-pointer"
                      >
                        <td className="py-2.5 pr-3 font-mono font-semibold text-ink">{b.submission_id}</td>
                        <td className="py-2.5 px-3 font-mono text-ink-secondary">{b.actor}</td>
                        <td className="py-2.5 px-3">
                          <StatusBadge status={b.status} />
                        </td>
                        <td className="py-2.5 px-3 font-mono text-ink-muted">{b.submitted_at}</td>
                        <td className="py-2.5 pl-3 text-right">
                          <Button size="sm" onClick={() => void openBatch(b.id)}>
                            Open
                          </Button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Selected Batch Review */}
          {selectedBatch && (
            <div className="pb-6">
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 mb-4 border-b border-hairline">
                <div>
                  <h2 className="text-[15px] font-semibold text-ink">
                    Batch <span className="font-mono">{selectedBatch.submission_id}</span>
                  </h2>
                  <div className="text-[12px] text-ink-muted mt-0.5">
                    Submitted by <span className="font-mono">{selectedBatch.actor}</span> ·{' '}
                    <StatusBadge status={selectedBatch.status} />
                  </div>
                </div>
                {!selectedBatch.comparison && selectedBatch.actor !== actor.staff_id && (
                  <Button
                    variant="primary"
                    size="sm"
                    busy={busy === 'compare'}
                    busyLabel="Comparing…"
                    onClick={() => void handleCompare(selectedBatch.id)}
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>Run Comparison</span>
                  </Button>
                )}
              </div>

              {selectedBatch.comparison && (
                <div className="mb-5">
                  <div className="flex items-center gap-6 text-[12.5px] mb-3">
                    <span>
                      Requests: <strong className="font-mono">{selectedBatch.comparison.requests}</strong>
                    </span>
                    <span>
                      Exceptions: <strong className="font-mono">{selectedBatch.comparison.exceptions}</strong>
                    </span>
                  </div>
                  <div className="overflow-x-auto border-t border-b border-hairline">
                    <table className="w-full border-collapse text-[12.5px]">
                      <thead>
                        <tr className="text-ink-muted text-[11.5px] border-b border-hairline">
                          <th className="py-2 pr-3 text-left font-medium">Request ID</th>
                          <th className="py-2 px-3 text-left font-medium">Result</th>
                          <th className="py-2 pl-3 text-left font-medium">Field Findings</th>
                        </tr>
                      </thead>
                      <tbody>
                        {selectedBatch.comparison.cases.map((c) => (
                          <tr key={c.request_id} className="border-b last:border-b-0 border-hairline">
                            <td className="py-2.5 pr-3 font-mono font-semibold text-ink">{c.request_id}</td>
                            <td className="py-2.5 px-3">
                              <Badge tone={c.matches ? 'pass' : 'exc'}>{c.matches ? 'Match' : 'Exception'}</Badge>
                            </td>
                            <td className="py-2.5 pl-3 text-ink-secondary">
                              {c.fields
                                .filter((f) => !f.matches)
                                .map((f) => `${f.field} (${f.flag || 'differs'}: ${f.expected ?? '—'} vs ${f.actual ?? '—'})`)
                                .join('; ') || 'All fields matched'}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {selectedBatch.actor !== actor.staff_id && selectedBatch.status === 'Awaiting check' && (
                    <div className="mt-4 flex flex-wrap items-center gap-2">
                      <input
                        value={decisionNote}
                        onChange={(e) => setDecisionNote(e.target.value)}
                        placeholder="Decision note (required for Needs correction)…"
                        className="flex-1 min-w-[240px] h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface text-[12.5px] focus:outline-none focus:border-accent"
                      />
                      <Button
                        variant="success"
                        size="sm"
                        disabled={selectedBatch.comparison.exceptions > 0}
                        busy={busy === 'decide-Approved'}
                        onClick={() => void handleDecision(selectedBatch.id, 'Approved')}
                      >
                        Approve Batch
                      </Button>
                      <Button
                        variant="danger"
                        size="sm"
                        busy={busy === 'decide-Needs correction'}
                        onClick={() => void handleDecision(selectedBatch.id, 'Needs correction')}
                      >
                        Needs Correction
                      </Button>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
