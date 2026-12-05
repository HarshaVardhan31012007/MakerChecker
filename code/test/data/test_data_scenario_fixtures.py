"""Phase 1 tests verifying the 8 uncovered reason-code and scenario fixtures."""

from __future__ import annotations

import csv
from pathlib import Path

from mcv.adapters import load_header, load_inputs
from mcv.rules.loader import load_strict_file

REPO_ROOT = Path(__file__).resolve().parents[3]
SCENARIOS_DIR = REPO_ROOT / "code" / "test" / "fixtures" / "scenarios"
BASELINE_RULESET = REPO_ROOT / "code" / "config" / "ruleset.yaml"

# The 8 core reason codes not covered by the 5 baseline scenarios in docs/.
UNCOVERED_CORE_REASON_CODES = {
    "OLD_VALUE_MISMATCH",
    "INVALID_FORMAT",
    "MULTIPLE_CHANGES",
    "UNKNOWN_FIELD",
    "UNKNOWN_VALUE",
    "UNSUPPORTED_ACTION",
    "KEY_CONFLICT",
    "INPUT_REJECTED",
}


def test_scenario_fixtures_load_through_adapters_with_baseline_ruleset() -> None:
    ruleset = load_strict_file(BASELINE_RULESET)
    csv_sources = {
        key: {**spec, "format": "csv"}
        for key, spec in ruleset["sources"].items()
    }

    inputs = load_inputs(
        {
            "request": SCENARIOS_DIR / "source_request_extra.csv",
            "change_log": SCENARIOS_DIR / "change_log_extra.csv",
            "evidence": SCENARIOS_DIR / "evidence_register_extra.csv",
        },
        csv_sources,
    )
    headers = load_header(
        {"request_header": SCENARIOS_DIR / "request_header_extra.csv"},
        csv_sources,
    )

    assert len(inputs.requests) == 30
    assert len(inputs.change_events) == 29
    assert len(inputs.evidence) == 22
    assert len(headers) == 30

    # Verify specific raw values required by the 8 uncovered reason-code scenarios.
    req_by_id = {r.request_id: r for r in inputs.requests}
    events_by_req: dict[str, list] = {}
    for ev in inputs.change_events:
        events_by_req.setdefault(ev.request_id, []).append(ev)

    # REQ-2001: OLD_VALUE_MISMATCH
    assert req_by_id["REQ-2001"].old_value == "011000015"
    assert events_by_req["REQ-2001"][0].old_value == "099999999"

    # REQ-2002 / REQ-2003: INVALID_FORMAT (bad ABA checksum & Excel scientific notation)
    assert req_by_id["REQ-2002"].new_value == "121000249"
    assert req_by_id["REQ-2003"].new_value == "1.21E+08"

    # REQ-2004: MULTIPLE_CHANGES (two events for ACH_HOLD)
    assert len(events_by_req["REQ-2004"]) == 2

    # REQ-2005: UNKNOWN_FIELD
    assert events_by_req["REQ-2005"][0].field == "Sett_Rtg_Code"

    # REQ-2006: UNKNOWN_VALUE (code 99 not in delivery_codes)
    assert events_by_req["REQ-2006"][0].new_value == "99"

    # REQ-2007: UNSUPPORTED_ACTION (ARCHIVE preserved verbatim)
    assert req_by_id["REQ-2007"].action == "ARCHIVE"

    # REQ-2008 / REQ-2009: KEY_CONFLICT (wrong customer & mismatched Request_id)
    assert events_by_req["REQ-2008"][0].customer_id != req_by_id["REQ-2008"].customer_id
    assert events_by_req["REQ-2009"][0].request_id == "REQ-2009"
    assert events_by_req["REQ-2009"][0].request_ref == "Request-9999"

    # REQ-2019: SoD violation in header (requestor == approver)
    header_by_id = {h.request_id: h for h in headers}
    assert header_by_id["REQ-2019"].requestor == header_by_id["REQ-2019"].approver == "NAC219"


def test_expected_results_extra_covers_all_8_uncovered_reason_codes_and_is_synthetic() -> None:
    with (SCENARIOS_DIR / "expected_results_extra.csv").open(
        "r", encoding="utf-8", newline=""
    ) as fh:
        rows = list(csv.DictReader(fh))

    assert len(rows) == 30
    found_codes: set[str] = set()
    for row in rows:
        assert row["synthetic_flag"] == "Y"
        for code in row["reason_codes"].split("|"):
            found_codes.add(code.strip())

    missing = UNCOVERED_CORE_REASON_CODES - found_codes
    assert not missing, f"Missing uncovered reason codes in fixtures: {missing}"
