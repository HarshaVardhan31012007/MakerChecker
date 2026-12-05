import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../app/App';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Maker–Checker React Workbench', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    vi.restoreAllMocks();
  });

  it('renders synthetic preview cases, masked customer IDs, SIMULATED badges, and exception explainability', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
      if (url === '/api/state') {
        return jsonResponse({
          health: { status: 'baseline_pending', ready: false },
          service_available: true,
          startup: { active_ruleset: null },
          actor: null,
          demo_password_configured: true,
          demo_users: [
            { username: 'maker1', role: 'operator' },
            { username: 'checker1', role: 'operator' },
            { username: 'admin1', role: 'admin' },
          ],
        });
      }
      if (url === '/api/preview') {
        return jsonResponse({
          mode: 'synthetic-preview',
          decisions_enabled: false,
          results: [
            {
              request_id: 'REQ-1001',
              customer_id_masked: '••••••9001',
              verdict: 'PASS',
              required_checkers: 1,
              summary: { requested: 3, matched: 3, exceptions: 0, unrequested: 0, documents: 1 },
              fields: [],
              case_findings: [],
            },
            {
              request_id: 'REQ-1002',
              customer_id_masked: '••••••9002',
              verdict: 'EXCEPTION',
              required_checkers: 1,
              summary: { requested: 3, matched: 2, exceptions: 1, unrequested: 0, documents: 1 },
              fields: [
                {
                  field: 'settlement_routing',
                  result: 'EXCEPTION',
                  checks_run: ['value'],
                  expected: { normalised: '121000248', raw: '121000248' },
                  actual: { normalised: '091000019', raw: '091000019' },
                  findings: [
                    {
                      code: 'VALUE_MISMATCH',
                      rule: 'settlement_routing.compare',
                      reason: 'Entered value does not match the approved value',
                    },
                  ],
                },
              ],
              case_findings: [],
            },
          ],
        });
      }
      return jsonResponse({});
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('REQ-1001')).toBeInTheDocument();
      expect(screen.getByText('REQ-1002')).toBeInTheDocument();
    });

    expect(screen.getByText('••••••9001')).toBeInTheDocument();
    expect(screen.getAllByText(/SIMULATED/i).length).toBeGreaterThan(0);

    // Open REQ-1002 detail view and verify 5-part Exception Explainability Summary
    fireEvent.click(screen.getByText('REQ-1002'));
    await waitFor(() => {
      expect(screen.getByText(/Exception Explainability Summary/i)).toBeInTheDocument();
      expect(screen.getAllByText('settlement_routing.compare').length).toBeGreaterThan(0);
    });
  });

  it('authenticates via same-origin cookie without persisting tokens in web storage and gates Checker exception approval', async () => {
    let signedIn = false;

    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
      if (url === '/api/auth/login') {
        signedIn = true;
        return jsonResponse({ actor: { user: 'checker1', staff_id: 'NAC905', role: 'operator' } });
      }
      if (url === '/api/state') {
        return jsonResponse({
          health: { status: 'ok', ready: true },
          service_available: true,
          startup: { active_ruleset: 'abcdef1234567890' },
          actor: signedIn ? { user: 'checker1', staff_id: 'NAC905', role: 'operator' } : null,
          demo_password_configured: true,
          demo_users: [{ username: 'checker1', role: 'operator' }],
        });
      }
      if (url === '/api/preview') {
        return jsonResponse({ mode: 'synthetic-preview', decisions_enabled: false, results: [] });
      }
      if (url === '/api/cases') {
        return jsonResponse({
          cases: [
            {
              request_id: 'REQ-1005',
              run_id: 'run-live-1',
              result_hash: 'hash-1005',
              customer_id_masked: '••••••9005',
              status: 'Pending',
              approvals: 0,
              required_checkers: 1,
              can_decide: true,
              can_inspect_values: true,
              decisions: [],
              result: {
                request_id: 'REQ-1005',
                verdict: 'EXCEPTION',
                summary: { requested: 1, matched: 0, exceptions: 1, unrequested: 0, documents: 0 },
                fields: [
                  {
                    field: 'settlement_routing',
                    result: 'EXCEPTION',
                    findings: [{ code: 'EVIDENCE_MISSING', rule: 'settlement_routing.evidence', reason: 'Missing doc' }],
                  },
                ],
                case_findings: [],
              },
            },
          ],
        });
      }
      if (url === '/api/analytics') {
        return jsonResponse({ maker: null, checker: null });
      }
      if (url === '/api/cases/REQ-1005') {
        return jsonResponse({
          request_id: 'REQ-1005',
          run_id: 'run-live-1',
          result_hash: 'hash-1005',
          customer_id_masked: '••••••9005',
          status: 'Pending',
          approvals: 0,
          required_checkers: 1,
          can_decide: true,
          can_inspect_values: true,
          decisions: [],
          result: {
            request_id: 'REQ-1005',
            verdict: 'EXCEPTION',
            summary: { requested: 1, matched: 0, exceptions: 1, unrequested: 0, documents: 0 },
            fields: [
              {
                field: 'settlement_routing',
                result: 'EXCEPTION',
                findings: [{ code: 'EVIDENCE_MISSING', rule: 'settlement_routing.evidence', reason: 'Missing doc' }],
              },
            ],
            case_findings: [],
          },
        });
      }
      if (url === '/api/cases/REQ-1005/aliases') {
        return jsonResponse({ supported: true, request_id: 'REQ-1005', suggestions: [] });
      }
      if (init?.method === 'POST' && url === '/api/cases/REQ-1005/decide') {
        return jsonResponse({ status: 'Approved' });
      }
      return jsonResponse({});
    });

    render(<App />);
    await waitFor(() => expect(screen.getAllByText('Sign In').length).toBeGreaterThan(0));

    fireEvent.click(screen.getAllByText('Sign In')[0]);
    fireEvent.change(screen.getByLabelText('Username'), { target: { value: 'checker1' } });
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'demo-secret-123' } });
    fireEvent.submit(screen.getByLabelText('Password').closest('form')!);

    await waitFor(() => {
      expect(screen.getByText('REQ-1005')).toBeInTheDocument();
    });

    // Verify no session token or secret stored in localStorage / sessionStorage
    expect(localStorage.getItem('mcv_session')).toBeNull();
    expect(sessionStorage.length).toBe(0);
    expect(fetchSpy).toHaveBeenCalledWith(
      '/api/auth/login',
      expect.objectContaining({ credentials: 'same-origin', method: 'POST' }),
    );

    // Open REQ-1005 and verify Approve button is disabled until a written reason is entered
    fireEvent.click(screen.getByText('REQ-1005'));
    const approveBtn = await screen.findByRole('button', { name: 'Approve' });
    expect(approveBtn).toBeDisabled();

    fireEvent.change(screen.getByLabelText(/Written Reason/i), {
      target: { value: 'Exception verified with operations supervisor' },
    });
    expect(approveBtn).not.toBeDisabled();
  });

  it('integrates Ruleset Lifecycle drafts and Alias Dictionary ranking', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = typeof input === 'string' ? input : input instanceof URL ? input.toString() : input.url;
      if (url === '/api/state') {
        return jsonResponse({
          health: { status: 'ok', ready: true },
          service_available: true,
          startup: { active_ruleset: 'abcdef1234567890' },
          actor: null,
          demo_password_configured: true,
          demo_users: [],
        });
      }
      if (url === '/api/preview') {
        return jsonResponse({ mode: 'synthetic-preview', decisions_enabled: false, results: [] });
      }
      if (url === '/api/rules/drafts') {
        return jsonResponse({
          supported: true,
          evidence_missing_excluded: true,
          drafts: [
            {
              kind: 'zero_pad',
              target: 'settlement_routing',
              change: {},
              case_ids: ['REQ-1001'],
              rationale: 'Observed leading zero width 9',
              requires_human_approval: true,
            },
          ],
        });
      }
      if (url === '/api/aliases/suggest') {
        return jsonResponse({
          label: 'Settlement Rtg',
          status: 'suggested',
          reason: 'One field has a clear similarity lead.',
          recommended_field: 'settlement_routing',
          score_margin: 0.42,
          candidates: [{ field: 'settlement_routing', matched_label: 'settlement_routing', score: 0.78, shared_words: ['settlement'] }],
        });
      }
      return jsonResponse({});
    });

    render(<App />);
    await waitFor(() => expect(screen.getByText('Ruleset Lifecycle')).toBeInTheDocument());

    fireEvent.click(screen.getByText('Ruleset Lifecycle'));
    await waitFor(() => {
      expect(screen.getByText(/Safety Guard: EVIDENCE_MISSING Excluded/i)).toBeInTheDocument();
      expect(screen.getByText('Observed leading zero width 9')).toBeInTheDocument();
    });

    // Natural Language Policy -> JSON conversion
    const nlpInput = screen.getByLabelText('Natural Language Policy to JSON Converter');
    fireEvent.change(nlpInput, {
      target: { value: 'Require 2 checkers and make evidence optional for settlement_routing' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Convert to JSON' }));
    const editor = screen.getByLabelText('Ruleset definition') as HTMLTextAreaElement;
    const parsed = JSON.parse(editor.value);
    expect(parsed.schema_version).toBe('1');
    expect(parsed.policies.min_checkers).toBe('2');
    expect(parsed.fields.settlement_routing.evidence_required).toBe('false');

    fireEvent.click(screen.getByText('Alias Dictionary'));
    fireEvent.click(screen.getByRole('button', { name: 'Settlement Rtg' }));
    await waitFor(() => {
      expect(screen.getAllByText('settlement_routing').length).toBeGreaterThan(0);
    });
  });
});
