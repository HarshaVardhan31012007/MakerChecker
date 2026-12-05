"""Standard records (AGENTS.md 8.4) and the typed ruleset the engine runs on.

The input records keep the adapters' field names and defaults exactly: `mcv.adapters.models`
re-exports these classes when this module exists. Add fields only as optional, never rename.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class RequestRow:
    """One requested field change from the approved request."""

    line_id: str
    request_id: str
    customer_id: str
    field_code: str
    field_label: str
    action: str
    old_value: str
    new_value: str
    data_type: str = ""
    required: str = ""
    second_approval: str = ""
    evidence_required: str = ""
    order: str = ""
    source_file: str = ""
    source_row: int = 0


@dataclass(frozen=True)
class ChangeEvent:
    """One change the system made, from the change log."""

    event_id: str
    request_id: str
    request_ref: str
    customer_id: str
    field: str
    action: str
    old_value: str
    new_value: str
    at: str
    source_file: str = ""
    source_row: int = 0


@dataclass(frozen=True)
class EvidenceRow:
    """One entry in the SIMULATED evidence register."""

    request_id: str
    line_id: str
    document_ref: str
    document_sha256: str
    source_file: str = ""
    source_row: int = 0
    file_format: str = ""
    extracted_value: str = ""
    doc_customer_id: str = ""
    expires_at: str = ""
    signature_verified: str = ""
    document_status: str = ""
    document_type: str = ""
    uploaded_at: str = ""


@dataclass(frozen=True)
class HeaderRow:
    """Request header, ID columns only. Application layer only (separation of duty)."""

    request_id: str
    customer_id: str
    requestor: str
    approver: str
    source_file: str = ""
    source_row: int = 0


@dataclass(frozen=True)
class DocumentFile:
    """The fingerprint of a document file as actually read (hex SHA-256 of its bytes)."""

    document_ref: str
    sha256: str


@dataclass(frozen=True)
class Inputs:
    """Everything the engine validates. Parsed completely before the engine runs."""

    requests: tuple[RequestRow, ...]
    change_events: tuple[ChangeEvent, ...]
    evidence: tuple[EvidenceRow, ...]
    input_fingerprint: str = ""
    # Optional: fingerprints of the evidence documents actually read. None means the files were not
    # checked (the register is trusted and labelled UNVERIFIED). A tuple, even an empty one, means
    # they were: a register entry whose document is absent or differs is EVIDENCE_MISSING.
    documents: tuple[DocumentFile, ...] | None = None


# --- ruleset ---------------------------------------------------------------------------------

@dataclass(frozen=True)
class Step:
    """One normalising step: `name` from the fixed vocabulary, `arg` its text argument or ""."""

    name: str
    arg: str = ""

    def label(self) -> str:
        return f"{self.name} {self.arg}" if self.arg else self.name


@dataclass(frozen=True)
class FieldRule:
    name: str
    aliases: tuple[str, ...]
    normalise: tuple[Step, ...]
    compare: Step
    format: Step | None = None
    evidence_required: bool = False
    source_aliases: tuple[tuple[str, tuple[str, ...]], ...] = ()


@dataclass(frozen=True)
class CodeTable:
    name: str
    status: str                       # "confirmed" or "inferred"
    values: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Policies:
    old_value_must_match: bool = True
    min_checkers: int = 1


@dataclass(frozen=True)
class Ruleset:
    """A schema-checked ruleset. `document` is the raw validated document the fingerprint covers."""

    schema_version: int
    ruleset_version: str
    sources: dict[str, Any]
    match_key: tuple[str, ...]
    fields: tuple[FieldRule, ...]
    code_tables: tuple[CodeTable, ...] = ()
    policies: Policies = field(default_factory=Policies)
    messages: tuple[tuple[str, str], ...] = ()
    document: dict[str, Any] = field(default_factory=dict, repr=False, compare=False)
