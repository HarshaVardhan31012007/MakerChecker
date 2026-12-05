# Architecture

Drawn from the code on `main` at commit `732b6ae`.

- [`architecture.pdf`](architecture.pdf): four line diagrams.
  1. System map: callers, front ends, the container boundary, HTTP, the application service, the validation domain, files and the ledger.
  2. Validation and decision path: the pipeline stages in order, then the seven checks a decision must pass, and where a refusal is logged.
  3. Rule changes: where a change comes from, load, schema, fingerprint, Rule Replay and direction, then automatic or Admin-reviewed publication.
  4. Start-up and integrity checks: what runs before the app serves anything, and the checks that can be run later.
- [`architecture.png`](architecture.png): page 1, the system map.
- [`architecture-diagrams.pptx`](architecture-diagrams.pptx): the editable source of the four diagrams.
- [`nfrs-and-invariants.pdf`](nfrs-and-invariants.pdf), two pages:
  1. the NFR matrix: target, mechanism, and the test that proves each one;
  2. the request and rule-change flows, the five scenarios, and invariants I1–I12.
- [`nfrs-source.html`](nfrs-source.html): the editable source of that PDF. To re-render it, print to PDF on A3 landscape in any Chromium browser.

The invariants and NFRs behind the design are in `nfrs-and-invariants.pdf` in this folder.
