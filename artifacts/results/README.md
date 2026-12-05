# Five-scenario results

- [`five-scenario-results.json`](five-scenario-results.json): the **live** run of all five cases through the
  app: baseline ruleset imported at first start, `validate --all` as `maker1`. Each result carries
  `engine_hash`, `ruleset_hash`, `input_hash` and `result_hash`, so `replay <run_id>` can reproduce it.
- `five-scenario-preview.json`: the earlier preview from the stub path (kept for reference).

| Case | Verdict | Finding |
|---|---|---|
| REQ-1001 | PASS | none |
| REQ-1002 | EXCEPTION | VALUE_MISMATCH |
| REQ-1003 | EXCEPTION | NOT_IMPLEMENTED |
| REQ-1004 | EXCEPTION | UNREQUESTED_CHANGE |
| REQ-1005 | EXCEPTION | EVIDENCE_MISSING |

Regenerate it from the repository root:

```bash
DEMO_PASSWORD=demo-only-uc01 MCV_DATA_DIR=$(mktemp -d) PYTHONPATH=code/src \
  python -m mcv --user maker1 validate --all --output artifacts/results/five-scenario-results.json
```

---

# Five-scenario results and Features handoff

`five-scenario-preview.json` is a synthetic preview generated with the existing validator in this checkout. Once the Core contracts are present, the preview entry point uses their five sample results. The preview cannot create a live run or accept a Checker decision.

From the repository root in PowerShell, using the local virtual environment:

```powershell
$env:PYTHONPATH = 'code/src'
.\.venv\Scripts\python.exe -m mcv validate --all --preview --output artifacts/results/five-scenario-preview.json
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m uvicorn mcv.api.main:app --host 127.0.0.1 --port 8080
```

When the lane handoffs are available and the baseline has been approved, use `python -m mcv --user USER validate --all --output artifacts/results/five-scenario-results.json` to generate the live results. For app-owned commands use `python -m mcv --help`. Docker uses `0.0.0.0` on port `8080` with its own health check.

### Integration

The UI can export `router` from `mcv.api.pages`. The app factory mounts it and exposes `request.app.state.service` and the separate `request.app.state.preview_results` callable. Pending Core/Data handoffs leave `service` unset. Use Core's signed-in actor for service calls. The `decide` method expects the `run_id` and `result_hash` from the case view. The Core duty callback receives the signed-in actor, the approved request header, and each submitting staff ID.

The service calls the Core and Data modules through the work split's named handoffs. The Core authorization callback receives the service operation name such as `submit`, `decide`, `approve_proposal`, or `export_csv` as its action. The backend tests use local fixture implementations of these handoffs to exercise the workflow. At startup the real service requires Core's `get_key("audit")`, core lock, and known-answer checks. Source storage in this slice contains synthetic snapshots. Core owns storage encryption and masking.

### Alias suggestions and Rule Replay

Try a read-only recommendation from the repository root with `PYTHONPATH` set as above:

```powershell
.\.venv\Scripts\python.exe -m mcv suggest-alias 'Settlement Rtg' --preview
.\.venv\Scripts\python.exe -m mcv suggest-alias 'Settlement Method' --preview
```

The first label suggests `settlement_routing`. The second abstains because it has competing field-name matches. The character n-gram TF-IDF ranker returns the closest known labels and similarity scores. It uses field names and configured aliases only. The scores are similarity measures, not probabilities.

When the live Core and Data handoffs and approved ruleset are available, run `mcv --user YOUR_USER suggest-alias LABEL`. Pass the returned `base_hash` and selected field to `mcv --user YOUR_USER propose-alias LABEL --field FIELD --base-hash HASH`. Use `mcv --user REVIEWER replay-proposal PROPOSAL_ID` to inspect the effect and `mcv --user REVIEWER approve-proposal PROPOSAL_ID` to publish. The signed-in reviewer must differ from the proposal author. Alias suggestions never publish automatically, and stale suggestions must be regenerated after the active rules change. The UI can call the equivalent `service.suggest_alias` and `service.propose_alias` methods.

For a source-aware ruleset, pass `--source request` or `--source change_log` to both alias commands. The proposed name is added to `fields.<field>.source_aliases.<source>` and the existing `aliases` list still applies to both sources. Core rejects collisions within each source and leaves an audit-only alias unrecognized on the request side.

The live integration test starts the actual Core service against a fresh database and copies the synthetic inputs before renaming an audit field. It signs in with the Core lane's simulated accounts, approves the baseline with two separate reviewers, then verifies that a source-scoped alias changes the seeded verdict only after independent approval. Run `python -m pytest -q code/test/app/test_live_core_integration.py` for this test. For a manually configured Windows demo, supply `MCV_DATA_DIR`, a process-local `DEMO_PASSWORD`, and an `AUDIT_HMAC_KEY` of at least 32 bytes. Core's private key-file fallback uses POSIX file permissions.

### Live suggestions from a case

After validating the source files, start from a case with an `UNKNOWN_FIELD` audit finding:

```powershell
python -m mcv --user YOUR_USER suggest-case-aliases REQ-1001
python -m mcv --user YOUR_USER propose-case-alias REQ-1001 'Settlement Rtg' --field settlement_routing --run-id RUN --result-hash HASH
python -m mcv --user REVIEWER replay-proposal PROPOSAL_ID
python -m mcv --user REVIEWER approve-proposal PROPOSAL_ID
```

Use the exact `finding_label`, `run_id`, and `result_hash` returned by the first command. The example label appears in the integration test's modified synthetic audit input. The suggestion includes audit event references and excludes underlying values. A superseded run, changed source snapshot, or label absent from the selected finding requires another validation. A proposal records the originating case, result fingerprint, and audit events so the independent reviewer can see where it came from.

UI callers can use `service.suggest_case_aliases(actor, request_id)` and `service.propose_case_alias(actor, request_id, label, field, run_id, result_hash)` with the signed-in actor. These calls cover audit labels. Request-side aliases still go through the separate manual review path.

### Maker and Checker analytics

On a ready app, use `python -m mcv --user YOUR_USER maker-analytics` or `python -m mcv --user YOUR_USER checker-analytics`. The UI uses `service.maker_analytics(actor)` and `service.checker_analytics(actor)` with the signed-in account.

- The Maker sees their own accepted submissions and their current case statuses. Intake failures are recorded separately with stable reasons. A source that could not be read counts as incomplete intake. A missing document in a completed validation remains a case finding.
- The Checker sees completed, pending cases they may independently review, oldest validation first. Groups show both the number of findings and the number of distinct requests, with request IDs for drill-down. The queue excludes self-review, stale results, unavailable request headers, and cases the signed-in person has already decided.
