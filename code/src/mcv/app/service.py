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

from mcv.app import batch_replay
from mcv.app.accounts import workspace_for
from mcv.app.analytics import batch_review_activity, checker_batch_dashboard, checker_dashboard, current_cases, maker_dashboard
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

    def audit_activity(self, actor, before=None):
        with self.store.transaction() as ledger:
            all_staff = attr(actor, "role") == "admin"
            identity = self._actor(ledger, actor, "read_audit_log" if all_staff else "read_own_audit_log")
            events = []
            for row in reversed(ledger.entries):
                if (before is not None and row["seq"] >= before) or (not all_staff and row["actor"] != identity):
                    continue
                event = {key: row[key] for key in ("seq", "at", "actor", "action")}
                body = row["body"]
                if row["action"] == "checker_access":
                    event.update({key: body[key] for key in ("operation", "resource", "status")})
                elif row["action"] in {"decision", "decision_refused", "address_checked", "batch_case_decided", "result_opened"}:
                    event["resource"] = {key: body[key] for key in ("request_id", "run_id", "id", "comparison_id") if key in body}
                    event["outcome"] = body.get("choice") or body.get("status")
                events.append(event)
                if len(events) == 100:
                    break
            return events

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
            self._actor(ledger, actor, "list_cases")
            previous = None
            feed = []
            for event in ledger.entries:
                body = event["body"]
                if event["action"] == "rule_proposed":
                    alias = body.get("alias_suggestion")
                    is_alias = alias or (body.get("batch_replay") or {}).get("kind") == "Field alias"
                    kind = "Alias" if is_alias else "Rule"
                    message = f"{kind} proposed · {self._proposal_title(body, alias)}"
                    pid = event["record_id"]
                elif event["action"] == "ruleset_published":
                    current = body["raw"]
                    changes = self._publication_changes(previous, current) if previous is not None else []
                    pid = body.get("proposal_id")
                    message = "Ruleset published" if pid else "Ruleset reverted"
                    if previous is None:
                        message = "Initial rules published"
                    if changes:
                        message += " · " + "; ".join(changes)
                    elif current.get("ruleset_version"):
                        message += f" · {current['ruleset_version']}"
                    previous = current
                else:
                    continue
                link = {"proposal_id": pid} if pid and workspace == "admin" else {}
                feed.append({"at": event["at"], "message": message, **link})
            return feed[-20:][::-1]

    @staticmethod
    def _publication_changes(before, after):
        def aliases(rules):
            result = set()
            for field, spec in rules.get("fields", {}).items():
                labels = spec.get("aliases", [])
                groups = labels if isinstance(labels, dict) else {"*": labels}
                for mapping in (groups, spec.get("source_aliases", {})):
                    for scope, names in mapping.items():
                        result.update((field, scope, name) for name in names)
            return result

        messages = []
        old, new = aliases(before), aliases(after)
        for verb, items in (("added", new - old), ("removed", old - new)):
            for field, scope, label in sorted(items):
                source = "all sources" if scope == "*" else scope
                messages.append(f"Alias {verb}: {label} → {field} ({source})")
        old_fields, new_fields = before.get("fields", {}), after.get("fields", {})
        for field in sorted(old_fields.keys() | new_fields.keys()):
            if field not in old_fields:
                messages.append(f"Field rule added: {field}")
            elif field not in new_fields:
                messages.append(f"Field rule removed: {field}")
            else:
                for key in sorted((old_fields[field].keys() | new_fields[field].keys()) - {"aliases", "source_aliases"}):
                    if old_fields[field].get(key) != new_fields[field].get(key):
                        verb = "removed" if key not in new_fields[field] else "added" if key not in old_fields[field] else "changed"
                        messages.append(f"Rule {verb}: {field}.{key}")
        for section in ("policies", "code_tables", "sources"):
            left, right = before.get(section, {}), after.get(section, {})
            for key in sorted(left.keys() | right.keys()):
                if left.get(key) != right.get(key):
                    verb = "removed" if key not in right else "added" if key not in left else "changed"
                    messages.append(f"Rule {verb}: {section}.{key}")
        return messages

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

    def checker_analytics(self, actor, *, batches_only=False):
        with self.store.transaction() as ledger:
            identity = self._actor(ledger, actor, "decide")
            if batches_only:
                if not getattr(actor, "user", None) or workspace_for(actor) != "checker":
                    raise Refused("Batch review analytics require a Checker")
                return checker_batch_dashboard(ledger, identity, datetime.now(timezone.utc).date())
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
            now = datetime.now(timezone.utc)
            dashboard = checker_dashboard(queue, now)
            if getattr(actor, "user", None) and workspace_for(actor) == "checker":
                dashboard["batch_activity"] = batch_review_activity(ledger, identity, now.date())
            return dashboard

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

    def suggest_alias(self, actor, label, source=None, comparison=None):
        """Return a read-only suggestion against the active ruleset."""
        with self.store.transaction() as ledger:
            self._actor(ledger, actor, "propose")
            active = self._ruleset(ledger)
            return {**rank_alias(active["raw"], label, source, comparison), "base_hash": active["hash"]}

    def propose_alias(self, actor, label, field, base_hash, source=None, comparison=None):
        """Submit a selected suggestion to Rule Replay without altering the live rules."""
        if isinstance(actor, Agent):
            raise Refused("A signed-in person must select an alias suggestion")
        with self.store.transaction(write=True) as ledger:
            self._actor(ledger, actor, "propose")
            active = self._ruleset(ledger)
            if active["hash"] != base_hash:
                raise ValueError("Active rules changed. Request a fresh alias suggestion.")
            candidate, suggestion = propose_alias_change(active["raw"], label=label, source=source, field=field, comparison=comparison)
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
                    "generation": entry["body"].get("generation"), "batch_replay": entry["body"].get("batch_replay"),
                    "selected_by": sorted({e["actor"] for e in selections} | set(entry["body"].get("prior_selectors", [])))}

    @staticmethod
    def _proposal_title(body, alias):
        if body["baseline"]:
            return "Publish the initial validation rules"
        replay = body.get("batch_replay") or {}
        if replay.get("kind") == "Field alias":
            return f'Map “{replay["label"]}” to {replay["field"]} in actual results'
        if replay.get("kind") == "Leading zeros":
            return f'Pad {replay["field"]} to {replay["width"]} digits with leading zeros'
        if alias:
            field = alias.get("selected_field") or alias.get("recommended_field")
            if alias.get("label") and field:
                return f'Map “{alias["label"]}” to {field}'
        changes = [c for c in body.get("changes", []) if c.get("path") and c["path"] != "ruleset_version"]
        if changes:
            path = changes[0]["path"]
            parts = path.split(".")
            if path.startswith("sources.evidence.columns."):
                title = f'Update evidence register mapping for {parts[-1]}'
            elif len(parts) >= 3 and parts[0] == "fields":
                title = f'Update {parts[2].replace("_", " ")} for {parts[1]}'
            else:
                title = f'Update {path}'
            if len(changes) == 1 and isinstance(changes[0].get("to"), (str, int, float)):
                return f'{title} to {changes[0]["to"]}'
            return title if len(changes) == 1 else f'{title} and {len(changes)-1} more changes'
        version = body.get("raw", {}).get("ruleset_version")
        return f"Publish validation rules version {version}" if version else "Publish revised validation rules"

    def list_proposals(self, actor):
        with self.store.transaction() as ledger:
            identity = self._actor(ledger, actor, "list_proposals")
            reviewed = {e["body"]["proposal_id"] for e in ledger.events("rule_reviewed") if e["actor"] == identity}
            selected = {e["body"]["proposal_id"] for e in ledger.events("rule_selected") if e["actor"] == identity}
            active = active_ruleset(ledger)
            output = []
            current_inputs = {}
            for entry in ledger.events("rule_proposed"):
                pid, body = entry["record_id"], entry["body"]
                status = proposal_state(ledger, pid)[1]
                alias = body.get("alias_suggestion")
                group = "history"
                if status == "pending":
                    source = "batch" if body.get("batch_replay") else "configured"
                    if source not in current_inputs:
                        try:
                            current_inputs[source] = (batch_replay.scope(self, ledger, active)[0]
                                                      if source == "batch" and active else digest(self._capture()))
                        except (ValueError, OSError):
                            current_inputs[source] = None
                    saved = body["batch_replay"]["scope"] if source == "batch" else digest(body.get("snapshot"))
                    if (body["base_hash"] != (active["hash"] if active else None)
                            or body["engine_hash"] != self.ports.engine_hash or body.get("generation")
                            or saved != current_inputs[source]):
                        group = "stale"
                    elif (entry["actor"] == identity or pid in selected or pid in reviewed
                          or identity in body.get("prior_selectors", [])):
                        group = "independent"
                    else:
                        group = "pending"
                output.append({"proposal_id": pid, "author": entry["actor"], "hash": body["hash"],
                               "baseline": body["baseline"], "status": status, "review_group": group,
                               "title": self._proposal_title(body, alias), "at": entry["at"],
                               "version": body.get("raw", {}).get("ruleset_version"),
                               "kind": "ML alias" if alias else (body.get("batch_replay") or
                                       body.get("generation", {})).get("kind", "Rule change")})
            return output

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
                    or proposal["engine_hash"] != self.ports.engine_hash):
                raise ValueError("The published rules or validation engine changed. A fresh replay is required.")
            if proposal.get("batch_replay"):
                report = proposal["batch_replay"]
                if not report["qualifies"] or batch_replay.scope(self, ledger, active)[0] != report["scope"]:
                    raise ValueError("Batch inputs or evidence changed. Wait for the automatic replay.")
            elif proposal.get("generation"):
                raise ValueError("This automatic proposal predates batch replay and must be reassessed.")
            else:
                if digest(self._capture()) != digest(proposal["snapshot"]):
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
