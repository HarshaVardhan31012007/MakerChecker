# Data contracts (contract_version 1)

JSON Schemas for what the engine and the application exchange (AGENTS.md section 9). Frozen after
phase 0: new **optional** fields only. Never rename, retype or remove a field.

- `field_result`, `case_result`: produced by `mcv.core.engine.validate`; the application adds `run_id`,
  `status`, `ruleset_state`, `engine_hash` and `result_hash` to a case result.
- `decision`, `audit_entry`, `proposal`: produced by the application and the store.
- `samples/REQ-1001.json` ... `REQ-1005.json`: the engine's case results for the five sample cases under
  the baseline ruleset. A test keeps them identical to the engine's output.
