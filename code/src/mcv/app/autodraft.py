"""Turn supported validation findings into narrow candidates for independent review."""

from collections import Counter, defaultdict
from copy import deepcopy

from mcv.app.cases import unknown_audit_labels
from mcv.suggest import propose_alias_change, suggest_alias
from mcv.suggest.proposals import draft_proposals_from_results


AUTHOR = "system:validation-rules"


def candidates(raw, results):
    if not raw.get("fields"):
        return
    for draft in draft_proposals_from_results(results):
        field = draft.target.removeprefix("fields.").rsplit(".", 1)[0]
        spec = raw["fields"].get(field)
        if not spec:
            continue
        steps = spec.get("normalise", [])
        candidate = deepcopy(raw)
        if draft.kind == "zero_pad":
            if any(isinstance(step, dict) and ("zero_pad" in step or "left_pad" in step) for step in steps):
                continue
            candidate["fields"][field].setdefault("normalise", []).append(draft.change["add_step"])
        elif draft.kind == "code_table_entry":
            tables = [step["decode"] for step in steps if isinstance(step, dict) and "decode" in step]
            if len(tables) != 1:
                continue
            values = candidate.get("code_tables", {}).get(tables[0], {}).get("values", {})
            if draft.change["code"] in values or draft.change["meaning"] in values.values():
                continue
            values[draft.change["code"]] = draft.change["meaning"]
        else:
            continue
        yield candidate, {"kind": draft.kind, "field": field, "case_ids": list(draft.case_ids)}, None

    if "change_log" not in raw.get("sources", {}):
        return
    labels = defaultdict(set)
    for result in results:
        for label in unknown_audit_labels(result):
            labels[label].add(result["request_id"])
    for label, case_ids in sorted(labels.items()):
        try:
            field = suggest_alias(raw, label, "change_log")["recommended_field"]
        except ValueError:
            continue  # Unusable source labels cannot become aliases.
        if field:
            candidate, suggestion = propose_alias_change(raw, label=label, source="change_log", field=field)
            yield candidate, {"kind": "alias", "field": field, "case_ids": sorted(case_ids)}, suggestion


def _findings(items):
    return Counter((f["code"], f.get("side"), f.get("rule"))
                   for item in items for f in item.get("findings", []))


def improves_findings(diff):
    """Require a current improvement and preserve passing fields and controls on every snapshot."""
    improved = False
    for row in diff:
        if row["before"] == "PASS" and row["after"] != "PASS":
            return False
        if row["before_case_findings"] != row["after_case_findings"]:
            return False
        for field in row["fields"]:
            before, after = field["before"], field["after"]
            if sum(f.get("result") == "PASS" for f in before) > sum(f.get("result") == "PASS" for f in after):
                return False
            old, new = _findings(before), _findings(after)
            if new - old or any(code == "EVIDENCE_MISSING" for code, _, _ in old - new):
                return False
            if any(code == "UNKNOWN_VALUE" and side == "actual" for code, side, _ in old - new):
                if any(code == "UNKNOWN_VALUE" and side == "expected" for code, side, _ in new):
                    return False
            if old - new and "saved_snapshot" not in row:
                improved = True
    return improved
