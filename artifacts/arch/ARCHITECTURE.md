# Architecture and operational controls

[Four architecture diagrams (PDF)](architecture.pdf) · [Editable PowerPoint](architecture-diagrams.pptx) · [Controls and operational evidence (PDF)](nfrs-and-invariants.pdf) · [Operator guide](../../README.md#operations-and-recovery)

![Deployment diagram showing clients, the FastAPI process, application services and persistent storage](architecture.png)

| Page | Question | Where to verify the answer |
| --- | --- | --- |
| 1. Deployment | Which components actually ship in Docker? | [Dockerfile](../../Dockerfile), [FastAPI startup](../../code/src/mcv/api/main.py), [optional React client](../../frontend/) |
| 2. Decisions | What closes an uploaded case, and how does a configured-run decision differ? | [Batch reconciliation](../../code/src/mcv/app/batches.py), [evidence checks](../../code/src/mcv/app/batch_evidence.py), [service decisions](../../code/src/mcv/app/service.py) |
| 3. Rule governance | Which suggestions reach Admin, and how are duplicates suppressed? | [Alias ranking](../../code/src/mcv/suggest/), [candidate replay](../../code/src/mcv/app/batch_replay.py) |
| 4. Readiness and recovery | How do operators detect an unready instance and verify a restore? | [Startup and health](../../code/src/mcv/api/main.py), [ledger verification](../../code/src/mcv/store/ledger.py), [recovery procedure](../../README.md#operations-and-recovery) |

The [controls reference](nfrs-and-invariants.pdf) maps controls to tests, explains the twelve configured-feed invariants, and gives release and recovery acceptance checks. The [HTML source](nfrs-source.html) prints on landscape A4 with background graphics and browser headers disabled.

To revise the architecture graphics, edit the four slides in the PowerPoint, export all slides to PDF and export slide 1 to PNG. The [team deck](../../docs/CodeItOn_LT_Demo_UC01_Team01_2026.pptx) uses the same diagrams in its technical appendix. Update both decks when a workflow changes. The [README](../../README.md) also contains Mermaid source for the runtime and workflows.
