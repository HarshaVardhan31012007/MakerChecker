import type { ValidationResult } from '../types/api';

export interface ExceptionExplainRow {
  field: string;
  expected: string;
  actual: string;
  rule: string;
  result: string;
  code: string;
  reason: string;
  detail: string;
}

export function classifyScenario(r?: ValidationResult | null): string[] {
  if (!r) return ['Unknown'];
  if (r.verdict === 'PASS') return ['Clean Match'];
  const codes = new Set<string>();
  (r.case_findings || []).forEach((f) => codes.add(String(f.code || '').toUpperCase()));
  (r.fields || []).forEach((fl) =>
    (fl.findings || []).forEach((f) => codes.add(String(f.code || '').toUpperCase())),
  );
  const tags: string[] = [];
  for (const code of codes) {
    if (code.includes('MISMATCH') || code.includes('FORMAT')) tags.push('Field Mismatch');
    if (code.includes('MISSING') && !code.includes('EVIDENCE')) tags.push('Missing Field');
    if (code.includes('UNREQUESTED') || code.includes('UNAUTHORIZED')) tags.push('Unauthorized Change');
    if (code.includes('EVIDENCE')) tags.push('Missing Evidence');
  }
  if ((r.summary?.unrequested || 0) > 0) tags.push('Unauthorized Change');
  const unique = [...new Set(tags)];
  return unique.length ? unique : [r.verdict === 'INCOMPLETE' ? 'Incomplete Input' : 'Exception'];
}

export function buildExceptionRows(r?: ValidationResult | null): ExceptionExplainRow[] {
  if (!r) return [];
  const rows: ExceptionExplainRow[] = [];
  (r.fields || []).forEach((f) => {
    if (f.result === 'EXCEPTION' || (f.findings || []).length > 0) {
      const exp = f.expected || {};
      const act = f.actual || {};
      (f.findings || []).forEach((fn) => {
        rows.push({
          field: f.field,
          expected: exp.normalised ?? exp.raw ?? '— (not requested)',
          actual: act.normalised ?? act.raw ?? '— (absent)',
          rule: fn.rule || (f.checks_run || []).join(', ') || 'configured_rule',
          result: f.result || 'EXCEPTION',
          code: fn.code || 'EXCEPTION',
          reason: fn.reason || '',
          detail: fn.detail || '',
        });
      });
    }
  });
  (r.case_findings || []).forEach((fn) => {
    rows.push({
      field: fn.field || 'case-level',
      expected: fn.expected || '—',
      actual: fn.actual || '—',
      rule: fn.rule || 'case_rule',
      result: 'EXCEPTION',
      code: fn.code || 'EXCEPTION',
      reason: fn.reason || '',
      detail: fn.detail || '',
    });
  });
  return rows;
}
