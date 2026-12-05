import { useEffect, useState } from 'react';
import { Copy } from 'lucide-react';
import { useWorkbench } from '../../app/providers';
import { api } from '../../services/api';
import type { AuditEventItem, IssuedTokenResponse, VerifyResponse } from '../../types/api';
import { Badge, Button } from '../../components/ui/Primitives';

interface SessionTokenEntry {
  token_id: string;
  expires: string;
  revoked: boolean;
}

export function AuditAdminPage() {
  const { appState, showError, pushToast } = useWorkbench();
  const [verifyInfo, setVerifyInfo] = useState<VerifyResponse | null>(null);
  const [auditEvents, setAuditEvents] = useState<AuditEventItem[]>([]);
  const [tokenMinutes, setTokenMinutes] = useState<number>(60);
  const [issuedToken, setIssuedToken] = useState<IssuedTokenResponse | null>(null);
  const [sessionTokens, setSessionTokens] = useState<SessionTokenEntry[]>([]);
  const [revokeId, setRevokeId] = useState('');
  const [busy, setBusy] = useState<string | null>(null);

  const actor = appState?.actor;
  const serviceAvailable = Boolean(appState?.service_available);

  useEffect(() => {
    if (!serviceAvailable || !actor) {
      setAuditEvents([]);
      return;
    }
    let cancelled = false;
    api
      .getAuditActivity()
      .then((res) => {
        if (!cancelled) setAuditEvents(res.events || []);
      })
      .catch(() => {
        if (!cancelled) setAuditEvents([]);
      });
    return () => {
      cancelled = true;
    };
  }, [actor, serviceAvailable]);

  const handleVerify = async () => {
    showError('');
    setBusy('verify');
    try {
      const res = await api.verifyLedger();
      setVerifyInfo(res);
      pushToast('Audit chain verified', 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setBusy(null);
    }
  };

  const handleIssueToken = async () => {
    showError('');
    setBusy('issue');
    try {
      const res = await api.issueToken(tokenMinutes);
      setIssuedToken(res);
      setSessionTokens((prev) => [{ token_id: res.token_id, expires: res.expires, revoked: false }, ...prev]);
      pushToast('Scoped agent token issued', 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Token issuance refused');
    } finally {
      setBusy(null);
    }
  };

  const handleRevoke = async (id: string) => {
    const trimmed = id.trim();
    if (!trimmed) return;
    showError('');
    setBusy(`revoke-${trimmed}`);
    try {
      await api.revokeToken(trimmed);
      setSessionTokens((prev) => prev.map((t) => (t.token_id === trimmed ? { ...t, revoked: true } : t)));
      if (revokeId.trim() === trimmed) setRevokeId('');
      pushToast('Token revoked', 'ok');
    } catch (err) {
      showError(err instanceof Error ? err.message : 'Revocation failed');
    } finally {
      setBusy(null);
    }
  };

  const copyText = async (text: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      pushToast(label, 'ok');
    } catch {
      pushToast('Clipboard copy failed', 'err');
    }
  };

  return (
    <section aria-labelledby="adminHeading">
      <header className="pb-4 mb-5 border-b border-hairline">
        <div className="font-mono text-[10.5px] font-semibold uppercase tracking-widest text-ink-muted mb-1">
          Cryptographic Assurance · Access Control
        </div>
        <h1 id="adminHeading" className="text-[18px] font-semibold tracking-tight text-ink">
          Audit &amp; Governance
        </h1>
        <p className="mt-1 max-w-2xl text-[13px] text-ink-muted">
          Verify tamper-evident ledger seals across the append-only SQLite store and administer time-bounded
          credentials for read-only / proposal-scoped automation agents.
        </p>
      </header>

      {/* Section 01: Append-Only Audit Chain */}
      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6 pb-6 mb-6 border-b border-hairline items-start">
        <div>
          <h2 className="text-[14px] font-semibold mb-1">01 · Append-Only Audit Chain</h2>
          <p className="text-[12.5px] text-ink-muted leading-relaxed">
            Recomputes every sequential HMAC-SHA256 seal from genesis through the latest ledger head. Any modified or
            deleted record triggers an immediate integrity failure.
          </p>
        </div>

        <div className="p-4 bg-surface border border-hairline rounded">
          <div className="flex items-center justify-between mb-3">
            <span className="text-[13.5px] font-semibold">Ledger Integrity Verification</span>
            <Button
              variant="primary"
              size="sm"
              busy={busy === 'verify'}
              busyLabel="Verifying…"
              onClick={() => void handleVerify()}
            >
              Verify Ledger
            </Button>
          </div>

          {!verifyInfo ? (
            <p className="text-[12.5px] text-ink-muted">
              Sign in and run verification to inspect the live chain head digest and entry count.
            </p>
          ) : (
            <div>
              <div
                className="mb-3 px-3 py-2 border rounded-sm flex items-center justify-between gap-2 text-[12.5px]"
                style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
              >
                <strong>HMAC Audit Chain Verified</strong>
                {verifyInfo.head && (
                  <button
                    type="button"
                    onClick={() => void copyText(verifyInfo.head!, 'Chain head copied')}
                    className="inline-flex items-center gap-1 px-2 py-0.5 border border-current rounded-xs text-[11px]"
                  >
                    <Copy className="w-3 h-3" /> Copy Head
                  </button>
                )}
              </div>
              <div className="flex items-center gap-2 overflow-x-auto py-1 font-mono text-[12px]">
                <div
                  className="px-3 py-2 border rounded-sm shrink-0"
                  style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
                >
                  <div className="text-[10px] opacity-75">GENESIS</div>
                  <strong>SEAL #0</strong>
                </div>
                <span className="text-ink-muted">──▶</span>
                <div
                  className="px-3 py-2 border rounded-sm shrink-0"
                  style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
                >
                  <div className="text-[10px] opacity-75">ENTRIES</div>
                  <strong className="tabular-nums">{verifyInfo.entries ?? verifyInfo.count ?? 'VALID'}</strong>
                </div>
                <span className="text-ink-muted">──▶</span>
                <div
                  className="px-3 py-2 border rounded-sm shrink-0"
                  style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
                >
                  <div className="text-[10px] opacity-75">HEAD SEAL</div>
                  <strong>{verifyInfo.head ? `${verifyInfo.head.slice(0, 14)}…` : 'VERIFIED'}</strong>
                </div>
              </div>
            </div>
          )}

          {auditEvents.length > 0 && (
            <div className="mt-4 pt-3 border-t border-hairline">
              <div className="text-[12px] font-semibold text-ink-secondary mb-2">
                Recent Scoped Audit Activity ({auditEvents.length})
              </div>
              <div className="max-h-48 overflow-y-auto border border-hairline rounded-sm">
                <table className="w-full border-collapse text-[12px]">
                  <thead>
                    <tr className="bg-recessed text-ink-muted text-[10.5px] uppercase tracking-wider border-b border-hairline">
                      <th className="py-1.5 px-3 text-left font-semibold">Action</th>
                      <th className="py-1.5 px-3 text-left font-semibold">Actor</th>
                      <th className="py-1.5 px-3 text-left font-semibold">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditEvents.slice(0, 15).map((ev, i) => (
                      <tr key={`${ev.at}-${i}`} className="border-b last:border-b-0 border-hairline">
                        <td className="py-1.5 px-3 font-mono">{ev.action}</td>
                        <td className="py-1.5 px-3 font-mono text-ink-secondary">{ev.actor}</td>
                        <td className="py-1.5 px-3 font-mono text-ink-muted">{ev.at}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Section 02: Scoped Agent Credentials */}
      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6 items-start">
        <div>
          <h2 className="text-[14px] font-semibold mb-1">02 · Scoped Agent Credentials</h2>
          <p className="text-[12.5px] text-ink-muted leading-relaxed">
            Administrators may issue short-lived bearer tokens (<code className="font-mono">1–1440</code> minutes) for
            external tooling. Agents are restricted by RBAC to verdict-only previews and unapproved rule
            proposals—never case approvals.
          </p>
        </div>

        <div className="p-4 bg-surface border border-hairline rounded">
          <div className="mb-3">
            <label htmlFor="reactTokenMinutes" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Token TTL (minutes)
            </label>
            <div className="flex items-center flex-wrap gap-2">
              <input
                id="reactTokenMinutes"
                type="number"
                min={1}
                max={1440}
                value={tokenMinutes}
                onChange={(e) => setTokenMinutes(Number(e.target.value) || 60)}
                className="w-32 h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface tabular-nums text-[13px]"
              />
              <Button
                variant="primary"
                busy={busy === 'issue'}
                busyLabel="Issuing…"
                onClick={() => void handleIssueToken()}
                className="h-8"
              >
                Issue Agent Token
              </Button>
              <div className="flex items-center gap-1">
                {[
                  ['15m', 15],
                  ['1h', 60],
                  ['4h', 240],
                  ['24h', 1440],
                ].map(([lbl, mins]) => (
                  <button
                    key={lbl}
                    type="button"
                    onClick={() => setTokenMinutes(Number(mins))}
                    className="h-6 px-2 border border-hairline rounded-xs bg-recessed hover:border-accent text-[11.5px]"
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {issuedToken && (
            <div
              className="mb-3 p-3 border rounded-sm"
              style={{ background: 'var(--pass-bg)', color: 'var(--pass-fg)', borderColor: 'var(--pass-bd)' }}
            >
              <div className="flex items-center justify-between mb-1">
                <strong className="text-[12.5px]">Token Issued (shown once)</strong>
                <Button size="sm" onClick={() => void copyText(issuedToken.token, 'Token copied')}>
                  Copy Token
                </Button>
              </div>
              <div className="font-mono text-[12px] break-all my-1">{issuedToken.token}</div>
              <div className="font-mono text-[11px] opacity-80">
                ID: {issuedToken.token_id} · Expires: {issuedToken.expires}
              </div>
            </div>
          )}

          {sessionTokens.length > 0 && (
            <div className="mb-4 space-y-1.5">
              <div className="text-[11.5px] font-semibold text-ink-muted">Issued This Session</div>
              {sessionTokens.map((t) => (
                <div
                  key={t.token_id}
                  className="flex items-center justify-between px-3 py-1.5 border border-hairline rounded-sm text-[12px]"
                >
                  <span className="font-mono">
                    {t.token_id.slice(0, 14)} ·{' '}
                    <Badge tone={t.revoked ? 'exc' : 'pass'}>{t.revoked ? 'Revoked' : 'Active'}</Badge>
                  </span>
                  {!t.revoked && (
                    <Button
                      variant="danger"
                      size="sm"
                      busy={busy === `revoke-${t.token_id}`}
                      busyLabel="…"
                      onClick={() => void handleRevoke(t.token_id)}
                    >
                      Revoke
                    </Button>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="pt-3 border-t border-hairline">
            <label htmlFor="reactRevokeId" className="block mb-1 text-[12px] font-semibold text-ink-secondary">
              Revoke Credential by ID
            </label>
            <div className="flex gap-2">
              <input
                id="reactRevokeId"
                value={revokeId}
                onChange={(e) => setRevokeId(e.target.value)}
                placeholder="Enter token_id…"
                className="flex-1 h-8 px-2.5 border border-hairline-strong rounded-sm bg-surface font-mono text-[12.5px]"
              />
              <Button
                variant="danger"
                busy={busy === `revoke-${revokeId.trim()}`}
                busyLabel="Revoking…"
                onClick={() => void handleRevoke(revokeId)}
                className="h-8"
              >
                Revoke
              </Button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
