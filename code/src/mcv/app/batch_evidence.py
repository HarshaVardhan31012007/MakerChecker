"""Evaluate batch evidence with the same register and document checks as the case engine."""

from collections import defaultdict
from copy import copy
from pathlib import Path

from mcv.adapters.errors import InputRejected
from mcv.adapters.mapper import load_evidence_register
from mcv.core.blocks import name_key
from mcv.core.engine import _Context, _SAFE_REF, _SHA256, _document_problem, _evidence_for
from mcv.core.model import Inputs


class BatchEvidence:
    def __init__(self, ruleset, directory):
        self.index = defaultdict(list)
        spec = ruleset.sources.get("evidence")
        self.source = "Simulated evidence register" if spec and spec.get("status") == "simulated" else "Evidence register"
        self.available = bool(spec and directory)
        rows, documents = (), ()
        if self.available:
            try:
                rows, documents = load_evidence_register(directory, spec)
                # The assigned Maker examples have their own simulated evidence, alongside
                # the configured demo register. Replay reads these same files from its snapshot.
                extra = "maker-form-evidence.csv"
                if (spec.get("status") == "simulated" and spec.get("file") == "evidence_register.csv"
                        and not spec.get("path") and (Path(directory) / extra).is_file()):
                    form_rows, form_documents = load_evidence_register(directory, {**spec, "file": extra})
                    rows += form_rows
                    documents += form_documents
            except (InputRejected, OSError):
                self.available = False
        for row in rows:
            self.index[name_key(row.request_id), name_key(row.line_id)].append(row)
        self.context = _Context(ruleset, Inputs((), (), rows, "", documents))
        self.metadata_checks = {}
        for column in ("file_format", "extracted_value", "doc_customer_id", "signature_verified",
                       "document_status", "document_type", "expires_at", "uploaded_at"):
            if column in self.context.evidence_columns:
                check = copy(self.context)
                check.evidence_columns = {column}
                self.metadata_checks[column] = check

    def _file_problems(self, item):
        ref = item.document_ref.strip()
        sha = item.document_sha256.strip().lower()
        valid_ref = _SAFE_REF.fullmatch(ref) and all(part not in (".", "..") for part in ref.split("/"))
        if not valid_ref:
            yield f"Document reference {ref!r} is not a plain document ID."
        valid_sha = _SHA256.fullmatch(sha)
        if not valid_sha:
            yield f"{ref}: register fingerprint is not a SHA-256."
        if valid_ref and ref not in self.context.documents:
            yield f"{ref}: document file not found."
        elif valid_ref and valid_sha and sha not in self.context.documents[ref]:
            yield f"{ref}: document altered (fingerprint differs from the register)."

    def check(self, request, rule, event_time, unique_line):
        entries = self.index.get((request.request_id, request.line_id), ())
        if not self.available:
            return [], ["The configured evidence register is unavailable."]
        if not request.line_id or not unique_line:
            return [], ["A unique request change ID is required to link the document to this field."]
        eligible = [item for item in entries if not item.doc_customer_id or
                    name_key(item.doc_customer_id) == request.customer_id]
        if entries and not eligible:
            return [], [f"The registered document on evidence row {item.source_row} belongs to a different customer."
                        for item in entries]
        listed, _, failed = _evidence_for([request], eligible, self.context, rule, event_time)
        if any(item["status"] == "valid" for item in listed) and "unsupported_document_format" not in failed:
            return listed, []
        # Core decides whether the evidence requirement passed. For a failed requirement,
        # evaluate independent metadata and file-integrity checks to explain each failure.
        problems = []
        for item in eligible:
            problems.extend(self._file_problems(item))
            for column, check in self.metadata_checks.items():
                if column == "document_type" and item.file_format == "XLSX" and "file_format" in self.metadata_checks:
                    # Core allows a settlement instruction sheet for this format.
                    check = copy(check)
                    check.evidence_columns = {"file_format", "document_type"}
                problem = _document_problem(item, request, check, rule, event_time)
                if problem:
                    problems.append(f"{item.document_ref} ({column}): {problem.replace('_', ' ')}")
        return listed, problems or [f"No document is registered for request change {request.line_id}."]
