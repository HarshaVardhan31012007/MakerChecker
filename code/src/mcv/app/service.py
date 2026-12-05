"""Features-lane application service shared by the UI and CLI."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from importlib import import_module
from pathlib import Path
import csv
import hashlib
import io
import json
import os
import re
import secrets

from mcv.app import autodraft
from mcv.app.analytics import checker_dashboard, current_cases, maker_dashboard
from mcv.app.cases import case_view, current_run, unknown_audit_labels, verdict
from mcv.app.decisions import record_decision
from mcv.app.intake import capture, read_snapshot
from mcv.app.views import masked_case, masked_diff, masked_result
from mcv.rules.lifecycle import active_ruleset, diff_results, direction, possibly_looser, proposal_state
from mcv.store import Store, digest, plain
from mcv.suggest import propose_alias_change, suggest_alias as rank_alias
from mcv.suggest.proposals import draft_proposals_from_results


ROOT = Path(__file__).resolve().parents[4]
CONFIG = ROOT / "code" / "config"


class Unavailable(RuntimeError):
    pass


class Refused(PermissionError):
    pass


class ValidationIncomplete(ValueError):
    pass


class UnknownRequest(KeyError):
    pass


class IntakeRefused(ValueError):
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def attr(value, name, default=None):
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def staff_id(actor):
    value = attr(actor, "staff_id")
    if not isinstance(value, str) or not value.strip():
        raise Refused("A signed-in staff identity is required")
    return value


def optional_module(name):
    try:
        return import_module(name)
    except ModuleNotFoundError as error:
        if error.name == name or name.startswith(f"{error.name}."):
            return None
        raise


@dataclass(frozen=True)
class Ports:
    load_inputs: object
    load_header: object
    load_strict: object
    parse: object
    ruleset_hash: object
    validate: object
    authorize: object
    check_duty: object
    engine_hash: str
    classify: object = None
    input_rejected: tuple = ()
    authorization_refused: tuple = ()


def exception_type(module, name):
    candidate = getattr(module, name, None)
    return (candidate,) if isinstance(candidate, type) and issubclass(candidate, Exception) else ()


@dataclass(frozen=True)
class Agent:
    token: str


def from_checkout():
    modules = {
        "adapters": ("mcv.adapters", ("load_inputs", "load_header")),
        "loader": ("mcv.rules.loader", ("load_strict",)),
        "schema": ("mcv.rules.schema", ("parse",)),
        "fingerprint": ("mcv.rules.fingerprint", ("ruleset_hash",)),
        "engine": ("mcv.core.engine", ("validate",)),
        "keys": ("mcv.app.keys", ("get_key",)),
        "authz": ("mcv.app.authz", ("authorize", "check_duty")),
        "selftest": ("mcv.selftest", ("run",)),
        "corelock": ("mcv.selftest.corelock", ("check",)),
    }
    loaded, missing = {}, []
    for slot, (name, functions) in modules.items():
        module = optional_module(name)
        if module is None or any(not callable(getattr(module, func, None)) for func in functions):
            missing.append(name)
        else:
            loaded[slot] = module
    if missing:
        raise Unavailable("Pending lane hand-offs: " + ", ".join(missing))
    lock = loaded["corelock"].check()
    report = loaded["selftest"].run()
    if lock is False or attr(lock, "ok", True) is False or attr(report, "ok", report) is not True:
        raise ValueError("Core lock or known-answer self-test failed")
    engine_hash = attr(lock, "engine_hash")
    if not engine_hash:
        raise ValueError("The verified Core lock did not provide an engine fingerprint")
    classifier = optional_module("mcv.rules.direction")
    ports = Ports(loaded["adapters"].load_inputs, loaded["adapters"].load_header,
                  loaded["loader"].load_strict, loaded["schema"].parse, loaded["fingerprint"].ruleset_hash,
                  loaded["engine"].validate, loaded["authz"].authorize, loaded["authz"].check_duty,
                  engine_hash, getattr(classifier, "classify", None),
                  exception_type(loaded["adapters"], "InputRejected"), exception_type(loaded["authz"], "Refused"))
    db_path = Path(os.environ.get("MCV_DATA_DIR", ROOT / "handoff-local")) / "mcv.sqlite3"
    configured_input = os.environ.get("MCV_INPUT_DIR")
    data_dir = Path(configured_input or ROOT / "docs" / "Data and FAQs")
    evidence_dir = os.environ.get("MCV_EVIDENCE_DIR") or (None if configured_input else ROOT / "code" / "data" / "simulated")
    service = Service(Store(db_path, loaded["keys"].get_key("audit")), ports, data_dir, evidence_dir=evidence_dir)
    service.import_baseline_at_first_start()
    service.startup()
    return service


class Service:
    def __init__(self, store, ports, input_dir, *, evidence_dir=None, automatic_stricter=True):
        self.store, self.ports, self.input_dir = store, ports, input_dir
        self.evidence_dir = evidence_dir
        self.automatic_stricter = automatic_stricter

    def _capture(self):
        supplements = (self.evidence_dir,) if self.evidence_dir else ()
        return capture(self.input_dir, *supplements)

    def startup(self):
        with self.store.transaction() as ledger:
            active = active_ruleset(ledger)
            if active:
                parsed = self.ports.parse(active["raw"])
                if self.ports.ruleset_hash(parsed) != active["hash"]:
                    raise Unavailable("Active ruleset fingerprint differs from the Core ruleset")
            return {"audit": ledger.verify(), "active_ruleset": active["hash"] if active else None}

    def _actor(self, ledger, actor, action, obj=None):
        if isinstance(actor, Agent):
            if action not in {"list_cases", "run_all", "propose"}:
                raise Refused("Agent is not authorized for this action")
            token_hash = hashlib.sha256(actor.token.encode()).hexdigest()
            issued = next((entry for entry in ledger.events("token_issued")
                           if secrets.compare_digest(entry["body"]["token_hash"], token_hash)), None)
            if (issued is None or datetime.fromisoformat(issued["body"]["expires"]) <= datetime.now(timezone.utc)
                    or any(entry["body"]["token_id"] == issued["record_id"] for entry in ledger.events("token_revoked"))):
                raise Refused("Agent token is invalid, expired, or revoked")
            return f"agent:{issued['record_id']} on behalf of {issued['actor']}"
        actor_id = staff_id(actor)
        try:
            if self.ports.authorize(actor, action, obj) is False:
                raise Refused("Core authorization refused")
        except self.ports.authorization_refused as error:
            raise Refused("Core authorization refused") from error
        return actor_id

    def _ruleset(self, ledger):
        live = active_ruleset(ledger)
        if live is None:
            raise Unavailable("No baseline ruleset has been approved")
        return live

    def _read(self, input_snapshot, raw):
        ruleset = self.ports.parse(raw)
        sources = attr(ruleset, "sources", raw.get("sources"))
        try:
            inputs, _ = read_snapshot(input_snapshot, sources, self.ports.load_inputs)
        except (OSError, ValueError, *self.ports.input_rejected) as error:
            raise ValidationIncomplete("Validation incomplete: captured source data could not be read") from error
        results = sorted(plain(list(self.ports.validate(inputs, ruleset))), key=lambda row: row["request_id"])
        ids = [row["request_id"] for row in results]
        if len(set(ids)) != len(ids):
            raise ValueError("Core returned duplicate request IDs")
        return results, plain(inputs)

    def _run(self, ledger, actor_id, request_id=None, submission_id=None, snapshot=None, attachments=()):
        rules = self._ruleset(ledger)
        try:
            if snapshot is None:
                snapshot = self._capture()
        except (ValueError, OSError) as error:
            raise ValidationIncomplete("Validation incomplete: configured source data could not be captured") from error
        all_results, normalized_inputs = self._read(snapshot, rules["raw"])
        results = all_results
        if request_id is not None:
            results = [row for row in results if row["request_id"] == request_id]
            if not results:
                raise UnknownRequest(request_id)
        if not results:
            raise ValueError("Validation incomplete: no cases were returned by Core")
        required = self._required_checkers(normalized_inputs, results, self.ports.parse(rules["raw"]))
        hashes = {row["request_id"]: digest(row) for row in results}
        submitters = {}
        for entry in ledger.events("validation"):
            prior = entry["body"]
            if prior["submission_id"] and prior["request_id"] in hashes:
                present_staff = submitters.setdefault(prior["request_id"], [])
                if prior["submitter"] not in present_staff:
                    present_staff.append(prior["submitter"])
        if submission_id and actor_id not in submitters.setdefault(request_id, []):
            submitters[request_id].append(actor_id)
        record = {"request_id": request_id, "results": results, "result_hashes": hashes, "snapshot": snapshot,
                  "input_hash": digest(normalized_inputs), "ruleset_hash": rules["hash"], "ruleset": rules["raw"],
                  "engine_hash": self.ports.engine_hash, "required_checkers": required,
                  "submission_id": submission_id, "submitter": actor_id if submission_id else None,
                  "submitters": submitters}
        if attachments:
            record["attachments"] = list(attachments)
        run_id = ledger.append("validation", actor_id, record)
        self._draft_after_validation(ledger, run_id, rules, snapshot, all_results)
        return run_id, results

    @staticmethod
    def _required_checkers(inputs, results, ruleset):
        policy = attr(ruleset, "min_checkers", attr(attr(ruleset, "policies", {}), "min_checkers", 1))
        if type(policy) is not int or policy < 1:
            raise ValueError("Minimum Checker count must be a positive integer")
        counts = {row["request_id"]: max(policy, int(row.get("min_checkers", row.get("required_checkers", 1))))
                  for row in results}

        def flags(value):
            if isinstance(value, list):
                for item in value:
                    flags(item)
            elif isinstance(value, dict):
                request_id = value.get("request_id")
                if request_id in counts and (value.get("secondary_approval_required") in (True, 1, "1")
                                             or value.get("second_approval") in (True, 1, "1")):
                    counts[request_id] = max(counts[request_id], 2)
                for item in value.values():
                    flags(item)

        flags(inputs)
        return counts

    def run_all(self, actor):
        if isinstance(actor, Agent):
            with self.store.transaction() as ledger:
                self._actor(ledger, actor, "run_all")
                rules = self._ruleset(ledger)
                results, _ = self._read(self._capture(), rules["raw"])
                return {"mode": "agent-preview", "decisions_enabled": False,
                        "results": [{"verdict": verdict(row)} for row in results]}
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "run_all")
            run_id, results = self._run(ledger, identity)
            return {"run_id": run_id, "results": [masked_result(result) for result in results]}

    def refresh_sources(self):
        """Validate changed inputs once, across concurrent app workers."""
        with self.store.transaction(write=True) as ledger:
            active = active_ruleset(ledger)
            if not active:
                return
            snapshot = self._capture()
            runs = ledger.events("validation")
            latest_full = next((i for i in range(len(runs) - 1, -1, -1)
                                if runs[i]["body"]["request_id"] is None), None)
            if latest_full is not None and all(r["body"]["ruleset_hash"] == active["hash"]
                    and r["body"]["engine_hash"] == self.ports.engine_hash and r["body"]["snapshot"] == snapshot
                    for r in runs[latest_full:]):
                return
            self._run(ledger, "system", snapshot=snapshot)

    def session_event(self, action, actor=None):
        if action not in {"sign_in", "sign_out", "sign_in_failed"}:
            raise ValueError("Unknown session event")
        with self.store.transaction(write=True) as ledger:
            ledger.append(action, staff_id(actor) if actor else "anonymous", {})

    def audit_activity(self, actor):
        with self.store.transaction() as ledger:
            all_staff = attr(actor, "role") == "admin"
            identity = self._actor(ledger, actor, "read_audit_log" if all_staff else "read_own_audit_log")
            return [{"seq": r["seq"], "at": r["at"], "actor": r["actor"], "action": r["action"]}
                    for r in reversed(ledger.entries) if all_staff or r["actor"] == identity][:100]

    def published_rules(self, actor):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "list_cases")
            active = self._ruleset(ledger)
            return {"hash": active["hash"], "rules": active["raw"]}

    def preview_ruleset(self, actor, text, kind):
        """Strictly parse and schema-check a candidate ruleset without recording anything."""
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "propose")
            if len(text.encode("utf-8")) > 1024 * 1024:
                raise ValueError("Ruleset exceeds the application size limit")
            raw = self.ports.load_strict(text, kind)
            self.ports.parse(raw)
            return {"rules": raw}

    def updates(self, actor, workspace):
        with self.store.transaction() as ledger:
            identity = self._actor(ledger, actor, "list_cases")
            mine = {e["body"]["request_id"] for e in ledger.events("validation")
                    if e["body"].get("submitter") == identity}
            proposals = {e["record_id"] for e in ledger.events("rule_proposed") if e["actor"] == identity}
            feed = []
            for event in reversed(ledger.entries):
                body, action = event["body"], event["action"]
                case = body.get("request_id")
                link = {}
                if action == "ruleset_published":
                    message = "Approved rules published"
                elif (workspace == "admin" and attr(actor, "role") == "admin" and action == "rule_proposed"
                      and body.get("generation") and proposal_state(ledger, event["record_id"])[1] == "pending"):
                    message = f"Rule Replay is ready for {body['generation']['field']}."
                    link["proposal_id"] = event["record_id"]
                elif action == "validation" and body.get("submission_id") and (workspace == "checker" or case in mine):
                    message = f"{case} submitted for review"
                elif action == "decision" and (case in mine or event["actor"] == identity):
                    message = f"{case} · {body['choice']} recorded"
                elif action in {"rule_rejected", "rule_reviewed"} and body.get("proposal_id") in proposals:
                    message = "Your proposal was " + ("rejected" if action == "rule_rejected" else "reviewed")
                else:
                    continue
                feed.append({"at": event["at"], "message": message, **link})
                if len(feed) == 20:
                    break
            return feed

    def submission_documents(self, actor, request_id, run_id, index=None):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "decide", request_id)
            run = current_run(ledger, request_id)
            if run["record_id"] != run_id:
                raise ValueError("The run changed. Reopen the case.")
            self._check_duty(ledger, actor, request_id, run["body"])
            body = run["body"]
            if not body.get("submission_id"):
                # Revalidation can produce a new run for the same captured inputs.
                latest = next((entry["body"] for entry in reversed(ledger.events("validation"))
                               if entry["body"].get("submission_id") and entry["body"]["request_id"] == request_id), {})
                body = latest if latest.get("snapshot") == body["snapshot"] else {}
            docs = body.get("attachments", [])
            if index is None:
                return [{k: v for k, v in doc.items() if k != "content"} for doc in docs]
            if index < 0 or index >= len(docs):
                raise KeyError("document")
            return docs[index]

    def _submit(self, ledger, identity, request_id, submission_id, documents):
        if not isinstance(submission_id, str) or not submission_id.strip() or len(submission_id) > 128:
            raise IntakeRefused("invalid_submission_id", "A nonblank submission ID of up to 128 characters is required")
        for entry in ledger.events("validation"):
            body = entry["body"]
            if body["submission_id"] == submission_id:
                if body["submitter"] != identity or body["request_id"] != request_id:
                    raise IntakeRefused("submission_id_conflict", "Submission ID already belongs to a different submission")
                if documents != body.get("attachments", []):
                    raise IntakeRefused("submission_id_conflict", "These files differ from the recorded submission")
                return case_view(ledger, entry, body["results"][0])
        run_id, results = self._run(ledger, identity, request_id, submission_id, attachments=documents)
        return case_view(ledger, ledger.record("validation", run_id), results[0])

    def submit(self, actor, request_id, submission_id, *, documents=()):
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "submit", request_id)
            try:
                return masked_case(self._submit(ledger, identity, request_id, submission_id, list(documents)))
            except (IntakeRefused, UnknownRequest, ValidationIncomplete, Unavailable) as error:
                refusal = error
            reasons = {UnknownRequest: "unknown_request", ValidationIncomplete: "validation_incomplete",
                       Unavailable: "baseline_unavailable"}
            reason = refusal.reason if isinstance(refusal, IntakeRefused) else reasons[type(refusal)]
            safe_request = request_id if isinstance(request_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}", request_id) else None
            ledger.append("intake_refused", identity, {"reason": reason, "request_id": safe_request})
        raise refusal

    def maker_analytics(self, actor):
        if isinstance(actor, Agent):
            raise Refused("Maker analytics require a signed-in person")
        with self.store.transaction() as ledger:
            identity = self._actor(ledger, actor, "list_cases")
            return maker_dashboard(ledger, identity)

    def checker_analytics(self, actor):
        with self.store.transaction() as ledger:
            identity = self._actor(ledger, actor, "decide")
            queue = []
            for request_id, (run, result) in current_cases(ledger).items():
                view = case_view(ledger, run, result)
                if view["status"] != "Pending" or any(decision["actor"] == identity for decision in view["decisions"]):
                    continue
                try:
                    self._check_duty(ledger, actor, request_id, run["body"])
                except Refused:
                    continue
                queue.append((result, view, run["at"]))
            return checker_dashboard(queue, datetime.now(timezone.utc))

    def list_cases(self, actor):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "list_cases")
            rows = [case_view(ledger, run, result) for _, (run, result) in sorted(current_cases(ledger).items())]
            if isinstance(actor, Agent):
                return [{"verdict": verdict(row["result"]), "status": row["status"]} for row in rows]
            return [masked_case(row) for row in rows]

    def get_case(self, actor, request_id, *, inspect=True):
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "get_case", request_id)
            run = current_run(ledger, request_id)
            result = next(row for row in run["body"]["results"] if row["request_id"] == request_id)
            view = case_view(ledger, run, result)
            eligible = inspect and self._may_inspect(ledger, actor, request_id, run)
            ledger.append("result_opened", identity, {"request_id": request_id, "run_id": run["record_id"]})
            return {**(view if eligible else masked_case(view)), "can_inspect_values": eligible,
                    "can_decide": eligible and view["status"] == "Pending" and
                    all(item["actor"] != identity for item in view["decisions"])}

    def _may_inspect(self, ledger, actor, request_id, run):
        try:
            self._actor(ledger, actor, "decide", request_id)
            self._check_duty(ledger, actor, request_id, run["body"])
        except Refused:
            return False
        return True

    def rule_drafts(self, actor):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "list_proposals")
            current = current_cases(ledger)
            drafts = draft_proposals_from_results(result for _, result in current.values())
            projected = []
            for draft in drafts:
                row = plain(draft)
                if draft.kind == "code_table_entry" and not all(
                    self._may_inspect(ledger, actor, rid, current[rid][0]) for rid in draft.case_ids
                ):
                    row["change"] = {}
                    row["rationale"] = "Consistent code mapping observed. An eligible Checker can inspect the values."
                projected.append(row)
            return projected

    def decide(self, actor, request_id, run_id, result_hash, choice, note=""):
        rejected = None
        with self.store.transaction(write=True) as ledger:
            try:
                identity = self._actor(ledger, actor, "decide", request_id)
            except Refused as error:
                # Invalid or unverified identities cannot add entries to the ledger.
                if isinstance(actor, Agent):
                    raise
                identity = staff_id(actor)
                rejected = error
            else:
                try:
                    def current_duty(body):
                        self._check_duty(ledger, actor, request_id, body)
                        try:
                            unchanged = self._capture() == body["snapshot"]
                        except (ValueError, OSError):
                            unchanged = False
                        if not unchanged:
                            raise Refused("Source files changed or are unavailable. Rerun before deciding.")
                    return record_decision(ledger, request_id, run_id, result_hash, choice, note, identity, current_duty)
                except (Refused, ValueError, KeyError) as error:
                    rejected = error
            ledger.append("decision_refused", identity, {"request_id": request_id, "run_id": run_id})
        raise rejected

    def _check_duty(self, ledger, actor, request_id, body):
        submitters = body["submitters"].get(request_id, [])
        if not submitters:
            raise Refused("Submit the case before recording a decision")
        if self._ruleset(ledger)["hash"] != body["ruleset_hash"] or body["engine_hash"] != self.ports.engine_hash:
            raise Refused("Validation rules or engine changed. Rerun the case before deciding.")
        sources = attr(self.ports.parse(body["ruleset"]), "sources", body["ruleset"].get("sources"))
        try:
            _, headers = read_snapshot(body["snapshot"], sources, self.ports.load_inputs, self.ports.load_header)
        except (OSError, ValueError, *self.ports.input_rejected) as error:
            raise Refused("The approved request header is unavailable") from error
        candidates = [row for row in headers if attr(row, "request_id") == request_id]
        if len(candidates) != 1:
            raise Refused("A unique approved request header is required")
        try:
            for submitter in submitters:
                if self.ports.check_duty(actor, candidates[0], submitter) is False:
                    raise Refused("Core separation of duty refused")
        except self.ports.authorization_refused as error:
            raise Refused("Core separation of duty refused") from error

    def verify(self, actor, expected_head=None):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "verify")
            return ledger.verify(expected_head)

    def replay(self, actor, run_id):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "replay", run_id)
            body = ledger.record("validation", run_id)["body"]
            if body["engine_hash"] != self.ports.engine_hash:
                return {"run_id": run_id, "status": "engine_changed", "matches": False}
            results, inputs = self._read(body["snapshot"], body["ruleset"])
            if body["request_id"]:
                results = [row for row in results if row["request_id"] == body["request_id"]]
            matches = (digest(inputs) == body["input_hash"]
                       and {row["request_id"]: digest(row) for row in results} == body["result_hashes"])
            return {"run_id": run_id, "status": "matched" if matches else "different", "matches": matches,
                    "diff": masked_diff(diff_results(body["results"], results))}

    @staticmethod
    def _archives(ledger, current_hash):
        historical = {}
        for entry in ledger.events("validation"):
            body = entry["body"]
            snapshot_hash = digest(body["snapshot"])
            if snapshot_hash != current_hash:
                ids = historical.setdefault(snapshot_hash, (body["snapshot"], set()))[1]
                ids.update(row["request_id"] for row in body["results"])
        return historical

    def _replay_rules(self, ledger, snapshot, current, proposed, *, before=None, historical=None):
        if before is None:
            before, _ = self._read(snapshot, current["raw"]) if current else ([], None)
        after, _ = self._read(snapshot, proposed)
        if (not after or any(verdict(row) not in {"PASS", "EXCEPTION"} for row in after)
                or current and {r["request_id"] for r in before} != {r["request_id"] for r in after}):
            raise ValueError("Rule publication requires a complete validation replay")
        comparisons = diff_results(before, after)
        if historical is None:
            historical = self._archives(ledger, digest(snapshot))
        for snapshot_hash, (archived, request_ids) in historical.items():
            old, _ = self._read(archived, current["raw"])
            new, _ = self._read(archived, proposed)
            old = [row for row in old if row["request_id"] in request_ids]
            new = [row for row in new if row["request_id"] in request_ids]
            if ({row["request_id"] for row in old} != request_ids or {row["request_id"] for row in new} != request_ids
                    or any(verdict(row) not in {"PASS", "EXCEPTION"} for row in new)):
                raise ValueError("Rule publication requires a complete replay of saved cases")
            comparisons.extend({**change, "saved_snapshot": snapshot_hash} for change in diff_results(old, new))
        return comparisons

    def _draft_after_validation(self, ledger, run_id, active, snapshot, results):
        previous = ledger.events("rule_proposed")
        generated = [p for p in previous if p["body"].get("generation")
                     and proposal_state(ledger, p["record_id"])[1] == "pending"]
        drafts = list(autodraft.candidates(active["raw"], results))
        if not drafts and not generated:
            return
        current_hash = digest(snapshot)
        archives = self._archives(ledger, current_hash)
        coverage = {"current_cases": len(results), "archived_cases": sum(len(ids) for _, ids in archives.values()),
                    "archived_snapshots": len(archives)}
        scope = digest([current_hash, {key: sorted(ids) for key, (_, ids) in archives.items()}])
        for entry in generated:
            body = entry["body"]
            if (body["generation"]["scope"] != scope or body["base_hash"] != active["hash"]
                    or body["engine_hash"] != self.ports.engine_hash):
                ledger.append("rule_superseded", autodraft.AUTHOR, {"proposal_id": entry["record_id"], "run_id": run_id})
        if any(verdict(row) not in {"PASS", "EXCEPTION"} for row in results):
            return
        for raw, metadata, alias in drafts:
            try:
                raw = self.ports.load_strict(json.dumps(raw, ensure_ascii=False), "json")
                candidate = self.ports.parse(raw)
                key = self.ports.ruleset_hash(candidate)
            except ValueError:
                continue  # The proposed edit must meet the active schema.
            matches = [p for p in previous if p["body"]["hash"] == key and p["body"]["base_hash"] == active["hash"]]
            states = [(p, proposal_state(ledger, p["record_id"])[1]) for p in matches]
            if any(status == "rule_rejected" or
                   (status == "pending" and p["body"].get("generation")) for p, status in states):
                continue
            try:
                changes = self._replay_rules(ledger, snapshot, active, raw, before=results, historical=archives)
            except ValueError as error:
                ledger.append("rule_replay_skipped", autodraft.AUTHOR, {"run_id": run_id, "hash": key,
                              "reason": type(error).__name__})
                continue
            if not autodraft.improves_findings(changes):
                continue
            manual = [p for p, status in states if status == "pending"]
            if any(p["body"]["snapshot"] == snapshot and p["body"]["engine_hash"] == self.ports.engine_hash
                   and p["body"]["diff"] == changes for p in manual):
                continue
            for entry in manual:
                ledger.append("rule_superseded", autodraft.AUTHOR, {"proposal_id": entry["record_id"], "run_id": run_id})
            body = self._proposal_body(active, candidate, key, raw, snapshot, changes, automated=True)
            body["generation"] = {**metadata, **coverage, "scope": scope, "run_id": run_id}
            if alias:
                body["alias_suggestion"] = alias
            # A refreshed replay still needs a reviewer independent of earlier human proposers.
            prior_ids = {p["record_id"] for p in matches}
            selectors = {p["actor"] for p in matches if p["actor"] != autodraft.AUTHOR}
            selectors.update(e["actor"] for e in ledger.events("rule_selected") if e["body"]["proposal_id"] in prior_ids)
            if selectors:
                body["prior_selectors"] = sorted(selectors)
            proposal_id = ledger.append("rule_proposed", autodraft.AUTHOR, body)
            previous.append(ledger.record("rule_proposed", proposal_id))

    def _proposal_body(self, active, candidate, key, raw, snapshot, diff, *, automated):
        classification, changes = direction(self.ports.classify, self.ports.parse(active["raw"]), candidate) if active else ("LOOSER", [])
        return {"hash": key, "raw": raw, "base_hash": active["hash"] if active else None,
                "baseline": active is None, "snapshot": snapshot, "engine_hash": self.ports.engine_hash,
                "direction": classification, "changes": changes, "diff": diff, "automated_author": automated}

    def _proposal(self, ledger, actor, text, kind, *, baseline=False, alias_suggestion=None, snapshot=None, require_review=False):
        identity = self._actor(ledger, actor, "baseline_import" if baseline else "propose")
        if len(text.encode("utf-8")) > 1024 * 1024:
            raise ValueError("Ruleset exceeds the application size limit")
        raw = self.ports.load_strict(text, kind)
        candidate = self.ports.parse(raw)
        candidate_hash = self.ports.ruleset_hash(candidate)
        active = active_ruleset(ledger)
        if baseline != (active is None):
            raise ValueError("Baseline import is only allowed before the first publication")
        if active and candidate_hash == active["hash"]:
            raise ValueError("Ruleset is already active")
        if snapshot is None:
            snapshot = self._capture()
        change_set = self._replay_rules(ledger, snapshot, active, raw)
        for entry in reversed(ledger.events("rule_proposed")):
            prior = entry["body"]
            if (prior.get("generation") and prior["base_hash"] == active["hash"] and prior["hash"] == candidate_hash
                    and prior["snapshot"] == snapshot and prior["engine_hash"] == self.ports.engine_hash
                    and prior["diff"] == change_set and proposal_state(ledger, entry["record_id"])[1] == "pending"):
                selection = {"proposal_id": entry["record_id"], "alias_suggestion": alias_suggestion}
                if not any(e["actor"] == identity and e["body"] == selection for e in ledger.events("rule_selected")):
                    ledger.append("rule_selected", identity, selection)
                return entry["record_id"], False
        body = self._proposal_body(active, candidate, candidate_hash, raw, snapshot, change_set, automated=isinstance(actor, Agent))
        if alias_suggestion is not None:
            body["alias_suggestion"] = alias_suggestion
        proposal_id = ledger.append("rule_proposed", identity, body)
        automatic = (not require_review and alias_suggestion is None and self.automatic_stricter and body["direction"] == "STRICTER" and not isinstance(actor, Agent)
                     and not possibly_looser(change_set))
        if automatic:
            self._publish(ledger, proposal_id, body, "system", automatic=True)
        return (proposal_id, automatic)

    def import_baseline_at_first_start(self):
        """AGENTS.md 12.3 step 2: an empty database imports the approved baseline. A record that no
        longer matches ruleset.yaml imports nothing; the app then waits for the two-reviewer flow."""
        record_file = CONFIG / "approvals" / "baseline.yaml"
        with self.store.transaction() as ledger:
            if active_ruleset(ledger) is not None or not record_file.is_file():
                return None
        try:
            record = self.ports.load_strict(record_file.read_text(encoding="utf-8"), "yaml")
            return self.import_recorded_baseline((CONFIG / "ruleset.yaml").read_text(encoding="utf-8"), record)
        except Unavailable:
            return None

    def import_recorded_baseline(self, text, record, kind="yaml"):
        approvers = record.get("approvers") if isinstance(record, dict) else None
        if (not isinstance(approvers, list) or not all(isinstance(a, str) and a.strip() for a in approvers)
                or len(set(approvers)) < 2):
            raise Unavailable("Baseline approval record must name two different approvers")
        raw = self.ports.load_strict(text, kind)
        candidate_hash = self.ports.ruleset_hash(self.ports.parse(raw))
        if record.get("ruleset_hash") != candidate_hash:
            raise Unavailable("Baseline approval record does not match ruleset.yaml")
        actor = "system:baseline-import"
        with self.store.transaction(write=True) as ledger:
            if active_ruleset(ledger) is not None:
                return None
            snapshot = self._capture()
            body = {"hash": candidate_hash, "raw": raw, "base_hash": None, "baseline": True, "snapshot": snapshot,
                    "engine_hash": self.ports.engine_hash, "direction": "LOOSER", "changes": [],
                    "diff": self._replay_rules(ledger, snapshot, None, raw), "automated_author": False,
                    "approval_record": {"approvers": list(approvers)}}
            proposal_id = ledger.append("rule_proposed", actor, body)
            for approver in approvers:
                ledger.append("rule_reviewed", approver, {"proposal_id": proposal_id, "source": "approval record"})
            self._publish(ledger, proposal_id, body, actor, reviewers=list(approvers))
            return proposal_id

    def import_baseline(self, actor, text, kind="yaml"):
        with self.store.transaction(write=True) as ledger:
            return self._proposal(ledger, actor, text, kind, baseline=True)[0]

    def propose(self, actor, text, kind="yaml"):
        with self.store.transaction(write=True) as ledger:
            proposal_id, automatic = self._proposal(ledger, actor, text, kind)
            return {"proposal_id": proposal_id, "status": "published" if automatic else "UNAPPROVED RULESET"}

    def propose_for_review(self, actor, text, kind, base_hash):
        with self.store.transaction(write=True) as ledger:
            if self._ruleset(ledger)["hash"] != base_hash:
                raise ValueError("The approved rules changed. Reload the editor before submitting.")
            proposal_id, _ = self._proposal(ledger, actor, text, kind, require_review=True)
            return {"proposal_id": proposal_id, "status": "UNAPPROVED RULESET"}

    def propose_inbox(self, actor):
        with (CONFIG / "ruleset.yaml").open("rb") as source:
            return self.propose(actor, source.read(1024 * 1024 + 1).decode("utf-8-sig"))

    def suggest_alias(self, actor, label, source=None):
        """Return a read-only suggestion against the active ruleset."""
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "propose")
            active = self._ruleset(ledger)
            return {**rank_alias(active["raw"], label, source), "base_hash": active["hash"]}

    def propose_alias(self, actor, label, field, base_hash, source=None):
        """Submit a selected suggestion to Rule Replay without altering the live rules."""
        if isinstance(actor, Agent):
            raise Refused("A signed-in person must select an alias suggestion")
        with self.store.transaction(write=True) as ledger:
            self._actor(ledger, actor, "propose")
            active = self._ruleset(ledger)
            if active["hash"] != base_hash:
                raise ValueError("Active rules changed. Request a fresh alias suggestion.")
            candidate, suggestion = propose_alias_change(active["raw"], label=label, source=source, field=field)
            proposal_id, _ = self._proposal(ledger, actor, json.dumps(candidate), "json", alias_suggestion=suggestion)
            return {"proposal_id": proposal_id, "status": "UNAPPROVED RULESET", "alias_suggestion": suggestion}

    def _case_alias_context(self, ledger, actor, request_id):
        self._actor(ledger, actor, "get_case", request_id)
        self._actor(ledger, actor, "propose", request_id)
        run = current_run(ledger, request_id)
        body = run["body"]
        active = self._ruleset(ledger)
        if body["ruleset_hash"] != active["hash"] or body["engine_hash"] != self.ports.engine_hash:
            raise ValueError("The case used older rules or engine code. Rerun it before suggesting an alias.")
        result = next(case for case in body["results"] if case["request_id"] == request_id)
        if verdict(result) not in {"PASS", "EXCEPTION"}:
            raise ValueError("Alias suggestions require a completed validation result")
        origin = {"request_id": request_id, "run_id": run["record_id"],
                  "result_hash": body["result_hashes"][request_id]}
        return active, origin, unknown_audit_labels(result), body["snapshot"]

    def suggest_case_aliases(self, actor, request_id):
        """Suggest mappings for the latest case's unmapped audit fields."""
        with self.store.transaction() as ledger:
            active, origin, labels, _ = self._case_alias_context(ledger, actor, request_id)
            suggestions = []
            for label, sources in labels.items():
                try:
                    suggestion = rank_alias(active["raw"], label, "change_log")
                except ValueError as error:
                    suggestion = {"status": "abstain", "reason": str(error),
                                  "recommended_field": None, "candidates": []}
                suggestions.append({**suggestion, "finding_label": label, "audit_sources": sources})
            return {**origin, "ruleset_hash": active["hash"], "suggestions": suggestions}

    def propose_case_alias(self, actor, request_id, label, field, run_id, result_hash):
        """Create a source-scoped proposal from an actual, current audit finding."""
        if isinstance(actor, Agent):
            raise Refused("A signed-in person must select an alias suggestion")
        with self.store.transaction(write=True) as ledger:
            active, origin, labels, saved_snapshot = self._case_alias_context(ledger, actor, request_id)
            if (origin["run_id"], origin["result_hash"]) != (run_id, result_hash):
                raise ValueError("The reviewed case was superseded. Request suggestions from its latest run.")
            if label not in labels:
                raise ValueError("Select an unmapped audit label from this case")
            snapshot = self._capture()
            if snapshot != saved_snapshot:
                raise ValueError("Source files changed. Rerun the case before proposing an alias.")
            candidate, suggestion = propose_alias_change(active["raw"], label=label, source="change_log", field=field)
            suggestion["case_origin"] = {**origin, "finding_label": label, "audit_sources": labels[label]}
            proposal_id, _ = self._proposal(ledger, actor, json.dumps(candidate), "json",
                                           alias_suggestion=suggestion, snapshot=snapshot)
            return {"proposal_id": proposal_id, "status": "UNAPPROVED RULESET", "alias_suggestion": suggestion}

    def replay_proposal(self, actor, proposal_id):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "replay_proposal", proposal_id)
            entry, status = proposal_state(ledger, proposal_id)
            selections = [e for e in ledger.events("rule_selected") if e["body"]["proposal_id"] == proposal_id]
            alias = next((e["body"]["alias_suggestion"] for e in reversed(selections) if e["body"]["alias_suggestion"]),
                         entry["body"].get("alias_suggestion"))
            return {"proposal_id": proposal_id, "status": "UNAPPROVED RULESET" if status == "pending" else status,
                    **{key: entry["body"][key] for key in ("hash", "base_hash", "baseline", "direction", "changes")},
                    "diff": masked_diff(entry["body"]["diff"]), "author": entry["actor"],
                    "reviewers": [r["actor"] for r in ledger.events("rule_reviewed") if r["body"]["proposal_id"] == proposal_id],
                    "alias_suggestion": alias, "candidate": entry["body"]["raw"],
                    "generation": entry["body"].get("generation"),
                    "selected_by": sorted({e["actor"] for e in selections} | set(entry["body"].get("prior_selectors", [])))}

    def list_proposals(self, actor):
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "list_proposals")
            return [{"proposal_id": entry["record_id"], "author": entry["actor"],
                     "hash": entry["body"]["hash"], "baseline": entry["body"]["baseline"],
                     "kind": "ML alias" if entry["body"].get("alias_suggestion") else
                             entry["body"].get("generation", {}).get("kind", "Rule change"),
                     "status": proposal_state(ledger, entry["record_id"])[1]} for entry in ledger.events("rule_proposed")]

    @staticmethod
    def _publish(ledger, proposal_id, proposal, actor, *, automatic=False, reviewers=()):
        ledger.append("ruleset_published", actor, {"proposal_id": proposal_id, "hash": proposal["hash"],
                      "raw": proposal["raw"], "automatic": automatic, "reviewers": list(reviewers)})

    def approve_proposal(self, actor, proposal_id):
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "approve_proposal", proposal_id)
            entry, status = proposal_state(ledger, proposal_id)
            selected = identity in entry["body"].get("prior_selectors", []) or any(
                e["actor"] == identity and e["body"]["proposal_id"] == proposal_id for e in ledger.events("rule_selected"))
            if status != "pending" or identity == entry["actor"] or selected:
                raise Refused("Only a different person may approve a pending proposal")
            proposal = entry["body"]
            active = active_ruleset(ledger)
            if ((active["hash"] if active else None) != proposal["base_hash"]
                    or proposal["engine_hash"] != self.ports.engine_hash
                    or digest(self._capture()) != digest(proposal["snapshot"])):
                raise ValueError("Proposal preview is stale. Create a fresh proposal for review.")
            if self._replay_rules(ledger, proposal["snapshot"], active, proposal["raw"]) != proposal["diff"]:
                raise ValueError("Saved cases changed the replay. Create a fresh proposal for review.")
            reviewers = [entry["actor"] for entry in ledger.events("rule_reviewed")
                         if entry["body"]["proposal_id"] == proposal_id]
            if identity in reviewers:
                raise Refused("This reviewer has already signed the proposal")
            reviewers.append(identity)
            ledger.append("rule_reviewed", identity, {"proposal_id": proposal_id})
            if proposal["baseline"] and len(reviewers) < 2:
                return {"status": "awaiting_second_reviewer", "reviewers": reviewers}
            self._publish(ledger, proposal_id, proposal, identity, reviewers=reviewers)
            return {"status": "published", "ruleset_hash": proposal["hash"]}

    def reject_proposal(self, actor, proposal_id, reason):
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2000:
            raise ValueError("Provide a rejection reason of 1 to 2000 characters")
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "reject_proposal", proposal_id)
            _, status = proposal_state(ledger, proposal_id)
            if status != "pending":
                raise ValueError("Proposal is no longer pending")
            ledger.append("rule_rejected", identity, {"proposal_id": proposal_id, "reason": reason.strip()})
            return {"status": "rejected"}

    def revert(self, actor):
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "revert")
            active = self._ruleset(ledger)
            target = next((entry["body"] for entry in reversed(ledger.events("ruleset_published"))
                           if not entry["body"]["automatic"] and entry["body"]["hash"] != active["hash"]), None)
            if not target:
                raise ValueError("No previous human-approved ruleset is available")
            self._publish(ledger, None, target, identity, reviewers=target["reviewers"])
            return {"status": "reverted", "ruleset_hash": target["hash"]}

    def issue_agent_token(self, actor, minutes=60):
        if type(minutes) is not int or not 1 <= minutes <= 1440:
            raise ValueError("Token duration must be between 1 and 1440 minutes")
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "issue_agent_token")
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
            token_id = ledger.append("token_issued", identity, {"token_hash": hashlib.sha256(token.encode()).hexdigest(), "expires": expires})
            return {"token_id": token_id, "token": token, "expires": expires}

    def revoke_agent_token(self, actor, token_id):
        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "revoke_agent_token", token_id)
            ledger.record("token_issued", token_id)
            ledger.append("token_revoked", identity, {"token_id": token_id})

    def export_csv(self, actor):
        def cell(value):
            value = str(value)
            return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value

        with self.store.transaction(write=True) as ledger:
            identity = self._actor(ledger, actor, "export_csv")
            current = {key: case_view(ledger, run, result) for key, (run, result) in current_cases(ledger).items()}
            out = io.StringIO(newline="")
            writer = csv.writer(out)
            writer.writerow(["request_id", "verdict", "status", "approvals", "required_checkers"])
            for request_id, row in sorted(current.items()):
                writer.writerow(map(cell, (request_id, verdict(row["result"]), row["status"], row["approvals"], row["required_checkers"])))
            ledger.append("csv_exported", identity, {"cases": len(current), "audit_head_before_export": ledger.head})
            return out.getvalue()


def preview_results():
    """Public UI fixture feed until the lane hand-offs exist, never stored or decidable."""
    import validator

    sample_dir = ROOT / "code" / "contracts" / "samples"
    sample_paths = [sample_dir / f"REQ-{case}.json" for case in range(1001, 1006)]
    if all(path.is_file() for path in sample_paths):
        results = [json.loads(path.read_text(encoding="utf-8-sig")) for path in sample_paths]
    else:
        results = validator.run(validator.DATA / "source-request.md", validator.DATA / "actual-changes-done.md",
                                validator.RULES, validator.EVIDENCE)["requests"]
    return {"mode": "synthetic-preview", "decisions_enabled": False, "results": results}


def preview_alias(label, source=None):
    raw = json.loads((CONFIG / "rules.json").read_text(encoding="utf-8-sig"))
    return {"mode": "synthetic-preview", "can_propose": False, **rank_alias(raw, label, source)}
