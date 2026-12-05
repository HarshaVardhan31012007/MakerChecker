"""Adapter data models wired to mcv.core.model when available.

When Core's ``mcv.core.model`` module is present, its canonical dataclasses are
re-exported directly so adapters return exact Core types. Until Core merges
``model.py`` into ``main``, identical frozen dataclasses are provided as a
compatible fallback.
"""

from __future__ import annotations

from dataclasses import dataclass

try:  # pragma: no cover - wired automatically once Core merges mcv.core.model
    from mcv.core.model import (  # type: ignore[import-not-found]
        ChangeEvent,
        DocumentFile,
        EvidenceRow,
        HeaderRow,
        Inputs,
        RequestRow,
    )
except ImportError:

    @dataclass(frozen=True)
    class RequestRow:
        """One requested field change from the source request feed."""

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
        """One system-implemented change event from the audit/change log."""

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
        """One supporting evidence entry from the SIMULATED evidence register."""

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
        """App-layer request header containing ID columns only (for SoD checks)."""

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
        """All parsed inputs passed into the pure validation core."""

        requests: tuple[RequestRow, ...]
        change_events: tuple[ChangeEvent, ...]
        evidence: tuple[EvidenceRow, ...]
        input_fingerprint: str = ""
        documents: tuple[DocumentFile, ...] = ()


__all__ = [
    "ChangeEvent",
    "DocumentFile",
    "EvidenceRow",
    "HeaderRow",
    "Inputs",
    "RequestRow",
]
