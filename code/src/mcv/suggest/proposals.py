"""Offline rule-change proposal generators (Phase 2, Architecture v2 p. 22).

Drafts narrow, human-reviewed loosening proposals from observed exceptions:
- Repeated leading-zero mismatches -> ``zero_pad`` proposal with observed width.
- Repeated unknown code with consistent expected meaning -> code-table entry proposal.
- Unmapped source column -> ranked ``sources`` column mapping proposal.
- Missing evidence (``EVIDENCE_MISSING``) -> NEVER drafts a proposal.

Every proposal produced here is a loosening change and requires human Admin
approval after Rule Replay; nothing is ever published automatically.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RuleProposalDraft:
    """A narrow, inspectable ruleset change proposal for human review."""

    kind: str  # "zero_pad" | "code_table_entry" | "source_column_mapping"
    target: str
    change: dict[str, Any]
    case_ids: tuple[str, ...]
    rationale: str
    requires_human_approval: bool = True


def _strip_leading_zeros(val: str) -> str:
    return val.lstrip("0") or "0"


def draft_zero_pad_proposals(
    case_results: Iterable[Mapping[str, Any]],
    *,
    min_cases: int = 1,
) -> list[RuleProposalDraft]:
    """Detect fields whose VALUE_MISMATCH findings differ only by leading zeros."""
    hits: dict[str, list[tuple[str, int]]] = defaultdict(list)

    for case in case_results:
        rid = str(case.get("request_id", ""))
        for fld in case.get("fields", ()):
            field_name = str(fld.get("field", ""))
            findings = fld.get("findings", ())
            codes = {f.get("code") for f in findings}
            if "VALUE_MISMATCH" not in codes:
                continue
            exp_raw = str((fld.get("expected") or {}).get("raw", "")).strip()
            act_raw = str((fld.get("actual") or {}).get("raw", "")).strip()
            if not (exp_raw.isascii() and exp_raw.isdigit() and act_raw.isascii() and act_raw.isdigit()):
                continue
            if exp_raw != act_raw and _strip_leading_zeros(exp_raw) == _strip_leading_zeros(act_raw):
                # Prefer the expected (approved) width.
                hits[field_name].append((rid, len(exp_raw)))

    proposals: list[RuleProposalDraft] = []
    for field_name in sorted(hits):
        entries = hits[field_name]
        unique_cases = tuple(sorted({rid for rid, _ in entries}))
        if len(unique_cases) < min_cases:
            continue
        widths = {width for _, width in entries}
        if len(widths) != 1:
            continue
        top_width = widths.pop()
        proposals.append(
            RuleProposalDraft(
                kind="zero_pad",
                target=f"fields.{field_name}.normalise",
                change={"add_step": {"zero_pad": str(top_width)}},
                case_ids=unique_cases,
                rationale=(
                    f"{len(unique_cases)} case(s) differed only by leading zeros on "
                    f"{field_name!r}; observed approved width is {top_width}."
                ),
            )
        )
    return proposals


def draft_code_table_proposals(
    case_results: Iterable[Mapping[str, Any]],
    *,
    min_cases: int = 1,
) -> list[RuleProposalDraft]:
    """Draft code-table additions when an UNKNOWN_VALUE maps consistently to one label."""
    # (field_name, unknown_code) -> list of (request_id, expected_label)
    observations: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)

    for case in case_results:
        rid = str(case.get("request_id", ""))
        for fld in case.get("fields", ()):
            field_name = str(fld.get("field", ""))
            findings = fld.get("findings", ())
            if not any(f.get("code") == "UNKNOWN_VALUE" and f.get("side", "actual") == "actual"
                       for f in findings):
                continue
            expected = fld.get("expected") or {}
            exp_val = str(expected.get("normalised") or expected.get("raw") or "").strip()
            act_val = str((fld.get("actual") or {}).get("raw", "")).strip()
            if exp_val and act_val and exp_val != act_val:
                observations[(field_name, act_val)].append((rid, exp_val))

    proposals: list[RuleProposalDraft] = []
    for (field_name, unknown_code) in sorted(observations):
        entries = observations[(field_name, unknown_code)]
        meanings = {label for _, label in entries}
        unique_cases = tuple(sorted({rid for rid, _ in entries}))
        # Only propose if every observed case agrees on a single meaning.
        if len(meanings) != 1 or len(unique_cases) < min_cases:
            continue
        meaning = next(iter(meanings))
        proposals.append(
            RuleProposalDraft(
                kind="code_table_entry",
                target=f"fields.{field_name}.code_table",
                change={"code": unknown_code, "meaning": meaning},
                case_ids=unique_cases,
                rationale=(
                    f"Code {unknown_code!r} appeared in {len(unique_cases)} case(s) "
                    f"with consistent expected meaning {meaning!r}."
                ),
            )
        )
    return proposals


def _token_jaccard(a: str, b: str) -> float:
    ta = {tok for tok in a.lower().replace("-", "_").replace(" ", "_").split("_") if tok}
    tb = {tok for tok in b.lower().replace("-", "_").replace(" ", "_").split("_") if tok}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def draft_column_mapping_proposal(
    unmapped_column: str,
    standard_names: Sequence[str],
    *,
    source_key: str,
    min_score: float = 0.25,
) -> RuleProposalDraft | None:
    """Draft a ``sources.<source_key>.columns`` mapping proposal for an unmapped header."""
    scored = sorted(
        ((_token_jaccard(unmapped_column, std), std) for std in standard_names),
        key=lambda item: (-item[0], item[1]),
    )
    if not scored or scored[0][0] < min_score:
        return None
    top_score, best_std = scored[0]
    if len(scored) > 1 and (top_score - scored[1][0]) < 0.10:
        return None
    return RuleProposalDraft(
        kind="source_column_mapping",
        target=f"sources.{source_key}.columns.{best_std}",
        change={"source_column": unmapped_column, "standard_name": best_std},
        case_ids=(),
        rationale=(
            f"Unmapped header {unmapped_column!r} matches standard column "
            f"{best_std!r} (score={top_score:.2f})."
        ),
    )


def draft_proposals_from_results(
    case_results: Iterable[Mapping[str, Any]],
    *,
    min_cases: int = 1,
) -> list[RuleProposalDraft]:
    """Collect all safe-to-draft proposals from validation results.

    Guarantee: ``EVIDENCE_MISSING`` findings NEVER produce any proposal.
    """
    materialised = list(case_results)
    proposals: list[RuleProposalDraft] = []
    proposals.extend(draft_zero_pad_proposals(materialised, min_cases=min_cases))
    proposals.extend(draft_code_table_proposals(materialised, min_cases=min_cases))
    return proposals
