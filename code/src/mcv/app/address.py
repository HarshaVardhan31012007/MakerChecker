"""Read and complete previously submitted address reviews."""


def summary(entry, decision=None):
    body = entry["body"]
    return {"id": entry["record_id"], "at": entry["at"], "maker": entry["actor"], "customer_ref": body["customer_ref"],
            "match": body["match"], "status": decision["body"]["status"] if decision else "Awaiting check",
            "note": decision["body"]["note"] if decision else ""}


class AddressReviews:
    def __init__(self, store):
        self.store = store

    @staticmethod
    def _decision(ledger, key):
        return next((d for d in reversed(ledger.events("address_checked")) if d["body"]["id"] == key), None)

    def queue(self, staff, desk):
        with self.store.transaction() as ledger:
            decisions = {d["body"]["id"]: d for d in ledger.events("address_checked")}
            entries = reversed(ledger.events("address_submitted"))
            if desk == "maker":
                visible = (entry for entry in entries if entry["actor"] == staff)
            elif desk == "checker":
                visible = (entry for entry in entries if entry["actor"] != staff)
            else:
                raise PermissionError("Sign in as a Maker or Checker")
            return [summary(entry, decisions.get(entry["record_id"])) for entry in visible]

    @staticmethod
    def _independent(ledger, checker, key):
        entry = ledger.record("address_submitted", key)
        if entry["actor"] == checker:
            raise PermissionError("A different staff member must check this submission")
        return entry

    def review(self, checker, key):
        with self.store.transaction() as ledger:
            entry = self._independent(ledger, checker, key)
            body = entry["body"]
            return {**summary(entry, self._decision(ledger, key)),
                    "expected": body["expected"], "actual": body["actual"], "proof_type": body["proof_type"],
                    "filenames": [f["name"] for f in body["files"]]}

    def file(self, checker, key, purpose):
        index = {"expected": 0, "actual": 1, "proof": 2}[purpose]
        with self.store.transaction() as ledger:
            entry = self._independent(ledger, checker, key)
            body = entry["body"]
            return body["files"][index], body["proof_type"] if purpose == "proof" else "application/octet-stream"

    def decide(self, checker, key, status, note):
        note = note.strip()
        if status not in {"Approved", "Needs correction"} or len(note) > 600 or (status == "Needs correction" and not note):
            raise ValueError("Describe what needs correcting in up to 600 characters")
        with self.store.transaction(write=True) as ledger:
            entry = self._independent(ledger, checker, key)
            if status == "Approved" and not entry["body"]["match"]:
                raise ValueError("The entered address differs from the requested address")
            decision = self._decision(ledger, key)
            body = {"id": key, "status": status, "note": note}
            if decision:
                if decision["actor"] != checker or decision["body"] != body:
                    raise ValueError("This submission has already been checked")
            else:
                decision_id = ledger.append("address_checked", checker, body)
                decision = ledger.record("address_checked", decision_id)
            return summary(entry, decision)

