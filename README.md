# Counterpart · Maker–Checker validation

Counterpart reconciles approved customer changes with recorded results. A Maker submits two CSVs. The Checker service compares them under the published ruleset, verifies required evidence, and records a verdict for each case. Clean cases receive an automatic approval. An independent Checker decides each exception and records why. Admins govern the rules used for future comparisons.

**Start here:** [Run the app](#run-the-app) · [Try the five cases](#walk-through-the-five-sample-cases) · [CSV contract](#csv-input-contract) · [Replay and approval](#rule-replay-and-approval) · [Operate the service](#operations-and-recovery) · [Architecture diagrams](artifacts/arch/ARCHITECTURE.md) · [Demo deck](docs/CodeItOn_LT_Demo_UC01_Team01_2026.pptx)

## Run the app

From a checkout of [the repository](https://github.com/ewfx/codeiton26-uc01-t01), with Docker running:

```sh
docker build -t uc01 .
docker volume create uc01-data
docker run -d --name uc01 -p 127.0.0.1:8080:8080 --env-file .env.example -v uc01-data:/app/data uc01
curl http://127.0.0.1:8080/health
```

Open **http://127.0.0.1:8080/**. A ready service returns `{"status":"ok","ready":true}`. Sign in using a demo account and the demo-only password in [.env.example](.env.example). The example configuration is for synthetic data on a local machine. `docker logs uc01` shows startup diagnostics. `docker stop uc01` and `docker start uc01` preserve the same volume. A new empty volume starts a separate installation.

| Desk | Demo accounts | What to try |
| --- | --- | --- |
| Maker | `maker1` through `maker5` | Upload both files, preview rows, reopen a submission, or expand **Enter an assigned customer update** to generate the pair from a form. |
| Checker | `checker1`, `checker2` | Inspect individual field findings, approve or investigate a case, and open analytics and replay reports. |
| Admin | `admin1`, `admin2`, `admin3` | Edit or import rules, preview changes, inspect replay, review another Admin’s proposal, verify the ledger, and manage agent tokens. |

The roster also includes `requestor101` and `approver0` for configured-feed separation-of-duty demonstrations. Staff identity and the assigned workspace determine access. [Account roster](code/config/users.yaml) · [Workspace assignments](code/src/mcv/app/accounts.py)

## Walk through the five sample cases

1. Sign in as `maker1`. Under **Submit a batch**, select **Use sample CSVs**, inspect the preview, and choose **Send batch to Checker**. The sample files are [source requests](code/src/mcv/api/assets/source_request.csv) and [actual results](code/src/mcv/api/assets/actual_results.csv).
2. Sign out and sign in as `checker1`. **Review a batch** opens the saved comparison. Expand a case to see the expected and actual rows, the rule, and each individual finding. **Review analytics** links a pending case to the exact comparison.
3. Record **Approve** or **Investigate** with a reason for one exception. Its row leaves the pending queue. The remaining cases still require decisions. The Maker can reopen the batch to read the decisions and notes.
4. In a separate rule demonstration, sign in as `admin1`, open **Rules**, load the second demo ruleset, inspect its diff, and send it to replay and approval. Use `admin2` to review the pending request in **Approval inbox**. The new rules apply to future comparisons.

| Request | Example outcome | What explains it |
| --- | --- | --- |
| REQ-1001 | PASS | The two routing values agree after the approved zero-padding rule. Evidence verifies. |
| REQ-1002 | EXCEPTION | The requested routing value is `121000248`; the recorded value is `091000019`. |
| REQ-1003 | EXCEPTION | A requested routing change has no result row. |
| REQ-1004 | EXCEPTION | A routing change appears only in the results. |
| REQ-1005 | EXCEPTION | The value agrees, but the required supporting document is missing. |

These are five designed test cases. The four exceptions illustrate failure modes. They do not estimate a real error rate. The assigned Maker form uses a separate simulated request and evidence set. Its prefilled entries for `maker2` and `maker4` pass under the shipped baseline.

## Two validation paths

| | Uploaded batches and Maker form | Configured feeds |
| --- | --- | --- |
| Inputs | Maker supplies both files. The server reads its configured evidence register. | Adapters read configured request, header, change-log and evidence sources. |
| Matching | Request, customer when supplied, canonical field. Unknown field names fall back to exact text comparison. | Frozen Core resolves aliases, reconciles operations in both directions, and checks old/new values, format, evidence and applicable header policy. |
| Review | One case per request/customer within a batch. PASS auto-approves. Each EXCEPTION needs one independent human disposition with a note. | Human decisions bind to a submitted run and result hash. Staff conflicts and second-approval requirements apply on this path. |
| Reproducibility | Saved CSVs, ruleset hash, comparison ID, case findings and decisions. Batch rule replay evaluates candidate changes across stored batches. | Input snapshots and engine, ruleset, input and result fingerprints allow a stored run to be replayed. |
| Entry points | FastAPI role desks and the separate React batch tab | JSON API, CLI and configured-source background refresh |

Uploaded files can represent an independent change log, but the application cannot establish their provenance from the contents alone. The assigned form generates its result CSV from the Maker’s entries. The standalone [encrypted handoff tool](code/src/handoff.py) seals an approved request snapshot with AES-256-GCM and authenticates it before validation. Its `generate-key`, `make` and `check` commands are a separate workflow. The normal web upload uses HTTP(S) and the encrypted ledger.

### Standalone encrypted handoff

The Maker selects a request, checks that its field rows belong to the same request and customer, and serializes the raw field records. Here “demapping” means separating the business request into field records. Their source labels remain available for Checker-side mapping. The Checker authenticates the envelope, decrypts the records, and reads the independent audit events, field rules and evidence locally. The handoff receipt database stores the resulting report, including field values; protect that file separately. [Implementation](code/src/handoff.py) · [Handoff tests](code/test/test_handoff.py)

```mermaid
sequenceDiagram
    participant M as Maker handoff CLI
    participant E as Encrypted envelope
    participant C as Checker handoff CLI
    participant V as Validator and local sources
    M->>M: Select request and validate field identities
    M->>E: Seal records with AES-256-GCM and a fresh nonce
    E->>C: Transfer version, handoff ID, nonce and ciphertext
    C->>C: Authenticate header and decrypt with shared key
    C->>V: Map fields and compare independent audit events and evidence
    V-->>C: Return findings and verdict
    C->>C: Save receipt and reuse on an identical retry
```

To exercise the standalone pair with the bundled synthetic inputs, start an ephemeral shell with `docker run --rm -it --network none uc01 sh`. Run the following commands **inside that shell**. Exiting removes this demonstration’s envelope and receipt database.

```sh
export MAKER_CHECKER_HANDOFF_KEY="$(python -m handoff generate-key)"
python -m handoff make REQ-1002 --output /tmp/request.json
python -m handoff check /tmp/request.json --db /tmp/receipts.sqlite3
```

## Deployment architecture

```mermaid
flowchart LR
    Browser["Maker / Checker / Admin"] --> Web
    React["Optional React + Vite client"] --> API
    subgraph Image["Docker image · non-root user mcv"]
        Web["Role desks at /"] --> API["FastAPI JSON routes"]
        API --> Batch["CSV comparison and case review"]
        API --> Core["Configured-feed validation"]
        Monitor["Background monitor"] --> Replay["Batch rule replay"]
        Monitor --> Core
        CLI["Python CLI"] --> Core
        Batch --> Store["Application ledger"]
        Replay --> Store
        Core --> Store
    end
    Store --> Volume[("Persistent /app/data")]
    API --> Session[("Sessions and audit alerts in /app/data")]
    Evidence["Configured sources and evidence"] --> Batch
    Evidence --> Core
    Evidence --> Replay
```

The image runs one Uvicorn process. HTML, JavaScript, CSS and fonts ship with the API. Python 3.12, FastAPI, SQLite, cryptography and the pinned Python dependencies support offline runtime. The optional React 18/TypeScript client runs separately through Vite’s same-origin API proxy. The CLI calls the application service in process. [Dockerfile](Dockerfile) · [Dependencies](code/requirements.txt) · [Editable diagrams](artifacts/arch/architecture-diagrams.pptx) · [Architecture PDF](artifacts/arch/architecture.pdf)

## CSV input contract

Send exactly one UTF-8 `source_request` file and one `actual_results` file. Preview parses both and preserves the original text, including leading zeros. The combined file limit is **4 MiB**. Reconciliation accepts up to **25,000 field values per file**. A pasted verdict or precomputed outcome column is rejected. Keep identifiers and routing numbers as text when exporting from spreadsheets.

**Long format** is useful when different customers request different changes. For example, this pair produces a value mismatch for the branch field.

```csv
request_id,customer_id,field,requested_value
R1,C1,branch,North
```

```csv
request_id,customer_id,field,actual_value
R1,C1,branch,South
```

**Wide format** uses `request_id,customer_id` followed by business-field columns. Both files may omit customer ID. If either includes it, both must include it. The exported feeds also accept names such as `field_code`, `updated column`, `new_value` and `company_id`. The register links evidence using request ID and a unique request change ID. Include `request_change_id` for evidence-bearing long-format lines. A field rule or an affirmative request flag can require evidence. [Reconciler](code/src/mcv/app/batches.py) · [Register checks](code/src/mcv/app/batch_evidence.py)

```mermaid
sequenceDiagram
    actor M as Maker
    participant A as Batch API
    participant C as Checker service
    participant L as Ledger
    actor H as Human Checker
    M->>A: Preview and submit both CSVs with submission ID
    A->>C: Reconcile against published rules and evidence
    C->>L: Save submission, comparison and automatic PASS decisions
    H->>A: Open pending request and customer
    A-->>H: Fields, rows, rules and individual findings
    H->>A: Decision, note and comparison ID
    A->>L: Validate identity and record case disposition
    M->>A: Read batch status and decision notes
```

After a restart the background monitor attempts to complete outstanding batch comparisons. It also refreshes batch replay and configured inputs, then waits up to 15 seconds before the next pass.

A retry with the same submission ID and identical files returns the existing submission. Reusing that ID with different files is refused. Duplicate keys on either side flag ambiguous pairing. Row-level value and evidence checks can still report independent failures. Value equality requires a unique, valid pair. Earlier saved comparisons can expose only the detail available from that run.

## Findings, cases and analytics

One bad field can create several findings. For example, two invalid request rows for `settlement_routing`, one invalid result row, and a missing required document for each request line produce **six findings**: one duplicate key, three invalid values, and two evidence failures. The queue contains **one affected case**. A case decision accepts or investigates the case as a whole and preserves its findings. [End-to-end regression](code/test/ui/test_workbench_enterprise.py)

```mermaid
stateDiagram-v2
    [*] --> Compared
    Compared --> Approved: All cases pass
    Compared --> Waiting: At least one exception
    Waiting --> Waiting: More cases need a decision
    Waiting --> Approved: Final decision and all cases approved
    Waiting --> Investigate: Final decision and any investigation
```

| View | Population and interpretation |
| --- | --- |
| Maker analytics | The signed-in Maker’s batch history, submission volume and review status. Use the period selector for recent activity. |
| Checker pending queue | Undecided exception cases from eligible uploaded batches, across all dates. Each row identifies a batch, request and customer. |
| Findings by reason or field | Counts every recorded finding in the pending cases. “Affected cases” counts a case once per grouping. |
| Checker activity charts | Seven- or thirty-day UTC windows show comparisons, exception causes and decision activity. The trendline is a trailing seven-day average of daily decisions. Decisions are attributed to the day they occurred. |
| Replay report | Counts corpus coverage and distinct relevant cases for each candidate. Its denominator differs from the live queue and the per-field finding count. |

[Analytics read models](code/src/mcv/app/analytics.py) · [Checker charts](code/src/mcv/api/assets/checker-analytics.js) · [Counting tests](code/test/app/test_checker_batch_analytics.py)

## Rule replay and approval

The baseline defines canonical fields, source aliases, code tables, ordered normalization steps, comparisons, formats and evidence policy. The frozen Core executes its defined vocabulary. Admins edit or import a JSON/YAML draft, validate the schema, and inspect the replay before publication. The packaged first-start approval record names the baseline and its independent reviewers. [Ruleset](code/config/ruleset.yaml) · [Baseline record](code/config/approvals/baseline.yaml)

```mermaid
flowchart TD
    A["Batch, evidence or active rules change"] --> B["Snapshot saved batches and current evidence"]
    B --> C["Test source aliases and eligible zero-padding edits"]
    C --> D["Replay candidate and published rules on the same inputs"]
    D --> E{"At least 3 distinct relevant cases, over 90% resolved, zero regressions?"}
    E -->|No| F["Withhold and record the reason"]
    E -->|Yes| G["Send candidate and replay results to Admin"]
    G --> H{"Independent review"}
    H -->|Approve| I["Publish for future comparisons"]
    H -->|Reject| J["Suppress this edit against this baseline"]
    G --> K["Changed replay scope supersedes pending automated proposal"]
```

- **Alias suggestions.** The offline character n-gram TF-IDF model ranks candidate fields using the active dictionary. The ranker checks the top score (minimum `0.38`), its lead over the runner-up (minimum `0.12`), and ambiguous matches. A score is text similarity. An ambiguous label can produce no recommendation.
- **Automated batch drafts.** The monitor tests source-specific aliases for missing/extra fields and leading-zero corrections when the approved format supplies a width. It evaluates the old and proposed rules on the same retained CSVs and captured evidence. All occurrences of a relevant request/customer pair must resolve for that pair to count. Exactly 90% does not qualify.
- **Duplicate and stale protection.** An unchanged scope skips evaluation. Before recording a report the service rechecks scope in a write transaction. New inputs supersede stale automated proposals. A rejected candidate hash stays suppressed against the same published baseline.
- **Publication.** Qualifying automated batch proposals go to Admin. The rules editor also requires review. The service has a separate stricter-only publication path with additional direction, actor and replay guards. Publishing preserves historical comparisons and decisions. A configured-feed run replay attempts to reproduce the original result; candidate replay asks what would change.

[Ranker](code/src/mcv/suggest/__init__.py) · [Candidate generation and gates](code/src/mcv/app/batch_replay.py) · [Approval logic](code/src/mcv/app/service.py)

## API and CLI

The running service publishes interactive API documentation at **/docs** and its schema at **/openapi.json**. Authenticate with `POST /api/auth/login` using `workspace`, `username` and `password`. Keep the returned HTTP-only cookie for subsequent requests. Sign out with `POST /api/auth/logout`.

| Task | API entry points |
| --- | --- |
| Check runtime and signed-in desk | `GET /health`, `GET /api/state` |
| Preview and submit | `POST /api/batches/preview`, `POST /api/batches`. JSON contains `files` with `purpose`, `name`, base64 `content`, and a `submission_id` for both endpoints. Use 1–128 letters, digits, underscores or hyphens. |
| List and inspect | `GET /api/batches`, `GET /api/batches/{key}` |
| Decide a batch case | `POST /api/batches/{key}/case-decisions` with `comparison_id`, `request_id`, `customer_id`, `choice`, and `note`. The former whole-batch decision endpoint returns 409. |
| Review analytics and ranking | `GET /api/analytics/checker?scope=batches`, `GET /api/batch-replay`, `POST /api/aliases/suggest` |
| Review rules | `GET /api/rules/active`, `POST /api/rules/preview`, `POST /api/proposals`, `GET /api/proposals/{proposal_id}`, `POST .../approve` or `.../reject` |
| Inspect configured cases and export | `GET /api/cases/{request_id}`, `POST /api/runs/{run_id}/replay`, `GET /api/export.csv`, `GET /api/results.json`, `GET /api/cases/{request_id}/packet` |
| Audit and integrity | `GET /api/audit` (supports `before` pagination), `GET /api/verify`, `GET /api/audit/alerts` |

The CLI works against the same configured store. Run these inside the existing container to inspect the same data volume. The named account is prompted for its password.

```sh
docker exec uc01 python -m mcv --help
docker exec -it uc01 python -m mcv --user maker1 validate --all
docker exec -it uc01 python -m mcv --user admin1 verify
```

CLI exit codes distinguish success (0), completed validation with exceptions (1), usage error (2), refused action (3), rejected or incomplete input (4), and integrity failure (5). The web application also has a synthetic preview mode. Preview output cannot record a live decision. [CLI commands](code/src/mcv/cli/__init__.py) · [HTTP routes](code/src/mcv/api/pages.py)

## Operations and recovery

| Setting | Use |
| --- | --- |
| `APP_PORT` | Container listener and health probe, default 8080. Match the container-side port in the Docker mapping if you override it. |
| `MCV_DATA_DIR` | Writable, persistent directory for ledger, sessions, audit alerts and generated keys. Container default `/app/data`. |
| `MCV_INPUT_DIR`, `MCV_EVIDENCE_DIR` | Override the configured feeds or evidence directory. Mount trusted inputs read-only. With a custom input directory, configure the intended evidence location explicitly. |
| `AUDIT_HMAC_KEY`, `SESSION_SECRET` | Literal UTF-8 strings of at least 32 bytes after trimming, or blank for private generated files under `keys/`. Preserve the original audit key for verification and decryption. |
| `MCV_WEB_PASSWORDS_FILE` | Path to the private scrypt password file. It takes precedence over `DEMO_PASSWORD`. Only provisioned accounts can sign in. |
| `DEMO_PASSWORD`, `MCV_AGENT_TOKEN` | Shared synthetic-demo password and optional scoped CLI agent credential, respectively. Keep demo credentials out of a live environment. |
| `MAKER_CHECKER_HANDOFF_KEY` | Standalone encrypted handoff only. Takes a base64-encoded 32-byte key. |

**Individual accounts.** Run `python -m mcv.app.provision --output workspace-passwords.json maker1 checker1 admin1 admin2` in a private directory with the project on `PYTHONPATH`. Supply the file via a read-only mount at `/run/secrets/web-passwords.json` and set `MCV_WEB_PASSWORDS_FILE` to that path. Make it readable by the service account only. Sessions expire after eight hours, revoke on sign-out, and bind to the account and credential configuration. Browser authentication uses a signed, server-tracked session cookie, with SameSite=Strict and Secure on HTTPS requests.

```mermaid
flowchart LR
    Boot["Open configuration and check Core lock"] --> Self["Run known-answer self-test"]
    Self --> Ledger["Open and verify ledger"]
    Ledger --> Base{"Approved ruleset active?"}
    Base -->|Yes| Ready["ok · ready true"]
    Base -->|No| Pending["baseline_pending · ready false"]
    Boot -->|Missing dependency| Missing["pending · ready false"]
    Ledger -->|Verification error| Failed["failed · HTTP 503"]
```

**Readiness.** `/health` returns 200 for `ok`, `pending`, and `baseline_pending`. Docker checks the JSON `ready` flag. Inspect `/api/state` for source-monitor status as well. For a missing baseline, inspect the configured approval record and use the baseline approval flow. For a failed integrity check, preserve the volume and investigate before accepting new work.

**Durability and privacy.** New ledger bodies use AES-256-GCM with a fresh nonce. HMAC seals chain entries in order. Earlier plaintext records remain readable. SQLite serializes writes. The data directory also holds separate session and alert databases; ledger-body encryption does not encrypt every file on the volume. The application masks selected views and restricts access to raw values and documents. Use storage encryption, access controls, and backups appropriate for customer data.

**Backup and restore.** Quiesce writers or stop the service before taking a coherent snapshot. Back up the entire data volume, any externally supplied secrets, private credential file, trusted inputs, and the image revision. Keep a trusted audit head outside the volume. Restore into an isolated instance with the same key material, check readiness, run `verify --expected-head <saved-head>` as Admin and replay a known configured-feed run before returning it to traffic. The external head helps detect restoration to an earlier internally consistent ledger. [Ledger](code/src/mcv/store/ledger.py) · [Key handling](code/src/mcv/app/keys.py)

**Deployment acceptance.** The shipped unit is a single application instance with SQLite on persistent local storage. A live deployment needs a trusted HTTPS ingress, tested proxy/scheme handling, individual credentials, bounded upload and resource limits, disk and readiness monitoring, protected audit checkpoints, and a rehearsed restore. Benchmark the expected batch size, retained history and simultaneous writers on the intended hardware. The sample suite establishes functional behavior; throughput, high availability, retention periods and recovery times require environment-specific evidence.

### Diagnosing common failures

| Symptom | First check |
| --- | --- |
| HTTP 200 but Docker reports unhealthy | Read the `ready` flag and `status` in `/health`. Check the baseline approval record and startup logs. |
| Login fails or a desk refuses an action | Check the assigned workspace, credential file and signed-in account. For a refusal, also check the actor’s duty conflict or proposal authorship. |
| Batch upload returns 413, 415 or 422 | Check the 4 MiB decoded total, JSON content type, submission ID, both file purposes, filenames and base64. Then inspect CSV headers and the field-value limit. |
| An exception remains after two values agree | Inspect all findings. Missing evidence, duplicate rows and formats can create separate findings on the same field. |
| An alias appears plausible but no proposal arrives | Inspect the replay report for ranker abstention, eligible exact-match fields, unique-case count, resolution, regressions, or a prior rejection against the same baseline. |
| Restore produces a chain error | Keep the backup intact. Check the audit key, snapshot consistency and expected external head before reopening writes. |

## Development and verification

Docker is the reference environment. Run the suite offline after building the image:

```sh
docker run --rm --network none -e HOME=/tmp uc01 python -m pytest -q -rs -p no:cacheprovider
```

The reference run against application revision `2502db6` passed 1,058 tests with 5 skipped, using the environment-template mount. To reproduce that run from a POSIX shell or PowerShell, use:

```sh
docker run --rm --network none -e HOME=/tmp --mount "type=bind,source=${PWD}/.env.example,target=/app/.env.example,readonly" uc01 python -m pytest -q -rs -p no:cacheprovider
```

The image contains tests and synthetic fixtures. Three environment-template checks skip when the checkout’s `.env.example` is absent from the image. Mount that file read-only at `/app/.env.example` to exercise them. The suite also skips inapplicable transition combinations. [Test inventory](code/test/) · [Core lock](code/core.lock) · [Saved scenario results](artifacts/results/README.md)

For local Python development on a POSIX host:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r code/requirements.txt
export PYTHONPATH="$PWD/code/src"
export MCV_DATA_DIR="$PWD/handoff-local"
python -m pytest -q
python -m uvicorn mcv.api.main:app --host 127.0.0.1 --port 8080
```

Set individual credentials or the demo environment before signing in. On Windows, Docker supplies the Linux permissions used by the generated-key implementation. To run the optional React client against the backend, run `npm ci`, then `npm run dev` in `frontend/` and open **http://127.0.0.1:5173/**. Use `npm test` and `npm run build` to check the client. [React guide](frontend/README.md)

## Repository map and ownership

| Location | Contents |
| --- | --- |
| [Use case](USE_CASE.md) and [supplied materials](docs/Data%20and%20FAQs/) | Original problem, source formats, examples and FAQs |
| [Application](code/src/mcv/app/) and [API](code/src/mcv/api/) | Batch reconciliation, routing, replay, authentication, analytics, audit and the default role desks |
| [Core](code/src/mcv/core/), [rules](code/src/mcv/rules/), [contracts](code/contracts/) | Deterministic validation, proposal lifecycle, strict schema and result contracts |
| [Adapters](code/src/mcv/adapters/), [data](code/data/), [configuration](code/config/) | Input formats, synthetic evidence, users, approved baseline and code tables |
| [Architecture](artifacts/arch/), [results](artifacts/results/), [presentation](docs/CodeItOn_LT_Demo_UC01_Team01_2026.pptx) | Editable diagrams, control evidence, five-case output and the team deck |

Team T01 owns UC01. [Ad1th](https://github.com/Ad1th) worked on Core and security, [ritwin82](https://github.com/ritwin82) on Features and the application, [Jaidev-cr7](https://github.com/Jaidev-cr7) on Data and evidence, and [HarshaVardhan31012007](https://github.com/HarshaVardhan31012007) on UI and UX. [viha7](https://github.com/viha7) is also on the [official roster](submission.yaml).
