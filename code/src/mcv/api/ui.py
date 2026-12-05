"""Self-contained HTML/CSS/JS Maker-Checker Validation Workbench UI."""


def render_workbench_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Maker–Checker Validation Workbench</title>
  <style>
    :root {
      --bg: #f8fafc;
      --surface: #ffffff;
      --surface-alt: #f1f5f9;
      --sidebar: #0f172a;
      --sidebar-hover: #1e293b;
      --sidebar-active: #2563eb;
      --text: #0f172a;
      --text-muted: #64748b;
      --border: #e2e8f0;
      --primary: #2563eb;
      --primary-hover: #1d4ed8;
      --pass-bg: #ecfdf5;
      --pass-fg: #047857;
      --pass-bd: #a7f3d0;
      --exc-bg: #fff1f2;
      --exc-fg: #be123c;
      --exc-bd: #fecdd3;
      --warn-bg: #fffbeb;
      --warn-fg: #b45309;
      --warn-bd: #fde68a;
      --info-bg: #eff6ff;
      --info-fg: #1d4ed8;
      --info-bd: #bfdbfe;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --radius: 10px;
      --shadow: 0 1px 3px rgba(15, 23, 42, 0.08), 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      display: flex;
      min-height: 100vh;
    }
    .sidebar {
      width: 248px;
      background: var(--sidebar);
      color: #f8fafc;
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
      padding: 20px 14px;
    }
    .brand {
      padding: 4px 10px 18px;
      border-bottom: 1px solid rgba(255,255,255,0.08);
      margin-bottom: 16px;
    }
    .brand-title { font-weight: 700; font-size: 15px; letter-spacing: -0.01em; }
    .brand-sub { font-size: 11px; color: #94a3b8; margin-top: 2px; }
    .nav { display: flex; flex-direction: column; gap: 4px; flex: 1; }
    .nav-btn {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      width: 100%;
      padding: 10px 12px;
      border: 0;
      border-radius: 8px;
      background: transparent;
      color: #cbd5e1;
      font-size: 13.5px;
      font-weight: 500;
      cursor: pointer;
      text-align: left;
      transition: background 0.15s, color 0.15s, transform 0.1s;
    }
    .nav-btn:hover { background: var(--sidebar-hover); color: #ffffff; }
    .nav-btn.active { background: var(--sidebar-active); color: #ffffff; }
    .nav-count {
      font-size: 11px;
      padding: 1px 7px;
      border-radius: 999px;
      background: rgba(255,255,255,0.14);
      color: #f8fafc;
    }
    .sidebar-foot {
      border-top: 1px solid rgba(255,255,255,0.08);
      padding-top: 14px;
      font-size: 12px;
      color: #94a3b8;
    }
    .main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .topbar {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 12px 24px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      position: sticky;
      top: 0;
      z-index: 20;
    }
    .topbar-left { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .topbar-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .content { padding: 20px 24px 36px; max-width: 1320px; width: 100%; margin: 0 auto; }
    .stepper {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }
    .step-pill {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 12px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      cursor: pointer;
      transition: border-color 0.15s, transform 0.12s, box-shadow 0.15s;
      text-align: left;
    }
    .step-pill:hover { border-color: var(--primary); transform: translateY(-1px); box-shadow: var(--shadow); }
    .step-pill.done { border-color: var(--pass-bd); background: #f0fdf4; }
    .step-pill.current { border-color: var(--primary); background: var(--info-bg); }
    .step-num {
      width: 24px;
      height: 24px;
      border-radius: 999px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 12px;
      font-weight: 700;
      background: var(--surface-alt);
      color: var(--text-muted);
      flex-shrink: 0;
    }
    .step-pill.done .step-num { background: #059669; color: #fff; }
    .step-pill.current .step-num { background: var(--primary); color: #fff; }
    .step-title { font-size: 12.5px; font-weight: 600; color: var(--text); }
    .step-sub { font-size: 11px; color: var(--text-muted); }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      padding: 18px 20px;
      margin-bottom: 18px;
      animation: fadeIn 0.18s ease-out;
    }
    @keyframes fadeIn { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: translateY(0); } }
    .card-title { font-size: 15px; font-weight: 600; margin: 0 0 12px; display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
    .grid-kpi {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(148px, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .kpi {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
      box-shadow: var(--shadow);
      cursor: pointer;
      transition: transform 0.12s, border-color 0.15s, box-shadow 0.15s;
      text-align: left;
    }
    .kpi:hover { transform: translateY(-2px); border-color: #93c5fd; }
    .kpi.active { border-color: var(--primary); box-shadow: 0 0 0 2px rgba(37,99,235,0.18); }
    .kpi-label { font-size: 11.5px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.04em; font-weight: 600; }
    .kpi-val { font-size: 24px; font-weight: 700; margin-top: 4px; }
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 2px 9px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 600;
      border: 1px solid transparent;
      white-space: nowrap;
    }
    .badge-pass { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }
    .badge-exc { background: var(--exc-bg); color: var(--exc-fg); border-color: var(--exc-bd); }
    .badge-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }
    .badge-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); }
    .badge-neutral { background: var(--surface-alt); color: #334155; border-color: var(--border); }
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      padding: 8px 14px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
      transition: all 0.15s;
    }
    .btn:hover:not(:disabled) { background: var(--surface-alt); }
    .btn:active:not(:disabled) { transform: scale(0.98); }
    .btn:disabled { opacity: 0.5; cursor: not-allowed; }
    .btn-primary { background: var(--primary); color: #fff; border-color: var(--primary); }
    .btn-primary:hover:not(:disabled) { background: var(--primary-hover); }
    .btn-success { background: #059669; color: #fff; border-color: #059669; }
    .btn-success:hover:not(:disabled) { background: #047857; }
    .btn-danger { background: #e11d48; color: #fff; border-color: #e11d48; }
    .btn-danger:hover:not(:disabled) { background: #be123c; }
    .btn-sm { padding: 5px 10px; font-size: 12px; }
    .btn-pill { border-radius: 999px; }
    .btn-pill.active { background: var(--primary); color: #fff; border-color: var(--primary); }
    .input, .select, .textarea {
      width: 100%;
      padding: 8px 11px;
      border: 1px solid var(--border);
      border-radius: 8px;
      font-size: 13px;
      font-family: inherit;
      background: #fff;
      color: var(--text);
    }
    .textarea { font-family: var(--mono); font-size: 12px; min-height: 120px; resize: vertical; }
    .input:focus, .select:focus, .textarea:focus { outline: 2px solid #93c5fd; border-color: var(--primary); }
    .toolbar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
    .toolbar .input { max-width: 280px; }
    .toolbar .select { max-width: 175px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--text-muted); font-weight: 600; background: var(--surface-alt); }
    th.sortable { cursor: pointer; user-select: none; }
    th.sortable:hover { color: var(--text); }
    tr.row-click { cursor: pointer; transition: background 0.1s; }
    tr.row-click:hover td { background: #f1f5f9; }
    .table-wrap { overflow-x: auto; }
    .mono { font-family: var(--mono); font-size: 12px; }
    .muted { color: var(--text-muted); font-size: 12px; }
    .banner {
      padding: 12px 16px;
      border-radius: var(--radius);
      margin-bottom: 16px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      font-size: 13px;
      border: 1px solid;
    }
    .banner-warn { background: var(--warn-bg); color: #78350f; border-color: var(--warn-bd); }
    .banner-info { background: var(--info-bg); color: #1e3a8a; border-color: var(--info-bd); }
    .banner-exc { background: var(--exc-bg); color: #881337; border-color: var(--exc-bd); }
    .banner-pass { background: var(--pass-bg); color: #064e3b; border-color: var(--pass-bd); }
    .pill-list { display: flex; flex-wrap: wrap; gap: 4px; }
    .chip {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 6px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 11px;
      font-family: var(--mono);
      color: #334155;
    }
    .dropzone {
      border: 1.5px dashed #cbd5e1;
      border-radius: 8px;
      padding: 10px 12px;
      text-align: center;
      font-size: 12px;
      color: var(--text-muted);
      margin-bottom: 10px;
      cursor: pointer;
      transition: border-color 0.15s, background 0.15s;
    }
    .dropzone.dragover { border-color: var(--primary); background: var(--info-bg); color: var(--primary); }
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.55);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 50;
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      background: var(--surface);
      border-radius: 12px;
      max-width: 440px;
      width: 100%;
      padding: 22px 24px;
      box-shadow: 0 20px 25px -5px rgba(15, 23, 42, 0.2);
    }
    .modal h2 { margin: 0 0 6px; font-size: 17px; }
    .form-group { margin-bottom: 12px; }
    .form-group label { display: block; font-size: 12px; font-weight: 600; margin-bottom: 4px; color: #334155; }
    .demo-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
    .demo-chip {
      padding: 4px 9px;
      border-radius: 6px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      font-size: 11.5px;
      cursor: pointer;
      transition: all 0.12s;
    }
    .demo-chip:hover { border-color: var(--primary); color: var(--primary); background: var(--info-bg); }
    .toast {
      position: fixed;
      bottom: 20px;
      right: 20px;
      padding: 11px 16px;
      border-radius: 8px;
      background: #0f172a;
      color: #fff;
      font-size: 13px;
      box-shadow: 0 10px 15px -3px rgba(0,0,0,0.2);
      z-index: 60;
      display: none;
      max-width: 420px;
    }
    .toast.show { display: block; animation: fadeIn 0.15s ease-out; }
    .toast.toast-ok { background: #065f46; }
    .toast.toast-err { background: #9f1239; }
    .split { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .bar-track { height: 8px; background: var(--surface-alt); border-radius: 999px; overflow: hidden; margin-top: 4px; }
    .bar-fill { height: 100%; background: var(--primary); border-radius: 999px; transition: width 0.35s ease; }
    .copy-btn {
      border: 0;
      background: var(--surface-alt);
      color: var(--text-muted);
      border-radius: 5px;
      padding: 2px 6px;
      font-size: 11px;
      cursor: pointer;
    }
    .copy-btn:hover { color: var(--primary); background: var(--info-bg); }
    .hidden { display: none !important; }
    @media (max-width: 860px) {
      body { flex-direction: column; }
      .sidebar { width: 100%; flex-direction: row; align-items: center; justify-content: space-between; padding: 10px 14px; }
      .brand { border-bottom: 0; margin-bottom: 0; padding: 0; }
      .nav { flex-direction: row; flex: 0; }
      .sidebar-foot { display: none; }
      .split { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-title">Maker–Checker</div>
      <div class="brand-sub">Validation Workbench</div>
    </div>
    <nav class="nav" aria-label="Primary">
      <button class="nav-btn active" data-tab="cases"><span>Cases &amp; Queue</span><span id="navCasesCount" class="nav-count">0</span></button>
      <button class="nav-btn" data-tab="rules"><span>Ruleset Lifecycle</span><span id="navRulesCount" class="nav-count">0</span></button>
      <button class="nav-btn" data-tab="aliases"><span>Alias Suggestions</span></button>
      <button class="nav-btn" data-tab="admin"><span>Audit &amp; Admin</span></button>
    </nav>
    <div class="sidebar-foot" id="sidebarFoot">
      Connecting…
    </div>
  </aside>

  <div class="main">
    <header class="topbar">
      <div class="topbar-left">
        <span id="healthBadge" class="badge badge-neutral">Checking health…</span>
        <span id="rulesetBadge" class="badge badge-neutral hidden"></span>
      </div>
      <div class="topbar-right">
        <button id="refreshTopBtn" class="btn btn-sm" title="Refresh state">↻ Refresh</button>
        <span id="actorBadge" class="badge badge-neutral">Not signed in</span>
        <button id="authBtn" class="btn btn-primary btn-sm">Sign In</button>
      </div>
    </header>

    <main class="content">
      <div id="workflowStepper" class="stepper"></div>
      <div id="globalBanner"></div>
      <div id="errorBanner" class="banner banner-exc hidden"></div>

      <!-- TAB: CASES -->
      <section id="tab-cases">
        <div id="caseListView">
          <div class="grid-kpi" id="kpiGrid"></div>
          <div class="card">
            <div class="card-title">
              <span>Validation Queue <span class="muted" style="font-weight:400;">(click any row or KPI card to filter/inspect)</span></span>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button id="runAllBtn" class="btn btn-primary btn-sm hidden">Run All Validations</button>
                <button id="exportCsvBtn" class="btn btn-sm hidden">Export CSV</button>
              </div>
            </div>
            <div class="toolbar">
              <input id="searchInput" class="input" type="search" placeholder="Search request ID or masked customer… (press /)" />
              <select id="verdictFilter" class="select">
                <option value="ALL">All Verdicts</option>
                <option value="PASS">PASS</option>
                <option value="EXCEPTION">EXCEPTION</option>
                <option value="INCOMPLETE">INCOMPLETE</option>
              </select>
              <select id="statusFilter" class="select">
                <option value="ALL">All Statuses</option>
                <option value="Pending">Pending</option>
                <option value="Approved">Approved</option>
                <option value="Investigate">Investigate</option>
                <option value="Validation incomplete">Validation incomplete</option>
              </select>
              <button id="clearFiltersBtn" class="btn btn-sm hidden">Clear Filters</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th class="sortable" data-sort="request_id">Request ID ↕</th>
                    <th>Customer</th>
                    <th class="sortable" data-sort="verdict">Verdict ↕</th>
                    <th>Fields (Match / Req / Exc / Unreq)</th>
                    <th>Docs</th>
                    <th>Approvals</th>
                    <th class="sortable" data-sort="status">Status ↕</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody id="casesTbody"></tbody>
              </table>
            </div>
          </div>
        </div>

        <div id="caseDetailView" class="hidden"></div>
      </section>

      <!-- TAB: RULES -->
      <section id="tab-rules" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">
              <span id="proposeCardTitle">Propose Ruleset Change</span>
              <button id="proposeInboxBtn" class="btn btn-sm">Load ruleset.yaml Inbox</button>
            </div>
            <p class="muted" style="margin-top:0;">
              Stricter human proposals auto-publish when safe; looser or baseline proposals require independent Admin approval (baseline requires 2 Admins).
            </p>
            <div id="ruleDropzone" class="dropzone">
              Drop a <code>.yaml</code>, <code>.yml</code>, or <code>.json</code> ruleset file here, or click to browse
              <input id="ruleFileInput" type="file" accept=".yaml,.yml,.json" class="hidden" />
            </div>
            <div class="form-group">
              <label for="ruleFormat">Format</label>
              <select id="ruleFormat" class="select">
                <option value="yaml">YAML</option>
                <option value="json">JSON</option>
              </select>
            </div>
            <div class="form-group">
              <label for="ruleText">Ruleset Content</label>
              <textarea id="ruleText" class="textarea" placeholder="Paste YAML or JSON ruleset here…"></textarea>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="submitRuleBtn" class="btn btn-primary">Submit Proposal</button>
              <button id="revertRuleBtn" class="btn btn-danger hidden">Revert to Previous Human-Approved</button>
            </div>
          </div>

          <div class="card">
            <div class="card-title">
              <span>Proposals Queue</span>
              <button id="refreshProposalsBtn" class="btn btn-sm">Refresh</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Proposal</th>
                    <th>Author</th>
                    <th>Type</th>
                    <th>Status</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody id="proposalsTbody"></tbody>
              </table>
            </div>
          </div>
        </div>
        <div id="proposalDetailCard" class="card hidden"></div>
      </section>

      <!-- TAB: ALIASES -->
      <section id="tab-aliases" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">Alias Similarity Ranker</div>
            <p class="muted" style="margin-top:0;">
              Offline character n-gram TF-IDF ranker over configured field dictionaries. Abstains on weak or competing matches.
            </p>
            <div class="form-group">
              <label for="aliasLabel">Unmapped Source Label</label>
              <input id="aliasLabel" class="input" placeholder="e.g. Settlement Rtg or Settlement Method" />
              <div class="demo-chips" style="margin-top:8px;">
                <button type="button" class="demo-chip alias-try" data-label="Settlement Rtg">Settlement Rtg</button>
                <button type="button" class="demo-chip alias-try" data-label="Settlement Method">Settlement Method</button>
                <button type="button" class="demo-chip alias-try" data-label="ACH Hold Flag">ACH Hold Flag</button>
                <button type="button" class="demo-chip alias-try" data-label="Delivery Pref">Delivery Pref</button>
              </div>
            </div>
            <div class="form-group">
              <label for="aliasSource">Source (optional for global, required for source-aware rulesets)</label>
              <select id="aliasSource" class="select">
                <option value="">(None / Global)</option>
                <option value="request">request</option>
                <option value="change_log">change_log</option>
                <option value="request_header">request_header</option>
                <option value="evidence">evidence</option>
              </select>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="suggestAliasBtn" class="btn btn-primary">Rank Candidates</button>
            </div>
          </div>

          <div class="card" id="aliasResultCard">
            <div class="card-title">Suggestion Output</div>
            <p class="muted">Click any sample label or enter your own and press <strong>Rank Candidates</strong>.</p>
          </div>
        </div>
      </section>

      <!-- TAB: ADMIN -->
      <section id="tab-admin" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">
              <span>Tamper-Evident Audit Chain</span>
              <button id="verifyBtn" class="btn btn-primary btn-sm">Verify Ledger</button>
            </div>
            <div id="verifyResult" class="muted">Sign in to verify the HMAC-chained SQLite audit ledger.</div>
          </div>

          <div class="card">
            <div class="card-title">Scoped Agent Tokens (Admin Only)</div>
            <div class="form-group">
              <label for="tokenMinutes">Validity (1–1440 minutes)</label>
              <input id="tokenMinutes" class="input" type="number" min="1" max="1440" value="60" />
            </div>
            <button id="issueTokenBtn" class="btn btn-primary btn-sm">Issue Agent Token</button>
            <div id="issuedTokenBox" style="margin-top:12px;"></div>
            <hr style="border:0;border-top:1px solid var(--border);margin:16px 0;" />
            <div class="form-group">
              <label for="revokeTokenId">Revoke Token ID</label>
              <div style="display:flex;gap:8px;">
                <input id="revokeTokenId" class="input" placeholder="token_id" />
                <button id="revokeTokenBtn" class="btn btn-danger btn-sm">Revoke</button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>

  <!-- SIGN IN MODAL -->
  <div id="loginModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="loginTitle">
    <div class="modal">
      <h2 id="loginTitle">Sign In to Workbench</h2>
      <p class="muted" style="margin-top:0;">Authenticated sessions use Core's simulated accounts and salted scrypt verification.</p>
      <div id="demoWarning" class="banner banner-warn hidden" style="margin-bottom:12px;padding:8px 12px;font-size:12px;">
        <code>DEMO_PASSWORD</code> is not set in the server environment. Sign-in will be refused until it is configured.
      </div>
      <div id="loginError" class="banner banner-exc hidden" style="margin-bottom:12px;padding:8px 12px;font-size:12px;"></div>
      <form id="loginForm">
        <div class="form-group">
          <label for="loginUser">Username</label>
          <input id="loginUser" class="input" autocomplete="username" required />
          <div id="demoChips" class="demo-chips"></div>
        </div>
        <div class="form-group">
          <label for="loginPass">Password</label>
          <input id="loginPass" class="input" type="password" autocomplete="current-password" required />
        </div>
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px;">
          <button type="button" id="cancelLoginBtn" class="btn">Cancel</button>
          <button id="loginSubmitBtn" type="submit" class="btn btn-primary">Sign In</button>
        </div>
      </form>
    </div>
  </div>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script>
    const state = {
      app: null,
      cases: [],
      isPreview: false,
      selectedCaseId: null,
      detailFieldFilter: 'ALL',
      proposals: [],
      activeTab: 'cases',
      sortBy: 'request_id',
      sortDir: 1,
      kpiFilter: null
    };

    const $ = (id) => document.getElementById(id);

    function esc(v) {
      if (v === null || v === undefined) return '';
      return String(v)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function toast(msg, kind = 'info') {
      const el = $('toast');
      el.textContent = msg;
      el.className = 'toast show' + (kind === 'ok' ? ' toast-ok' : kind === 'err' ? ' toast-err' : '');
      clearTimeout(el._t);
      el._t = setTimeout(() => el.classList.remove('show'), 3600);
    }

    window.copyText = async function(text, label = 'Copied') {
      try {
        await navigator.clipboard.writeText(text);
        toast(label + ': ' + text.slice(0, 18) + (text.length > 18 ? '…' : ''), 'ok');
      } catch (_) {
        toast('Copy failed', 'err');
      }
    };

    function showError(msg) {
      const el = $('errorBanner');
      if (!msg) { el.classList.add('hidden'); el.textContent = ''; return; }
      el.textContent = msg;
      el.classList.remove('hidden');
      toast(msg, 'err');
    }

    async function withBusy(btn, label, fn) {
      if (!btn) return fn();
      const orig = btn.innerHTML;
      btn.disabled = true;
      btn.textContent = label;
      try { return await fn(); }
      finally { btn.disabled = false; btn.innerHTML = orig; }
    }

    async function api(url, opts = {}) {
      const res = await fetch(url, {
        headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
        ...opts
      });
      const ct = res.headers.get('content-type') || '';
      const data = ct.includes('application/json') ? await res.json() : await res.text();
      if (!res.ok) {
        const msg = (data && data.detail) ? data.detail : (typeof data === 'string' ? data : 'Request failed');
        throw new Error(msg);
      }
      return data;
    }

    function verdictBadge(v) {
      if (v === 'PASS') return '<span class="badge badge-pass">PASS</span>';
      if (v === 'EXCEPTION') return '<span class="badge badge-exc">EXCEPTION</span>';
      return '<span class="badge badge-warn">' + esc(v || 'INCOMPLETE') + '</span>';
    }

    function statusBadge(s) {
      if (s === 'Approved' || s === 'published' || s === 'ruleset_published') return '<span class="badge badge-pass">' + esc(s) + '</span>';
      if (s === 'Investigate' || s === 'rejected' || s === 'rule_rejected') return '<span class="badge badge-exc">' + esc(s) + '</span>';
      if (s === 'Pending' || s === 'pending' || s === 'UNAPPROVED RULESET') return '<span class="badge badge-info">' + esc(s) + '</span>';
      return '<span class="badge badge-warn">' + esc(s) + '</span>';
    }

    window.switchTab = function(tab) {
      state.activeTab = tab;
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tab));
      ['cases', 'rules', 'aliases', 'admin'].forEach(t => $('tab-' + t).classList.toggle('hidden', t !== tab));
      showError('');
      if (tab === 'rules' && state.app?.actor && state.app?.service_available) loadProposals();
    };

    async function refreshAll() {
      showError('');
      try {
        state.app = await api('/api/state');
        renderHeader();
        await loadCasesOrPreview();
        if (state.activeTab === 'rules' && state.app.actor && state.app.service_available) {
          await loadProposals();
        }
        renderStepper();
      } catch (e) {
        showError(e.message);
      }
    }

    function renderStepper() {
      const { service_available, startup, actor } = state.app || {};
      const hasRuleset = !!(startup && startup.active_ruleset);
      const hasLiveCases = !state.isPreview && state.cases.length > 0;
      const hasDecision = !state.isPreview && state.cases.some(c => (c.decisions || []).length > 0);
      const steps = [
        { n: 1, title: 'Sign In', sub: actor ? `${actor.user} (${actor.role})` : 'Choose Maker/Checker/Admin', done: !!actor, act: () => actor ? switchTab('cases') : openLogin() },
        { n: 2, title: 'Baseline Ruleset', sub: hasRuleset ? 'Active & verified' : (service_available ? 'Admin import & approve' : 'Preview active'), done: hasRuleset, act: () => switchTab('rules') },
        { n: 3, title: 'Validate & Submit', sub: hasLiveCases ? `${state.cases.length} live cases` : 'Run all & Maker submit', done: hasLiveCases, act: () => switchTab('cases') },
        { n: 4, title: 'Checker Decision', sub: hasDecision ? 'Decisions recorded' : 'Independent Approve/Investigate', done: hasDecision, act: () => switchTab('cases') }
      ];
      let foundCurrent = false;
      $('workflowStepper').innerHTML = steps.map((s, idx) => {
        const cls = s.done ? 'done' : (!foundCurrent ? (foundCurrent = true, 'current') : '');
        return `<button type="button" class="step-pill ${cls}" onclick="window._stepAct(${idx})">
          <span class="step-num">${s.done ? '✓' : s.n}</span>
          <div><div class="step-title">${esc(s.title)}</div><div class="step-sub">${esc(s.sub)}</div></div>
        </button>`;
      }).join('');
      window._stepAct = (i) => steps[i].act();
    }

    function renderHeader() {
      const { health, service_available, startup, actor, demo_password_configured, demo_users } = state.app;
      const hb = $('healthBadge');
      if (health.status === 'ok') {
        hb.className = 'badge badge-pass';
        hb.textContent = 'System Ready';
      } else if (health.status === 'baseline_pending') {
        hb.className = 'badge badge-warn';
        hb.textContent = 'Baseline Ruleset Pending';
      } else if (health.status === 'pending') {
        hb.className = 'badge badge-warn';
        hb.textContent = 'Preview Mode (Pending Handoffs)';
      } else {
        hb.className = 'badge badge-exc';
        hb.textContent = 'Startup Failed';
      }

      const rb = $('rulesetBadge');
      if (startup && startup.active_ruleset) {
        rb.classList.remove('hidden');
        rb.className = 'badge badge-neutral mono';
        rb.textContent = 'Ruleset ' + startup.active_ruleset.slice(0, 12);
      } else {
        rb.classList.add('hidden');
      }

      const ab = $('actorBadge');
      const authBtn = $('authBtn');
      if (actor) {
        ab.className = 'badge badge-info';
        ab.textContent = `${actor.user} (${actor.staff_id} · ${actor.role})`;
        authBtn.textContent = 'Sign Out';
        authBtn.className = 'btn btn-sm';
      } else {
        ab.className = 'badge badge-neutral';
        ab.textContent = 'Not signed in';
        authBtn.textContent = 'Sign In';
        authBtn.className = 'btn btn-primary btn-sm';
      }

      $('sidebarFoot').innerHTML = service_available
        ? 'Mode: <strong>Live Ledger</strong>'
        : 'Mode: <strong>Synthetic Preview</strong>';

      const isAdmin = actor && actor.role === 'admin';
      const isLive = service_available && !!actor;
      const hasRuleset = !!(startup && startup.active_ruleset);
      $('runAllBtn').classList.toggle('hidden', !(isLive && hasRuleset));
      $('exportCsvBtn').classList.toggle('hidden', !(isLive && hasRuleset));
      $('revertRuleBtn').classList.toggle('hidden', !(isLive && isAdmin && hasRuleset));
      $('proposeCardTitle').textContent = hasRuleset ? 'Propose Ruleset Change' : 'Import Baseline Ruleset (Admin Only)';

      const gb = $('globalBanner');
      if (!service_available) {
        gb.innerHTML = '<div class="banner banner-warn"><div><strong>Synthetic Preview Mode:</strong> Core/Data handoffs are pending. Displaying the 5 synthetic scenarios. Maker submissions and Checker decisions are disabled.</div></div>';
      } else if (!hasRuleset) {
        gb.innerHTML = `<div class="banner banner-warn"><div><strong>Baseline Ruleset Pending:</strong> Import and approve a baseline ruleset before running live validations. ${isAdmin ? 'Go to <strong>Ruleset Lifecycle</strong> to import <code>ruleset.yaml</code>.' : 'Sign in as an Admin to import the baseline.'}</div><button class="btn btn-sm" onclick="switchTab('rules')">Open Ruleset Lifecycle</button></div>`;
      } else if (!actor) {
        gb.innerHTML = '<div class="banner banner-info"><div><strong>Sign in required for live operations:</strong> Showing synthetic preview below. Sign in to run validations, submit cases, record Checker decisions, or review rulesets.</div><button class="btn btn-primary btn-sm" onclick="openLogin()">Sign In</button></div>';
      } else {
        gb.innerHTML = '';
      }

      // Demo chips in login modal (one Maker, one Checker, one Admin for quick testing)
      $('demoWarning').classList.toggle('hidden', demo_password_configured);
      const primaryDemoUsers = new Set(['maker1', 'checker1', 'admin1']);
      $('demoChips').innerHTML = (demo_users || [])
        .filter(u => primaryDemoUsers.has(u.username))
        .map(u =>
          `<button type="button" class="demo-chip" onclick="pickDemoUser('${esc(u.username)}')">${esc(u.username)} <span class="muted">(${esc(u.role)})</span></button>`
        ).join('');
    }

    window.pickDemoUser = function(u) {
      $('loginUser').value = u;
      $('loginPass').focus();
    };

    window.openLogin = function() {
      $('loginError').classList.add('hidden');
      $('loginModal').classList.add('open');
      $('loginUser').focus();
    };

    async function loadCasesOrPreview() {
      const { service_available, actor, startup } = state.app;
      const hasRuleset = !!(startup && startup.active_ruleset);
      if (service_available && actor && hasRuleset) {
        state.isPreview = false;
        const data = await api('/api/cases');
        state.cases = data.cases || [];
      } else {
        state.isPreview = true;
        const data = await api('/api/preview');
        state.cases = (data.results || []).map(r => ({
          request_id: r.request_id,
          run_id: null,
          result: r,
          customer_id_masked: r.customer_id_masked || r.customer_id,
          status: 'Preview Only',
          approvals: 0,
          required_checkers: r.required_checkers || 1,
          decisions: []
        }));
      }
      $('navCasesCount').textContent = state.cases.length;
      renderKpis();
      renderCasesTable();
      if (state.selectedCaseId) {
        const found = state.cases.find(c => c.request_id === state.selectedCaseId);
        if (found) renderCaseDetail(found);
        else closeCaseDetail();
      }
    }

    window.applyKpiFilter = function(key) {
      if (state.kpiFilter === key || key === 'ALL') {
        state.kpiFilter = null;
        $('verdictFilter').value = 'ALL';
        $('statusFilter').value = 'ALL';
      } else {
        state.kpiFilter = key;
        if (['PASS', 'EXCEPTION', 'INCOMPLETE'].includes(key)) {
          $('verdictFilter').value = key;
          $('statusFilter').value = 'ALL';
        } else {
          $('verdictFilter').value = 'ALL';
          $('statusFilter').value = key;
        }
      }
      renderKpis();
      renderCasesTable();
    };

    function renderKpis() {
      const total = state.cases.length;
      const pass = state.cases.filter(c => c.result?.verdict === 'PASS').length;
      const exc = state.cases.filter(c => c.result?.verdict === 'EXCEPTION').length;
      const inc = state.cases.filter(c => c.result?.verdict === 'INCOMPLETE').length;
      const pending = state.cases.filter(c => c.status === 'Pending').length;
      const approved = state.cases.filter(c => c.status === 'Approved').length;
      const cards = [
        ['ALL', 'Total Cases', total],
        ['PASS', 'PASS', pass],
        ['EXCEPTION', 'EXCEPTION', exc],
        ['INCOMPLETE', 'INCOMPLETE', inc],
        ['Pending', 'Pending Review', pending],
        ['Approved', 'Approved', approved]
      ];
      $('kpiGrid').innerHTML = cards.map(([k, l, v]) =>
        `<button type="button" class="kpi ${state.kpiFilter === k ? 'active' : ''}" onclick="applyKpiFilter('${k}')">
          <div class="kpi-label">${l}</div><div class="kpi-val">${v}</div>
        </button>`
      ).join('');
    }

    function renderCasesTable() {
      const q = $('searchInput').value.trim().toLowerCase();
      const vf = $('verdictFilter').value;
      const sf = $('statusFilter').value;
      $('clearFiltersBtn').classList.toggle('hidden', !q && vf === 'ALL' && sf === 'ALL');

      let rows = state.cases.filter(c => {
        const r = c.result || {};
        if (vf !== 'ALL' && r.verdict !== vf) return false;
        if (sf !== 'ALL' && c.status !== sf) return false;
        if (q) {
          const hay = `${c.request_id} ${c.customer_id_masked || ''}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      });

      rows.sort((a, b) => {
        const va = state.sortBy === 'verdict' ? (a.result?.verdict || '') : (a[state.sortBy] || '');
        const vb = state.sortBy === 'verdict' ? (b.result?.verdict || '') : (b[state.sortBy] || '');
        return va.localeCompare(vb) * state.sortDir;
      });

      if (!rows.length) {
        $('casesTbody').innerHTML = '<tr><td colspan="8" class="muted" style="text-align:center;padding:24px;">No cases match the current filters. Run validations or clear filters.</td></tr>';
        return;
      }

      const canQuickSubmit = !state.isPreview && state.app?.actor?.role === 'operator';
      $('casesTbody').innerHTML = rows.map(c => {
        const r = c.result || {};
        const s = r.summary || {};
        const quickSub = canQuickSubmit && c.status === 'Pending'
          ? `<button class="btn btn-sm btn-primary" onclick="event.stopPropagation();quickSubmit('${esc(c.request_id)}', this)">Submit</button>`
          : '';
        return `<tr class="row-click" onclick="openCase('${esc(c.request_id)}')">
          <td class="mono"><strong>${esc(c.request_id)}</strong></td>
          <td class="mono">${esc(c.customer_id_masked || '••••')}</td>
          <td>${verdictBadge(r.verdict)}</td>
          <td class="mono">${s.matched ?? 0} / ${s.requested ?? 0} / ${s.exceptions ?? 0} / ${s.unrequested ?? 0}</td>
          <td class="mono">${s.documents ?? 0}</td>
          <td class="mono">${c.approvals ?? 0} / ${c.required_checkers ?? 1}</td>
          <td>${statusBadge(c.status)}</td>
          <td style="display:flex;gap:6px;flex-wrap:wrap;">
            ${quickSub}
            <button class="btn btn-sm" onclick="event.stopPropagation();openCase('${esc(c.request_id)}')">Inspect</button>
          </td>
        </tr>`;
      }).join('');
    }

    window.quickSubmit = async function(requestId, btn) {
      showError('');
      await withBusy(btn, 'Submitting…', async () => {
        try {
          await api(`/api/cases/${encodeURIComponent(requestId)}/submit`, {
            method: 'POST',
            body: JSON.stringify({ submission_id: `sub-${requestId.toLowerCase()}-${Date.now().toString().slice(-5)}` })
          });
          toast(`Submitted ${requestId}`, 'ok');
          await refreshAll();
        } catch (e) { showError(e.message); }
      });
    };

    window.openCase = async function(requestId) {
      state.selectedCaseId = requestId;
      state.detailFieldFilter = 'ALL';
      let c = state.cases.find(x => x.request_id === requestId);
      if (!state.isPreview && state.app?.actor) {
        try { c = await api('/api/cases/' + encodeURIComponent(requestId)); } catch (_) {}
      }
      if (!c) return;
      renderCaseDetail(c);
      $('caseListView').classList.add('hidden');
      $('caseDetailView').classList.remove('hidden');
    };

    window.closeCaseDetail = function() {
      state.selectedCaseId = null;
      $('caseDetailView').classList.add('hidden');
      $('caseListView').classList.remove('hidden');
    };

    window.setDetailFieldFilter = function(f) {
      state.detailFieldFilter = f;
      const c = state.cases.find(x => x.request_id === state.selectedCaseId);
      if (c) renderCaseDetail(c);
    };

    function renderCaseDetail(c) {
      const r = c.result || {};
      const s = r.summary || {};
      const actor = state.app?.actor;
      const isOperator = actor && actor.role === 'operator';
      const canLive = !state.isPreview && !!actor;
      const isException = r.verdict === 'EXCEPTION';
      const canDecide = canLive && isOperator && c.status === 'Pending' && (r.verdict === 'PASS' || r.verdict === 'EXCEPTION');

      const findingsHtml = (r.case_findings || []).length ? `
        <div class="card">
          <div class="card-title">Case-Level Findings</div>
          ${(r.case_findings || []).map(f => `
            <div class="banner banner-exc" style="margin-bottom:8px;">
              <div><strong>${esc(f.code)}</strong> (${esc(f.rule)}): ${esc(f.reason)}</div>
            </div>
          `).join('')}
        </div>` : '';

      const allFields = r.fields || [];
      const shownFields = allFields.filter(f => state.detailFieldFilter === 'ALL' || f.result === state.detailFieldFilter);

      const fieldsHtml = shownFields.map(f => {
        const exp = f.expected || {};
        const act = f.actual || {};
        const steps = (f.steps || []).map(st => `<span class="chip">${esc(st)}</span>`).join('');
        const labels = (f.labels || []).map(lb => `<span class="badge badge-warn">${esc(lb)}</span>`).join(' ');
        const findings = (f.findings || []).map(fn => `<div style="color:var(--exc-fg);font-size:12px;"><strong>${esc(fn.code)}:</strong> ${esc(fn.reason)}</div>`).join('');
        const ev = (f.evidence || []).map(e => `<div class="mono" style="font-size:11.5px;">${esc(e.document_ref)} <span class="badge badge-neutral">${esc(e.status || 'checked')}</span> ${e.document_sha256 ? `<button class="copy-btn" onclick="copyText('${esc(e.document_sha256)}','SHA256 copied')">sha256</button>` : ''}</div>`).join('');
        const suggestBtn = f.result === 'EXCEPTION'
          ? `<button class="btn btn-sm" style="margin-top:4px;" onclick="jumpToAlias('${esc(f.field)}')">Suggest Alias →</button>`
          : '';
        return `<tr>
          <td><strong class="mono">${esc(f.field)}</strong><div style="margin-top:4px;">${labels}</div>${suggestBtn}</td>
          <td>${verdictBadge(f.result)}</td>
          <td class="mono">
            <div>New: <strong>${esc(exp.normalised ?? '')}</strong> <span class="muted">(raw: ${esc(exp.raw ?? '')})</span></div>
            ${exp.old ? `<div class="muted">Old: ${esc(exp.old.normalised ?? '')} (raw: ${esc(exp.old.raw ?? '')})</div>` : ''}
          </td>
          <td class="mono">
            <div>New: <strong>${esc(act.normalised ?? '')}</strong> <span class="muted">(raw: ${esc(act.raw ?? '')})</span></div>
            ${act.old ? `<div class="muted">Old: ${esc(act.old.normalised ?? '')} (raw: ${esc(act.old.raw ?? '')})</div>` : ''}
          </td>
          <td><div class="pill-list">${steps || '<span class="muted">—</span>'}</div></td>
          <td>${findings || '<span class="muted">None</span>'}${ev ? '<div style="margin-top:6px;">' + ev + '</div>' : ''}</td>
        </tr>`;
      }).join('');

      const decisionsHtml = (c.decisions || []).length
        ? c.decisions.map(d => `
          <div style="padding:10px 0;border-bottom:1px solid var(--border);">
            <div style="display:flex;justify-content:space-between;gap:8px;">
              <span>${statusBadge(d.choice)} by <strong class="mono">${esc(d.actor)}</strong></span>
              <span class="muted mono">${esc(d.at || '')}</span>
            </div>
            ${d.note ? `<div style="margin-top:4px;font-size:13px;">${esc(d.note)}</div>` : ''}
          </div>`).join('')
        : '<p class="muted">No Checker decisions recorded on this run yet.</p>';

      $('caseDetailView').innerHTML = `
        <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap;">
          <button class="btn btn-sm" onclick="closeCaseDetail()">← Back to Queue (Esc)</button>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            ${c.result_hash ? `<button class="btn btn-sm" onclick="copyText('${esc(c.result_hash)}','Result hash copied')">Copy Result Hash</button>` : ''}
            ${canLive && c.run_id ? `<button class="btn btn-sm" onclick="replayRun('${esc(c.run_id)}', this)">Verify Replay</button>` : ''}
          </div>
        </div>

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
            <div>
              <h2 style="margin:0;font-size:20px;" class="mono">${esc(c.request_id)}</h2>
              <div class="muted mono" style="margin-top:4px;">
                Customer: ${esc(c.customer_id_masked || '••••')} · Approvals: ${c.approvals ?? 0} / ${c.required_checkers ?? 1}
                ${c.run_id ? ` · Run: ${esc(c.run_id.slice(0, 12))}` : ''}
              </div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;">
              ${verdictBadge(r.verdict)}
              ${statusBadge(c.status)}
            </div>
          </div>
          <div class="grid-kpi" style="margin-top:14px;margin-bottom:0;">
            <div class="kpi" style="cursor:default;"><div class="kpi-label">Requested</div><div class="kpi-val">${s.requested ?? 0}</div></div>
            <div class="kpi" style="cursor:default;"><div class="kpi-label">Matched</div><div class="kpi-val">${s.matched ?? 0}</div></div>
            <div class="kpi" style="cursor:default;"><div class="kpi-label">Exceptions</div><div class="kpi-val">${s.exceptions ?? 0}</div></div>
            <div class="kpi" style="cursor:default;"><div class="kpi-label">Unrequested</div><div class="kpi-val">${s.unrequested ?? 0}</div></div>
            <div class="kpi" style="cursor:default;"><div class="kpi-label">Documents</div><div class="kpi-val">${s.documents ?? 0}</div></div>
          </div>
        </div>

        ${canLive && isOperator ? `
        <div class="split">
          <div class="card">
            <div class="card-title">Maker Submission</div>
            <p class="muted" style="margin-top:0;">Submit this case as Maker (records submitter for separation-of-duty enforcement).</p>
            <div style="display:flex;gap:8px;">
              <input id="submissionIdInput" class="input mono" value="sub-${esc(c.request_id.toLowerCase())}-${Date.now().toString().slice(-4)}" />
              <button class="btn btn-primary" onclick="submitCase('${esc(c.request_id)}', this)">Submit Case</button>
            </div>
          </div>
          <div class="card">
            <div class="card-title">Checker Decision</div>
            <div id="decisionError" class="banner banner-exc hidden" style="margin-bottom:10px;padding:8px 12px;font-size:12px;"></div>
            ${canDecide ? `
              <div class="form-group">
                <label for="decisionNote">Written Reason / Note ${isException ? '<span style="color:var(--exc-fg);">(Required to approve an EXCEPTION)</span>' : '(optional for PASS)'}</label>
                <textarea id="decisionNote" class="textarea" style="min-height:70px;font-family:var(--sans);" placeholder="Enter review rationale…" oninput="updateNoteHint(${isException})"></textarea>
                <div id="noteHint" class="muted" style="margin-top:4px;">0 / 2000 characters</div>
              </div>
              <div style="display:flex;gap:8px;">
                <button id="approveCaseBtn" class="btn btn-success" onclick="decideCase('${esc(c.request_id)}','${esc(c.run_id)}','${esc(c.result_hash)}','Approve', this)">Approve</button>
                <button class="btn btn-danger" onclick="decideCase('${esc(c.request_id)}','${esc(c.run_id)}','${esc(c.result_hash)}','Investigate', this)">Investigate</button>
              </div>
            ` : `<p class="muted" style="margin-top:0;">Decisions are available to an independent Operator when case status is <strong>Pending</strong> and the case has been submitted.</p>`}
          </div>
        </div>` : ''}

        ${findingsHtml}

        <div class="card">
          <div class="card-title">
            <span>Field-by-Field Trace &amp; Normalization (${shownFields.length}/${allFields.length})</span>
            <div style="display:flex;gap:6px;">
              <button class="btn btn-sm btn-pill ${state.detailFieldFilter === 'ALL' ? 'active' : ''}" onclick="setDetailFieldFilter('ALL')">All</button>
              <button class="btn btn-sm btn-pill ${state.detailFieldFilter === 'EXCEPTION' ? 'active' : ''}" onclick="setDetailFieldFilter('EXCEPTION')">Exceptions</button>
              <button class="btn btn-sm btn-pill ${state.detailFieldFilter === 'PASS' ? 'active' : ''}" onclick="setDetailFieldFilter('PASS')">Passed</button>
            </div>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Result</th>
                  <th>Expected (Request)</th>
                  <th>Actual (Change Log)</th>
                  <th>Normalization Steps</th>
                  <th>Findings &amp; Evidence</th>
                </tr>
              </thead>
              <tbody>${fieldsHtml || '<tr><td colspan="6" class="muted">No matching fields.</td></tr>'}</tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-title">Decision Audit History</div>
          ${decisionsHtml}
        </div>
      `;
    }

    window.updateNoteHint = function(isException) {
      const val = ($('decisionNote')?.value || '');
      const hint = $('noteHint');
      if (!hint) return;
      if (isException && !val.trim()) {
        hint.innerHTML = '<span style="color:var(--exc-fg);">Reason required before approving an EXCEPTION</span>';
      } else {
        hint.textContent = `${val.length} / 2000 characters`;
      }
    };

    window.jumpToAlias = function(field) {
      $('aliasLabel').value = field;
      switchTab('aliases');
    };

    window.submitCase = async function(requestId, btn) {
      showError('');
      const subId = $('submissionIdInput').value.trim();
      await withBusy(btn, 'Submitting…', async () => {
        try {
          await api(`/api/cases/${encodeURIComponent(requestId)}/submit`, {
            method: 'POST',
            body: JSON.stringify({ submission_id: subId })
          });
          toast(`Submitted ${requestId}`, 'ok');
          await refreshAll();
          await openCase(requestId);
        } catch (e) { showError(e.message); }
      });
    };

    window.decideCase = async function(requestId, runId, resultHash, choice, btn) {
      showError('');
      const decErr = $('decisionError');
      if (decErr) { decErr.classList.add('hidden'); decErr.textContent = ''; }
      const note = ($('decisionNote')?.value || '').trim();
      await withBusy(btn, 'Saving…', async () => {
        try {
          await api(`/api/cases/${encodeURIComponent(requestId)}/decide`, {
            method: 'POST',
            body: JSON.stringify({ run_id: runId, result_hash: resultHash, choice, note })
          });
          toast(`Recorded decision: ${choice}`, 'ok');
          await refreshAll();
          await openCase(requestId);
        } catch (e) {
          if (decErr) { decErr.textContent = e.message; decErr.classList.remove('hidden'); }
          showError(e.message);
        }
      });
    };

    window.replayRun = async function(runId, btn) {
      showError('');
      await withBusy(btn, 'Replaying…', async () => {
        try {
          const res = await api(`/api/runs/${encodeURIComponent(runId)}/replay`, { method: 'POST' });
          toast(`Replay status: ${res.status} (matches=${res.matches})`, res.matches ? 'ok' : 'err');
        } catch (e) { showError(e.message); }
      });
    };

    async function loadProposals() {
      try {
        const data = await api('/api/proposals');
        state.proposals = data.proposals || [];
        $('navRulesCount').textContent = state.proposals.length;
        $('proposalsTbody').innerHTML = state.proposals.length
          ? state.proposals.slice().reverse().map(p => `<tr class="row-click" onclick="inspectProposal('${esc(p.proposal_id)}')">
              <td class="mono">${esc(p.proposal_id.slice(0, 10))}</td>
              <td class="mono">${esc(p.author)}</td>
              <td>${p.baseline ? '<span class="badge badge-info">Baseline</span>' : 'Update'}</td>
              <td>${statusBadge(p.status)}</td>
              <td><button class="btn btn-sm" onclick="event.stopPropagation();inspectProposal('${esc(p.proposal_id)}')">Replay &amp; Review</button></td>
            </tr>`).join('')
          : '<tr><td colspan="5" class="muted">No ruleset proposals yet.</td></tr>';
      } catch (e) { showError(e.message); }
    }

    window.inspectProposal = async function(id) {
      showError('');
      try {
        const p = await api(`/api/proposals/${encodeURIComponent(id)}`);
        const isAdmin = state.app?.actor?.role === 'admin';
        const isPending = p.status === 'UNAPPROVED RULESET' || p.status === 'pending';
        const diffRows = (p.diff || []).map(d => `<tr>
          <td class="mono">${esc(d.request_id)}</td>
          <td>${verdictBadge(d.before)} → ${verdictBadge(d.after)}</td>
          <td class="mono">${(d.fields || []).map(f => esc(f.field)).join(', ') || '—'}</td>
        </tr>`).join('');
        const card = $('proposalDetailCard');
        card.classList.remove('hidden');
        card.innerHTML = `
          <div class="card-title">
            <span>Rule Replay: <span class="mono">${esc(p.proposal_id)}</span></span>
            <div style="display:flex;gap:8px;align-items:center;">
              <span class="badge ${p.direction === 'STRICTER' ? 'badge-pass' : 'badge-warn'}">${esc(p.direction)}</span>
              ${statusBadge(p.status)}
            </div>
          </div>
          <p class="muted mono">Hash: ${esc(p.hash)} · Base: ${esc(p.base_hash || 'none (baseline)')}</p>
          ${p.alias_suggestion ? `<div class="banner banner-info">Alias suggestion: <strong>${esc(p.alias_suggestion.label)}</strong> → <strong class="mono">${esc(p.alias_suggestion.field)}</strong></div>` : ''}
          <div class="table-wrap" style="margin-bottom:14px;">
            <table>
              <thead><tr><th>Request ID</th><th>Verdict Change</th><th>Changed Fields</th></tr></thead>
              <tbody>${diffRows || '<tr><td colspan="3" class="muted">No validation outcome changes across current &amp; archived cases.</td></tr>'}</tbody>
            </table>
          </div>
          ${isAdmin && isPending ? `
            <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
              <button class="btn btn-success" onclick="approveProposal('${esc(p.proposal_id)}', this)">Approve Proposal</button>
              <input id="rejectReason" class="input" style="max-width:320px;" placeholder="Rejection reason…" />
              <button class="btn btn-danger" onclick="rejectProposal('${esc(p.proposal_id)}', this)">Reject Proposal</button>
            </div>` : ''}
        `;
      } catch (e) { showError(e.message); }
    };

    window.approveProposal = async function(id, btn) {
      showError('');
      await withBusy(btn, 'Approving…', async () => {
        try {
          const res = await api(`/api/proposals/${encodeURIComponent(id)}/approve`, { method: 'POST' });
          toast(`Proposal ${res.status}`, 'ok');
          await refreshAll();
          await inspectProposal(id);
        } catch (e) { showError(e.message); }
      });
    };

    window.rejectProposal = async function(id, btn) {
      showError('');
      const reason = ($('rejectReason')?.value || '').trim();
      await withBusy(btn, 'Rejecting…', async () => {
        try {
          await api(`/api/proposals/${encodeURIComponent(id)}/reject`, {
            method: 'POST',
            body: JSON.stringify({ reason })
          });
          toast('Proposal rejected', 'ok');
          await loadProposals();
          await inspectProposal(id);
        } catch (e) { showError(e.message); }
      });
    };

    // Event bindings
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    document.querySelectorAll('th.sortable').forEach(th => {
      th.addEventListener('click', () => {
        const key = th.dataset.sort;
        if (state.sortBy === key) state.sortDir *= -1;
        else { state.sortBy = key; state.sortDir = 1; }
        renderCasesTable();
      });
    });

    $('refreshTopBtn').addEventListener('click', () => refreshAll().then(() => toast('Refreshed', 'ok')));

    $('authBtn').addEventListener('click', async () => {
      if (state.app?.actor) {
        await api('/api/auth/logout', { method: 'POST' });
        toast('Signed out');
        await refreshAll();
      } else {
        openLogin();
      }
    });

    $('cancelLoginBtn').addEventListener('click', () => $('loginModal').classList.remove('open'));
    $('loginModal').addEventListener('click', (e) => {
      if (e.target === $('loginModal')) $('loginModal').classList.remove('open');
    });

    $('loginForm').addEventListener('submit', async (e) => {
      e.preventDefault();
      $('loginError').classList.add('hidden');
      await withBusy($('loginSubmitBtn'), 'Signing in…', async () => {
        try {
          await api('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ username: $('loginUser').value, password: $('loginPass').value })
          });
          $('loginPass').value = '';
          $('loginModal').classList.remove('open');
          toast('Signed in', 'ok');
          await refreshAll();
        } catch (err) {
          $('loginError').textContent = err.message;
          $('loginError').classList.remove('hidden');
        }
      });
    });

    $('searchInput').addEventListener('input', renderCasesTable);
    $('verdictFilter').addEventListener('change', () => { state.kpiFilter = null; renderKpis(); renderCasesTable(); });
    $('statusFilter').addEventListener('change', () => { state.kpiFilter = null; renderKpis(); renderCasesTable(); });
    $('clearFiltersBtn').addEventListener('click', () => {
      $('searchInput').value = '';
      applyKpiFilter('ALL');
    });

    // Keyboard shortcuts: / focuses search, Escape closes modal/detail
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        if ($('loginModal').classList.contains('open')) $('loginModal').classList.remove('open');
        else if (state.selectedCaseId) closeCaseDetail();
      } else if (e.key === '/' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        switchTab('cases');
        $('searchInput').focus();
      }
    });

    $('runAllBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Running…', async () => {
        try {
          const res = await api('/api/cases/run-all', { method: 'POST' });
          toast(`Validation run complete (${(res.results || []).length} cases)`, 'ok');
          await refreshAll();
        } catch (err) { showError(err.message); }
      });
    });

    $('exportCsvBtn').addEventListener('click', () => {
      window.location.href = '/api/export.csv';
    });

    // Drag & drop ruleset file loader
    const dz = $('ruleDropzone');
    const rfi = $('ruleFileInput');
    dz.addEventListener('click', () => rfi.click());
    dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('dragover'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
    dz.addEventListener('drop', (e) => {
      e.preventDefault();
      dz.classList.remove('dragover');
      if (e.dataTransfer.files?.[0]) loadRuleFile(e.dataTransfer.files[0]);
    });
    rfi.addEventListener('change', () => { if (rfi.files?.[0]) loadRuleFile(rfi.files[0]); });

    async function loadRuleFile(file) {
      const text = await file.text();
      $('ruleText').value = text;
      $('ruleFormat').value = file.name.toLowerCase().endsWith('.json') ? 'json' : 'yaml';
      toast(`Loaded ${file.name}`, 'ok');
    }

    $('proposeInboxBtn').addEventListener('click', async (e) => {
      showError('');
      const hasRuleset = !!(state.app?.startup?.active_ruleset);
      const url = hasRuleset ? '/api/proposals' : '/api/proposals/baseline';
      await withBusy(e.currentTarget, 'Loading…', async () => {
        try {
          const res = await api(url, { method: 'POST', body: JSON.stringify({ use_inbox: true }) });
          toast(`Submitted ruleset (${res.status})`, 'ok');
          await refreshAll();
        } catch (err) { showError(err.message); }
      });
    });

    $('submitRuleBtn').addEventListener('click', async (e) => {
      showError('');
      const hasRuleset = !!(state.app?.startup?.active_ruleset);
      const url = hasRuleset ? '/api/proposals' : '/api/proposals/baseline';
      await withBusy(e.currentTarget, 'Submitting…', async () => {
        try {
          const res = await api(url, {
            method: 'POST',
            body: JSON.stringify({ text: $('ruleText').value, kind: $('ruleFormat').value, use_inbox: false })
          });
          toast(`Submitted ruleset (${res.status})`, 'ok');
          await refreshAll();
        } catch (err) { showError(err.message); }
      });
    });

    $('revertRuleBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Reverting…', async () => {
        try {
          const res = await api('/api/rules/revert', { method: 'POST' });
          toast(`Reverted to ${res.ruleset_hash.slice(0, 12)}`, 'ok');
          await refreshAll();
        } catch (err) { showError(err.message); }
      });
    });

    $('refreshProposalsBtn').addEventListener('click', loadProposals);

    document.querySelectorAll('.alias-try').forEach(btn => {
      btn.addEventListener('click', () => {
        $('aliasLabel').value = btn.dataset.label;
        $('suggestAliasBtn').click();
      });
    });

    $('suggestAliasBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Ranking…', async () => {
        try {
          const res = await api('/api/aliases/suggest', {
            method: 'POST',
            body: JSON.stringify({ label: $('aliasLabel').value, source: $('aliasSource').value || null })
          });
          const cands = (res.candidates || []).map(c => `
            <div style="margin-bottom:10px;">
              <div style="display:flex;justify-content:space-between;font-size:13px;">
                <span><strong class="mono">${esc(c.field)}</strong> <span class="muted">(matched "${esc(c.matched_label)}")</span></span>
                <strong class="mono">${c.score}</strong>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.round(c.score * 100)}%"></div></div>
            </div>`).join('');
          const proposeBtn = (res.can_propose && res.recommended_field && res.base_hash)
            ? `<button class="btn btn-primary btn-sm" onclick="proposeAlias('${esc(res.label)}','${esc(res.recommended_field)}','${esc(res.base_hash)}','${esc(res.source || '')}', this)">Propose Alias to Rule Replay</button>`
            : '';
          $('aliasResultCard').innerHTML = `
            <div class="card-title">
              <span>Suggestion Output</span>
              ${statusBadge(res.status)}
            </div>
            <p style="margin-top:0;">${esc(res.reason)}</p>
            ${res.recommended_field ? `<div class="banner banner-pass">Recommended field: <strong class="mono">${esc(res.recommended_field)}</strong> (margin ${esc(res.score_margin)})</div>` : ''}
            ${cands || '<p class="muted">No candidates scored above 0.</p>'}
            ${proposeBtn}
          `;
        } catch (err) { showError(err.message); }
      });
    });

    window.proposeAlias = async function(label, field, baseHash, source, btn) {
      showError('');
      await withBusy(btn, 'Proposing…', async () => {
        try {
          const res = await api('/api/aliases/propose', {
            method: 'POST',
            body: JSON.stringify({ label, field, base_hash: baseHash, source: source || null })
          });
          toast(`Alias proposal created (${res.proposal_id.slice(0, 10)})`, 'ok');
          switchTab('rules');
        } catch (e) { showError(e.message); }
      });
    };

    $('verifyBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Verifying…', async () => {
        try {
          const res = await api('/api/verify');
          $('verifyResult').innerHTML = `<div class="banner banner-pass"><strong>Audit Chain Verified</strong><span class="mono">Entries: ${res.entries ?? res.count ?? 'ok'} · Head: ${esc(res.head || '')}</span></div>`;
          toast('Audit chain verified', 'ok');
        } catch (err) {
          $('verifyResult').innerHTML = `<div class="banner banner-exc">${esc(err.message)}</div>`;
        }
      });
    });

    $('issueTokenBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Issuing…', async () => {
        try {
          const res = await api('/api/tokens', {
            method: 'POST',
            body: JSON.stringify({ minutes: parseInt($('tokenMinutes').value, 10) || 60 })
          });
          $('issuedTokenBox').innerHTML = `
            <div class="banner banner-pass" style="display:block;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>Token Issued (shown once)</strong>
                <button class="btn btn-sm" onclick="copyText('${esc(res.token)}','Token copied')">Copy Token</button>
              </div>
              <div class="mono" style="word-break:break-all;margin:6px 0;">${esc(res.token)}</div>
              <div class="muted mono">ID: ${esc(res.token_id)} · Expires: ${esc(res.expires)}</div>
            </div>`;
        } catch (err) { showError(err.message); }
      });
    });

    $('revokeTokenBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Revoking…', async () => {
        try {
          const id = $('revokeTokenId').value.trim();
          await api(`/api/tokens/${encodeURIComponent(id)}`, { method: 'DELETE' });
          toast('Token revoked', 'ok');
          $('revokeTokenId').value = '';
        } catch (err) { showError(err.message); }
      });
    });

    refreshAll();
  </script>
</body>
</html>
"""
