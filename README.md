# UC01 Maker–Checker validator

A configuration-driven validator for bank maker–checker changes. It compares what was **approved** with what the system **actually changed**, field by field and in both directions, and explains every finding. A Checker then records **Approve** or **Investigate**. The system never decides.

## Table of Contents
- [Problem](#problem)
- [Solution](#solution)
- [Architecture](#architecture)
- [How to run](#how-to-run)
- [Tech stack](#tech-stack)
- [Security](#security)
- [Team](#team)

## Problem
A bank changes customer settings through maker–checker: a request is raised and approved, a **Maker** enters the change, and a **Checker** confirms that what was entered matches what was approved. Today that check is manual. It is slow, and errors slip through: a wrong routing number, a change that was never made, an extra change nobody asked for, or a missing supporting document. The problem statement is in [`USE_CASE.md`](USE_CASE.md) and [`docs/Use case/`](docs/Use%20case/).

## Solution
For each request, the validator pairs the approved request lines with the system's own change log. That log is an **independent** audit feed, not anything the Maker typed. The validator then:

1. names each field through configured aliases (`Setl Rt` and `Settlement Rate` are the same routing field);
2. normalises values while keeping the raw ones (for example, `zero_pad: 9` turns `0121000248` into `121000248`);
3. matches in **both directions**: requested but not made, made but not requested, or made twice;
4. compares the new value, the old value and the format (an ABA routing checksum), and checks required evidence;
5. gives **PASS** only when there is no finding at all. Anything unknown becomes an exception, and an unreadable feed gives **Validation incomplete**.

Every finding states the expected and actual values (raw and normalised), the source row IDs, the rule and the reason, plus `SIMULATED` or `INFERRED` labels. The five seeded scenarios:

| Case | Verdict | Finding |
|---|---|---|
| REQ-1001 | PASS | none (routing matches only after `zero_pad`) |
| REQ-1002 | EXCEPTION | `VALUE_MISMATCH`: approved 121000248, entered 091000019 |
| REQ-1003 | EXCEPTION | `NOT_IMPLEMENTED`: routing change requested, never made |
| REQ-1004 | EXCEPTION | `UNREQUESTED_CHANGE`: routing changed without a request |
| REQ-1005 | EXCEPTION | `EVIDENCE_MISSING`: the value matches, but no supporting document |

**Configuration, not code.** Fields, aliases, code tables, normalising steps, evidence policy and wording all live in [`code/config/ruleset.yaml`](code/config/ruleset.yaml). Removing the `zero_pad` line flips REQ-1001 to EXCEPTION with no code change (requirement 14). Rule changes are governed:

- a change becomes a **proposal**;
- **Rule Replay** re-runs every stored case under the old and new rules;
- only provably stricter changes publish by themselves;
- anything that could loosen a result needs a second person who isn't the author.

## Architecture
Diagrams and NFR map: [`artifacts/arch/`](artifacts/arch/). Four line diagrams drawn from the code (system map, validation and decision path, rule changes, start-up and integrity), page 1 as a PNG, and the NFR matrix with the invariants.

One container, one process, one SQLite database, fully offline. The layers only call downward:

- **Front ends:** the workbench page served at `/`, the optional React frontend in `frontend/` (run separately, not in the image) and the CLI. Presentation only.
- **Application service** (`mcv.app`): the single door. One `authorize` call denies by default, and separation of duty is checked by staff ID.
- **Rule lifecycle** (`mcv.rules`): a strict YAML loader, schema v1, fingerprints, proposals, Rule Replay and the stricter-or-looser table.
- **Constant core** (`mcv.core`): pure Python using only the standard library. No clock, network or files; a test enforces this. Same inputs, rules and engine give byte-identical results.
- **Store** (`mcv.store`): one SQLite file with append-only tables, every record encrypted with AES-256-GCM, and an HMAC-chained audit log.
- **Adapters** (`mcv.adapters`): strict readers for markdown, CSV/TSV, JSON/JSONL, XML, Excel and fixed-width files.

Every result carries `engine_hash`, `ruleset_hash` and `input_hash`. A decision binds to the exact `result_hash` the Checker saw, and `replay <run_id>` reproduces any past result.

## How to run
```bash
# Clone
git clone https://github.com/ewfx/codeiton26-uc01-t01.git
cd codeiton26-uc01-t01

# Build and run (the same way the organisers' self-check does)
docker build -t uc01 .
docker run --rm -p 8080:8080 --env-file .env.example uc01
# open http://localhost:8080 ; health: http://localhost:8080/health

# Run the tests inside the image, offline
docker run --rm --network=none -e HOME=/tmp uc01 python -m pytest -q -p no:cacheprovider

# Or locally (Python 3.12)
python -m venv .venv && . .venv/bin/activate
pip install -r code/requirements.txt
python -m pytest -q
```

On first start the app generates its keys into the data folder. It then imports the baseline ruleset with its two-person approval record (`code/config/approvals/baseline.yaml`), runs the known-answer self-test, and checks the `core.lock` fingerprint and the audit chain.

**Demo accounts** (SIMULATED, in [`code/config/users.yaml`](code/config/users.yaml)) all sign in with the demo-only `DEMO_PASSWORD` from `.env.example`:

| Account | Role | Staff ID | Shows |
|---|---|---|---|
| `maker1`–`maker5` | Operator | NAC800–NAC804 | Makers. Each has one SIMULATED customer request to fill in; `maker2` and `maker4` start with entries that all match, the others each carry one exception |
| `checker1`, `checker2` | Operator | NAC905, NAC906 | independent Checkers (two for two-Checker cases) |
| `requestor101` | Operator | NAC101 | requested REQ-1001, so is refused as its Checker |
| `approver0` | Operator | NAC900 | approved REQ-1001, so is refused as its Checker |
| `admin1`, `admin2`, `admin3` | Admin | NAC950–NAC952 | rule approvals; admins never decide cases |

**Individual credentials for web and CLI.** With `code/src` on `PYTHONPATH`, run the following command in a private directory outside the checkout. It prompts twice for each password and creates a new file of salted scrypt hashes. Include the additional Checker and Admin accounts when exercising two-person approvals.

```text
python -m mcv.app.provision --output workspace-passwords.json maker1 checker1 checker2 admin1 admin2 admin3
```

Set `MCV_WEB_PASSWORDS_FILE` to the file's absolute path for both the app and CLI. In Docker, mount the private file read-only and use its container path. Accounts omitted from the file cannot sign in. The file takes precedence over `DEMO_PASSWORD`. The shared password in the example environment enables the simulated demo.

Browser sessions expire after eight hours. Sign-out revokes the session on the server. Changing an account's password, staff ID or workspace invalidates its existing sessions. Switching credential modes or upgrading from the older cookie format requires signing in again.

**Web workspaces.** Open `/` and choose the sign-in page for your assigned desk.

**Maker details form.** The Maker desk opens on **Update customer details**: the Maker's assigned request, with the current value, the approved new value and an input for the value they entered. **Send to Checker** turns the entries into the two CSVs below and submits them as a batch.

**Batch comparison is the default workflow.** The Maker sends exactly two UTF-8 CSVs per batch (or uses the form above). **Source requests** contains the customer’s requested values and **Actual results** contains the Maker’s recorded values. Select **Use sample CSVs** to preview the original request and audit-event layouts, including both case-distinct request ID headers and the original zero-padded values. File names may vary. Both files together can total up to 4 MiB, with up to 25,000 field values per file.

- **One row per field:** use `request_id,customer_id,field,requested_value` in the request CSV and `request_id,customer_id,field,actual_value` in the results CSV. The exported project feeds also support `field_code/requested_value` and `updated column/new_value` with `company_id`.
- **One row per request:** use `request_id,customer_id` followed by business-field columns such as `email,delivery_method`. Customer ID can be omitted from both files. Rows may occur in any order. A request may contain multiple different fields.
- **Checker comparison:** submission stores the raw CSVs. An independent Checker selects **Run comparison** to use the active rules and record a separate, attributed result. Compare request ID, customer ID (when supplied), and field. Use the published field aliases, normalisation, format and comparison rules where configured. Other fields use exact text comparison. Missing, extra, duplicate, invalid and differing values are exceptions. This two-file check compares requested and actual values only.
- **Review:** expand a request to see both values and source row numbers. The Checker can approve a fully matched batch or return it with a correction note. The Maker can reopen the submitted tables and read the Checker’s decision under **My batches**.

Additional configured-feed tools are available under **More tools**.

- **Checker** — **Other case reviews** shows field verdicts, expected and actual values, source rows, evidence checks, attachments and prior decisions. Detailed values and files require an eligible independent Checker. **Suggestions & replay** shows case-linked ML suggestions, draft rules and replay impact. Review a candidate and submit it to the Admin inbox. **Review analytics** counts cases eligible for your review. Both desks have an updates feed that refreshes every 30 seconds while visible.
- **Admin** — In **Approval inbox**, inspect a rule or ML mapping, its author, reviewers and before/after results on current and historical inputs. Approve the pending proposal or reject it with a reason. Baseline publication requires two independent reviewers. **Audit log** shows system activity.

After a saved validation, the app looks for unambiguous leading-zero widths, unknown codes that consistently match one meaning in the approved requests, and high-confidence audit field aliases. Each distinct edit goes through Rule Replay against every case in the current input and every case saved in earlier input snapshots. The Admin inbox shows the affected fields, originating cases and replay coverage. A candidate needs to resolve a current finding and preserve passing fields and evidence requirements throughout replay.

Repeated validations and manual selections of the same pending automated change share one inbox item. When the replay inputs change, a new review supersedes the older one. Rejection suppresses that edit against the same baseline. Only an authorized Admin can publish a validation-generated proposal.

Use a named Docker volume (`-v uc01-data:/app/data`) to keep the ledger and generated keys across container replacements. If the packaged approval record does not match the ruleset, import the baseline and collect two independent Admin approvals through the workbench.

**CLI** (signs in as a person, JSON output, stable exit codes):

```bash
docker run --rm -it -e DEMO_PASSWORD=demo-only-uc01 uc01 python -m mcv --user maker1 validate --all
docker run --rm -it -e DEMO_PASSWORD=demo-only-uc01 uc01 python -m mcv --help
```

Exit codes: `0` OK · `1` completed with exceptions · `2` usage error · `3` refused · `4` input rejected or incomplete · `5` integrity failure.

## Tech stack
- **Frontend:** server-rendered role workspaces from FastAPI (escaped HTML plus small static scripts) over a JSON API; an optional React + TypeScript client in `frontend/` (Vite, run separately)
- **Backend:** Python 3.12, FastAPI, uvicorn; a pure validation core using only the standard library
- **Database:** SQLite (rollback journal, `BEGIN IMMEDIATE`, 15 s busy timeout); append-only tables protected by triggers; HMAC-SHA256 audit chain
- **Other:** PyYAML (`BaseLoader` plus duplicate-key, tag and anchor checks), `hashlib` scrypt (passwords), HMAC-SHA256 (audit chain, session cookies), AES-256-GCM (new ledger records), pytest and Hypothesis. **No external or LLM APIs.** The alias assistant is an offline character n-gram TF-IDF ranker whose output is only a proposal, never part of a verdict.

## Security
- **Stored records:** new ledger bodies, including snapshots and decision notes, use AES-256-GCM with a fresh nonce and a domain-separated key derived from the audit secret. The reader supports earlier plaintext records. Keep the original keys with the data volume when backing up or restoring.
- **Secrets:** none are committed. `AUDIT_HMAC_KEY` and `SESSION_SECRET` are left empty in `.env.example`; the app then generates them at first start into the data folder (mode 0600), outside the database. `DEMO_PASSWORD` is a labelled demo-only value for the SIMULATED accounts.
- **Access:** one permission check guards every action from the web, the CLI or an agent, and denies by default. A Checker who requested, approved or submitted a case is refused, compared by **staff ID**. Admins and AI agents can never decide a case. Approving an exception needs a written note.
- **Integrity:** append-only tables and an HMAC chain, so a single changed byte fails `verify`. Every result carries three fingerprints. `code/core.lock` fingerprints the frozen engine; any change fails the build until a second person reviews the new lock.
- **Input safety:** strict parsers with size, row and cell limits; no `eval` or `pickle`; YAML tags, anchors and duplicate keys are refused; document references must stay inside the evidence folder; parameterised SQL; CSV export neutralises formula cells.
- **Data:** synthetic data only. The evidence register is labelled **SIMULATED** and the delivery code table **INFERRED**. Ignored columns are dropped at parse time; values are masked in lists and logs. The answer columns in `expected-results.md` are never read, and a test scrambles them to prove it.

## Team
Team T01, use case UC01 (see [`submission.yaml`](submission.yaml)). Work was split into four lanes, and each lane owned its files outright.
- [Ad1th](https://github.com/Ad1th): Core and security: validation engine, ruleset schema, permissions, separation of duty, self-test, `core.lock`
- [ritwin82](https://github.com/ritwin82): Features and app: application service, store and audit chain, CLI, rule lifecycle, Docker
- [Jaidev-cr7](https://github.com/Jaidev-cr7): Data and evidence: adapters, strict loader, baseline ruleset, simulated evidence
- [HarshaVardhan31012007](https://github.com/HarshaVardhan31012007): UI and UX: workbench pages and styles
- [viha7](https://github.com/viha7): team member
