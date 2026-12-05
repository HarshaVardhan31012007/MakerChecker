"""Tests for real-world banking input readers: XML, fixed-width, Parquet, Avro."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcv.adapters import (
    InputRejected,
    ReaderLimits,
    parse_fixed_width,
    parse_xml,
    read_avro,
    read_fixed_width,
    read_parquet,
    read_source_table,
    read_xml,
    records_to_raw_table,
)


# ---------------------------------------------------------------------------
# XML (ISO 20022 / legacy banking XML)
# ---------------------------------------------------------------------------


def test_xml_flat_and_iso20022_dotted_path_with_namespace(tmp_path: Path) -> None:
    xml_path = tmp_path / "requests.xml"
    xml_path.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:acmt.001">
  <Record>
    <RequestId>REQ-3001</RequestId>
    <Customer><Id>CUST-9301</Id></Customer>
    <Routing>011000015</Routing>
  </Record>
</Document>
""",
        encoding="utf-8",
    )

    # Without dotted path mapping, nested <Customer><Id> is refused.
    with pytest.raises(InputRejected) as nested_exc:
        read_xml(xml_path)
    assert nested_exc.value.reason == "nested_object_forbidden"

    # With dotted path mapping via read_source_table, namespace is stripped & mapped cleanly.
    spec = {
        "format": "xml",
        "record_tag": "Record",
        "columns": {
            "request_id": "RequestId",
            "customer_id": "Customer.Id",
            "value": "Routing",
        },
        "ignore": [],
    }
    table, _ = read_source_table(xml_path, spec, source_key="request")
    assert table.headers == ("RequestId", "Customer.Id", "Routing")
    assert table.rows[0]["RequestId"] == "REQ-3001"
    assert table.rows[0]["Customer.Id"] == "CUST-9301"
    assert table.rows[0]["Routing"] == "011000015"


def test_xml_blocks_xxe_doctype_and_entity_attacks() -> None:
    xxe = """<?xml version="1.0"?>
<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>
<Records><Record><Id>&xxe;</Id></Record></Records>
"""
    with pytest.raises(InputRejected) as exc_info:
        parse_xml(xxe, source_name="xxe.xml")
    assert exc_info.value.reason == "xml_dtd_forbidden"


def test_xml_rejects_duplicate_sibling_tags_and_empty_root() -> None:
    dup = "<Records><Record><Id>1</Id><Id>2</Id></Record></Records>"
    with pytest.raises(InputRejected) as dup_exc:
        parse_xml(dup, source_name="dup.xml")
    assert dup_exc.value.reason == "duplicate_key"

    with pytest.raises(InputRejected) as empty_exc:
        parse_xml("<Records></Records>", source_name="empty.xml")
    assert empty_exc.value.reason == "empty_table"


# ---------------------------------------------------------------------------
# Fixed-width mainframe flat files (.dat / .fwf / .txt)
# ---------------------------------------------------------------------------


def test_fixed_width_reads_mainframe_records_and_preserves_leading_zeros(
    tmp_path: Path,
) -> None:
    fwf_path = tmp_path / "mainframe.dat"
    # Widths: request_id=10, customer_id=10, routing=10 (total=30 chars per line)
    fwf_path.write_text(
        "REQ-ID    CUST-ID   ROUTING   \n"
        "REQ-4001  CUST-9401 011000015 \n"
        "REQ-4002  CUST-9402 0011000015\n",
        encoding="utf-8",
    )
    spec = {
        "format": "fixed_width",
        "has_header": "true",
        "widths": {"request_id": 10, "customer_id": 10, "routing": 10},
        "columns": {
            "request_id": "request_id",
            "customer_id": "customer_id",
            "value": "routing",
        },
        "ignore": [],
    }
    table, _ = read_source_table(fwf_path, spec, source_key="request")
    assert len(table.rows) == 2
    assert table.rows[0] == {
        "request_id": "REQ-4001",
        "customer_id": "CUST-9401",
        "routing": "011000015",
    }
    assert table.rows[1]["routing"] == "0011000015"


def test_fixed_width_rejects_truncated_and_overlong_lines(tmp_path: Path) -> None:
    widths = [("request_id", 8), ("routing", 9)]

    # Truncated line (only 12 chars instead of 17)
    with pytest.raises(InputRejected) as short_exc:
        parse_fixed_width("REQ-40010110\n", widths=widths, source_name="short.dat")
    assert short_exc.value.reason == "wrong_line_length"

    # Overlong line (18 chars instead of 17)
    with pytest.raises(InputRejected) as long_exc:
        parse_fixed_width("REQ-40010110000159\n", widths=widths, source_name="long.dat")
    assert long_exc.value.reason == "wrong_line_length"

    # Header-only file rejected
    fwf = tmp_path / "header_only.dat"
    fwf.write_text("REQ-ID  ROUTING  \n", encoding="utf-8")
    with pytest.raises(InputRejected) as empty_exc:
        read_fixed_width(fwf, widths=widths, has_header=True)
    assert empty_exc.value.reason == "empty_table"


# ---------------------------------------------------------------------------
# Parquet / Avro (columnar warehouse batch feeds)
# ---------------------------------------------------------------------------


def test_columnar_records_conversion_and_limits() -> None:
    table = records_to_raw_table(
        [
            {"request_id": "REQ-5001", "routing": "011000015", "flag": True},
            {"request_id": "REQ-5002", "routing": "121000248", "flag": False},
        ],
        source_name="batch.parquet",
    )
    assert table.headers == ("request_id", "routing", "flag")
    assert table.rows[0] == {"request_id": "REQ-5001", "routing": "011000015", "flag": "true"}

    # Nested dict in a columnar cell is refused.
    with pytest.raises(InputRejected) as nested_exc:
        records_to_raw_table([{"a": {"nested": 1}}], source_name="nested.avro")
    assert nested_exc.value.reason == "nested_object_forbidden"

    # Row limit enforced.
    tight = ReaderLimits(max_rows=1)
    with pytest.raises(InputRejected) as row_exc:
        records_to_raw_table([{"a": "1"}, {"a": "2"}], limits=tight, source_name="big.parquet")
    assert row_exc.value.reason == "row_limit_exceeded"


def test_parquet_and_avro_fail_safe_when_empty_or_driver_absent(tmp_path: Path) -> None:
    empty_pq = tmp_path / "empty.parquet"
    empty_pq.write_bytes(b"")
    with pytest.raises(InputRejected) as pq_empty:
        read_parquet(empty_pq)
    assert pq_empty.value.reason == "empty_file"

    fake_pq = tmp_path / "sample.parquet"
    fake_pq.write_bytes(b"PAR1fake")
    with pytest.raises(InputRejected) as pq_exc:
        read_parquet(fake_pq)
    assert pq_exc.value.reason in {"optional_dependency_missing", "malformed_parquet"}

    fake_avro = tmp_path / "sample.avro"
    fake_avro.write_bytes(b"Obj\x01fake")
    with pytest.raises(InputRejected) as avro_exc:
        read_avro(fake_avro)
    assert avro_exc.value.reason in {"optional_dependency_missing", "malformed_avro"}
