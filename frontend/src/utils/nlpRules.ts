export interface NlpConversionResult {
  json: string;
  applied: string[];
  warnings: string[];
}

function createBaselineRulesetObject(): Record<string, unknown> {
  return {
    schema_version: '1',
    ruleset_version: new Date().toISOString().slice(0, 10) + '.nlp',
    sources: {
      request: {
        file: 'source-request.md',
        format: 'markdown',
        layout: 'long',
        columns: {
          line_id: 'request_change_id',
          request_id: 'request_id',
          customer_id: 'customer_id',
          field: ['field_code', 'field_label'],
          action: 'change_action',
          old_value: 'current_value',
          new_value: 'requested_value',
          data_type: 'data_type',
          required: 'is_required',
          second_approval: 'secondary_approval_required',
          evidence_required: 'supporting_document_required',
          order: 'sequence_number',
        },
        ignore: ['section_name'],
      },
      change_log: {
        file: 'actual-changes-done.md',
        format: 'markdown',
        layout: 'long',
        columns: {
          event_id: 'audit_event_id',
          request_id: 'request_id',
          request_ref: 'Request_id',
          customer_id: 'company_id',
          field: 'updated column',
          action: 'action_type',
          old_value: 'old_value',
          new_value: 'new_value',
          at: 'event_timestamp',
        },
        ignore: ['report_process_date', 'location_code', 'company_name', 'screen_code'],
        actions: { CHANGE: 'UPDATE' },
      },
      request_header: {
        file: 'expected-results.md',
        format: 'markdown',
        layout: 'long',
        columns: {
          request_id: 'request_id',
          customer_id: 'customer_id',
          requestor: 'requestor_id',
          approver: 'approver_id',
        },
        ignore: ['requestor_name', 'request_status', 'scenario_key', 'scenario_title', 'scenario_description', 'approved_at'],
      },
      evidence: {
        file: 'evidence_register.csv',
        status: 'simulated',
        format: 'csv',
        layout: 'long',
        columns: {
          request_id: 'request_id',
          line_id: 'request_change_id',
          document_ref: 'document_ref',
          document_sha256: 'sha256',
        },
        ignore: [
          'expected_sha256',
          'document_type',
          'file_format',
          'extracted_value',
          'signature_verified',
          'document_status',
          'doc_customer_id',
          'uploaded_at',
          'expires_at',
          'hash_verified',
          'synthetic_flag',
        ],
      },
    },
    match_key: ['request_id', 'customer_id'],
    fields: {
      settlement_routing: {
        aliases: ['Settlement Rate', 'Setl Rt'],
        normalise: ['trim', 'digits_only', { zero_pad: '9' }],
        compare: 'exact',
        format: 'aba_routing',
        evidence_required: 'true',
      },
      delivery_method: {
        aliases: ['DELIVERY_METHOD', 'Delivery Method'],
        normalise: ['trim', { decode: 'delivery_codes' }],
        compare: 'exact',
      },
      ach_hold: {
        aliases: ['ACH_HOLD', 'ACH Hold'],
        normalise: ['trim', 'upper'],
        compare: 'exact',
      },
    },
    code_tables: {
      delivery_codes: {
        status: 'inferred',
        values: {
          '01': 'Mail',
          '03': 'Email',
        },
      },
    },
    policies: {
      old_value_must_match: 'true',
      min_checkers: '1',
    },
  };
}

/**
 * Deterministic natural-language policy parser that translates plain-English
 * validation instructions into a schema-valid JSON ruleset for Ruleset Lifecycle.
 */
export function convertNaturalLanguageToRulesetJson(promptText: string): NlpConversionResult {
  const doc = createBaselineRulesetObject();
  const fields = doc.fields as Record<string, Record<string, unknown>>;
  const policies = doc.policies as Record<string, unknown>;
  const codeTables = doc.code_tables as Record<string, { status: string; values: Record<string, string> }>;

  const applied: string[] = [];
  const warnings: string[] = [];
  const text = promptText.trim();

  if (!text) {
    return {
      json: JSON.stringify(doc, null, 2),
      applied: ['Generated baseline ruleset JSON'],
      warnings: [],
    };
  }

  const lower = text.toLowerCase();

  // 1. Checker count (min_checkers)
  const checkerMatch =
    lower.match(/(?:require|set|min(?:imum)?\s*checkers?(?:\s*to)?|need)?\s*(\d+)\s*checkers?/i) ||
    lower.match(/min_checkers\s*[:=]\s*(\d+)/i);
  if (checkerMatch) {
    const count = Math.max(1, Math.min(5, Number(checkerMatch[1])));
    policies.min_checkers = String(count);
    applied.push(`policies.min_checkers = ${count}`);
  } else if (/\bdual\s+checker\b|\btwo\s+checkers?\b/.test(lower)) {
    policies.min_checkers = '2';
    applied.push('policies.min_checkers = 2');
  } else if (/\bsingle\s+checker\b|\bone\s+checker\b/.test(lower)) {
    policies.min_checkers = '1';
    applied.push('policies.min_checkers = 1');
  }

  // 2. Old value matching policy
  if (/(?:ignore|skip|allow|disable)\s+old[\s_]value|old[\s_]value\s+(?:optional|not\s+required)/i.test(lower)) {
    policies.old_value_must_match = 'false';
    applied.push('policies.old_value_must_match = false');
  } else if (/old[\s_]value\s+(?:must\s+match|required)/i.test(lower)) {
    policies.old_value_must_match = 'true';
    applied.push('policies.old_value_must_match = true');
  }

  // 3. Evidence requirement (per-field or settlement_routing default)
  const knownFields = Object.keys(fields);
  const mentionedField = knownFields.find((f) => lower.includes(f));

  if (/evidence\s+(?:optional|not\s+required|false)|(?:disable|skip|no)\s+evidence/i.test(lower)) {
    const target = mentionedField || 'settlement_routing';
    fields[target].evidence_required = 'false';
    applied.push(`fields.${target}.evidence_required = false`);
  } else if (/(?:require|mandatory|enable)\s+evidence|evidence\s+(?:required|true)/i.test(lower)) {
    const target = mentionedField || 'settlement_routing';
    fields[target].evidence_required = 'true';
    applied.push(`fields.${target}.evidence_required = true`);
  }

  // 4. Add alias: add alias "X" to <field> OR add alias X to <field>
  const aliasRegex = /(?:add\s+alias|map)\s+(?:["']([^"']+)["']|([A-Za-z0-9 _-]{1,40}?))\s+(?:to|for)\s+([a-z_][a-z0-9_]*)/gi;
  let aliasMatch: RegExpExecArray | null;
  while ((aliasMatch = aliasRegex.exec(text)) !== null) {
    const label = (aliasMatch[1] || aliasMatch[2] || '').trim();
    const fieldName = aliasMatch[3].toLowerCase();
    if (!label) continue;
    if (!fields[fieldName]) {
      fields[fieldName] = { aliases: [fieldName], normalise: ['trim'], compare: 'exact' };
    }
    const list = Array.isArray(fields[fieldName].aliases) ? (fields[fieldName].aliases as string[]) : [];
    if (!list.includes(label)) list.push(label);
    fields[fieldName].aliases = list;
    applied.push(`Added alias "${label}" to fields.${fieldName}`);
  }

  // 5. Add delivery code: code 02 as Phone / decode "04" as "SMS"
  const codeRegex = /(?:code|decode)\s+["']?(\w{1,8})["']?\s+(?:as|to|means|=)\s+["']?([A-Za-z0-9 _-]{1,32})["']?/gi;
  let codeMatch: RegExpExecArray | null;
  while ((codeMatch = codeRegex.exec(text)) !== null) {
    const code = codeMatch[1].trim();
    const label = codeMatch[2].trim();
    codeTables.delivery_codes.values[code] = label;
    applied.push(`code_tables.delivery_codes["${code}"] = "${label}"`);
  }

  // 6. Zero padding: zero pad <N>
  const padMatch = lower.match(/zero[\s_-]?pad\s*(?:to)?\s*(\d+)/i);
  if (padMatch) {
    const padLen = Math.max(1, Math.min(20, Number(padMatch[1])));
    const target = mentionedField || 'settlement_routing';
    const norm = Array.isArray(fields[target].normalise) ? [...(fields[target].normalise as unknown[])] : ['trim'];
    const idx = norm.findIndex((x) => typeof x === 'object' && x !== null && 'zero_pad' in x);
    if (idx >= 0) norm[idx] = { zero_pad: String(padLen) };
    else norm.push({ zero_pad: String(padLen) });
    fields[target].normalise = norm;
    applied.push(`fields.${target}.normalise zero_pad = ${padLen}`);
  }

  // 7. Add custom field: add field <name>
  const addFieldRegex = /add\s+field\s+([a-z_][a-z0-9_]*)/gi;
  let fieldMatch: RegExpExecArray | null;
  while ((fieldMatch = addFieldRegex.exec(text)) !== null) {
    const fname = fieldMatch[1].toLowerCase();
    if (!fields[fname]) {
      fields[fname] = { aliases: [fname], normalise: ['trim'], compare: 'exact' };
      applied.push(`Added field rule fields.${fname}`);
    }
  }

  if (applied.length === 0) {
    warnings.push(
      'No specific rule keywords matched; generated baseline JSON. Try clauses like "require 2 checkers", "evidence optional for settlement_routing", or \'add alias "Routing No" to settlement_routing\'.',
    );
  }

  return {
    json: JSON.stringify(doc, null, 2),
    applied,
    warnings,
  };
}
