"""Stage 9: the explanation every result carries (field result and case result contracts, AGENTS.md 9).

No result exists without its explanation: expected and actual (raw and normalised), the source rows,
the steps that ran, each finding's rule and reason, and the SIMULATED / INFERRED labels.
"""

from __future__ import annotations

from typing import Any

from mcv.core.registry import REASONS

CONTRACT_VERSION = 1


def finding(code: str, rule: str, messages: dict[str, str], *, side: str | None = None,
            detail: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"code": code, "rule": rule, "reason": messages.get(code, REASONS[code])}
    if side:
        out["side"] = side
    if detail:
        out["detail"] = detail
    return out


def side(raw: str, normalised: str | None, source: str, *, old_raw: str | None = None,
         old_normalised: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"raw": raw, "normalised": normalised, "source": source}
    if old_raw is not None:
        out["old"] = {"raw": old_raw, "normalised": old_normalised}
    return out


def field_result(name: str, *, checks_run: list[str], findings: list[dict[str, Any]],
                 expected: dict[str, Any] | None, actual: dict[str, Any] | None, steps: list[str],
                 labels: list[str], evidence: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "field": name,
        "result": "EXCEPTION" if findings else "PASS",      # PASS if and only if no findings
        "checks_run": checks_run,
        "findings": findings,
        "expected": expected,
        "actual": actual,
        "steps": steps,
        "labels": sorted(set(labels)),
        "evidence": evidence or [],
    }
