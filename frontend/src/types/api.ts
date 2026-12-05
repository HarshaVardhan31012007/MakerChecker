export type Role = 'operator' | 'admin' | 'agent';
export type Verdict = 'PASS' | 'EXCEPTION' | 'INCOMPLETE';

export interface Actor {
  user: string;
  staff_id: string;
  role: Role;
}

export interface HealthState {
  status: 'ok' | 'baseline_pending' | 'pending' | 'failed';
  ready: boolean;
  reason?: string;
}

export interface DemoUser {
  username: string;
  role: string;
}

export interface AppStateResponse {
  health: HealthState;
  source_status?: Record<string, unknown> | null;
  service_available: boolean;
  startup?: {
    audit?: Record<string, unknown>;
    active_ruleset?: string | null;
    error?: string;
  } | null;
  actor: Actor | null;
  demo_password_configured: boolean;
  demo_users: DemoUser[];
}

export interface ValueSide {
  raw?: string | null;
  normalised?: string | null;
  source?: string | null;
  old?: {
    raw?: string | null;
    normalised?: string | null;
  } | null;
}

export interface FindingItem {
  code: string;
  rule?: string;
  reason: string;
  detail?: string;
  field?: string;
  expected?: string;
  actual?: string;
}

export interface EvidenceRef {
  document_ref: string;
  document_sha256?: string;
  status?: string;
  source?: string;
}

export interface FieldResult {
  contract_version?: number;
  field: string;
  result: Verdict;
  checks_run?: string[];
  findings: FindingItem[];
  expected?: ValueSide | null;
  actual?: ValueSide | null;
  steps?: string[];
  labels?: string[];
  evidence?: EvidenceRef[];
}

export interface CaseSummary {
  requested: number;
  matched: number;
  exceptions: number;
  unrequested: number;
  documents: number;
}

export interface ValidationResult {
  contract_version?: number;
  request_id: string;
  customer_id?: string;
  customer_id_masked?: string;
  verdict: Verdict;
  required_checkers?: number;
  summary?: CaseSummary;
  fields?: FieldResult[];
  case_findings?: FindingItem[];
  labels?: string[];
  engine_version?: string;
  ruleset_version?: string;
  ruleset_hash?: string;
  input_hash?: string;
}

export interface DecisionRecord {
  request_id: string;
  run_id: string;
  result_hash: string;
  choice: 'Approve' | 'Investigate';
  note: string;
  actor: string;
  at: string;
}

export interface CaseView {
  request_id: string;
  run_id: string | null;
  result: ValidationResult;
  result_hash?: string;
  ruleset_hash?: string;
  engine_hash?: string;
  input_hash?: string;
  customer_id_masked?: string;
  status: string;
  approvals: number;
  required_checkers: number;
  decisions: DecisionRecord[];
  can_decide?: boolean;
  can_inspect_values?: boolean;
  stale?: boolean;
}

export interface PreviewResponse {
  mode: string;
  decisions_enabled: boolean;
  results: ValidationResult[];
}

export interface ReplayResponse {
  run_id: string;
  status: string;
  matches: boolean;
  diff?: ProposalDiffItem[];
}

export interface CompliancePacket {
  packet_version: number;
  label: string;
  generated_at: string;
  generated_by?: Actor;
  request_id: string;
  customer_id_masked: string;
  status: string;
  approvals?: number;
  required_checkers?: number;
  seals?: {
    run_id: string;
    result_hash: string;
    ruleset_hash: string;
    engine_hash: string;
    input_hash: string;
  };
  result: ValidationResult;
  decisions: DecisionRecord[];
}

export interface ProposalSummary {
  proposal_id: string;
  author: string;
  hash: string;
  baseline: boolean;
  status: string;
}

export interface ProposalDiffItem {
  request_id: string;
  before: string | null;
  after: string | null;
  fields: Array<{
    field: string;
    before: unknown[];
    after: unknown[];
  }>;
  before_case_findings?: FindingItem[];
  after_case_findings?: FindingItem[];
  saved_snapshot?: string;
}

export interface ProposalReplayDetail {
  proposal_id: string;
  status: string;
  hash: string;
  base_hash: string | null;
  baseline: boolean;
  direction: 'STRICTER' | 'LOOSER' | string;
  changes: unknown[];
  diff: ProposalDiffItem[];
  alias_suggestion?: {
    label: string;
    field: string;
    source?: string | null;
  } | null;
  can_approve?: boolean;
  reviewers?: string[];
  required_reviewers?: number;
}

export interface RuleDraftItem {
  kind: string;
  target: string;
  change: Record<string, unknown>;
  case_ids: string[];
  rationale: string;
  requires_human_approval: boolean;
}

export interface RuleDraftsResponse {
  supported: boolean;
  mode?: string;
  evidence_missing_excluded: boolean;
  drafts: RuleDraftItem[];
}

export interface AliasCandidate {
  field: string;
  matched_label: string;
  score: number;
  shared_words?: string[];
}

export interface AliasSuggestionResponse {
  mode?: string;
  can_propose?: boolean;
  model?: string;
  label: string;
  source?: string | null;
  status: 'suggested' | 'abstain' | 'already_mapped' | string;
  reason: string;
  recommended_field: string | null;
  score_margin?: number;
  base_hash?: string;
  candidates: AliasCandidate[];
  mapped_fields?: string[];
}

export interface CaseAliasItem extends AliasSuggestionResponse {
  finding_label: string;
  audit_sources: string[];
}

export interface CaseAliasesResponse {
  supported: boolean;
  request_id: string;
  run_id?: string;
  result_hash?: string;
  ruleset_hash?: string;
  suggestions: CaseAliasItem[];
}

export interface MakerAnalytics {
  submitted_count: number;
  unique_case_count: number;
  cases_by_status: Record<string, number>;
  intake_failure_count: number;
  intake_failures_by_reason: Record<string, number>;
  submissions: Array<{
    submission_id: string;
    request_id: string;
    submitted_at: string;
    run_id: string;
    status: string;
    verdict: Verdict;
  }>;
  intake_failures: Array<{
    at: string;
    reason: string;
    request_id?: string;
  }>;
}

export interface CheckerAnalytics {
  pending_case_count: number;
  exception_case_count: number;
  finding_count: number;
  findings_by_reason: Array<{
    reason: string;
    finding_count: number;
    request_count: number;
    request_ids: string[];
  }>;
  findings_by_field: Array<{
    field: string;
    finding_count: number;
    request_count: number;
    request_ids: string[];
  }>;
  queue: Array<{
    request_id: string;
    run_id: string;
    verdict: Verdict;
    validated_at: string;
    validation_age_hours: number;
    finding_count: number;
    approvals_remaining: number;
  }>;
}

export interface RoleAnalyticsResponse {
  maker: MakerAnalytics | null;
  checker: CheckerAnalytics | null;
}

export interface AuditEventItem {
  seq?: number;
  at: string;
  actor: string;
  action: string;
  record_id?: string;
  summary?: string;
}

export interface VerifyResponse {
  ok?: boolean;
  entries?: number;
  count?: number;
  head?: string;
}

export interface IssuedTokenResponse {
  token_id: string;
  token: string;
  expires: string;
}

export interface BatchCsvPreview {
  name: string;
  columns: string[];
  rows: string[][];
  total_rows?: number;
}

export interface BatchSummary {
  id: string;
  submission_id: string;
  actor: string;
  submitted_at: string;
  status: string;
  note?: string;
  checked_by?: string;
  checked_at?: string;
  files?: Array<{ name: string; size?: number }>;
}

export interface BatchComparisonCase {
  request_id: string;
  customer_id?: string | null;
  matches: boolean;
  fields: Array<{
    field: string;
    matches: boolean;
    flag?: string | null;
    expected?: string | null;
    actual?: string | null;
    expected_row?: number | null;
    actual_row?: number | null;
  }>;
}

export interface BatchComparisonResult {
  id: string;
  ruleset_hash?: string;
  requests: number;
  exceptions: number;
  cases: BatchComparisonCase[];
}

export interface BatchDetail extends BatchSummary {
  tables: BatchCsvPreview[];
  comparison?: BatchComparisonResult;
  compared_by?: string;
}
