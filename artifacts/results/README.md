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

For a source-aware ruleset, pass `--source SOURCE` to both alias commands. The proposal path accepts `fields.<field>.aliases` as either the prototype's global list or, for a source-aware field, a map from source names to alias lists, with `*` for shared aliases. Core's real parser still decides whether the proposed shape is valid. If the selected field cannot express source scope, the service refuses the proposal instead of adding an alias for every source.
