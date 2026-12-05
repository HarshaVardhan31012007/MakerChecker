-- mcv.store schema v1: one SQLite file in DATA_DIR (WAL).
--
-- Idempotent: every statement is IF NOT EXISTS, so migrate() can run on every start.
-- Timestamps are TEXT, ISO 8601 UTC. JSON columns hold canonical JSON.
-- Every trigger message starts with a stable code ('append-only: <table>' or 'refused: <reason>');
-- the store raises Refused(code) and the app maps the code to HTTP 403 / CLI exit 3.
--
-- Append-only: users, submissions, snapshot_fields, rulesets, ruleset_activations,
--              runs, results, findings, decisions, audit_log.
-- Mutable, only as stated: cases (latest_result_hash, status, updated_at);
--                          proposals (state, reviewer_id, replay_json, decided_at).
--
-- Never stored: the answer columns of expected-results.md. No column here carries their names.

-- ============================================================================ tables

CREATE TABLE IF NOT EXISTS users (
    user_id        TEXT PRIMARY KEY,
    username       TEXT NOT NULL UNIQUE,
    staff_id       TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(staff_id) BETWEEN 1 AND 32 AND staff_id NOT GLOB '*[^A-Za-z0-9_-]*'),  -- canonical: no spaces or look-alikes
    role           TEXT NOT NULL CHECK (role IN ('OPERATOR', 'ADMIN')),
    actor_type     TEXT NOT NULL DEFAULT 'person' CHECK (actor_type IN ('person', 'agent')),
    password_hash  TEXT NOT NULL,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS submissions (
    submission_id       TEXT PRIMARY KEY,               -- the idempotency key
    request_id          TEXT NOT NULL,
    customer_id         TEXT NOT NULL,
    submitted_by        TEXT NOT NULL REFERENCES users (user_id),
    requestor_staff_id  TEXT NOT NULL CHECK (length(requestor_staff_id) BETWEEN 1 AND 32 AND requestor_staff_id NOT GLOB '*[^A-Za-z0-9_-]*'),  -- request header (duty check)
    approver_staff_id   TEXT NOT NULL CHECK (length(approver_staff_id) BETWEEN 1 AND 32 AND approver_staff_id NOT GLOB '*[^A-Za-z0-9_-]*'),  -- request header (duty check)
    snapshot_hash       TEXT NOT NULL CHECK (snapshot_hash GLOB 'sha256:*'),
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshot_fields (
    submission_id      TEXT NOT NULL REFERENCES submissions (submission_id),
    line_id            TEXT NOT NULL,
    field              TEXT NOT NULL,
    action             TEXT NOT NULL CHECK (action IN ('UPDATE', 'ADD', 'DELETE')),
    old_value_raw      TEXT,                            -- raw, never normalised
    new_value_raw      TEXT,                            -- raw, never normalised
    evidence_required  INTEGER NOT NULL CHECK (evidence_required IN (0, 1)),
    second_approval    INTEGER NOT NULL CHECK (second_approval IN (0, 1)),
    source_row         TEXT NOT NULL,                   -- e.g. 'request_change_id 4'
    PRIMARY KEY (submission_id, line_id)
);

CREATE TABLE IF NOT EXISTS rulesets (                   -- approved rulesets only; never edited
    ruleset_hash     TEXT PRIMARY KEY CHECK (ruleset_hash GLOB 'sha256:*'),
    ruleset_version  TEXT NOT NULL,
    schema_version   TEXT NOT NULL,
    canonical_json   TEXT NOT NULL,
    proposal_id      TEXT REFERENCES proposals (proposal_id),   -- NULL: the baseline
    approved_by      TEXT REFERENCES users (user_id),           -- NULL: auto-published (or the baseline)
    approval_record  TEXT,                                       -- the baseline's two-person record
    created_at       TEXT NOT NULL,
    CHECK (proposal_id IS NOT NULL OR approval_record IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS ruleset_activations (        -- active ruleset = highest activation_id
    activation_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    ruleset_hash   TEXT NOT NULL REFERENCES rulesets (ruleset_hash),
    reason         TEXT NOT NULL CHECK (reason IN ('BASELINE_IMPORT', 'APPROVED', 'AUTO_PUBLISHED', 'REVERTED')),
    actor_id       TEXT REFERENCES users (user_id),
    at             TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS proposals (
    proposal_id            TEXT PRIMARY KEY,
    author_id              TEXT NOT NULL REFERENCES users (user_id),
    author_type            TEXT NOT NULL CHECK (author_type IN ('person', 'agent')),
    base_ruleset_hash      TEXT NOT NULL REFERENCES rulesets (ruleset_hash),
    proposed_ruleset_hash  TEXT NOT NULL CHECK (proposed_ruleset_hash GLOB 'sha256:*'),
    proposed_json          TEXT NOT NULL,
    changes_json           TEXT NOT NULL,               -- [{path, from, to}]
    direction              TEXT NOT NULL CHECK (direction IN ('STRICTER', 'LOOSER')),
    replay_json            TEXT,
    state                  TEXT NOT NULL CHECK (state IN ('PROPOSED', 'APPROVED', 'REJECTED', 'AUTO_PUBLISHED', 'REVERTED')),
    reviewer_id            TEXT REFERENCES users (user_id),
    created_at             TEXT NOT NULL,
    decided_at             TEXT
);

CREATE TABLE IF NOT EXISTS runs (
    run_id          TEXT PRIMARY KEY,
    submission_id   TEXT REFERENCES submissions (submission_id),   -- NULL for validate --all
    ruleset_hash    TEXT NOT NULL,
    ruleset_state   TEXT NOT NULL CHECK (ruleset_state IN ('APPROVED', 'UNAPPROVED')),
    proposal_id     TEXT REFERENCES proposals (proposal_id),       -- set for previews
    engine_version  TEXT NOT NULL,
    engine_hash     TEXT NOT NULL,
    input_hash      TEXT NOT NULL,
    started_by      TEXT NOT NULL REFERENCES users (user_id),
    started_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS results (                    -- one CaseResult per case per run
    result_hash        TEXT PRIMARY KEY CHECK (result_hash GLOB 'sha256:*'),
    run_id             TEXT NOT NULL REFERENCES runs (run_id),
    request_id         TEXT NOT NULL,
    verdict            TEXT NOT NULL CHECK (verdict IN ('PASS', 'EXCEPTION', 'INCOMPLETE')),
    required_checkers  INTEGER NOT NULL CHECK (required_checkers >= 1),
    summary_json       TEXT NOT NULL,
    labels_json        TEXT NOT NULL,
    body_json          TEXT NOT NULL,                   -- the full CaseResult, contract v1
    created_at         TEXT NOT NULL,
    UNIQUE (run_id, request_id)
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    result_hash      TEXT NOT NULL REFERENCES results (result_hash),
    field            TEXT,                              -- NULL: a case finding
    code             TEXT NOT NULL,
    rule             TEXT NOT NULL,
    expected_raw     TEXT,
    expected_norm    TEXT,
    actual_raw       TEXT,
    actual_norm      TEXT,
    expected_source  TEXT,
    actual_source    TEXT
);

CREATE TABLE IF NOT EXISTS cases (                      -- the only mutable pointer; history is in audit_log
    request_id          TEXT PRIMARY KEY,
    customer_id         TEXT NOT NULL,
    latest_result_hash  TEXT NOT NULL REFERENCES results (result_hash),
    status              TEXT NOT NULL CHECK (status IN ('PENDING', 'APPROVED', 'INVESTIGATE')),
    updated_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS decisions (
    decision_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    result_hash       TEXT NOT NULL REFERENCES results (result_hash),
    checker_id        TEXT NOT NULL REFERENCES users (user_id),
    checker_staff_id  TEXT NOT NULL COLLATE NOCASE,
    decision          TEXT NOT NULL CHECK (decision IN ('APPROVE', 'INVESTIGATE')),
    note              TEXT,
    audit_seq         INTEGER NOT NULL UNIQUE REFERENCES audit_log (seq),
    decided_at        TEXT NOT NULL,
    UNIQUE (result_hash, checker_staff_id)
);

CREATE TABLE IF NOT EXISTS audit_log (
    seq           INTEGER PRIMARY KEY,                  -- contiguous from 1, assigned inside the transaction
    at            TEXT NOT NULL CHECK (at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]*Z'),
    actor_id      TEXT REFERENCES users (user_id),      -- NULL for system events
    actor_type    TEXT NOT NULL CHECK (actor_type IN ('person', 'agent', 'system')),
    action        TEXT NOT NULL,                        -- add-only constant set in audit.py
    object        TEXT NOT NULL,
    details_hash  TEXT NOT NULL CHECK (details_hash GLOB 'sha256:*'),
    prev          TEXT NOT NULL,
    entry         TEXT NOT NULL UNIQUE CHECK (entry GLOB 'hmac:*'),
    CHECK ((actor_id IS NULL) = (actor_type = 'system'))
);

-- ============================================================================ indexes

CREATE INDEX IF NOT EXISTS ix_snapshot_fields_submission ON snapshot_fields (submission_id);
CREATE INDEX IF NOT EXISTS ix_submissions_request ON submissions (request_id);
CREATE INDEX IF NOT EXISTS ix_runs_submission ON runs (submission_id);
CREATE INDEX IF NOT EXISTS ix_runs_proposal ON runs (proposal_id);
CREATE INDEX IF NOT EXISTS ix_results_request ON results (request_id);
CREATE INDEX IF NOT EXISTS ix_findings_result ON findings (result_hash);
CREATE INDEX IF NOT EXISTS ix_decisions_result ON decisions (result_hash);
CREATE INDEX IF NOT EXISTS ix_activations_ruleset ON ruleset_activations (ruleset_hash);
CREATE INDEX IF NOT EXISTS ix_proposals_state ON proposals (state);
CREATE INDEX IF NOT EXISTS ix_rulesets_proposal ON rulesets (proposal_id);
CREATE INDEX IF NOT EXISTS ix_audit_action ON audit_log (action);

-- ============================================================================ append-only

CREATE TRIGGER IF NOT EXISTS users_no_update BEFORE UPDATE ON users
BEGIN SELECT RAISE(ABORT, 'append-only: users'); END;
CREATE TRIGGER IF NOT EXISTS users_no_delete BEFORE DELETE ON users
BEGIN SELECT RAISE(ABORT, 'append-only: users'); END;

CREATE TRIGGER IF NOT EXISTS submissions_no_update BEFORE UPDATE ON submissions
BEGIN SELECT RAISE(ABORT, 'append-only: submissions'); END;
CREATE TRIGGER IF NOT EXISTS submissions_no_delete BEFORE DELETE ON submissions
BEGIN SELECT RAISE(ABORT, 'append-only: submissions'); END;

CREATE TRIGGER IF NOT EXISTS snapshot_fields_no_update BEFORE UPDATE ON snapshot_fields
BEGIN SELECT RAISE(ABORT, 'append-only: snapshot_fields'); END;
CREATE TRIGGER IF NOT EXISTS snapshot_fields_no_delete BEFORE DELETE ON snapshot_fields
BEGIN SELECT RAISE(ABORT, 'append-only: snapshot_fields'); END;

CREATE TRIGGER IF NOT EXISTS rulesets_no_update BEFORE UPDATE ON rulesets
BEGIN SELECT RAISE(ABORT, 'append-only: rulesets'); END;
CREATE TRIGGER IF NOT EXISTS rulesets_no_delete BEFORE DELETE ON rulesets
BEGIN SELECT RAISE(ABORT, 'append-only: rulesets'); END;

CREATE TRIGGER IF NOT EXISTS ruleset_activations_no_update BEFORE UPDATE ON ruleset_activations
BEGIN SELECT RAISE(ABORT, 'append-only: ruleset_activations'); END;
CREATE TRIGGER IF NOT EXISTS ruleset_activations_no_delete BEFORE DELETE ON ruleset_activations
BEGIN SELECT RAISE(ABORT, 'append-only: ruleset_activations'); END;

CREATE TRIGGER IF NOT EXISTS runs_no_update BEFORE UPDATE ON runs
BEGIN SELECT RAISE(ABORT, 'append-only: runs'); END;
CREATE TRIGGER IF NOT EXISTS runs_no_delete BEFORE DELETE ON runs
BEGIN SELECT RAISE(ABORT, 'append-only: runs'); END;

CREATE TRIGGER IF NOT EXISTS results_no_update BEFORE UPDATE ON results
BEGIN SELECT RAISE(ABORT, 'append-only: results'); END;
CREATE TRIGGER IF NOT EXISTS results_no_delete BEFORE DELETE ON results
BEGIN SELECT RAISE(ABORT, 'append-only: results'); END;

CREATE TRIGGER IF NOT EXISTS findings_no_update BEFORE UPDATE ON findings
BEGIN SELECT RAISE(ABORT, 'append-only: findings'); END;
CREATE TRIGGER IF NOT EXISTS findings_no_delete BEFORE DELETE ON findings
BEGIN SELECT RAISE(ABORT, 'append-only: findings'); END;

CREATE TRIGGER IF NOT EXISTS decisions_no_update BEFORE UPDATE ON decisions
BEGIN SELECT RAISE(ABORT, 'append-only: decisions'); END;
CREATE TRIGGER IF NOT EXISTS decisions_no_delete BEFORE DELETE ON decisions
BEGIN SELECT RAISE(ABORT, 'append-only: decisions'); END;

CREATE TRIGGER IF NOT EXISTS audit_log_no_update BEFORE UPDATE ON audit_log
BEGIN SELECT RAISE(ABORT, 'append-only: audit_log'); END;
CREATE TRIGGER IF NOT EXISTS audit_log_no_delete BEFORE DELETE ON audit_log
BEGIN SELECT RAISE(ABORT, 'append-only: audit_log'); END;

-- INSERT OR REPLACE deletes a conflicting row without firing DELETE triggers (unless
-- recursive_triggers is on), so every insert trigger first refuses a row that already exists.
-- Tables with a guard trigger do this as the guard's first statement.
CREATE TRIGGER IF NOT EXISTS users_no_replace BEFORE INSERT ON users
BEGIN
    SELECT RAISE(ABORT, 'append-only: users')
     WHERE EXISTS (SELECT 1 FROM users WHERE user_id = NEW.user_id OR username = NEW.username
                                         OR staff_id = NEW.staff_id);
END;
CREATE TRIGGER IF NOT EXISTS snapshot_fields_no_replace BEFORE INSERT ON snapshot_fields
BEGIN
    SELECT RAISE(ABORT, 'append-only: snapshot_fields')
     WHERE EXISTS (SELECT 1 FROM snapshot_fields WHERE submission_id = NEW.submission_id AND line_id = NEW.line_id);
    -- once a run has used the submission, its snapshot is what was checked; no line is added after
    SELECT RAISE(ABORT, 'refused: submission frozen')
     WHERE EXISTS (SELECT 1 FROM runs WHERE submission_id = NEW.submission_id);
END;
CREATE TRIGGER IF NOT EXISTS findings_no_replace BEFORE INSERT ON findings
BEGIN
    SELECT RAISE(ABORT, 'append-only: findings')
     WHERE EXISTS (SELECT 1 FROM findings WHERE finding_id = NEW.finding_id);
END;

CREATE TRIGGER IF NOT EXISTS cases_no_delete BEFORE DELETE ON cases
BEGIN SELECT RAISE(ABORT, 'refused: delete not allowed'); END;
CREATE TRIGGER IF NOT EXISTS proposals_no_delete BEFORE DELETE ON proposals
BEGIN SELECT RAISE(ABORT, 'refused: delete not allowed'); END;

-- ============================================================================ audit_log

-- seq is contiguous and prev links to the previous entry ('genesis' for seq 1).
-- The HMAC itself can only be checked with the key, by verify().
CREATE TRIGGER IF NOT EXISTS audit_log_chain BEFORE INSERT ON audit_log
BEGIN
    SELECT RAISE(ABORT, 'append-only: audit_log')
     WHERE EXISTS (SELECT 1 FROM audit_log WHERE seq = NEW.seq OR entry = NEW.entry);
    SELECT RAISE(ABORT, 'refused: audit seq')
     WHERE NEW.seq IS NOT (SELECT COALESCE(MAX(seq), 0) + 1 FROM audit_log);
    SELECT RAISE(ABORT, 'refused: audit prev')
     WHERE NEW.prev IS NOT COALESCE((SELECT entry FROM audit_log ORDER BY seq DESC LIMIT 1), 'genesis');
    SELECT RAISE(ABORT, 'refused: audit actor')
     WHERE NEW.actor_id IS NOT NULL
       AND NEW.actor_type IS NOT (SELECT actor_type FROM users WHERE user_id = NEW.actor_id);
END;

-- ============================================================================ submissions

-- Only an Operator person submits (AGENTS.md 11.1: Admin no, agent no).
CREATE TRIGGER IF NOT EXISTS submissions_submitter BEFORE INSERT ON submissions
BEGIN
    SELECT RAISE(ABORT, 'append-only: submissions')
     WHERE EXISTS (SELECT 1 FROM submissions WHERE submission_id = NEW.submission_id);
    SELECT RAISE(ABORT, 'refused: submitter not an operator')
     WHERE NOT EXISTS (SELECT 1 FROM users
                        WHERE user_id = NEW.submitted_by AND role = 'OPERATOR' AND actor_type = 'person');
END;

-- ============================================================================ rulesets

CREATE TRIGGER IF NOT EXISTS rulesets_guard BEFORE INSERT ON rulesets
BEGIN
    SELECT RAISE(ABORT, 'append-only: rulesets')
     WHERE EXISTS (SELECT 1 FROM rulesets WHERE ruleset_hash = NEW.ruleset_hash);
    SELECT RAISE(ABORT, 'refused: ruleset differs from proposal')
     WHERE NEW.proposal_id IS NOT NULL
       AND NEW.ruleset_hash IS NOT (SELECT proposed_ruleset_hash FROM proposals WHERE proposal_id = NEW.proposal_id);
    SELECT RAISE(ABORT, 'refused: self review')
     WHERE NEW.approved_by IS NOT NULL
       AND NEW.approved_by = (SELECT author_id FROM proposals WHERE proposal_id = NEW.proposal_id);
    SELECT RAISE(ABORT, 'refused: agent cannot approve')
     WHERE NEW.approved_by IS NOT NULL
       AND (SELECT actor_type FROM users WHERE user_id = NEW.approved_by) IS NOT 'person';
    SELECT RAISE(ABORT, 'refused: reviewer not admin')
     WHERE NEW.approved_by IS NOT NULL
       AND (SELECT role FROM users WHERE user_id = NEW.approved_by) IS NOT 'ADMIN';
    -- auto-published (proposal, no approver): only a person's stricter-only change
    SELECT RAISE(ABORT, 'refused: agent proposal cannot auto-publish')
     WHERE NEW.proposal_id IS NOT NULL AND NEW.approved_by IS NULL
       AND (SELECT author_type FROM proposals WHERE proposal_id = NEW.proposal_id) IS NOT 'person';
    SELECT RAISE(ABORT, 'refused: looser change cannot auto-publish')
     WHERE NEW.proposal_id IS NOT NULL AND NEW.approved_by IS NULL
       AND (SELECT direction FROM proposals WHERE proposal_id = NEW.proposal_id) IS NOT 'STRICTER';
    -- one baseline, carrying a two-person approval record ({"approvers": [..at least two..]})
    SELECT RAISE(ABORT, 'refused: baseline exists')
     WHERE NEW.proposal_id IS NULL AND EXISTS (SELECT 1 FROM rulesets WHERE proposal_id IS NULL);
    SELECT RAISE(ABORT, 'refused: approval record')
     WHERE NEW.proposal_id IS NULL
       AND (CASE WHEN json_valid(NEW.approval_record)
                 THEN COALESCE(json_array_length(NEW.approval_record, '$.approvers'), 0) ELSE 0 END) < 2;
    -- a proposal's ruleset is stored only once the proposal is approved by that reviewer, or auto-published
    SELECT RAISE(ABORT, 'refused: proposal not approved')
     WHERE NEW.proposal_id IS NOT NULL
       AND NOT EXISTS (SELECT 1 FROM proposals p WHERE p.proposal_id = NEW.proposal_id
                          AND ((NEW.approved_by IS NOT NULL AND p.state = 'APPROVED' AND p.reviewer_id = NEW.approved_by)
                            OR (NEW.approved_by IS NULL AND p.state = 'AUTO_PUBLISHED')));
END;

CREATE TRIGGER IF NOT EXISTS ruleset_activations_guard BEFORE INSERT ON ruleset_activations
BEGIN
    SELECT RAISE(ABORT, 'append-only: ruleset_activations')
     WHERE EXISTS (SELECT 1 FROM ruleset_activations WHERE activation_id = NEW.activation_id);
    SELECT RAISE(ABORT, 'refused: activation reason')
     WHERE (NEW.reason = 'BASELINE_IMPORT'
            AND ((SELECT proposal_id FROM rulesets WHERE ruleset_hash = NEW.ruleset_hash) IS NOT NULL
                 OR EXISTS (SELECT 1 FROM ruleset_activations)))
        OR (NEW.reason = 'APPROVED'
            AND NOT EXISTS (SELECT 1 FROM rulesets r JOIN proposals p ON p.proposal_id = r.proposal_id
                             WHERE r.ruleset_hash = NEW.ruleset_hash AND r.approved_by IS NOT NULL
                               AND p.state = 'APPROVED'))
        OR (NEW.reason = 'AUTO_PUBLISHED'
            AND NOT EXISTS (SELECT 1 FROM rulesets r JOIN proposals p ON p.proposal_id = r.proposal_id
                             WHERE r.ruleset_hash = NEW.ruleset_hash AND r.approved_by IS NULL
                               AND p.state = 'AUTO_PUBLISHED'))
        -- a revert lands only on the baseline or a human-approved ruleset that was not itself reverted
        OR (NEW.reason = 'REVERTED'
            AND NOT EXISTS (SELECT 1 FROM rulesets r LEFT JOIN proposals p ON p.proposal_id = r.proposal_id
                             WHERE r.ruleset_hash = NEW.ruleset_hash
                               AND (r.proposal_id IS NULL OR (r.approved_by IS NOT NULL AND p.state = 'APPROVED'))));
    -- a proposal goes live only on top of the ruleset it was made against
    SELECT RAISE(ABORT, 'refused: stale proposal')
     WHERE NEW.reason IN ('APPROVED', 'AUTO_PUBLISHED')
       AND (SELECT p.base_ruleset_hash FROM rulesets r JOIN proposals p ON p.proposal_id = r.proposal_id
             WHERE r.ruleset_hash = NEW.ruleset_hash)
           IS NOT (SELECT ruleset_hash FROM ruleset_activations ORDER BY activation_id DESC LIMIT 1);
    SELECT RAISE(ABORT, 'refused: revert needs admin')
     WHERE NEW.reason = 'REVERTED'
       AND NOT EXISTS (SELECT 1 FROM users WHERE user_id = NEW.actor_id AND role = 'ADMIN' AND actor_type = 'person');
END;

-- ============================================================================ proposals

CREATE TRIGGER IF NOT EXISTS proposals_insert BEFORE INSERT ON proposals
BEGIN
    SELECT RAISE(ABORT, 'refused: proposal exists')
     WHERE EXISTS (SELECT 1 FROM proposals WHERE proposal_id = NEW.proposal_id);
    SELECT RAISE(ABORT, 'refused: new proposal must be proposed')
     WHERE NEW.state IS NOT 'PROPOSED' OR NEW.reviewer_id IS NOT NULL OR NEW.decided_at IS NOT NULL;
    SELECT RAISE(ABORT, 'refused: author type mismatch')
     WHERE NEW.author_type IS NOT (SELECT actor_type FROM users WHERE user_id = NEW.author_id);
END;

-- One BEFORE UPDATE trigger per table: SQLite does not promise an order between triggers,
-- so every check lives in one body, in the order the codes should win.
CREATE TRIGGER IF NOT EXISTS proposals_update BEFORE UPDATE ON proposals
BEGIN
    -- only state, reviewer_id, replay_json and decided_at may change
    SELECT RAISE(ABORT, 'refused: proposal columns fixed')
     WHERE NEW.proposal_id IS NOT OLD.proposal_id OR NEW.author_id IS NOT OLD.author_id
        OR NEW.author_type IS NOT OLD.author_type OR NEW.base_ruleset_hash IS NOT OLD.base_ruleset_hash
        OR NEW.proposed_ruleset_hash IS NOT OLD.proposed_ruleset_hash OR NEW.proposed_json IS NOT OLD.proposed_json
        OR NEW.changes_json IS NOT OLD.changes_json OR NEW.direction IS NOT OLD.direction
        OR NEW.created_at IS NOT OLD.created_at;
    -- state moves forward only
    SELECT RAISE(ABORT, 'refused: proposal state')
     WHERE NEW.state IS NOT OLD.state
       AND NOT ((OLD.state = 'PROPOSED' AND NEW.state IN ('APPROVED', 'REJECTED', 'AUTO_PUBLISHED'))
             OR (OLD.state IN ('APPROVED', 'AUTO_PUBLISHED') AND NEW.state = 'REVERTED'));
    SELECT RAISE(ABORT, 'refused: decided_at without a state change')
     WHERE NEW.decided_at IS NOT OLD.decided_at AND NEW.state IS OLD.state;
    SELECT RAISE(ABORT, 'refused: replay after decision')
     WHERE NEW.replay_json IS NOT OLD.replay_json AND OLD.state IS NOT 'PROPOSED';
    SELECT RAISE(ABORT, 'refused: reviewer fixed')
     WHERE OLD.reviewer_id IS NOT NULL AND NEW.reviewer_id IS NOT OLD.reviewer_id;
    SELECT RAISE(ABORT, 'refused: self review')
     WHERE NEW.reviewer_id IS NOT NULL AND NEW.reviewer_id = NEW.author_id;
    SELECT RAISE(ABORT, 'refused: reviewer required')
     WHERE NEW.state IS NOT OLD.state AND NEW.state IN ('APPROVED', 'REJECTED') AND NEW.reviewer_id IS NULL;
    SELECT RAISE(ABORT, 'refused: agent cannot approve')
     WHERE NEW.reviewer_id IS NOT NULL
       AND (SELECT actor_type FROM users WHERE user_id = NEW.reviewer_id) IS NOT 'person';
    SELECT RAISE(ABORT, 'refused: reviewer not admin')
     WHERE NEW.state IS NOT OLD.state AND NEW.state = 'APPROVED'
       AND (SELECT role FROM users WHERE user_id = NEW.reviewer_id) IS NOT 'ADMIN';
    SELECT RAISE(ABORT, 'refused: auto-publish has no reviewer')
     WHERE NEW.state = 'AUTO_PUBLISHED' AND NEW.reviewer_id IS NOT NULL;
    SELECT RAISE(ABORT, 'refused: agent proposal cannot auto-publish')
     WHERE NEW.state = 'AUTO_PUBLISHED' AND OLD.state IS NOT 'AUTO_PUBLISHED' AND NEW.author_type = 'agent';
    SELECT RAISE(ABORT, 'refused: looser change cannot auto-publish')
     WHERE NEW.state = 'AUTO_PUBLISHED' AND OLD.state IS NOT 'AUTO_PUBLISHED' AND NEW.direction IS NOT 'STRICTER';
END;

-- ============================================================================ runs and results

CREATE TRIGGER IF NOT EXISTS runs_guard BEFORE INSERT ON runs
BEGIN
    SELECT RAISE(ABORT, 'append-only: runs')
     WHERE EXISTS (SELECT 1 FROM runs WHERE run_id = NEW.run_id);
    SELECT RAISE(ABORT, 'refused: unknown ruleset')
     WHERE NEW.ruleset_state = 'APPROVED'
       AND NOT EXISTS (SELECT 1 FROM rulesets WHERE ruleset_hash = NEW.ruleset_hash);
    -- results under any ruleset other than the active one are previews (I6)
    SELECT RAISE(ABORT, 'refused: ruleset not active')
     WHERE NEW.ruleset_state = 'APPROVED'
       AND NEW.ruleset_hash IS NOT (SELECT ruleset_hash FROM ruleset_activations
                                     ORDER BY activation_id DESC LIMIT 1);
    SELECT RAISE(ABORT, 'refused: preview needs proposal')
     WHERE NEW.ruleset_state = 'UNAPPROVED' AND NEW.proposal_id IS NULL;
END;

CREATE TRIGGER IF NOT EXISTS results_guard BEFORE INSERT ON results
BEGIN
    SELECT RAISE(ABORT, 'append-only: results')
     WHERE EXISTS (SELECT 1 FROM results WHERE result_hash = NEW.result_hash
                      OR (run_id = NEW.run_id AND request_id = NEW.request_id));
    SELECT RAISE(ABORT, 'refused: submission mismatch')
     WHERE EXISTS (SELECT 1 FROM runs r JOIN submissions s ON s.submission_id = r.submission_id
                    WHERE r.run_id = NEW.run_id AND s.request_id IS NOT NEW.request_id);
    -- I5: secondary_approval_required = 1 on the request raises required Checkers to 2
    SELECT RAISE(ABORT, 'refused: second approval waived')
     WHERE NEW.required_checkers < 2
       AND EXISTS (SELECT 1 FROM runs r JOIN snapshot_fields f ON f.submission_id = r.submission_id
                    WHERE r.run_id = NEW.run_id AND f.second_approval = 1);
END;

-- ============================================================================ cases

CREATE TRIGGER IF NOT EXISTS cases_insert BEFORE INSERT ON cases
BEGIN
    SELECT RAISE(ABORT, 'refused: case exists')
     WHERE EXISTS (SELECT 1 FROM cases WHERE request_id = NEW.request_id);
    SELECT RAISE(ABORT, 'refused: preview cannot be latest')
     WHERE (SELECT r.ruleset_state FROM results x JOIN runs r ON r.run_id = x.run_id
             WHERE x.result_hash = NEW.latest_result_hash) IS NOT 'APPROVED';
    SELECT RAISE(ABORT, 'refused: result for another case')
     WHERE (SELECT request_id FROM results WHERE result_hash = NEW.latest_result_hash) IS NOT NEW.request_id;
    SELECT RAISE(ABORT, 'refused: new case must be pending')
     WHERE NEW.status IS NOT 'PENDING';
END;

CREATE TRIGGER IF NOT EXISTS cases_update BEFORE UPDATE ON cases
BEGIN
    -- only latest_result_hash, status and updated_at may change
    SELECT RAISE(ABORT, 'refused: case columns fixed')
     WHERE NEW.request_id IS NOT OLD.request_id OR NEW.customer_id IS NOT OLD.customer_id;
    -- previews sit beside live results; they never replace them
    SELECT RAISE(ABORT, 'refused: preview cannot be latest')
     WHERE (SELECT r.ruleset_state FROM results x JOIN runs r ON r.run_id = x.run_id
             WHERE x.result_hash = NEW.latest_result_hash) IS NOT 'APPROVED';
    SELECT RAISE(ABORT, 'refused: result for another case')
     WHERE (SELECT request_id FROM results WHERE result_hash = NEW.latest_result_hash) IS NOT NEW.request_id;
    SELECT RAISE(ABORT, 'refused: result already reviewed')
     WHERE NEW.latest_result_hash IS NOT OLD.latest_result_hash
       AND EXISTS (SELECT 1 FROM decisions WHERE result_hash = NEW.latest_result_hash);
    -- a new result starts a new review (I8)
    SELECT RAISE(ABORT, 'refused: new result must be pending')
     WHERE NEW.latest_result_hash IS NOT OLD.latest_result_hash AND NEW.status IS NOT 'PENDING';
    -- the same result: status moves only from PENDING, and only when decisions justify it (I1)
    SELECT RAISE(ABORT, 'refused: case already decided')
     WHERE NEW.latest_result_hash IS OLD.latest_result_hash AND NEW.status IS NOT OLD.status
       AND OLD.status IS NOT 'PENDING';
    SELECT RAISE(ABORT, 'refused: not enough approvals')
     WHERE NEW.latest_result_hash IS OLD.latest_result_hash AND NEW.status = 'APPROVED'
       AND OLD.status IS NOT 'APPROVED'
       AND (SELECT COUNT(DISTINCT upper(checker_staff_id)) FROM decisions
             WHERE result_hash = NEW.latest_result_hash AND decision = 'APPROVE')
         < (SELECT required_checkers FROM results WHERE result_hash = NEW.latest_result_hash);
    SELECT RAISE(ABORT, 'refused: investigate decision exists')
     WHERE NEW.status = 'APPROVED' AND OLD.status IS NOT 'APPROVED'
       AND EXISTS (SELECT 1 FROM decisions
                    WHERE result_hash = NEW.latest_result_hash AND decision = 'INVESTIGATE');
    SELECT RAISE(ABORT, 'refused: no investigate decision')
     WHERE NEW.latest_result_hash IS OLD.latest_result_hash AND NEW.status = 'INVESTIGATE'
       AND OLD.status IS NOT 'INVESTIGATE'
       AND NOT EXISTS (SELECT 1 FROM decisions
                        WHERE result_hash = NEW.latest_result_hash AND decision = 'INVESTIGATE');
END;

-- ============================================================================ decisions

-- Defence in depth behind mcv.app's permission and duty checks. Order matters: the most
-- specific reason is reported first.
CREATE TRIGGER IF NOT EXISTS decisions_guard BEFORE INSERT ON decisions
BEGIN
    SELECT RAISE(ABORT, 'append-only: decisions')
     WHERE EXISTS (SELECT 1 FROM decisions WHERE decision_id = NEW.decision_id OR audit_seq = NEW.audit_seq);
    SELECT RAISE(ABORT, 'refused: unknown result')
     WHERE NOT EXISTS (SELECT 1 FROM results WHERE result_hash = NEW.result_hash);
    SELECT RAISE(ABORT, 'refused: unapproved result')
     WHERE (SELECT r.ruleset_state FROM results x JOIN runs r ON r.run_id = x.run_id
             WHERE x.result_hash = NEW.result_hash) IS NOT 'APPROVED';
    SELECT RAISE(ABORT, 'refused: superseded result')
     WHERE NOT EXISTS (SELECT 1 FROM cases WHERE latest_result_hash = NEW.result_hash);
    SELECT RAISE(ABORT, 'refused: case not pending')
     WHERE (SELECT status FROM cases WHERE latest_result_hash = NEW.result_hash) IS NOT 'PENDING';
    SELECT RAISE(ABORT, 'refused: duplicate decision')
     WHERE EXISTS (SELECT 1 FROM decisions
                    WHERE result_hash = NEW.result_hash AND upper(checker_staff_id) = upper(NEW.checker_staff_id));
    SELECT RAISE(ABORT, 'refused: no submission')
     WHERE (SELECT r.submission_id FROM results x JOIN runs r ON r.run_id = x.run_id
             WHERE x.result_hash = NEW.result_hash) IS NULL;
    SELECT RAISE(ABORT, 'refused: approve incomplete')
     WHERE NEW.decision = 'APPROVE'
       AND (SELECT verdict FROM results WHERE result_hash = NEW.result_hash) = 'INCOMPLETE';
    -- I11: blank means NULL, empty, or only whitespace and invisible characters: ASCII whitespace,
    -- NEL, no-break spaces, the U+2000 spaces, zero-width space/joiners, line and paragraph
    -- separators, word joiner, ideographic space and the BOM.
    SELECT RAISE(ABORT, 'refused: exception needs note')
     WHERE NEW.decision = 'APPROVE'
       AND (SELECT verdict FROM results WHERE result_hash = NEW.result_hash) = 'EXCEPTION'
       AND (NEW.note IS NULL OR trim(NEW.note, char(9, 10, 11, 12, 13, 32, 133, 160, 5760, 6158, 8192, 8193, 8194, 8195, 8196, 8197, 8198, 8199, 8200, 8201, 8202, 8203, 8204, 8205, 8232, 8233, 8239, 8287, 8288, 12288, 65279)) = '');
    -- I10: agents never decide; AGENTS.md 11.1: Admins never decide cases
    SELECT RAISE(ABORT, 'refused: agent cannot decide')
     WHERE (SELECT actor_type FROM users WHERE user_id = NEW.checker_id) IS NOT 'person';
    SELECT RAISE(ABORT, 'refused: admin cannot decide')
     WHERE (SELECT role FROM users WHERE user_id = NEW.checker_id) = 'ADMIN';
    SELECT RAISE(ABORT, 'refused: staff id mismatch')
     WHERE (SELECT staff_id FROM users WHERE user_id = NEW.checker_id) IS NOT NEW.checker_staff_id;
    -- I2: never the requestor, the approver or the submitter (compared by staff ID), across every
    -- submission of the same request, so a re-submission by someone else cannot launder the Maker.
    -- Staff IDs are canonical (CHECKs above); case is ignored.
    SELECT RAISE(ABORT, 'refused: separation of duty')
     WHERE EXISTS (SELECT 1 FROM submissions s JOIN users u ON u.user_id = s.submitted_by
                    WHERE s.request_id = (SELECT request_id FROM results WHERE result_hash = NEW.result_hash)
                      AND upper(NEW.checker_staff_id) IN (upper(s.requestor_staff_id),
                                                          upper(s.approver_staff_id),
                                                          upper(u.staff_id)));
    SELECT RAISE(ABORT, 'refused: audit link')
     WHERE NOT EXISTS (SELECT 1 FROM audit_log WHERE seq = NEW.audit_seq AND action = 'DECISION_RECORDED'
                          AND actor_id = NEW.checker_id);
END;
