import type {
  AliasSuggestionResponse,
  AppStateResponse,
  AuditEventItem,
  BatchComparisonResult,
  BatchCsvPreview,
  BatchDetail,
  BatchSummary,
  CaseAliasesResponse,
  CaseView,
  CheckerAnalytics,
  CompliancePacket,
  IssuedTokenResponse,
  MakerAnalytics,
  PreviewResponse,
  ProposalReplayDetail,
  ProposalSummary,
  ReplayResponse,
  RoleAnalyticsResponse,
  RuleDraftsResponse,
  ValidationResult,
  VerifyResponse,
} from '../types/api';

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      ...(init.headers || {}),
    },
    ...init,
  });

  const contentType = response.headers.get('content-type') || '';
  const body = contentType.includes('application/json')
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in body && typeof body.detail === 'string'
        ? body.detail
        : typeof body === 'string' && body.trim()
          ? body
          : `Request failed (${response.status})`;
    throw new ApiError(response.status, detail);
  }

  return body as T;
}

export const api = {
  // System & Preview
  getHealth: () => requestJson<{ status: string; ready: boolean }>('/health'),
  getState: () => requestJson<AppStateResponse>('/api/state'),
  getPreview: () => requestJson<PreviewResponse>('/api/preview'),

  // Cases & Maker-Checker Workflow
  listCases: () => requestJson<{ cases: CaseView[] }>('/api/cases'),
  runAllCases: () => requestJson<{ run_id?: string; results: ValidationResult[] }>('/api/cases/run-all', { method: 'POST' }),
  getCase: (requestId: string) => requestJson<CaseView>(`/api/cases/${encodeURIComponent(requestId)}`),
  submitCase: (requestId: string, submissionId: string) =>
    requestJson<CaseView>(`/api/cases/${encodeURIComponent(requestId)}/submit`, {
      method: 'POST',
      body: JSON.stringify({ submission_id: submissionId }),
    }),
  decideCase: (
    requestId: string,
    payload: { run_id: string; result_hash: string; choice: 'Approve' | 'Investigate'; note: string },
  ) =>
    requestJson<CaseView>(`/api/cases/${encodeURIComponent(requestId)}/decide`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getCasePacket: (requestId: string) =>
    requestJson<CompliancePacket>(`/api/cases/${encodeURIComponent(requestId)}/packet`),
  replayRun: (runId: string) =>
    requestJson<ReplayResponse>(`/api/runs/${encodeURIComponent(runId)}/replay`, { method: 'POST' }),

  // Case-Scoped & Global Alias Intelligence
  getCaseAliases: (requestId: string) =>
    requestJson<CaseAliasesResponse>(`/api/cases/${encodeURIComponent(requestId)}/aliases`),
  proposeCaseAlias: (
    requestId: string,
    payload: { label: string; field: string; run_id: string; result_hash: string },
  ) =>
    requestJson<{ proposal_id: string; status: string }>(
      `/api/cases/${encodeURIComponent(requestId)}/aliases/propose`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
  suggestAlias: (label: string, source: string | null) =>
    requestJson<AliasSuggestionResponse>('/api/aliases/suggest', {
      method: 'POST',
      body: JSON.stringify({ label, source: source || null }),
    }),
  proposeAlias: (payload: { label: string; field: string; base_hash: string; source: string | null }) =>
    requestJson<{ proposal_id: string; status: string }>('/api/aliases/propose', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // Analytics
  getRoleAnalytics: () => requestJson<RoleAnalyticsResponse>('/api/analytics'),
  getMakerAnalytics: () => requestJson<MakerAnalytics>('/api/analytics/maker'),
  getCheckerAnalytics: () => requestJson<CheckerAnalytics>('/api/analytics/checker'),

  // Ruleset Lifecycle & Proposals
  getInboxRuleset: () =>
    requestJson<{ text: string; kind: 'yaml' | 'json'; source: string }>('/api/rules/inbox'),
  getRuleDrafts: () => requestJson<RuleDraftsResponse>('/api/rules/drafts'),
  listProposals: () => requestJson<{ proposals: ProposalSummary[] }>('/api/proposals'),
  importBaseline: (payload: { text?: string; kind?: string; use_inbox: boolean }) =>
    requestJson<{ proposal_id: string; status: string }>('/api/proposals/baseline', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  proposeRuleset: (payload: { text?: string; kind?: string; use_inbox: boolean }) =>
    requestJson<{ proposal_id: string; status: string }>('/api/proposals', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getProposalReplay: (proposalId: string) =>
    requestJson<ProposalReplayDetail>(`/api/proposals/${encodeURIComponent(proposalId)}`),
  approveProposal: (proposalId: string) =>
    requestJson<{ status: string; ruleset_hash?: string; reviewers?: string[] }>(
      `/api/proposals/${encodeURIComponent(proposalId)}/approve`,
      { method: 'POST' },
    ),
  rejectProposal: (proposalId: string, reason: string) =>
    requestJson<{ status: string }>(`/api/proposals/${encodeURIComponent(proposalId)}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  revertRuleset: () =>
    requestJson<{ status: string; ruleset_hash: string }>('/api/rules/revert', { method: 'POST' }),

  // Audit, Integrity & Scoped Agent Tokens
  verifyLedger: () => requestJson<VerifyResponse>('/api/verify'),
  getAuditActivity: () => requestJson<{ events: AuditEventItem[] }>('/api/audit'),
  issueToken: (minutes: number) =>
    requestJson<IssuedTokenResponse>('/api/tokens', {
      method: 'POST',
      body: JSON.stringify({ minutes }),
    }),
  revokeToken: (tokenId: string) =>
    requestJson<{ status: string; token_id: string }>(`/api/tokens/${encodeURIComponent(tokenId)}`, {
      method: 'DELETE',
    }),

  // Two-CSV Batch Comparison Workflow
  listBatches: () => requestJson<BatchSummary[]>('/api/batches'),
  previewBatch: (payload: {
    submission_id: string;
    files: Array<{ name: string; purpose: 'source_request' | 'actual_results'; content: string }>;
  }) =>
    requestJson<BatchCsvPreview[]>('/api/batches/preview', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitBatch: (payload: {
    submission_id: string;
    files: Array<{ name: string; purpose: 'source_request' | 'actual_results'; content: string }>;
  }) =>
    requestJson<BatchSummary>('/api/batches', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getBatch: (key: string) => requestJson<BatchDetail>(`/api/batches/${encodeURIComponent(key)}`),
  compareBatch: (key: string) =>
    requestJson<BatchComparisonResult>(`/api/batches/${encodeURIComponent(key)}/compare`, {
      method: 'POST',
    }),
  decideBatch: (key: string, status: 'Approved' | 'Needs correction', note: string) =>
    requestJson<BatchSummary>(`/api/batches/${encodeURIComponent(key)}/decision`, {
      method: 'POST',
      body: JSON.stringify({ status, note }),
    }),
  getActiveRules: () => requestJson<{ rules: Record<string, unknown>; hash: string }>('/api/rules/active'),
};
