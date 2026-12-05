# Maker–Checker validation core

Run from the repository root with Python 3.10 or newer. The core uses only the Python standard library.

```sh
python code/src/validator.py
python -m unittest discover -s code/test -v
```

The CLI reads the organiser's approved request and audit tables independently and prints a JSON report with one verdict per request, field findings, and original record IDs. The alternate `--requests`, `--audit`, `--rules`, and `--evidence` inputs use the same file formats as the bundled inputs. The current adapters support the organisers' simple Markdown tables and UPDATE/CHANGE records.

`code/config/rules.json` configures field aliases, audit code translations, and comparisons. Changing `settlement_routing.comparison` from `settlement_padding` to `exact` makes the clean case report a settlement mismatch because its raw audit value has an extra leading zero. `code/fixtures/synthetic_evidence.json` contains simulated reference IDs for the evidence check. The inputs and expected-results answer key under `docs/` are organiser materials.

## Supporting evidence

Evidence records are linked by request, customer, and canonical field. Each entry in a field's `evidence_requirements` must be satisfied by a linked document of the configured type. Optional `allowed_statuses` and `allowed_sources` constrain which records count. A field with no configured requirements still needs a linked reference when the request marks supporting evidence as required. Evidence findings are separate from value comparisons, so a matching value can coexist with an evidence exception.

These prototype policies draw on the IIA's guidance on relevant, reliable, and sufficient evidence and NIST AU-3's guidance on recording source and entity identifiers. The allowed document types, statuses, and sources are local demo choices. The validator checks metadata in the supplied manifest. The fixture contains synthetic references and does not include signatures or document files.

- [IIA explanation of Global Internal Audit Standard 14.1](https://www.theiia.org/en/content/podcast/getting-started-with/2025/ep-0030/)
- [NIST SP 800-53 AU-3, Content of Audit Records](https://csrc.nist.gov/CSRC/media/Projects/risk-management/800-53%20Downloads/800-53r5/SP_800-53_v5_1-derived-OSCAL.pdf#page=71)

## Encrypted Maker–Checker handoff

Run this PowerShell demo from the repository root using Python 3.10 or newer. Install the handoff dependency into your environment first.

```powershell
python -m pip install -r code/requirements.txt
New-Item -ItemType Directory -Force handoff-local | Out-Null
$env:MAKER_CHECKER_HANDOFF_KEY = python code/src/handoff.py generate-key
$package = "handoff-local/$([guid]::NewGuid()).json"
python code/src/handoff.py make REQ-1005 --output $package
python code/src/handoff.py check $package --db handoff-local/receipts.sqlite3
python -m unittest discover -s code/test -v
```

The source request table acts as the approved feed. The Maker packages one request as its original field rows, preserving the field names, values, and record IDs. AES-256-GCM authenticates the version and handoff ID and encrypts the request body. The Checker verifies the package before loading audit events, rules, and evidence from separate local inputs. A completed report is saved in SQLite and returned for a retry of the same package with the same receipt database.

Keep the key in the process environment. Keep the same key to reopen existing demo packages. The CLI assumes the Maker and Checker processes are trusted with a shared key. It provides package confidentiality and integrity. Role authentication, key management across services, and encryption at rest for the report database are outside this local demo. The report contains the original synthetic values and belongs in the ignored `handoff-local/` directory.
