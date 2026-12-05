"""Known-answer self-test (AGENTS.md 12.3 step 3).

Runs the engine on cases built here, under a ruleset built here: never the live ruleset, never
`expected-results.md`. If any answer differs, the app must run no checks and take no decisions.

    run() -> Report(ok, checks)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from mcv.core import blocks
from mcv.core.engine import validate
from mcv.core.model import ChangeEvent, EvidenceRow, Inputs, RequestRow, Step
from mcv.rules.schema import parse

# A built-in TEST ruleset: same shape as the baseline, its own names. Never edited at runtime.
TEST_RULESET = {
    "schema_version": "1",
    "ruleset_version": "selftest-1",
    "sources": {
        "request": {"file": "request.md", "format": "markdown", "columns": {
            "line_id": "line", "request_id": "req", "customer_id": "cust", "field": ["code", "label"],
            "action": "act", "old_value": "old", "new_value": "new", "evidence_required": "doc"}},
        "change_log": {"file": "log.md", "format": "markdown", "columns": {
            "event_id": "event", "request_id": "req", "customer_id": "cust", "field": "col", "action": "act",
            "old_value": "old", "new_value": "new", "at": "at"}},
        "request_header": {"file": "header.md", "format": "markdown", "columns": {
            "request_id": "req", "customer_id": "cust", "requestor": "by", "approver": "ok"}},
        "evidence": {"file": "evidence.csv", "format": "csv", "status": "simulated", "columns": {
            "request_id": "req", "line_id": "line", "document_ref": "ref", "document_sha256": "sha"}},
    },
    "match_key": ["request_id", "customer_id"],
    "fields": {
        "routing": {"aliases": ["RT"], "normalise": ["trim", "digits_only", {"zero_pad": "9"}],
                    "compare": "exact", "format": "aba_routing", "evidence_required": "true"},
        "colour": {"aliases": ["CLR"], "normalise": ["trim", {"decode": "colours"}], "compare": "exact"},
    },
    "code_tables": {"colours": {"status": "confirmed", "values": {"1": "Red", "2": "Blue"}}},
    "policies": {"old_value_must_match": "true", "min_checkers": "1"},
}


def _req(rid, line, code, old, new, evidence="0"):
    return RequestRow(line, rid, "C", code, code, "UPDATE", old, new, evidence_required=evidence, order=line)


def _ev(rid, eid, col, old, new):
    return ChangeEvent(eid, rid, "", "C", col, "UPDATE", old, new, f"2026-01-01T00:00:{int(eid):02d}Z")


_DOC = "b" * 64
CASES = Inputs(
    requests=(
        _req("K1", "1", "RT", "011000015", "121000248"), _req("K1", "2", "CLR", "Red", "Blue"),
        _req("K2", "3", "RT", "011000015", "121000248"),
        _req("K3", "4", "RT", "011000015", "121000248"),
        _req("K4", "5", "CLR", "Red", "Blue"),
        _req("K5", "6", "RT", "011000015", "121000248"),
    ),
    change_events=(
        _ev("K1", "1", "RT", "0011000015", "0121000248"), _ev("K1", "2", "CLR", "1", "2"),
        _ev("K2", "3", "RT", "011000015", "091000019"),
        _ev("K4", "4", "CLR", "1", "2"), _ev("K4", "5", "RT", "011000015", "121000248"),
        _ev("K5", "6", "RT", "011000015", "121000248"), _ev("K5", "7", "XX", "a", "b"),
    ),
    evidence=(EvidenceRow("K1", "1", "DOC-1", _DOC), EvidenceRow("K2", "3", "DOC-3", _DOC),
              EvidenceRow("K3", "4", "DOC-4", _DOC), EvidenceRow("K5", "6", "DOC-6", "z" * 64)),
)
# request -> (verdict, {field: [codes]})
ANSWERS = {
    "K1": ("PASS", {"routing": [], "colour": []}),
    "K2": ("EXCEPTION", {"routing": ["VALUE_MISMATCH"]}),
    "K3": ("EXCEPTION", {"routing": ["NOT_IMPLEMENTED"]}),
    "K4": ("EXCEPTION", {"colour": [], "routing": ["UNREQUESTED_CHANGE"]}),
    "K5": ("EXCEPTION", {"routing": ["EVIDENCE_MISSING"], "XX": ["UNKNOWN_FIELD"]}),
}


@dataclass(frozen=True)
class Report:
    ok: bool
    checks: tuple[tuple[str, bool, str], ...] = field(default_factory=tuple)

    @property
    def failed(self) -> list[str]:
        return [name for name, passed, _ in self.checks if not passed]


def run() -> Report:
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, test) -> None:
        try:
            passed, detail = test()
        except Exception as error:  # a crash is a failure, never a pass
            passed, detail = False, f"{type(error).__name__}"
        checks.append((name, passed is True, detail))

    check("zero_pad", lambda: _pair(blocks.normalise("0121000248", (Step("zero_pad", "9"),), {}), ("121000248", None)))
    check("zero_pad keeps significant digits",
          lambda: _pair(blocks.normalise("1121000248", (Step("zero_pad", "9"),), {}), (None, "INVALID_FORMAT")))
    check("aba_routing", lambda: _pair([blocks.format_ok(v, Step("aba_routing"))
                                        for v in ("011000015", "121000248", "091000019", "121000249")],
                                       [True, True, True, False]))
    check("digits_only refuses letters", lambda: _pair(blocks.normalise("1.21E+08", (Step("digits_only"),), {}),
                                                       (None, "INVALID_FORMAT")))
    results = []
    check("engine runs", lambda: (bool(results.extend(validate(CASES, parse(TEST_RULESET))) or results), "ran"))
    by_id = {r["request_id"]: r for r in results}
    for rid, (verdict, fields) in ANSWERS.items():
        check(f"known answer {rid}", lambda rid=rid, verdict=verdict, fields=fields: _case(by_id.get(rid), verdict, fields))
    return Report(ok=bool(checks) and all(passed for _, passed, _ in checks), checks=tuple(checks))


def _pair(got, want) -> tuple[bool, str]:
    return got == want, "" if got == want else f"got {got!r}"


def _case(result, verdict, fields) -> tuple[bool, str]:
    if result is None:
        return False, "missing"
    got = {f["field"]: sorted(x["code"] for x in f["findings"]) for f in result["fields"]}
    ok = result["verdict"] == verdict and got == fields
    return ok, "" if ok else f"{result['verdict']} {got}"
