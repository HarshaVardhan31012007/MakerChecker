from contextlib import closing
import sqlite3

from mcv.store import Store


def test_encrypted_records_use_distinct_packets_and_reopen(tmp_path, test_audit_key):
    path = tmp_path / "ledger.sqlite3"
    store = Store(path, test_audit_key)
    note = {"note": "Synthetic review note"}
    with store.transaction(write=True) as ledger:
        first = ledger.append("example", "checker", note)
        second = ledger.append("example", "checker", note)
    with closing(sqlite3.connect(path)) as db:
        packets = [body for body, in db.execute("SELECT body FROM records")]
    assert len(set(packets)) == 2
    assert all(packet.startswith("gcm1:") and note["note"] not in packet for packet in packets)
    with Store(path, test_audit_key).transaction() as ledger:
        assert ledger.record("example", first)["body"] == ledger.record("example", second)["body"] == note
        assert ledger.verify()["ok"]
