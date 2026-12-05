# Ruleset approval records

The application records approvals in SQLite. Keep this directory free of pre-approved demo identities. Runtime approvals refer to the exact proposal and ruleset hash.

- `rule_proposed` records the proposed ruleset hash, the active base hash, and the reviewed replay diff.
- `rule_reviewed` records the proposal ID and the reviewer's authenticated staff ID and timestamp through the audit ledger.
- `ruleset_published` records the proposal ID, ruleset hash, reviewer IDs, and whether the Core classified the publication as stricter-only. The baseline requires two different authenticated reviewers, neither of whom authored the proposal. Agent proposals require a human reviewer even when Core classifies them as stricter.

The Data lane supplies `code/config/ruleset.yaml`. Use `mcv --user USER import-baseline` to propose that file, and use `replay-proposal` and `approve-proposal` from the appropriate signed-in accounts. Later edits enter through `propose-inbox`. The active approved ruleset is read from the ledger, so editing the inbox file cannot change live validation on its own.
