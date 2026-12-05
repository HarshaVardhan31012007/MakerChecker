"""Review uploaded CSVs against the published rules and one narrowly scoped edit at a time."""

from base64 import b64decode
from collections import Counter
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from mcv.app.batches import reconcile
from mcv.app.intake import capture_directory, snapshot_path
from mcv.rules.lifecycle import active_ruleset, proposal_state
from mcv.rules.schema import parse
from mcv.store import digest
from mcv.suggest import suggest_alias

AUTHOR = "system:batch-replay"
MIN_CASES = 3
POLICY_VERSION = 3


def scope(service, ledger, active):
    batches = ledger.events("batch_submitted")
    evidence = {}
    directory = service.evidence_dir or service.input_dir
    if batches and directory and Path(directory).is_dir():
        capture_directory(directory, evidence, 0)
    key = digest([POLICY_VERSION, service.ports.engine_hash, active["hash"],
                  [entry["record_id"] for entry in batches], digest(evidence)])
    return key, batches, evidence


def patterns(raw, cases, rankings):
    """Only infer a field alias or a width already prescribed by an approved format."""
    unknown = {}
    widths = set()
    for case in cases:
        if case["verdict"] != "EXCEPTION":
            continue
        missing = {f["field"] for f in case["fields"] if f["status"] == "Missing result"}
        for f in case["fields"]:
            if f["status"] == "Unrequested result" and f["field"] not in raw["fields"]:
                unknown.setdefault(f["field"], set()).update(missing)
            spec = raw["fields"].get(f["field"], {})
            fmt = spec.get("format")
            width = 9 if fmt == "aba_routing" else fmt.get("length") if isinstance(fmt, dict) else None
            if width and spec.get("compare") == "exact" and f["status"] in {"Invalid value", "Value differs"}:
                if not any(isinstance(s, dict) for s in spec["normalise"]) and padding_pair(f, int(width)):
                    widths.add((f["field"], int(width)))
    for label in sorted(unknown):
        if len(label) > 128 or not label.isprintable():
            continue
        ranking = suggest_alias(raw, label, "change_log")
        # The ranker folds case, whereas the CSV reconciler uses the exact dictionary spelling.
        target = (ranking["mapped_fields"][0] if ranking["status"] == "already_mapped"
                  else ranking["recommended_field"])
        candidates = ranking["candidates"]
        if ranking["status"] == "already_mapped":
            candidates = [{"field": target, "score": 1.0, "matched_label": label}]
        reason = ranking["reason"]
        if target and target not in unknown[label]:
            reason = "The suggested field was not missing from the expected side of the same case."
            target = None
        if target and raw["fields"][target]["compare"] != "exact":
            reason = "Automatic alias replay requires an exact comparison rule."
            target = None
        decision = {"label": label, "model": ranking["model"], "candidates": candidates,
                    "selected_field": target, "reason": reason}
        rankings.append(decision)
        if target:
            candidate = deepcopy(raw)
            candidate["fields"][target].setdefault("source_aliases", {}).setdefault("change_log", []).append(label)
            yield {"kind": "Field alias", "field": target, "label": label, "ranking": decision}, candidate
    for field, width in sorted(widths):
        candidate = deepcopy(raw)
        candidate["fields"][field]["normalise"].append({"zero_pad": str(width)})
        yield {"kind": "Leading zeros", "field": field, "width": width}, candidate


def padding_pair(f, width):
    if len(f["expected"]) != 1 or len(f["actual"]) != 1:
        return False
    a, b = f["expected"][0]["value"], f["actual"][0]["value"]
    return (a.isascii() and a.isdigit() and b.isascii() and b.isdigit()
            and len(a) == width and len(b) < width and b.zfill(width) == a)


def audit_case(edit, before, after):
    old = {f["field"]: f for f in before["fields"]}
    new = {f["field"]: f for f in after["fields"]}
    field = edit["field"]
    target = old.get(field)
    result = new.get(field)
    alias = edit.get("label")
    # Compare verdicts, values and evidence; rule descriptions can change even on a clean row.
    def facts(f):
        return (f["expected"], f["actual"], f["status"], f.get("evidence", []), f["verdict"]) if f else None

    changed = {k for k in old.keys() | new.keys() if facts(old.get(k)) != facts(new.get(k))}
    if alias:
        extra = old.get(alias)
        relevant = bool(extra and extra["actual"] and before["verdict"] == "EXCEPTION")
        # Both rows must belong to this case, with one original request and one actual event.
        paired = (target and target["status"] == "Missing result" and extra
                  and extra["status"] == "Unrequested result" and len(extra["actual"]) == 1
                  and len(target["expected"]) == 1 and result and alias not in new
                  and result["actual"] == extra["actual"] and result["expected"] == target["expected"]
                  and result.get("evidence", []) == target.get("evidence", []))
        safe = not changed or (paired and changed <= {alias, field})
        proof = paired and result["verdict"] == "PASS"
    else:
        relevant = bool(target and target["status"] in {"Value differs", "Invalid value"})
        proof = (target and result and padding_pair(target, edit["width"])
                 and result["verdict"] == "PASS" and result.get("evidence", []) == target.get("evidence", []))
        safe = not changed or (proof and changed == {field})
    regression = not safe or (before["verdict"] == "PASS" and after["verdict"] != "PASS")
    resolved = bool(relevant and proof and after["verdict"] == "PASS" and not regression)
    return relevant, resolved, bool(regression)


def evaluate(baselines, raw, edit, directory):
    candidate = parse(raw)
    outcomes = {}
    regressions = 0
    findings = []
    for batch, before in baselines:
        after = reconcile(batch["body"]["files"], candidate, directory)
        by_key = {(c["request_id"], c["customer_id"]): c for c in after}
        if set(by_key) != {(c["request_id"], c["customer_id"]) for c in before}:
            raise ValueError("Replay changed the set of cases.")
        for old in before:
            key = old["request_id"], old["customer_id"]
            new = by_key[key]
            relevant, resolved, regressed = audit_case(edit, old, new)
            if relevant:
                outcomes[key] = outcomes.get(key, True) and resolved
            regressions += regressed
            if relevant or regressed:
                def field_results(case):
                    return [{"field": f["field"], "status": f["status"], "rule": f["rule_applied"],
                             "evidence": [e["reason"] for e in f.get("evidence", []) if e["verdict"] == "EXCEPTION"]}
                            for f in case["fields"] if f["field"] in {edit.get("label"), edit["field"]} or f["verdict"] == "EXCEPTION"]
                findings.append({"batch_id": batch["record_id"], "request_id": key[0], "customer_id": key[1],
                                 "before": old["verdict"], "after": new["verdict"],
                                 "original_fields": field_results(old), "replayed_fields": field_results(new),
                                 "finding": "Regression" if regressed else "Resolved" if resolved else "Still an exception"})
    resolved, total = sum(outcomes.values()), len(outcomes)
    qualifies = total >= MIN_CASES and resolved * 10 > 9 * total and not regressions
    return {**edit, "resolved": resolved, "relevant": total, "regressions": regressions,
            "qualifies": qualifies, "findings": findings}


def refresh(service):
    with service.store.transaction() as ledger:
        active = active_ruleset(ledger)
        if not active:
            return
        key, batches, evidence = scope(service, ledger, active)
        old = ledger.events("batch_replay_report")
        if old and old[-1]["body"]["scope"] == key:
            return

    # Work on a fixed snapshot without holding the audit database write lock.
    evaluated = []
    with TemporaryDirectory(prefix="mcv-batch-replay-") as temp:
        directory = Path(temp)
        for name, content in evidence.items():
            target = directory / snapshot_path(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b64decode(content, validate=True))
        rules = parse(active["raw"]) if batches else None
        baselines = [(b, reconcile(b["body"]["files"], rules, directory)) for b in batches]
        cases = [case for _, rows in baselines for case in rows]
        reasons = Counter()
        for case in cases:
            for f in case["fields"]:
                if f["verdict"] == "EXCEPTION":
                    reasons.update([f["status"]] if f["status"] != "Match" else [])
                    if any(e["verdict"] == "EXCEPTION" for e in f.get("evidence", [])):
                        reasons["Missing or invalid evidence"] += 1
        report = {"scope": key, "base_hash": active["hash"], "batches": len(batches), "cases": len(cases),
                  "exceptions": sum(c["verdict"] == "EXCEPTION" for c in cases),
                  "reasons": dict(reasons), "rankings": [], "candidates": [], "minimum_cases": MIN_CASES}
        for edit, raw in patterns(active["raw"], cases, report["rankings"]):
            result = evaluate(baselines, raw, edit, directory)
            parsed = service.ports.parse(raw)
            evaluated.append((raw, parsed, service.ports.ruleset_hash(parsed), result))

    with service.store.transaction(write=True) as ledger:
        current = active_ruleset(ledger)
        old = ledger.events("batch_replay_report")
        if (old and old[-1]["body"]["scope"] == key) or scope(service, ledger, current)[0] != key:
            return
        proposals = ledger.events("rule_proposed")
        rejected = set()
        for p in proposals:
            body = p["body"]
            if not (body.get("batch_replay") or body.get("generation")):
                continue
            state = proposal_state(ledger, p["record_id"])[1]
            if state == "pending":
                ledger.append("rule_superseded", AUTHOR, {"proposal_id": p["record_id"], "scope": key})
            if state == "rule_rejected" and body["base_hash"] == active["hash"]:
                rejected.add(body["hash"])
        for raw, parsed, rule_hash, result in evaluated:
            if rule_hash in rejected:
                result["status"] = "Previously rejected"
            elif result["qualifies"]:
                result["status"] = "Sent to Admin"
                body = service._proposal_body(active, parsed, rule_hash, raw, {}, [], automated=True)
                body["batch_replay"] = {**result, "scope": key, "batches": len(batches), "cases": len(cases)}
                result["proposal_id"] = ledger.append("rule_proposed", AUTHOR, body)
            else:
                result["status"] = "Withheld"
            report["candidates"].append(result)
        ledger.append("batch_replay_report", AUTHOR, report)


def latest(service):
    with service.store.transaction() as ledger:
        reports = ledger.events("batch_replay_report")
        report = reports[-1]["body"] if reports else {"batches": 0, "cases": 0, "exceptions": 0,
                                                      "reasons": {}, "candidates": [], "minimum_cases": MIN_CASES}
        history = []
        for p in reversed(ledger.events("rule_proposed")):
            replay = p["body"].get("batch_replay")
            if replay:
                history.append({"field": replay["field"], "kind": replay["kind"], "at": p["at"],
                                "status": proposal_state(ledger, p["record_id"])[1],
                                "resolved": replay["resolved"], "relevant": replay["relevant"]})
            if len(history) == 20:
                break
        active = active_ruleset(ledger)
        return {**report, "history": history,
                "pending": not reports or len(ledger.events("batch_submitted")) != report["batches"]
                           or bool(active and active["hash"] != report.get("base_hash")),
                "at": reports[-1]["at"] if reports else None}

