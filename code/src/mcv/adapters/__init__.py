"""Input adapters for Markdown, CSV, TSV, JSON, and JSON Lines (Phase 1).

Primary hand-offs:
- ``load_inputs(data_dir, sources) -> Inputs`` (raises ``InputRejected``)
- ``load_header(data_dir, sources) -> list[HeaderRow]`` — ID columns only
"""

from mcv.adapters.columnar import read_avro, read_parquet, records_to_raw_table
from mcv.adapters.delimited import parse_delimited, read_delimited
from mcv.adapters.errors import InputRejected
from mcv.adapters.excel import ExcelReadResult, parse_excel_rows, read_excel
from mcv.adapters.fixed_width import parse_fixed_width, read_fixed_width
from mcv.adapters.json_reader import parse_json, parse_jsonl, read_json, read_jsonl
from mcv.adapters.layouts import demap_paired_table, demap_wide_table
from mcv.adapters.limits import DEFAULT_LIMITS, ReaderLimits
from mcv.adapters.mapper import (
    load_header,
    load_inputs,
    read_source_table,
    validate_table_against_source,
)
from mcv.adapters.markdown import parse_markdown_table, read_markdown_table
from mcv.adapters.models import (
    ChangeEvent,
    DocumentFile,
    EvidenceRow,
    HeaderRow,
    Inputs,
    RequestRow,
)
from mcv.adapters.text import RawTable, decode_strict_bytes, normalise_identifier
from mcv.adapters.xml_reader import parse_xml, read_xml

__all__ = [
    "ChangeEvent",
    "DEFAULT_LIMITS",
    "DocumentFile",
    "EvidenceRow",
    "ExcelReadResult",
    "HeaderRow",
    "InputRejected",
    "Inputs",
    "RawTable",
    "ReaderLimits",
    "RequestRow",
    "decode_strict_bytes",
    "demap_paired_table",
    "demap_wide_table",
    "load_header",
    "load_inputs",
    "normalise_identifier",
    "parse_delimited",
    "parse_excel_rows",
    "parse_fixed_width",
    "parse_json",
    "parse_jsonl",
    "parse_markdown_table",
    "parse_xml",
    "read_avro",
    "read_delimited",
    "read_excel",
    "read_fixed_width",
    "read_json",
    "read_jsonl",
    "read_markdown_table",
    "read_parquet",
    "read_source_table",
    "read_xml",
    "records_to_raw_table",
    "validate_table_against_source",
]
