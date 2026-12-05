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
