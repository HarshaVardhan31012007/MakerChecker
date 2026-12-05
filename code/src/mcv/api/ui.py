"""Self-contained advanced HTML/CSS/JS Maker-Checker Validation Workbench UI."""


def render_workbench_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Maker–Checker Validation Workbench</title>
  <style>
    /* ==========================================================================
       Maker-Checker Validation Workbench — Institutional Ledger Design System
       Aesthetic: Editorial precision, warm architectural neutrals, hairline grids,
       purpose-built screen layouts, zero decorative AI dashboard cliches.
       ========================================================================== */

    :root {
      color-scheme: light;

      --font: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      --sans: var(--font);
      --mono: "SF Mono", ui-monospace, SFMono-Regular, "Cascadia Mono", Menlo, Consolas, monospace;

      /* Warm architectural paper & ink palette */
      --bg: #f6f6f3;
      --surface: #ffffff;
      --surface-elevated: #ffffff;
      --surface-alt: #f0f0ec;
      --surface-hover: #f8f8f5;
      --code-bg: #fafaf8;
      --border: #e3e3dd;
      --border-strong: #cbc9c0;

      --text: #141517;
      --text-secondary: #3d4047;
      --text-muted: #6c7078;

      /* Institutional slate-navy accent (restrained, trustworthy, zero neon) */
      --primary: #1d3b66;
      --primary-hover: #152c4d;
      --primary-ink: #1d3b66;
      --primary-soft: rgba(29, 59, 102, 0.07);
      --primary-ring: rgba(29, 59, 102, 0.24);
      --on-primary: #ffffff;

      /* Semantic ledger statuses */
      --pass: #157347;
      --pass-fg: #0f5836;
      --pass-bg: #edf7f1;
      --pass-bd: #c2e2cf;

      --exc: #c02b2b;
      --exc-fg: #9c1f1f;
      --exc-bg: #fdf1f1;
      --exc-bd: #f3c8c8;

      --warn: #b26500;
      --warn-fg: #824900;
      --warn-bg: #fef7ea;
      --warn-bd: #eed7ab;

      --info-bg: #eef3f9;
      --info-fg: #1d3b66;
      --info-bd: #cddbef;

      --success-solid: #156d44;
      --danger-solid: #b82828;

      --c-neutral: #8b909a;
      --c-green: var(--pass);
      --c-red: var(--exc);
      --c-amber: var(--warn);
      --c-indigo: var(--primary);
      --c-teal: #156c78;

      --sidebar-bg: #f1f1ed;
      --sidebar-text: #464950;
      --sidebar-hover: rgba(20, 21, 23, 0.05);

      --radius: 6px;
      --radius-sm: 5px;
      --radius-xs: 4px;
      --shadow-sm: 0 1px 1px rgba(20, 21, 23, 0.03);
      --shadow: 0 2px 6px rgba(20, 21, 23, 0.06);
      --shadow-lg: 0 16px 40px -8px rgba(20, 21, 23, 0.20), 0 0 0 1px rgba(20, 21, 23, 0.06);

      --s-1: 4px;
      --s-2: 8px;
      --s-3: 12px;
      --s-4: 16px;
      --s-5: 20px;
      --s-6: 24px;
      --s-8: 32px;

      --ease: cubic-bezier(0.2, 0, 0, 1);
      --t-fast: 110ms;
      --t-med: 160ms;
    }

    [data-theme="dark"] {
      color-scheme: dark;
      --bg: #0e1013;
      --surface: #14171c;
      --surface-elevated: #1a1e24;
      --surface-alt: #1c2026;
      --surface-hover: #181c22;
      --code-bg: #111418;
      --border: #262b33;
      --border-strong: #363d48;

      --text: #ededeb;
      --text-secondary: #c1c5cc;
      --text-muted: #888e99;

      --primary: #4c7cc0;
      --primary-hover: #5e8dd0;
      --primary-ink: #8cb4ec;
      --primary-soft: rgba(124, 168, 230, 0.13);
      --primary-ring: rgba(124, 168, 230, 0.34);
      --on-primary: #ffffff;

      --pass: #2ea972;
      --pass-fg: #5dd39b;
      --pass-bg: rgba(46, 169, 114, 0.12);
      --pass-bd: rgba(46, 169, 114, 0.30);

      --exc: #e25555;
      --exc-fg: #ff8f8f;
      --exc-bg: rgba(226, 85, 85, 0.12);
      --exc-bd: rgba(226, 85, 85, 0.30);

      --warn: #df9526;
      --warn-fg: #f3b859;
      --warn-bg: rgba(223, 149, 38, 0.12);
      --warn-bd: rgba(223, 149, 38, 0.30);

      --info-bg: rgba(124, 168, 230, 0.12);
      --info-fg: #9cc0f2;
      --info-bd: rgba(124, 168, 230, 0.28);

      --success-solid: #1e7e53;
      --danger-solid: #c23838;
      --c-neutral: #6b7280;

      --sidebar-bg: #111317;
      --sidebar-text: #a5abb5;
      --sidebar-hover: rgba(255, 255, 255, 0.04);

      --shadow-sm: none;
      --shadow: 0 2px 8px rgba(0, 0, 0, 0.35);
      --shadow-lg: 0 20px 48px -10px rgba(0, 0, 0, 0.72), 0 0 0 1px rgba(255, 255, 255, 0.07);
    }

    /* ---- Base ------------------------------------------------------------- */
    * { box-sizing: border-box; scrollbar-width: thin; scrollbar-color: var(--border-strong) transparent; }
    html { -webkit-text-size-adjust: 100%; }
    body {
      margin: 0;
      display: flex;
      min-height: 100vh;
      font-family: var(--font);
      font-size: 13px;
      line-height: 1.5;
      color: var(--text);
      background: var(--bg);
      -webkit-font-smoothing: antialiased;
      -moz-osx-font-smoothing: grayscale;
    }
    button, input, select, textarea { font: inherit; color: inherit; }
    h1, h2, h3, p { margin: 0; }
    ::selection { background: var(--primary-soft); }
    code {
      font-family: var(--mono);
      font-size: 11.5px;
      padding: 1px 5px;
      border-radius: 3px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
    }
    hr.divider { border: 0; border-top: 1px solid var(--border); margin: var(--s-5) 0; }

    .num { font-variant-numeric: tabular-nums; }
    .mono { font-family: var(--mono); font-size: 12px; }
    .muted { color: var(--text-muted); font-size: 12.5px; }
    .hidden { display: none !important; }

    .icon { width: 15px; height: 15px; display: inline-block; vertical-align: -2.5px; flex-shrink: 0; }
    .icon-sm { width: 13.5px; height: 13.5px; vertical-align: -2px; flex-shrink: 0; }
    .icon-lg { width: 16px; height: 16px; flex-shrink: 0; }

    :focus { outline: none; }
    :focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; border-radius: var(--radius-xs); }

    .skip-link {
      position: absolute;
      left: -9999px;
      top: 8px;
      z-index: 100;
      padding: 7px 12px;
      border-radius: var(--radius-xs);
      background: var(--primary);
      color: var(--on-primary);
      font-weight: 600;
      text-decoration: none;
    }
    .skip-link:focus { left: 12px; }

    /* ---- Sidebar Rail ----------------------------------------------------- */
    .sidebar {
      width: 224px;
      flex-shrink: 0;
      display: flex;
      flex-direction: column;
      position: sticky;
      top: 0;
      height: 100vh;
      overflow-y: auto;
      padding: 16px 12px;
      background: var(--sidebar-bg);
      border-right: 1px solid var(--border);
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 2px 8px 16px;
      margin-bottom: 10px;
      border-bottom: 1px solid var(--border);
    }
    .brand-logo {
      width: 26px;
      height: 26px;
      border-radius: 5px;
      display: flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
      background: var(--text);
      color: var(--surface);
    }
    .brand-title { font-size: 13.5px; font-weight: 650; letter-spacing: -0.015em; line-height: 1.2; color: var(--text); }
    .brand-sub { font-size: 11px; color: var(--text-muted); line-height: 1.3; margin-top: 1px; }

    .nav-section {
      padding: 6px 8px 6px;
      font-size: 10.5px;
      font-weight: 600;
      letter-spacing: 0.07em;
      text-transform: uppercase;
      color: var(--text-muted);
    }
    .nav { display: flex; flex-direction: column; gap: 1px; flex: 1; }
    .nav-btn {
      position: relative;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      width: 100%;
      height: 31px;
      padding: 0 9px;
      border: 0;
      border-radius: var(--radius-sm);
      background: transparent;
      color: var(--sidebar-text);
      font-size: 13px;
      font-weight: 500;
      text-align: left;
      cursor: pointer;
      transition: background var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
    }
    .nav-btn-left { display: flex; align-items: center; gap: 9px; min-width: 0; }
    .nav-btn .icon { color: var(--text-muted); }
    .nav-btn:hover { background: var(--sidebar-hover); color: var(--text); }
    .nav-btn.active {
      background: var(--surface);
      color: var(--text);
      font-weight: 600;
      box-shadow: inset 0 0 0 1px var(--border);
    }
    .nav-btn.active .icon { color: var(--primary-ink); }
    .nav-count {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-muted);
      font-variant-numeric: tabular-nums;
    }

    .sidebar-foot {
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
    }
    .mode-pill {
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 11.5px;
      color: var(--text-secondary);
      padding: 2px 4px;
    }
    .sim-note {
      display: flex;
      align-items: center;
      gap: 6px;
      padding: 5px 8px;
      border-radius: var(--radius-xs);
      background: var(--warn-bg);
      border: 1px solid var(--warn-bd);
      color: var(--warn-fg);
      font-size: 10.5px;
      font-weight: 650;
      letter-spacing: 0.04em;
    }
    .kbd-hint { display: flex; align-items: center; justify-content: space-between; padding: 0 4px; font-size: 11.5px; color: var(--text-muted); }
    kbd {
      font-family: var(--mono);
      font-size: 10.5px;
      padding: 1px 5px;
      border-radius: 3px;
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--text-muted);
    }

    .status-dot {
      width: 7px;
      height: 7px;
      border-radius: 50%;
      display: inline-block;
      flex-shrink: 0;
      background: currentColor;
    }
    .status-dot.is-live { color: var(--pass); }
    .status-dot.is-preview { color: var(--warn); }

    /* ---- Topbar & Main Shell ---------------------------------------------- */
    .main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 30;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      min-height: 48px;
      padding: 8px 28px;
      background: var(--surface);
      border-bottom: 1px solid var(--border);
    }
    .topbar-left, .topbar-right { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
    .cmd-trigger {
      display: inline-flex;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      min-width: 220px;
      height: 28px;
      padding: 0 7px 0 9px;
      border: 1px solid var(--border);
      border-radius: var(--radius-sm);
      background: var(--bg);
      color: var(--text-muted);
      font-size: 12.5px;
      cursor: pointer;
      transition: border-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
    }
    .cmd-trigger:hover { border-color: var(--border-strong); color: var(--text-secondary); }

    .content { width: 100%; max-width: 1360px; margin: 0 auto; padding: 24px 28px 56px; min-width: 0; }

    /* ---- Page Headers ----------------------------------------------------- */
    .page-header {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 16px;
      padding-bottom: 16px;
      margin-bottom: 20px;
      border-bottom: 1px solid var(--border);
    }
    .page-eyebrow {
      font-family: var(--mono);
      font-size: 10.5px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--text-muted);
      margin-bottom: 4px;
    }
    .page-title { font-size: 18px; line-height: 1.25; font-weight: 650; letter-spacing: -0.02em; color: var(--text); }
    .page-desc { margin-top: 4px; max-width: 68ch; color: var(--text-muted); font-size: 13px; line-height: 1.5; }

    section:not(.hidden), #caseListView:not(.hidden), #caseDetailView:not(.hidden) {
      animation: viewIn var(--t-med) var(--ease);
    }
    @keyframes viewIn { from { opacity: 0; } to { opacity: 1; } }

    /* ---- Screen 1: Unified Ledger Metric Strip (NO floating card grid) ---- */
    .ledger-overview {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      margin-bottom: 20px;
      overflow: hidden;
    }
    .grid-kpi {
      display: grid;
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 0;
    }
    .kpi {
      position: relative;
      display: block;
      width: 100%;
      padding: 14px 16px;
      text-align: left;
      background: transparent;
      border: 0;
      border-right: 1px solid var(--border);
      border-radius: 0;
      cursor: pointer;
      transition: background var(--t-fast) var(--ease);
    }
    .kpi:last-child { border-right: 0; }
    .kpi:hover { background: var(--surface-hover); }
    .kpi.active { background: var(--primary-soft); }
    .kpi.active::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 2px;
      background: var(--primary);
    }
    .kpi-top { display: block; }
    .kpi-label {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--text-muted);
    }
    .kpi-label::before {
      content: "";
      width: 6px;
      height: 6px;
      border-radius: 1px;
      flex-shrink: 0;
      background: var(--kpi-accent, var(--c-neutral));
    }
    .kpi-val {
      margin-top: 6px;
      font-size: 22px;
      line-height: 1.15;
      font-weight: 650;
      letter-spacing: -0.025em;
      font-variant-numeric: tabular-nums;
      color: var(--text);
    }
    .kpi-sub { margin-top: 3px; font-size: 11.5px; color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .kpi-skel { pointer-events: none; cursor: default; }

    /* Compact inline distribution footer strip attached below KPIs */
    .analytics-strip {
      display: grid;
      grid-template-columns: 1.2fr 1fr;
      gap: 24px;
      align-items: center;
      padding: 11px 16px;
      background: var(--surface-alt);
      border-top: 1px solid var(--border);
    }
    .strip-group { display: flex; align-items: center; gap: 14px; min-width: 0; flex-wrap: wrap; }
    .strip-label { font-size: 11.5px; font-weight: 600; color: var(--text-secondary); white-space: nowrap; }
    .donut-wrap { display: flex; align-items: center; gap: 14px; flex: 1; min-width: 180px; }
    .donut-svg { width: 28px; height: 28px; flex-shrink: 0; }
    .donut-seg { cursor: pointer; }
    .legend { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .legend-item {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 12px;
      color: var(--text-secondary);
      cursor: pointer;
      padding: 2px 5px;
      border-radius: var(--radius-xs);
    }
    .legend-item:hover { background: var(--surface); }
    .legend-dot { display: inline-block; width: 7px; height: 7px; border-radius: 1px; }
    .health-bar { display: flex; gap: 1px; height: 6px; flex: 1; min-width: 100px; overflow: hidden; border-radius: 2px; background: var(--border); }

    /* ---- Panels & Structural Sheets --------------------------------------- */
    .sheet {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      margin-bottom: 20px;
      overflow: hidden;
    }
    .sheet-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      padding: 12px 16px;
      border-bottom: 1px solid var(--border);
      background: var(--surface);
    }
    .sheet-title { font-size: 13.5px; font-weight: 650; letter-spacing: -0.01em; display: flex; align-items: center; gap: 8px; }
    .sheet-toolbar {
      display: flex;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      padding: 10px 16px;
      background: var(--code-bg);
      border-bottom: 1px solid var(--border);
    }

    .card {
      min-width: 0;
      margin-bottom: 16px;
      padding: 18px 20px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
    }
    .card-title {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      margin: 0 0 12px;
      font-size: 13.5px;
      font-weight: 650;
      letter-spacing: -0.01em;
    }
    .card-title-left { display: flex; align-items: center; gap: 8px; }

    /* Purpose-built screen layouts (distinct per page) */
    .split { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; align-items: start; margin-bottom: 16px; }
    .split > .card { margin-bottom: 0; }

    /* Screen 2: Ruleset Asymmetric Studio (Code Workbench + Review Rail) */
    .studio-layout {
      display: grid;
      grid-template-columns: minmax(0, 1.45fr) minmax(320px, 0.95fr);
      gap: 20px;
      align-items: start;
      margin-bottom: 20px;
    }
    .editor-frame {
      border: 1px solid var(--border);
      border-radius: var(--radius);
      background: var(--surface);
      overflow: hidden;
    }
    .editor-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      padding: 8px 12px;
      background: var(--surface-alt);
      border-bottom: 1px solid var(--border);
    }
    .editor-frame .textarea {
      border: 0;
      border-radius: 0;
      background: var(--code-bg);
      min-height: 240px;
      box-shadow: none;
    }
    .editor-frame .textarea:focus-visible { box-shadow: inset 0 0 0 2px var(--primary); }
    .editor-foot {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      padding: 10px 14px;
      border-top: 1px solid var(--border);
      background: var(--surface);
    }

    /* Screen 3: Alias Query Bar + Full-Width Result Sheet */
    .query-workbench {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 20px;
      margin-bottom: 18px;
    }
    .query-grid {
      display: grid;
      grid-template-columns: minmax(0, 1.6fr) minmax(200px, 0.8fr) auto;
      gap: 12px;
      align-items: end;
    }

    /* Screen 4: Governance / Settings Spec Rows (Label col | Control col) */
    .settings-section {
      display: grid;
      grid-template-columns: 280px minmax(0, 1fr);
      gap: 28px;
      padding: 20px 0;
      border-bottom: 1px solid var(--border);
      align-items: start;
    }
    .settings-section:first-of-type { padding-top: 4px; }
    .settings-section:last-of-type { border-bottom: 0; }
    .settings-meta h2 { font-size: 14px; font-weight: 650; margin-bottom: 4px; }
    .settings-meta p { font-size: 12.5px; color: var(--text-muted); line-height: 1.55; }

    /* Case Detail Dossier Spec Strip */
    .dossier-grid {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      border-top: 1px solid var(--border);
      margin-top: 14px;
      padding-top: 12px;
      gap: 12px;
    }
    .dossier-cell { border-right: 1px solid var(--border); padding-right: 12px; }
    .dossier-cell:last-child { border-right: 0; padding-right: 0; }
    .dossier-k { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); }
    .dossier-v { font-size: 18px; font-weight: 650; margin-top: 2px; font-variant-numeric: tabular-nums; }

    .form-group { margin-bottom: 12px; }
    .form-group label, .form-label {
      display: block;
      margin-bottom: 5px;
      font-size: 12px;
      font-weight: 600;
      color: var(--text-secondary);
    }

    /* ---- Badges & Status Indicators (Refined rectangular tags, not bubbles) */
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 20px;
      padding: 0 7px;
      border: 1px solid transparent;
      border-radius: var(--radius-xs);
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.02em;
      line-height: 1;
      white-space: nowrap;
    }
    .badge-pass { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }
    .badge-exc { background: var(--exc-bg); color: var(--exc-fg); border-color: var(--exc-bd); }
    .badge-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }
    .badge-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); }
    .badge-neutral { background: var(--surface-alt); color: var(--text-secondary); border-color: var(--border); }

    .pipeline { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
    .chip {
      display: inline-flex;
      align-items: center;
      padding: 1px 6px;
      border-radius: 3px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-secondary);
      font-family: var(--mono);
      font-size: 11px;
    }
    .pipe-arrow { color: var(--text-muted); font-size: 11px; }
    .diff-val { display: inline-block; padding: 1px 6px; border-radius: 3px; font-family: var(--mono); font-size: 12px; font-weight: 600; }
    .diff-match { background: var(--pass-bg); color: var(--pass-fg); }
    .diff-mismatch { background: var(--exc-bg); color: var(--exc-fg); }

    .mini-bar { display: flex; width: 76px; height: 4px; margin-top: 5px; overflow: hidden; border-radius: 2px; background: var(--surface-alt); }
    .approval-dots { display: inline-flex; align-items: center; gap: 4px; margin-right: 6px; }
    .adot { display: inline-block; width: 7px; height: 7px; border-radius: 1px; background: var(--border-strong); }
    .adot.filled { background: var(--pass); }

    .bar-track { height: 5px; margin-top: 6px; overflow: hidden; border-radius: 2px; background: var(--surface-alt); }
    .bar-fill { height: 100%; background: var(--primary); transition: width 0.3s var(--ease); }

    .checklist { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }
    .check-item {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      height: 21px;
      padding: 0 7px;
      border: 1px solid var(--border);
      border-radius: var(--radius-xs);
      background: var(--surface-alt);
      color: var(--text-muted);
      font-size: 11.5px;
      font-weight: 600;
    }
    .check-item.ok { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }
    .check-item.warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }

    /* ---- Buttons (Crisp architectural proportions, no pill overload) ------ */
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      height: 30px;
      padding: 0 11px;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--surface);
      color: var(--text);
      font-size: 12.5px;
      font-weight: 550;
      line-height: 1;
      white-space: nowrap;
      cursor: pointer;
      transition: background var(--t-fast) var(--ease), border-color var(--t-fast) var(--ease);
    }
    .btn:hover:not(:disabled) { background: var(--surface-alt); }
    .btn:active:not(:disabled) { transform: translateY(0.5px); }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; }
    .btn-primary {
      background: var(--primary);
      border-color: var(--primary);
      color: var(--on-primary);
    }
    .btn-primary:hover:not(:disabled) { background: var(--primary-hover); border-color: var(--primary-hover); }
    .btn-success { background: var(--success-solid); border-color: var(--success-solid); color: #fff; }
    .btn-success:hover:not(:disabled) { filter: brightness(1.07); background: var(--success-solid); }
    .btn-danger { background: var(--danger-solid); border-color: var(--danger-solid); color: #fff; }
    .btn-danger:hover:not(:disabled) { filter: brightness(1.07); background: var(--danger-solid); }
    .btn-sm { height: 26px; padding: 0 9px; font-size: 12px; border-radius: var(--radius-xs); }
    .btn-icon { width: 28px; padding: 0; }
    .btn-pill { border-radius: var(--radius-xs); }
    .btn-pill.active, button[aria-pressed="true"] { background: var(--primary); border-color: var(--primary); color: var(--on-primary); font-weight: 600; }
    .toolbar { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; }
    .card .mono, .sheet .mono { overflow-wrap: anywhere; }

    .demo-chips { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
    .demo-chip {
      display: inline-flex;
      align-items: center;
      height: 24px;
      padding: 0 8px;
      border: 1px solid var(--border);
      border-radius: var(--radius-xs);
      background: var(--surface);
      color: var(--text-secondary);
      font-size: 12px;
      cursor: pointer;
      transition: border-color var(--t-fast) var(--ease), color var(--t-fast) var(--ease), background var(--t-fast) var(--ease);
    }
    .demo-chip:hover { border-color: var(--primary); color: var(--primary-ink); background: var(--primary-soft); }

    .copy-btn {
      height: 20px;
      padding: 0 6px;
      border: 1px solid var(--border);
      border-radius: 3px;
      background: var(--surface);
      color: var(--text-muted);
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
    }
    .copy-btn:hover { color: var(--primary-ink); border-color: var(--primary); }

    .spinner {
      display: inline-block;
      width: 11px;
      height: 11px;
      border: 1.8px solid currentColor;
      border-right-color: transparent;
      border-radius: 50%;
      animation: spin 0.6s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }

    /* ---- Inputs & Controls ------------------------------------------------ */
    .input, .select, .textarea {
      width: 100%;
      height: 32px;
      padding: 0 10px;
      border: 1px solid var(--border-strong);
      border-radius: var(--radius-sm);
      background: var(--surface);
      color: var(--text);
      font-size: 13px;
      transition: border-color var(--t-fast) var(--ease), box-shadow var(--t-fast) var(--ease);
    }
    .input::placeholder, .textarea::placeholder { color: var(--text-muted); opacity: 1; }
    .input:focus-visible, .select:focus-visible, .textarea:focus-visible {
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 2px var(--primary-ring);
    }
    .textarea {
      height: auto;
      min-height: 160px;
      padding: 10px 12px;
      font-family: var(--mono);
      font-size: 12px;
      line-height: 1.6;
      resize: vertical;
    }
    .select {
      padding-right: 28px;
      -webkit-appearance: none;
      appearance: none;
      cursor: pointer;
      background-image: linear-gradient(45deg, transparent 50%, var(--text-muted) 50%), linear-gradient(135deg, var(--text-muted) 50%, transparent 50%);
      background-position: calc(100% - 14px) 13px, calc(100% - 9px) 13px;
      background-size: 5px 5px, 5px 5px;
      background-repeat: no-repeat;
    }
    .search-box { position: relative; flex: 1 1 240px; max-width: 340px; min-width: 190px; }
    .search-box .icon-sm { position: absolute; left: 10px; top: 50%; transform: translateY(-50%); color: var(--text-muted); pointer-events: none; }
    .search-box .input { padding-left: 30px; height: 28px; font-size: 12.5px; }
    .sheet-toolbar .select { width: auto; min-width: 140px; height: 28px; font-size: 12.5px; background-position: calc(100% - 14px) 11px, calc(100% - 9px) 11px; }

    .dropzone {
      padding: 10px 14px;
      border-bottom: 1px dashed var(--border-strong);
      background: var(--surface);
      color: var(--text-muted);
      font-size: 12px;
      text-align: center;
      cursor: pointer;
      transition: background var(--t-fast) var(--ease), color var(--t-fast) var(--ease);
    }
    .dropzone:hover, .dropzone.dragover { background: var(--primary-soft); color: var(--primary-ink); }

    /* ---- Data Tables (Ledger Density & Precision) ------------------------- */
    .table-wrap { overflow-x: auto; background: var(--surface); }
    .card .table-wrap { border: 1px solid var(--border); border-radius: var(--radius-sm); }
    .table-wrap table { min-width: 580px; }
    #caseListView .table-wrap table { min-width: 960px; }
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
    th, td { padding: 9px 14px; text-align: left; vertical-align: middle; border-bottom: 1px solid var(--border); }
    tbody tr:last-child td { border-bottom: 0; }
    th {
      background: var(--surface-alt);
      color: var(--text-muted);
      font-size: 11px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      white-space: nowrap;
    }
    th.sortable { cursor: pointer; user-select: none; }
    th.sortable:hover { color: var(--text); }
    tr.row-click { cursor: pointer; }
    tr.row-click:hover td { background: var(--surface-hover); }
    tr.row-click:focus-visible { outline: 2px solid var(--primary); outline-offset: -2px; }

    /* ---- Banners, Empty States, Toasts, Modals ---------------------------- */
    .banner {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 16px;
      padding: 9px 14px;
      border: 1px solid;
      border-left-width: 3px;
      border-radius: var(--radius-sm);
      font-size: 12.5px;
    }
    .banner-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); border-left-color: var(--warn); }
    .banner-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); border-left-color: var(--primary); }
    .banner-exc { background: var(--exc-bg); color: var(--exc-fg); border-color: var(--exc-bd); border-left-color: var(--exc); }
    .banner-pass { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); border-left-color: var(--pass); }

    .empty-state { padding: 36px 16px; text-align: center; color: var(--text-muted); font-size: 12.5px; }
    .empty-state strong { display: block; margin-bottom: 3px; color: var(--text); font-size: 13.5px; font-weight: 600; }

    .skeleton {
      display: block;
      border-radius: 3px;
      background: linear-gradient(90deg, var(--surface-alt) 25%, var(--border) 37%, var(--surface-alt) 63%);
      background-size: 400% 100%;
      animation: shimmer 1.4s ease infinite;
    }
    @keyframes shimmer { 0% { background-position: 100% 50%; } 100% { background-position: 0 50%; } }

    .toast-stack { position: fixed; right: 20px; bottom: 20px; z-index: 80; display: flex; flex-direction: column; gap: 8px; max-width: 380px; }
    .toast-item {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 12px;
      border: 1px solid var(--border-strong);
      border-left: 3px solid var(--text-muted);
      border-radius: var(--radius-sm);
      background: var(--surface-elevated);
      color: var(--text);
      font-size: 12.5px;
      font-weight: 500;
      box-shadow: var(--shadow-lg);
      animation: toastIn var(--t-med) var(--ease);
    }
    .toast-item.toast-ok { border-left-color: var(--pass); }
    .toast-item.toast-err { border-left-color: var(--exc); }
    @keyframes toastIn { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
    .toast-close { padding: 0 4px; border: 0; background: transparent; color: var(--text-muted); font-size: 16px; line-height: 1; cursor: pointer; }
    .toast-close:hover { color: var(--text); }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 60;
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      background: rgba(15, 17, 21, 0.48);
    }
    .modal-backdrop.open { display: flex; }
    .modal {
      width: 100%;
      max-width: 420px;
      padding: 22px 24px;
      background: var(--surface-elevated);
      border: 1px solid var(--border);
      border-radius: 8px;
      box-shadow: var(--shadow-lg);
    }
    .modal-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 6px; }
    .modal h2 { font-size: 16px; font-weight: 650; letter-spacing: -0.015em; }
    .modal-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }

    .cmd-modal { align-self: flex-start; max-width: 540px; margin-top: 11vh; padding: 0; overflow: hidden; }
    .cmd-input-wrap { display: flex; align-items: center; gap: 10px; padding: 11px 14px; border-bottom: 1px solid var(--border); color: var(--text-muted); }
    .cmd-input { width: 100%; border: 0; outline: none; background: transparent; color: var(--text); font-size: 14px; }
    .cmd-list { max-height: 320px; overflow-y: auto; padding: 6px; }
    .cmd-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      min-height: 34px;
      padding: 6px 10px;
      border-radius: var(--radius-xs);
      color: var(--text);
      font-size: 13px;
      cursor: pointer;
    }
    .cmd-item:hover, .cmd-item.selected { background: var(--primary-soft); color: var(--primary-ink); }
    .cmd-cat { font-family: var(--mono); font-size: 10.5px; text-transform: uppercase; color: var(--text-muted); }

    .chain-viz { display: flex; align-items: center; gap: 8px; overflow-x: auto; padding: 10px 0; }
    .chain-block {
      flex-shrink: 0;
      min-width: 124px;
      padding: 8px 12px;
      border: 1px solid var(--pass-bd);
      border-radius: var(--radius-sm);
      background: var(--pass-bg);
      color: var(--pass-fg);
    }
    .chain-link { color: var(--text-muted); font-family: var(--mono); font-size: 12px; }

    /* ---- Responsive Breakpoints ------------------------------------------- */
    @media (max-width: 1120px) {
      .grid-kpi { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .kpi:nth-child(-n+3) { border-bottom: 1px solid var(--border); }
      .kpi:nth-child(3) { border-right: 0; }
      .studio-layout { grid-template-columns: minmax(0, 1fr); }
      .analytics-strip { grid-template-columns: minmax(0, 1fr); gap: 10px; }
    }
    @media (max-width: 920px) {
      .split, .query-grid, .settings-section { grid-template-columns: minmax(0, 1fr); gap: 14px; }
      .dossier-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
      .topbar { padding-left: 18px; padding-right: 18px; }
      .content { padding: 20px 18px 44px; }
    }
    @media (max-width: 820px) {
      body { flex-direction: column; }
      .sidebar {
        position: sticky;
        top: 0;
        z-index: 40;
        flex-direction: row;
        align-items: center;
        gap: 10px;
        width: 100%;
        height: auto;
        padding: 8px 14px;
        overflow-x: auto;
        overflow-y: hidden;
        border-right: 0;
        border-bottom: 1px solid var(--border);
      }
      .brand { padding: 0; margin: 0; border: 0; flex-shrink: 0; }
      .brand-sub, .nav-section, .sidebar-foot { display: none; }
      .nav { flex: 0 0 auto; flex-direction: row; gap: 4px; }
      .nav-btn { width: auto; white-space: nowrap; }
      .topbar { position: static; }
      .cmd-trigger { min-width: 0; }
      .cmd-trigger > span > span { display: none; }
    }
    @media (max-width: 600px) {
      .grid-kpi { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .kpi { border-bottom: 1px solid var(--border); }
      .kpi:nth-child(2n) { border-right: 0; }
      .dossier-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
      .content { padding: 16px 14px 36px; }
      .topbar { padding: 8px 14px; }
      .search-box { max-width: none; flex-basis: 100%; }
      .toast-stack { left: 12px; right: 12px; bottom: 12px; max-width: none; }
    }

    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
    }

    @media print {
      .sidebar, .topbar, .no-print, .modal-backdrop, .toast-stack, .skip-link { display: none !important; }
      body { display: block !important; background: #fff !important; color: #000 !important; }
      .content { max-width: 100% !important; padding: 0 !important; }
      .card, .sheet { box-shadow: none !important; border: 1px solid #cbd5e1 !important; break-inside: avoid; }
    }
    </style>
</head>
<body>
  <a href="#mainWorkspace" class="skip-link">Skip to main workspace</a>
  <aside class="sidebar" aria-label="Application sidebar">
    <div class="brand">
      <div class="brand-logo" aria-hidden="true">
        <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
      </div>
      <div>
        <div class="brand-title">Maker–Checker</div>
        <div class="brand-sub">Validation Ledger</div>
      </div>
    </div>

    <div class="nav-section">Operations</div>
    <nav class="nav" aria-label="Primary">
      <button class="nav-btn active" data-tab="cases" aria-current="page">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="3" y1="10" x2="21" y2="10"/><line x1="9" y1="10" x2="9" y2="20"/></svg>
          <span>Cases &amp; Queue</span>
        </span>
        <span id="navCasesCount" class="nav-count">0</span>
      </button>
      <button class="nav-btn hidden" id="analyticsNav" data-tab="analytics">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
          <span>My Analytics</span>
        </span>
      </button>
      <button class="nav-btn" data-tab="rules">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          <span>Ruleset Lifecycle</span>
        </span>
        <span id="navRulesCount" class="nav-count hidden"></span>
      </button>
      <button class="nav-btn" data-tab="aliases">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="8" y1="11" x2="14" y2="11"/></svg>
          <span>Alias Dictionary</span>
        </span>
      </button>
      <button class="nav-btn" data-tab="admin">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          <span>Audit &amp; Governance</span>
        </span>
      </button>
    </nav>

    <div class="sidebar-foot">
      <div class="mode-pill" id="sidebarFoot">Connecting…</div>
      <div class="sim-note">
        <span>SIMULATED DATA &amp; ACCOUNTS</span>
      </div>
      <div class="kbd-hint"><span>Command bar</span><kbd>Ctrl K</kbd></div>
      <div class="kbd-hint"><span>Filter queue</span><kbd>/</kbd></div>
    </div>
  </aside>

  <div class="main">
    <header class="topbar">
      <div class="topbar-left">
        <span id="healthBadge" class="badge badge-neutral">Checking health…</span>
        <span class="badge badge-warn" title="All requests, change logs, accounts, and evidence in this prototype are synthetic/simulated">SIMULATED</span>
        <span id="rulesetBadge" class="badge badge-neutral mono hidden"></span>
      </div>
      <div class="topbar-right">
        <button id="cmdTriggerBtn" class="cmd-trigger" type="button" title="Open Command Palette (Ctrl+K)" aria-label="Open command palette">
          <span style="display:flex;align-items:center;gap:7px;">
            <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <span>Jump to case or action…</span>
          </span>
          <kbd>Ctrl K</kbd>
        </button>
        <button id="themeToggleBtn" class="btn btn-sm btn-icon" type="button" title="Toggle light/dark appearance" aria-label="Toggle theme">
          <svg id="themeIcon" class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
        <button id="refreshTopBtn" class="btn btn-sm" type="button" title="Refresh workspace">
          <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          <span>Refresh</span>
        </button>
        <span id="actorBadge" class="badge badge-neutral">Not signed in</span>
        <button id="authBtn" class="btn btn-primary btn-sm" type="button">Sign In</button>
      </div>
    </header>

    <main id="mainWorkspace" class="content" role="main">
      <div id="globalBanner"></div>
      <div id="errorBanner" class="banner banner-exc hidden" role="alert"></div>

      <!-- SCREEN 1: CASES & VALIDATION LEDGER -->
      <section id="tab-cases" aria-labelledby="title-cases">
        <div id="caseListView">
          <header class="page-header">
            <div>
              <div class="page-eyebrow">Operational Control · First-Pass Verification</div>
              <h1 class="page-title" id="title-cases">Validation Queue</h1>
              <p class="page-desc">Deterministic field-level reconciliation between approved maintenance requests and executed audit logs. Final disposition remains exclusively with an independent human Checker.</p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="runAllBtn" class="btn btn-primary hidden" type="button">
                <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                <span>Run All Validations</span>
              </button>
              <a id="exportResults" class="btn hidden" href="/api/results.json" style="text-decoration:none;" download>Results JSON</a>
              <button id="exportCsvBtn" class="btn hidden" type="button">
                <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                <span>Export CSV</span>
              </button>
            </div>
          </header>

          <!-- Unified Hairline Metric Ledger + Inline Proportional Strip -->
          <div class="ledger-overview" id="analyticsCard">
            <div class="grid-kpi" id="kpiGrid" aria-busy="true">
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
              <div class="kpi kpi-skel"><span class="skeleton" style="width:64px;height:10px;"></span><span class="skeleton" style="width:36px;height:22px;margin-top:8px;"></span><span class="skeleton" style="width:88px;height:10px;margin-top:6px;"></span></div>
            </div>
            <div class="analytics-strip">
              <div class="strip-group">
                <span class="strip-label">Verdict ratio</span>
                <div class="donut-wrap" id="donutWrap"></div>
                <span class="muted mono" id="matchRateLabel">—</span>
              </div>
              <div class="strip-group">
                <span class="strip-label">Field accuracy</span>
                <div class="health-bar" id="fieldHealthBar"></div>
                <strong class="mono num" style="font-size:12px;" id="fieldAccPct">—</strong>
              </div>
            </div>
          </div>

          <div id="roleAnalyticsPanel" class="hidden"></div>

          <!-- Integrated Ledger Table Sheet -->
          <div class="sheet">
            <div class="sheet-toolbar">
              <div class="search-box">
                <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                <input id="searchInput" class="input" type="search" placeholder="Search request ID or masked customer… (/)" aria-label="Filter cases" />
              </div>
              <select id="verdictFilter" class="select" aria-label="Filter by verdict">
                <option value="ALL">Verdict: All</option>
                <option value="PASS">PASS</option>
                <option value="EXCEPTION">EXCEPTION</option>
                <option value="INCOMPLETE">INCOMPLETE</option>
              </select>
              <select id="statusFilter" class="select" aria-label="Filter by status">
                <option value="ALL">Status: All</option>
                <option value="Pending">Pending</option>
                <option value="Approved">Approved</option>
                <option value="Investigate">Investigate</option>
                <option value="Validation incomplete">Validation incomplete</option>
              </select>
              <button id="clearFiltersBtn" class="btn btn-sm hidden" type="button">Reset</button>
              <span class="muted mono num" style="margin-left:auto;" id="visibleCountBadge">0 shown</span>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th class="sortable" data-sort="request_id">Request ID ↕</th>
                    <th>Customer</th>
                    <th>Classification</th>
                    <th class="sortable" data-sort="verdict">Verdict ↕</th>
                    <th>Fields (Match / Req / Exc)</th>
                    <th>Evidence</th>
                    <th>Sign-Offs</th>
                    <th class="sortable" data-sort="status">Status ↕</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody id="casesTbody">
                  <tr><td colspan="9"><span class="skeleton" style="height:14px;"></span></td></tr>
                  <tr><td colspan="9"><span class="skeleton" style="height:14px;"></span></td></tr>
                  <tr><td colspan="9"><span class="skeleton" style="height:14px;"></span></td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>

        <div id="caseDetailView" class="hidden"></div>
      </section>

      <!-- SCREEN 1B: ROLE-SCOPED PERSONAL ANALYTICS -->
      <section id="tab-analytics" class="hidden" aria-labelledby="title-analytics">
        <header class="page-header">
          <div>
            <div class="page-eyebrow">Operational Telemetry · Role-Scoped</div>
            <h1 class="page-title" id="title-analytics">My Analytics</h1>
            <p class="page-desc">Inspect personal Maker intake submissions or Separation-of-Duty filtered pending Checker obligations.</p>
          </div>
          <div class="toolbar" style="margin-bottom:0;" aria-label="Analytics views">
            <button class="btn" id="makerMetrics" type="button">Maker submissions</button>
            <button class="btn" id="checkerMetrics" type="button">Checker queue</button>
          </div>
        </header>
        <div class="card" id="analyticsReport" aria-live="polite"></div>
      </section>

      <!-- SCREEN 2: RULESET LIFECYCLE STUDIO (Asymmetric Code Workbench + Review Rail) -->
      <section id="tab-rules" class="hidden" aria-labelledby="title-rules">
        <header class="page-header">
          <div>
            <div class="page-eyebrow">Policy Governance · Rule Replay</div>
            <h1 class="page-title" id="title-rules">Ruleset Lifecycle</h1>
            <p class="page-desc">Author external YAML/JSON validation policies, deterministically replay every stored snapshot before publication, and enforce independent Admin sign-off on loosening changes.</p>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="editInboxBtn" class="btn btn-sm" type="button" title="Load code/config/ruleset.yaml into the editor">Load ruleset.yaml into Editor</button>
            <button id="proposeInboxBtn" class="btn btn-sm" type="button">Submit Inbox File</button>
            <button id="revertRuleBtn" class="btn btn-danger btn-sm hidden" type="button">Revert Active Ruleset</button>
          </div>
        </header>

        <div class="studio-layout">
          <div class="editor-frame">
            <div class="editor-bar">
              <strong style="font-size:12.5px;" id="proposeCardTitle">Propose Ruleset Change</strong>
              <div style="display:flex;align-items:center;gap:10px;">
                <span class="muted mono" id="ruleStats">0 lines · 0 B</span>
                <label for="ruleFormat" class="hidden">Format</label>
                <select id="ruleFormat" class="select" style="width:auto;height:26px;font-size:12px;padding:0 24px 0 8px;">
                  <option value="yaml">YAML</option>
                  <option value="json">JSON</option>
                </select>
              </div>
            </div>
            <div id="ruleDropzone" class="dropzone">
              Drop a <code>.yaml</code>, <code>.yml</code>, or <code>.json</code> policy file here, or click to upload
              <input id="ruleFileInput" type="file" accept=".yaml,.yml,.json" class="hidden" />
            </div>
            <label for="ruleText" class="hidden">Ruleset definition</label>
            <textarea id="ruleText" class="textarea" placeholder="# Paste or load YAML / JSON ruleset specification…"></textarea>
            <div class="editor-foot">
              <div class="demo-chips" style="margin-top:0;">
                <span class="muted" style="font-size:11.5px;margin-right:4px;align-self:center;">Presets:</span>
                <button type="button" class="demo-chip rule-preset" data-preset="dual_checker">min_checkers: 2</button>
                <button type="button" class="demo-chip rule-preset" data-preset="optional_evidence">evidence_required: false</button>
              </div>
              <button id="submitRuleBtn" class="btn btn-primary" type="button">Submit Proposal</button>
            </div>
          </div>

          <div class="sheet" style="margin-bottom:0;">
            <div class="sheet-head">
              <span class="sheet-title">Proposals Ledger</span>
              <button id="refreshProposalsBtn" class="btn btn-sm" type="button">Refresh</button>
            </div>
            <div class="table-wrap">
              <table style="min-width:0;">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Author</th>
                    <th>Scope</th>
                    <th>Status</th>
                    <th>Review</th>
                  </tr>
                </thead>
                <tbody id="proposalsTbody"></tbody>
              </table>
            </div>
          </div>
        </div>

        <div id="proposalDetailCard" class="card hidden"></div>
        <div id="ruleDraftsCard" class="sheet"></div>
      </section>

      <!-- SCREEN 3: ALIAS DICTIONARY LOOKUP WORKBENCH -->
      <section id="tab-aliases" class="hidden" aria-labelledby="title-aliases">
        <header class="page-header">
          <div>
            <div class="page-eyebrow">Schema Reconciliation · Offline TF-IDF</div>
            <h1 class="page-title" id="title-aliases">Alias Dictionary &amp; Ranker</h1>
            <p class="page-desc">Evaluate unmapped source column headers against canonical field definitions using local character n-gram similarity. Ambiguous matches automatically abstain; confirmed mappings enter Rule Replay as human-reviewed proposals.</p>
          </div>
        </header>

        <div class="query-workbench">
          <div class="query-grid">
            <div class="form-group" style="margin-bottom:0;">
              <label for="aliasLabel">Unmapped source header or label</label>
              <input id="aliasLabel" class="input" placeholder="Enter column header, e.g. Settlement Rtg…" />
            </div>
            <div class="form-group" style="margin-bottom:0;">
              <label for="aliasSource">Source namespace</label>
              <select id="aliasSource" class="select">
                <option value="">Global / Unscoped</option>
                <option value="request">request</option>
                <option value="change_log">change_log</option>
                <option value="request_header">request_header</option>
                <option value="evidence">evidence</option>
              </select>
            </div>
            <button id="suggestAliasBtn" class="btn btn-primary" style="height:32px;" type="button">Rank Candidates</button>
          </div>
          <div class="demo-chips" style="margin-top:10px;">
            <span class="muted" style="font-size:11.5px;align-self:center;margin-right:4px;">Test inputs:</span>
            <button type="button" class="demo-chip alias-try" data-label="Settlement Rtg">Settlement Rtg</button>
            <button type="button" class="demo-chip alias-try" data-label="Settlement Method">Settlement Method</button>
            <button type="button" class="demo-chip alias-try" data-label="ACH Hold Flag">ACH Hold Flag</button>
            <button type="button" class="demo-chip alias-try" data-label="Delivery Pref">Delivery Pref</button>
          </div>
        </div>

        <div class="card" id="aliasResultCard">
          <div class="card-title">Dictionary Match Analysis</div>
          <p class="muted">Enter a source label above or select a test input to inspect cosine similarity scores, lead margins, and lexical overlap.</p>
        </div>
      </section>

      <!-- SCREEN 4: AUDIT & GOVERNANCE SETTINGS ROWS -->
      <section id="tab-admin" class="hidden" aria-labelledby="title-admin">
        <header class="page-header">
          <div>
            <div class="page-eyebrow">Cryptographic Assurance · Access Control</div>
            <h1 class="page-title" id="title-admin">Audit &amp; Governance</h1>
            <p class="page-desc">Verify tamper-evident ledger seals across the append-only SQLite store and administer time-bounded credentials for read-only / proposal-scoped automation agents.</p>
          </div>
        </header>

        <div class="settings-section">
          <div class="settings-meta">
            <h2>01 · Append-Only Audit Chain</h2>
            <p>Recomputes every sequential HMAC-SHA256 seal from genesis through the latest ledger head. Any modified or deleted record triggers an immediate integrity failure.</p>
          </div>
          <div class="card" style="margin-bottom:0;">
            <div class="card-title">
              <span>Ledger Integrity Verification</span>
              <button id="verifyBtn" class="btn btn-primary btn-sm" type="button">Verify Ledger</button>
            </div>
            <div id="verifyResult" class="muted">Sign in and run verification to inspect the live chain head digest and entry count.</div>
            <div id="auditActivity" style="margin-top:12px;"></div>
          </div>
        </div>

        <div class="settings-section">
          <div class="settings-meta">
            <h2>02 · Scoped Agent Credentials</h2>
            <p>Administrators may issue short-lived bearer tokens (<code>1–1440</code> minutes) for external tooling. Agents are restricted by RBAC to verdict-only previews and unapproved rule proposals—never case approvals.</p>
          </div>
          <div class="card" style="margin-bottom:0;">
            <div class="form-group">
              <label for="tokenMinutes">Token TTL (minutes)</label>
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                <input id="tokenMinutes" class="input num" style="max-width:140px;" type="number" min="1" max="1440" value="60" />
                <button id="issueTokenBtn" class="btn btn-primary" style="height:32px;" type="button">Issue Agent Token</button>
                <div class="demo-chips" style="margin-top:0;">
                  <button type="button" class="demo-chip token-preset" data-min="15">15m</button>
                  <button type="button" class="demo-chip token-preset" data-min="60">1h</button>
                  <button type="button" class="demo-chip token-preset" data-min="240">4h</button>
                  <button type="button" class="demo-chip token-preset" data-min="1440">24h</button>
                </div>
              </div>
            </div>
            <div id="issuedTokenBox" style="margin-top:12px;"></div>
            <div id="sessionTokensList" style="margin-top:12px;"></div>
            <hr class="divider" />
            <div class="form-group" style="margin-bottom:0;">
              <label for="revokeTokenId">Revoke Credential by ID</label>
              <div style="display:flex;gap:8px;">
                <input id="revokeTokenId" class="input mono" placeholder="Enter token_id…" />
                <button id="revokeTokenBtn" class="btn btn-danger" style="height:32px;" type="button">Revoke</button>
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
      <div class="modal-head">
        <h2 id="loginTitle">Sign in to Workbench</h2>
        <span class="badge badge-warn">SIMULATED</span>
      </div>
      <p class="muted" style="margin-bottom:14px;">Sessions authenticate against Core's SIMULATED roster (<code>users.yaml</code>) using salted scrypt verification.</p>
      <div id="demoWarning" class="banner banner-warn hidden" style="padding:8px 12px;font-size:12px;">
        <span><code>DEMO_PASSWORD</code> is not set in the server environment. Sign-in is refused until configured.</span>
      </div>
      <div id="loginError" class="banner banner-exc hidden" style="padding:8px 12px;font-size:12px;" role="alert"></div>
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
        <div class="modal-actions">
          <button type="button" id="cancelLoginBtn" class="btn">Cancel</button>
          <button id="loginSubmitBtn" type="submit" class="btn btn-primary">Sign In</button>
        </div>
      </form>
    </div>
  </div>

  <!-- COMMAND PALETTE MODAL -->
  <div id="cmdModal" class="modal-backdrop" role="dialog" aria-modal="true" aria-label="Command Palette">
    <div class="modal cmd-modal">
      <div class="cmd-input-wrap">
        <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <input id="cmdInput" class="cmd-input" placeholder="Search cases, views, or actions…" autocomplete="off" aria-label="Command search" />
        <kbd>Esc</kbd>
      </div>
      <div id="cmdList" class="cmd-list"></div>
    </div>
  </div>

  <div id="toastStack" class="toast-stack" role="status" aria-live="polite"></div>

  <script>
    const state = {
      app: null,
      cases: [],
      isPreview: false,
      selectedCaseId: null,
      detailFieldFilter: 'ALL',
      showRawTrace: true,
      replayResult: null,
      proposals: [],
      sessionTokens: [],
      activeTab: 'cases',
      sortBy: 'request_id',
      sortDir: 1,
      kpiFilter: null,
      cmdIndex: 0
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

    function applyTheme(theme) {
      document.documentElement.setAttribute('data-theme', theme);
      try { localStorage.setItem('mcv_theme', theme); } catch (_) {}
      const icon = $('themeIcon');
      if (icon) {
        icon.innerHTML = theme === 'dark'
          ? '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>'
          : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
      }
    }

    function toggleTheme() {
      const cur = document.documentElement.getAttribute('data-theme') || 'light';
      applyTheme(cur === 'dark' ? 'light' : 'dark');
    }

    try {
      const saved = localStorage.getItem('mcv_theme');
      if (saved === 'dark' || saved === 'light') applyTheme(saved);
    } catch (_) {}

    function toast(msg, kind = 'info') {
      const stack = $('toastStack');
      const item = document.createElement('div');
      item.className = 'toast-item' + (kind === 'ok' ? ' toast-ok' : kind === 'err' ? ' toast-err' : '');
      item.innerHTML = `<span>${esc(msg)}</span><button class="toast-close" aria-label="Close">&times;</button>`;
      item.querySelector('.toast-close').onclick = () => item.remove();
      stack.appendChild(item);
      setTimeout(() => { if (item.parentNode) item.remove(); }, 4200);
    }

    window.copyText = async function(text, label = 'Copied') {
      try {
        await navigator.clipboard.writeText(text);
        toast(`${label}: ${text.slice(0, 18)}${text.length > 18 ? '…' : ''}`, 'ok');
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
      ['cases', 'analytics', 'rules', 'aliases', 'admin'].forEach(t => $('tab-' + t).classList.toggle('hidden', t !== tab));
      showError('');
      if (tab === 'analytics') loadAnalytics(state.analyticsRole || 'maker');
      if (tab === 'rules') {
        if (state.app?.actor && state.app?.service_available) loadProposals();
        loadRuleDrafts();
      }
    };

    async function refreshAll() {
      showError('');
      try {
        state.app = await api('/api/state');
        renderHeader();
        await loadCasesOrPreview();
        if (state.activeTab === 'analytics') await loadAnalytics(state.analyticsRole || 'maker');
        if (state.activeTab === 'rules') {
          if (state.app.actor && state.app.service_available) await loadProposals();
          await loadRuleDrafts();
        }
      } catch (e) {
        showError(e.message);
      }
    }

    function renderHeader() {
      const { health, service_available, startup, actor, demo_password_configured, demo_users } = state.app;
      const hb = $('healthBadge');
      if (health.status === 'ok') {
        hb.className = 'badge badge-pass';
        hb.innerHTML = '<span class="status-dot"></span> System Ready';
      } else if (health.status === 'baseline_pending') {
        hb.className = 'badge badge-warn';
        hb.textContent = 'Baseline Ruleset Pending';
      } else if (health.status === 'pending') {
        hb.className = 'badge badge-warn';
        hb.textContent = 'Preview Mode';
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
        ? '<span class="status-dot" style="color:#10b981;"></span> <span>Mode: <strong>Live Ledger</strong></span>'
        : '<span class="status-dot" style="color:#f59e0b;"></span> <span>Mode: <strong>Synthetic Preview</strong></span>';

      const isAdmin = actor && actor.role === 'admin';
      const isLive = service_available && !!actor;
      const hasRuleset = !!(startup && startup.active_ruleset);
      $('runAllBtn').classList.toggle('hidden', !(isLive && hasRuleset));
      $('exportCsvBtn').classList.toggle('hidden', !(isLive && hasRuleset));
      $('exportResults').classList.toggle('hidden', !(isLive && hasRuleset));
      $('revertRuleBtn').classList.toggle('hidden', !(isLive && isAdmin && hasRuleset));
      $('proposeCardTitle').textContent = hasRuleset ? 'Propose Ruleset Change' : 'Import Baseline Ruleset (Admin Only)';

      $('analyticsNav').classList.toggle('hidden', !(isLive && actor.role === 'operator'));
      $('issueTokenBtn').closest('.card').classList.toggle('hidden', !(isLive && isAdmin));
      $('verifyBtn').disabled = !isLive;
      $('proposeInboxBtn').disabled = $('submitRuleBtn').disabled = !(isLive && (hasRuleset || isAdmin));
      const gb = $('globalBanner');
      if (health.status === 'failed') {
        gb.textContent = 'Integrity or storage check failed. Live operations are unavailable.';
      } else if (!service_available) {
        gb.innerHTML = '<div class="banner banner-warn"><div><strong>Synthetic Preview Mode:</strong> Core/Data handoffs are pending. Displaying the 5 synthetic scenarios. Maker submissions and Checker decisions are disabled.</div></div>';
      } else if (state.app.source_status) {
        gb.textContent = state.app.source_status;
      } else if (!hasRuleset) {
        gb.innerHTML = `<div class="banner banner-warn"><div><strong>Baseline Ruleset Pending:</strong> Import and approve a baseline ruleset before running live validations. ${isAdmin ? 'Open <strong>Ruleset Lifecycle</strong> to import <code>ruleset.yaml</code>.' : 'Sign in as an Admin to import the baseline.'}</div><button class="btn btn-sm" onclick="switchTab('rules')">Open Ruleset Lifecycle</button></div>`;
      } else if (!actor) {
        gb.innerHTML = '<div class="banner banner-info"><div><strong>Sign in for live operations:</strong> Showing synthetic preview below. Sign in to run validations, submit cases, record Checker decisions, or review rulesets.</div><button class="btn btn-primary btn-sm" onclick="openLogin()">Sign In</button></div>';
      } else {
        gb.innerHTML = '';
      }

      // Demo chips in login modal (one Maker, one Checker, one Admin for quick testing)
      $('demoWarning').classList.toggle('hidden', demo_password_configured);
      const primaryDemoUsers = new Set(['maker1', 'checker1', 'checker2', 'admin1', 'admin2', 'admin3']);
      $('demoChips').innerHTML = (demo_users || [])
        .filter(u => primaryDemoUsers.has(u.username))
        .map(u =>
          `<button type="button" class="demo-chip" data-arg0="${esc(u.username)}" onclick="pickDemoUser(this.dataset.arg0)">${esc(u.username)} <span class="muted">(${esc(u.role)})</span></button>`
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
        loadRoleAnalytics();
      } else {
        state.isPreview = true;
        $('roleAnalyticsPanel').classList.add('hidden');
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
      renderKpisAndCharts();
      renderCasesTable();
      if (state.selectedCaseId) {
        const found = state.cases.find(c => c.request_id === state.selectedCaseId);
        if (found) await openCase(found.request_id);
        else closeCaseDetail();
      }
    }

    function classifyScenario(r) {
      if (!r) return ['Unknown'];
      if (r.verdict === 'PASS') return ['Clean Match'];
      const codes = new Set();
      (r.case_findings || []).forEach(f => codes.add(String(f.code || '').toUpperCase()));
      (r.fields || []).forEach(fl => (fl.findings || []).forEach(f => codes.add(String(f.code || '').toUpperCase())));
      const tags = [];
      for (const code of codes) {
        if (code.includes('MISMATCH') || code.includes('FORMAT')) tags.push('Field Mismatch');
        if (code.includes('MISSING') && !code.includes('EVIDENCE')) tags.push('Missing Field');
        if (code.includes('UNREQUESTED') || code.includes('UNAUTHORIZED')) tags.push('Unauthorized Change');
        if (code.includes('EVIDENCE')) tags.push('Missing Evidence');
      }
      if ((r.summary?.unrequested || 0) > 0) tags.push('Unauthorized Change');
      const unique = [...new Set(tags)];
      return unique.length ? unique : [r.verdict === 'INCOMPLETE' ? 'Incomplete Input' : 'Exception'];
    }

    async function loadRoleAnalytics() {
      const panel = $('roleAnalyticsPanel');
      try {
        const data = await api('/api/analytics');
        const m = data.maker;
        const ch = data.checker;
        if (!m && !ch) { panel.classList.add('hidden'); return; }
        const blocks = [];
        if (m) {
          const failTags = Object.entries(m.intake_failures_by_reason || {}).map(([k, v]) => `<span class="badge badge-warn">${esc(k)}: ${v}</span>`).join(' ');
          blocks.push(`
            <div class="card" style="margin-bottom:0;">
              <div class="card-title"><span>My Maker Analytics</span><span class="badge badge-info">Role-Scoped</span></div>
              <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:8px;">
                <div><div class="muted">Submitted</div><strong class="num" style="font-size:20px;">${m.submitted_count ?? 0}</strong></div>
                <div><div class="muted">Unique Cases</div><strong class="num" style="font-size:20px;">${m.unique_case_count ?? 0}</strong></div>
                <div><div class="muted">Intake Failures</div><strong class="num" style="font-size:20px;">${m.intake_failure_count ?? 0}</strong></div>
              </div>
              ${failTags ? `<div class="pipeline">${failTags}</div>` : '<span class="muted">No intake failures recorded.</span>'}
            </div>`);
        }
        if (ch) {
          const reasonTags = (ch.findings_by_reason || []).slice(0, 4).map(g => `<span class="badge badge-exc">${esc(g.reason)} (${g.finding_count})</span>`).join(' ');
          const eligibleLinks = (ch.queue || []).slice(0, 5).map(q =>
            `<button type="button" class="demo-chip mono" data-value0="${esc(q.request_id)}" onclick="openCase(this.dataset.value0)">${esc(q.request_id)} · ${q.approvals_remaining} left (${q.validation_age_hours}h)</button>`
          ).join('');
          blocks.push(`
            <div class="card" style="margin-bottom:0;">
              <div class="card-title"><span>My Eligible Checker Queue</span><span class="badge badge-pass">SoD Filtered</span></div>
              <div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:8px;">
                <div><div class="muted">Eligible Pending</div><strong class="num" style="font-size:20px;">${ch.pending_case_count ?? 0}</strong></div>
                <div><div class="muted">With Exceptions</div><strong class="num" style="font-size:20px;">${ch.exception_case_count ?? 0}</strong></div>
                <div><div class="muted">Total Findings</div><strong class="num" style="font-size:20px;">${ch.finding_count ?? 0}</strong></div>
              </div>
              ${reasonTags ? `<div class="pipeline" style="margin-bottom:6px;">${reasonTags}</div>` : ''}
              ${eligibleLinks ? `<div class="demo-chips">${eligibleLinks}</div>` : '<span class="muted">No eligible pending cases awaiting your sign-off.</span>'}
            </div>`);
        }
        panel.className = blocks.length > 1 ? 'split' : '';
        panel.style.marginBottom = '18px';
        panel.innerHTML = blocks.join('');
      } catch (_) {
        panel.classList.add('hidden');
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
      renderKpisAndCharts();
      renderCasesTable();
    };

    function renderKpisAndCharts() {
      const total = state.cases.length;
      const pass = state.cases.filter(c => c.result?.verdict === 'PASS').length;
      const exc = state.cases.filter(c => c.result?.verdict === 'EXCEPTION').length;
      const inc = state.cases.filter(c => c.result?.verdict === 'INCOMPLETE').length;
      const pending = state.cases.filter(c => c.status === 'Pending').length;
      const approved = state.cases.filter(c => c.status === 'Approved').length;

      const cards = [
        ['ALL', 'Total Cases', total, 'All queued requests', 'var(--c-neutral)'],
        ['PASS', 'Passed', pass, total ? Math.round((pass / total) * 100) + '% clean' : '0%', 'var(--c-green)'],
        ['EXCEPTION', 'Exceptions', exc, 'Needs attention', 'var(--c-red)'],
        ['INCOMPLETE', 'Incomplete', inc, 'Data/input gaps', 'var(--c-amber)'],
        ['Pending', 'Pending Review', pending, 'Awaiting Checker', 'var(--c-indigo)'],
        ['Approved', 'Approved', approved, 'Signed & sealed', 'var(--c-teal)']
      ];
      $('kpiGrid').setAttribute('aria-busy', 'false');
      $('kpiGrid').innerHTML = cards.map(([k, l, v, sub, col]) =>
        `<button type="button" class="kpi ${state.kpiFilter === k ? 'active' : ''}" style="--kpi-accent:${col};" onclick="applyKpiFilter('${k}')">
          <div class="kpi-top"><span class="kpi-label">${l}</span></div>
          <div class="kpi-val num">${v}</div>
          <div class="kpi-sub">${sub}</div>
        </button>`
      ).join('');

      // Inline proportional verdict bar + interactive legend
      const segs = [
        { key: 'PASS', label: 'Pass', val: pass, color: 'var(--c-green)' },
        { key: 'EXCEPTION', label: 'Exception', val: exc, color: 'var(--c-red)' },
        { key: 'INCOMPLETE', label: 'Incomplete', val: inc, color: 'var(--c-amber)' }
      ];
      const passPct = total ? Math.round((pass / total) * 100) : 0;
      $('matchRateLabel').textContent = `${passPct}% pass rate`;
      $('donutWrap').innerHTML = `
        <div class="health-bar" role="img" aria-label="Verdict distribution: ${pass} pass, ${exc} exception, ${inc} incomplete">
          ${total ? segs.filter(s => s.val > 0).map(s => `<div style="width:${(s.val / total) * 100}%;background:${s.color};cursor:pointer;" title="${s.label}: ${s.val}" onclick="applyKpiFilter('${s.key}')"></div>`).join('') : ''}
        </div>
        <div class="legend">
          ${segs.map(s => `
            <div class="legend-item" role="button" tabindex="0" onkeydown="if(event.key==='Enter'||event.key===' '){event.preventDefault();this.click();}" onclick="applyKpiFilter('${s.key}')">
              <span class="legend-dot" style="background:${s.color};"></span>
              <span>${s.label}</span>
              <strong class="num mono">${s.val}</strong>
            </div>`).join('')}
        </div>
      `;

      // Field health bar
      let fMatched = 0, fExc = 0, fUnreq = 0;
      state.cases.forEach(c => {
        const s = c.result?.summary || {};
        fMatched += s.matched || 0;
        fExc += s.exceptions || 0;
        fUnreq += s.unrequested || 0;
      });
      const fTotal = fMatched + fExc + fUnreq;
      const fAcc = fTotal ? Math.round((fMatched / fTotal) * 100) : 0;
      $('fieldAccPct').textContent = fTotal ? `${fMatched}/${fTotal} (${fAcc}%)` : '—';
      $('fieldHealthBar').innerHTML = fTotal ? `
        <div style="width:${(fMatched / fTotal) * 100}%;background:var(--c-green);" title="Matched: ${fMatched}"></div>
        <div style="width:${(fExc / fTotal) * 100}%;background:var(--c-red);" title="Exceptions: ${fExc}"></div>
        <div style="width:${(fUnreq / fTotal) * 100}%;background:var(--c-amber);" title="Unrequested: ${fUnreq}"></div>
      ` : '';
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

      $('visibleCountBadge').textContent = `${rows.length} shown`;

      if (!rows.length) {
        $('casesTbody').innerHTML = '<tr><td colspan="9" class="muted" style="text-align:center;padding:30px;">No cases match the current filters. Run validations or clear filters.</td></tr>';
        return;
      }

      const canQuickSubmit = !state.isPreview && state.app?.actor?.role === 'operator';
      $('casesTbody').innerHTML = rows.map(c => {
        const r = c.result || {};
        const s = r.summary || {};
        const req = s.requested || 0;
        const mat = s.matched || 0;
        const exc = s.exceptions || 0;
        const totalF = Math.max(req + (s.unrequested || 0), 1);
        const reqC = c.required_checkers || 1;
        const appC = c.approvals || 0;
        const dots = Array.from({ length: reqC }, (_, i) => `<span class="adot ${i < appC ? 'filled' : ''}"></span>`).join('');
        const scenarioBadges = classifyScenario(r).map(t => `<span class="chip">${esc(t)}</span>`).join(' ');
        const quickSub = canQuickSubmit && c.status === 'Pending'
          ? `<button class="btn btn-sm btn-primary" data-arg0="${esc(c.request_id)}" onclick="event.stopPropagation();quickSubmit(this.dataset.arg0, this)">Submit</button>`
          : '';
        return `<tr class="row-click" data-arg0="${esc(c.request_id)}" onclick="openCase(this.dataset.arg0)">
          <td class="mono"><strong>${esc(c.request_id)}</strong></td>
          <td class="mono">${esc(c.customer_id_masked || '••••')}</td>
          <td><div class="pipeline">${scenarioBadges}</div></td>
          <td>${verdictBadge(r.verdict)}</td>
          <td>
            <div class="mono num">${mat} / ${req} <span class="muted">(${exc} exc)</span></div>
            <div class="mini-bar">
              <div style="width:${(mat / totalF) * 100}%;background:#10b981;"></div>
              <div style="width:${(exc / totalF) * 100}%;background:#f43f5e;"></div>
            </div>
          </td>
          <td class="mono num">${s.documents ?? 0}</td>
          <td class="mono num"><span class="approval-dots">${dots}</span>${appC} / ${reqC}</td>
          <td>${statusBadge(c.status)}</td>
          <td>
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              ${quickSub}
              <button class="btn btn-sm" data-value0="${esc(c.request_id)}" onclick="event.stopPropagation();openCase(this.dataset.value0)">Inspect</button>
            </div>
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
            body: JSON.stringify({ submission_id: `sub-${requestId.toLowerCase()}-${crypto.randomUUID()}` })
          });
          toast(`Submitted ${requestId}`, 'ok');
          await refreshAll();
        } catch (e) { showError(e.message); }
      });
    };

    window.openCase = async function(requestId) {
      state.selectedCaseId = requestId;
      state.detailFieldFilter = 'ALL';
      state.replayResult = null;
      let c = state.cases.find(x => x.request_id === requestId);
      if (!state.isPreview && state.app?.actor) {
        try { c = await api('/api/cases/' + encodeURIComponent(requestId)); } catch (err) { closeCaseDetail(); showError(err.message); return; }
      }
      if (!c || state.selectedCaseId !== requestId) return;
      state.detail = c;
      renderCaseDetail(c);
      $('caseListView').classList.add('hidden');
      $('caseDetailView').classList.remove('hidden');
      window.scrollTo({ top: 0, behavior: 'smooth' });
    };

    window.closeCaseDetail = function() {
      state.selectedCaseId = null;
      state.replayResult = null;
      state.detail = null;
      $('caseDetailView').classList.add('hidden');
      $('caseListView').classList.remove('hidden');
    };

    window.stepCase = function(delta) {
      const idx = state.cases.findIndex(c => c.request_id === state.selectedCaseId);
      if (idx === -1) return;
      const next = state.cases[idx + delta];
      if (next) openCase(next.request_id);
    };

    window.setDetailFieldFilter = function(f) {
      state.detailFieldFilter = f;
      const c = state.detail;
      if (c) renderCaseDetail(c);
    };

    window.toggleRawTrace = function() {
      state.showRawTrace = !state.showRawTrace;
      const c = state.detail;
      if (c) renderCaseDetail(c);
    };

    window.fillDecisionTemplate = function(text, isException) {
      const box = $('decisionNote');
      if (box) {
        box.value = text;
        box.focus();
        updateNoteHint(isException);
      }
    };

    function renderCaseDetail(c) {
      const r = c.result || {};
      const s = r.summary || {};
      const actor = state.app?.actor;
      const isOperator = actor && actor.role === 'operator';
      const canLive = !state.isPreview && !!actor;
      const isException = r.verdict === 'EXCEPTION';
      const canDecide = canLive && c.can_decide && isOperator && c.status === 'Pending' && (r.verdict === 'PASS' || r.verdict === 'EXCEPTION');
      const idx = state.cases.findIndex(x => x.request_id === c.request_id);
      const hasPrev = idx > 0;
      const hasNext = idx >= 0 && idx < state.cases.length - 1;

      const findingsHtml = (r.case_findings || []).length ? `
        <div class="card">
          <div class="card-title">Case-Level Findings (${r.case_findings.length})</div>
          ${(r.case_findings || []).map(f => `
            <div class="banner banner-exc" style="margin-bottom:8px;">
              <div><strong>${esc(f.code)}</strong> <span class="mono">(${esc(f.rule)})</span>: ${esc(f.reason)}</div>
            </div>
          `).join('')}
        </div>` : '';

      const replayBanner = state.replayResult ? `
        <div class="banner ${state.replayResult.matches ? 'banner-pass' : 'banner-exc'}">
          <div>
            <strong>Deterministic Replay: ${esc(state.replayResult.status).toUpperCase()}</strong>
            <span class="mono" style="margin-left:8px;">Run ${esc((state.replayResult.run_id || '').slice(0, 12))} · matches=${state.replayResult.matches}</span>
          </div>
          <button class="btn btn-sm" onclick="state.replayResult=null;renderCaseDetail(state.detail)">Dismiss</button>
        </div>` : '';

      const allFields = r.fields || [];
      const shownFields = allFields.filter(f => state.detailFieldFilter === 'ALL' || f.result === state.detailFieldFilter);

      // Build explicit 5-part Exception Explainability Summary (Expected, Actual, Rule Applied, Result, Reason)
      const exceptionRows = [];
      allFields.forEach(f => {
        if (f.result === 'EXCEPTION' || (f.findings || []).length) {
          const exp = f.expected || {};
          const act = f.actual || {};
          (f.findings || []).forEach(fn => {
            exceptionRows.push({
              field: f.field,
              expected: exp.normalised ?? exp.raw ?? '— (not requested)',
              actual: act.normalised ?? act.raw ?? '— (absent)',
              rule: fn.rule || (f.checks_run || []).join(', ') || 'configured_rule',
              result: f.result || 'EXCEPTION',
              code: fn.code || 'EXCEPTION',
              reason: fn.reason || '',
              detail: fn.detail || ''
            });
          });
        }
      });
      (r.case_findings || []).forEach(fn => {
        exceptionRows.push({
          field: fn.field || 'case-level',
          expected: fn.expected || '—',
          actual: fn.actual || '—',
          rule: fn.rule || 'case_rule',
          result: 'EXCEPTION',
          code: fn.code || 'EXCEPTION',
          reason: fn.reason || '',
          detail: fn.detail || ''
        });
      });

      const explainCard = exceptionRows.length ? `
        <div class="card" style="border-color:var(--exc-bd);">
          <div class="card-title">
            <span style="color:var(--exc-fg);">Exception Explainability Summary (${exceptionRows.length})</span>
            <span class="badge badge-exc">Expected · Actual · Rule Applied · Result · Reason</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Field</th>
                  <th>Expected Value</th>
                  <th>Actual Value</th>
                  <th>Rule Applied</th>
                  <th>Result</th>
                  <th>Reason &amp; Detail</th>
                </tr>
              </thead>
              <tbody>
                ${exceptionRows.map(ex => `<tr>
                  <td class="mono"><strong>${esc(ex.field)}</strong></td>
                  <td class="mono"><span class="diff-val diff-match">${esc(ex.expected)}</span></td>
                  <td class="mono"><span class="diff-val diff-mismatch">${esc(ex.actual)}</span></td>
                  <td class="mono"><span class="chip">${esc(ex.rule)}</span></td>
                  <td>${verdictBadge(ex.result)}</td>
                  <td>
                    <div style="color:var(--exc-fg);font-weight:600;font-size:12.5px;">${esc(ex.code)}: ${esc(ex.reason)}</div>
                    ${ex.detail ? `<div class="muted mono" style="margin-top:3px;">${esc(ex.detail)}</div>` : ''}
                  </td>
                </tr>`).join('')}
              </tbody>
            </table>
          </div>
        </div>` : '';

      const fieldsHtml = shownFields.map(f => {
        const exp = f.expected || {};
        const act = f.actual || {};
        const isMatch = f.result === 'PASS';
        const steps = (f.steps || []).map((st, i) => `${i > 0 ? '<span class="pipe-arrow">→</span>' : ''}<span class="chip">${esc(st)}</span>`).join('');
        const rulesApplied = [...new Set([
          ...(f.findings || []).map(fn => fn.rule).filter(Boolean),
          ...(f.checks_run || []).map(chk => `${f.field}.${chk}`)
        ])];
        const rulesHtml = rulesApplied.map(rl => `<span class="chip">${esc(rl)}</span>`).join('');
        const labels = (f.labels || []).map(lb => `<span class="badge badge-warn">${esc(lb)}</span>`).join(' ');
        const findings = (f.findings || []).map(fn => `
          <div style="color:var(--exc-fg);font-size:12px;margin-bottom:4px;">
            <strong>${esc(fn.code)}</strong>${fn.rule ? ` <span class="chip">${esc(fn.rule)}</span>` : ''}: ${esc(fn.reason)}
            ${fn.detail ? `<div class="muted mono" style="margin-top:2px;">${esc(fn.detail)}</div>` : ''}
          </div>`).join('');
        const ev = (f.evidence || []).map(e => `
          <div class="mono" style="font-size:11.5px;margin-top:4px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="badge badge-warn">SIMULATED</span>
            <span>${esc(e.document_ref)}</span>
            <span class="badge badge-neutral">${esc(e.status || 'checked')}</span>
            ${e.document_sha256 ? `<button class="copy-btn" data-value0="${esc(e.document_sha256)}" onclick="copyText(this.dataset.value0,'SHA-256 copied')">SHA-256</button>` : ''}
          </div>`).join('');
        return `<tr>
          <td>
            <strong class="mono">${esc(f.field)}</strong>
            ${labels ? `<div style="margin-top:5px;">${labels}</div>` : ''}
          </td>
          <td>${verdictBadge(f.result)}</td>
          <td class="mono">
            <div><span class="diff-val ${isMatch ? 'diff-match' : 'diff-mismatch'}">${esc(exp.normalised ?? '—')}</span></div>
            ${state.showRawTrace ? `<div class="muted" style="margin-top:4px;">raw: ${esc(exp.raw ?? '—')}${exp.source ? ` · ${esc(exp.source)}` : ''}</div>` : ''}
            ${state.showRawTrace && exp.old ? `<div class="muted">old: ${esc(exp.old.normalised ?? '')} (raw: ${esc(exp.old.raw ?? '')})</div>` : ''}
          </td>
          <td class="mono">
            <div><span class="diff-val ${isMatch ? 'diff-match' : 'diff-mismatch'}">${esc(act.normalised ?? '—')}</span></div>
            ${state.showRawTrace ? `<div class="muted" style="margin-top:4px;">raw: ${esc(act.raw ?? '—')}${act.source ? ` · ${esc(act.source)}` : ''}</div>` : ''}
            ${state.showRawTrace && act.old ? `<div class="muted">old: ${esc(act.old.normalised ?? '')} (raw: ${esc(act.old.raw ?? '')})</div>` : ''}
          </td>
          <td>
            <div class="pipeline" style="margin-bottom:5px;">${rulesHtml || '<span class="muted">—</span>'}</div>
            <div class="pipeline">${steps || '<span class="muted">direct</span>'}</div>
          </td>
          <td>${findings || '<span class="muted">Matched configured rules</span>'}${ev}</td>
        </tr>`;
      }).join('');

      const decisionsHtml = (c.decisions || []).length
        ? c.decisions.map(d => `
          <div style="padding:12px 0;border-bottom:1px solid var(--border);">
            <div style="display:flex;justify-content:space-between;gap:8px;align-items:center;">
              <span>${statusBadge(d.choice)} by <strong class="mono">${esc(d.actor)}</strong></span>
              <span class="muted mono">${esc(d.at || '')}</span>
            </div>
            ${d.note ? `<div style="margin-top:6px;font-size:13px;color:var(--text-secondary);">${esc(d.note)}</div>` : ''}
          </div>`).join('')
        : '<p class="muted">No Checker decisions recorded on this run yet.</p>';

      const scenarioBar = state.cases.length ? `
        <div class="demo-chips no-print" style="margin-top:0;margin-bottom:14px;">
          ${state.cases.map(item => {
            const vd = item.result?.verdict || '';
            const dotCol = vd === 'PASS' ? '#10b981' : (vd === 'EXCEPTION' ? '#f43f5e' : '#f59e0b');
            const activeStyle = item.request_id === c.request_id ? 'border-color:var(--primary);background:var(--info-bg);color:var(--primary);font-weight:700;' : '';
            return `<button type="button" class="demo-chip mono" style="${activeStyle}" data-value0="${esc(item.request_id)}" onclick="openCase(this.dataset.value0)">
              <span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${dotCol};margin-right:5px;"></span>${esc(item.request_id)}
            </button>`;
          }).join('')}
        </div>` : '';

      $('caseDetailView').innerHTML = `
        ${scenarioBar}
        <div class="no-print" style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap;">
          <div style="display:flex;gap:8px;align-items:center;">
            <button class="btn btn-sm" onclick="closeCaseDetail()">← Queue (Esc)</button>
            <button class="btn btn-sm" ${hasPrev ? '' : 'disabled'} onclick="stepCase(-1)">‹ Prev</button>
            <button class="btn btn-sm" ${hasNext ? '' : 'disabled'} onclick="stepCase(1)">Next ›</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button class="btn btn-sm" data-value0="${esc(c.request_id)}" onclick="exportCompliancePacket(this.dataset.value0, this)">Export Audit Packet (.json)</button>
            <button class="btn btn-sm" onclick="window.print()">Print Audit Slip</button>
            ${c.result_hash ? `<button class="btn btn-sm" data-arg0="${esc(c.result_hash)}" onclick="copyText(this.dataset.arg0,'Result hash copied')">Copy Result Hash</button>` : ''}
            ${canLive && c.run_id ? `<button class="btn btn-sm" data-arg0="${esc(c.run_id)}" onclick="replayRun(this.dataset.arg0, this)">Verify Replay</button>` : ''}
          </div>
        </div>

        ${replayBanner}

        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
            <div>
              <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
                <h2 style="margin:0;font-size:22px;letter-spacing:-0.02em;" class="mono">${esc(c.request_id)}</h2>
                ${classifyScenario(r).map(t => `<span class="badge badge-info">${esc(t)}</span>`).join('')}
              </div>
              <div class="muted mono" style="margin-top:5px;">
                Customer: ${esc(c.customer_id_masked || '••••')} · Approvals: ${c.approvals ?? 0} / ${c.required_checkers ?? 1}
                ${c.run_id ? ` · Run: ${esc(c.run_id.slice(0, 12))}` : ''}
              </div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;">
              ${verdictBadge(r.verdict)}
              ${statusBadge(c.status)}
            </div>
          </div>
          <div class="dossier-grid">
            <div class="dossier-cell"><div class="dossier-k">Requested</div><div class="dossier-v">${s.requested ?? 0}</div></div>
            <div class="dossier-cell"><div class="dossier-k">Matched</div><div class="dossier-v" style="color:var(--pass-fg);">${s.matched ?? 0}</div></div>
            <div class="dossier-cell"><div class="dossier-k">Exceptions</div><div class="dossier-v" style="color:${(s.exceptions ?? 0) > 0 ? 'var(--exc-fg)' : 'var(--text)'};">${s.exceptions ?? 0}</div></div>
            <div class="dossier-cell"><div class="dossier-k">Unrequested</div><div class="dossier-v">${s.unrequested ?? 0}</div></div>
            <div class="dossier-cell"><div class="dossier-k">Evidence Docs</div><div class="dossier-v">${s.documents ?? 0}</div></div>
          </div>
        </div>

        ${canLive && isOperator ? `
        <div class="split">
          <div class="card">
            <div class="card-title">Maker Submission</div>
            <p class="muted" style="margin-top:0;">Records your staff ID as the case submitter for separation-of-duty enforcement.</p>
            <div style="display:flex;gap:8px;">
              <input id="submissionIdInput" class="input mono" value="sub-${esc(c.request_id.toLowerCase())}-${crypto.randomUUID()}" />
              <button class="btn btn-primary" data-arg0="${esc(c.request_id)}" onclick="submitCase(this.dataset.arg0, this)">Submit Case</button>
            </div>
          </div>
          <div class="card">
            <div class="card-title">Checker Decision</div>
            <div id="decisionError" class="banner banner-exc hidden" style="margin-bottom:10px;padding:8px 12px;font-size:12px;"></div>
            ${canDecide ? `
              <div class="checklist">
                <span class="check-item ok">Role: Operator</span>
                <span class="check-item ok">Status: Pending</span>
                <span id="reasonCheckPill" class="check-item ${isException ? 'warn' : 'ok'}">${isException ? 'Reason Required for Exception' : 'Reason Optional'}</span>
              </div>
              <div class="form-group">
                <label for="decisionNote">Written Reason / Note ${isException ? '<span style="color:var(--exc-fg);">(Required to approve an EXCEPTION)</span>' : '(optional for PASS)'}</label>
                <textarea id="decisionNote" maxlength="2000" class="textarea" style="min-height:76px;font-family:var(--sans);" placeholder="Enter review rationale…" oninput="updateNoteHint(${isException})"></textarea>
                <div style="display:flex;justify-content:space-between;align-items:center;margin-top:5px;">
                  <div id="noteHint" class="muted">0 / 2000 characters</div>
                </div>
                <div class="demo-chips">
                  <button type="button" class="demo-chip" onclick="fillDecisionTemplate('Verified against approved request and supporting letter.', ${isException})">Verified vs letter</button>
                  <button type="button" class="demo-chip" onclick="fillDecisionTemplate('Escalating discrepancy to operations for investigation.', ${isException})">Escalate discrepancy</button>
                  <button type="button" class="demo-chip" onclick="fillDecisionTemplate('Missing required evidence document; held for follow-up.', ${isException})">Missing evidence</button>
                </div>
              </div>
              <div style="display:flex;gap:8px;margin-top:10px;">
                <button id="approveCaseBtn" class="btn btn-success" data-value0="${esc(c.request_id)}" data-value1="${esc(c.run_id)}" data-value2="${esc(c.result_hash)}" onclick="decideCase(this.dataset.value0,this.dataset.value1,this.dataset.value2,'Approve', this)">Approve</button>
                <button class="btn btn-danger" data-value0="${esc(c.request_id)}" data-value1="${esc(c.run_id)}" data-value2="${esc(c.result_hash)}" onclick="decideCase(this.dataset.value0,this.dataset.value1,this.dataset.value2,'Investigate', this)">Investigate</button>
              </div>
            ` : `<p class="muted" style="margin-top:0;">Decisions are available to an independent Operator when case status is <strong>Pending</strong> and the case has been submitted.</p>`}
          </div>
        </div>` : ''}

        ${explainCard}
        ${(r.labels || []).map(label => '<span class="badge badge-warn">' + esc(label) + '</span>').join(' ')}
        ${canLive && !c.can_inspect_values ? '<p class="muted">Field values are available to an independent Checker after submission.</p>' : ''}
        ${canLive && (r.fields || []).some(f => (f.findings || []).some(x => x.code === 'UNKNOWN_FIELD' && x.side === 'actual')) ?
          '<div class="card"><h2>Unmapped audit fields</h2><p class="muted">Source: change log · independent approval required</p><button class="btn" id="rankCaseAliases">Review mapping suggestions</button><div id="caseAliasResults" aria-live="polite"></div></div>' : ''}
        ${findingsHtml}

        <div class="card">
          <div class="card-title">
            <span>Field-by-Field Diff, Rule Applied &amp; Normalization Trace (${shownFields.length}/${allFields.length})</span>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
              <button class="btn btn-sm" onclick="toggleRawTrace()">${state.showRawTrace ? 'Hide Raw &amp; Sources' : 'Show Raw &amp; Sources'}</button>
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
                  <th>Rule Applied &amp; Pipeline</th>
                  <th>Reason &amp; Evidence</th>
                </tr>
              </thead>
              <tbody>${fieldsHtml || '<tr><td colspan="6" class="muted" style="text-align:center;padding:20px;">No matching fields.</td></tr>'}</tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="card-title">Cryptographic Audit Seals &amp; Decision History</div>
          <div class="pipeline" style="margin-bottom:12px;">
            ${c.engine_hash ? `<span class="chip">engine: ${esc(c.engine_hash.slice(0, 12))}…</span>` : ''}
            ${c.ruleset_hash ? `<span class="chip">ruleset: ${esc(c.ruleset_hash.slice(0, 12))}…</span>` : ''}
            ${c.input_hash ? `<span class="chip">input: ${esc(c.input_hash.slice(0, 12))}…</span>` : ''}
            ${c.result_hash ? `<span class="chip">result: ${esc(c.result_hash.slice(0, 12))}…</span>` : ''}
          </div>
          ${decisionsHtml}
        </div>
      `;
      const rank = $('rankCaseAliases');
      if (rank) rank.onclick = () => reviewCaseAliases(c, rank);
      if (rank) reviewCaseAliases(c, rank);
      if (canDecide) updateNoteHint(isException);
    }

    window.exportCompliancePacket = async function(requestId, btn) {
      await withBusy(btn, 'Exporting…', async () => {
        try {
          let packet;
          if (!state.isPreview && state.app?.actor) {
            packet = await api(`/api/cases/${encodeURIComponent(requestId)}/packet`);
          } else {
            const c = state.cases.find(x => x.request_id === requestId) || {};
            const r = { ...(c.result || {}) };
            delete r.customer_id;
            packet = {
              packet_version: 1,
              label: 'SIMULATED_PREVIEW',
              generated_at: new Date().toISOString(),
              request_id: requestId,
              customer_id_masked: c.customer_id_masked || '••••',
              status: c.status,
              result: r,
              decisions: []
            };
          }
          const blob = new Blob([JSON.stringify(packet, null, 2)], { type: 'application/json' });
          const a = document.createElement('a');
          a.href = URL.createObjectURL(blob);
          a.download = `compliance-packet-${requestId}.json`;
          a.click();
          URL.revokeObjectURL(a.href);
          toast(`Downloaded compliance-packet-${requestId}.json`, 'ok');
        } catch (e) { showError(e.message); }
      });
    };

    async function loadRuleDrafts() {
      const card = $('ruleDraftsCard');
      if (!card) return;
      try {
        const res = await api('/api/rules/drafts');
        const drafts = res.drafts || [];
        card.innerHTML = `
          <div class="card-title">
            <span>Pattern-Detected Rule Proposal Drafts (${drafts.length})</span>
            <span class="badge badge-pass">Safety Guard: EVIDENCE_MISSING Excluded</span>
          </div>
          <p class="muted" style="margin-top:0;">Offline pattern analyzer scans recurring width/code discrepancies for human review without ever proposing to weaken missing-evidence controls.</p>
          ${drafts.length ? `<div class="table-wrap"><table><thead><tr><th>Kind</th><th>Target Field</th><th>Affected Cases</th><th>Rationale</th></tr></thead><tbody>
            ${drafts.map(d => `<tr>
              <td><span class="badge badge-info">${esc(d.kind)}</span></td>
              <td class="mono"><strong>${esc(d.target)}</strong></td>
              <td class="mono">${esc((d.case_ids || []).join(', '))}</td>
              <td>${esc(d.rationale)}</td>
            </tr>`).join('')}
          </tbody></table></div>` : '<div class="muted">No automatic loosening patterns detected in current run.</div>'}
        `;
      } catch (_) {
        card.classList.add('hidden');
      }
    }

    window.updateNoteHint = function(isException) {
      const val = ($('decisionNote')?.value || '');
      const hint = $('noteHint');
      $('approveCaseBtn').disabled = isException && !val.trim();
      const pill = $('reasonCheckPill');
      if (hint) {
        if (isException && !val.trim()) {
          hint.innerHTML = '<span style="color:var(--exc-fg);">Reason required before approving an EXCEPTION</span>';
        } else {
          hint.textContent = `${val.length} / 2000 characters`;
        }
      }
      if (pill && isException) {
        pill.className = 'check-item ' + (val.trim() ? 'ok' : 'warn');
        pill.textContent = val.trim() ? 'Reason Provided' : 'Reason Required for Exception';
      }
    };

    window.jumpToAlias = function(field) {
      $('aliasLabel').value = field;
      switchTab('aliases');
      runAliasRanker();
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
          state.replayResult = res;
          toast(`Replay status: ${res.status} (matches=${res.matches})`, res.matches ? 'ok' : 'err');
          const c = state.detail;
          if (c) renderCaseDetail(c);
        } catch (e) { showError(e.message); }
      });
    };

    async function loadProposals() {
      try {
        const data = await api('/api/proposals');
        state.proposals = data.proposals || [];
        $('navRulesCount').textContent = state.proposals.length;
        $('navRulesCount').classList.remove('hidden');
        $('proposalsTbody').innerHTML = state.proposals.length
          ? state.proposals.slice().reverse().map(p => `<tr class="row-click" data-value0="${esc(p.proposal_id)}" onclick="inspectProposal(this.dataset.value0)">
              <td class="mono"><strong>${esc(p.proposal_id.slice(0, 10))}</strong></td>
              <td class="mono">${esc(p.author)}</td>
              <td>${p.baseline ? '<span class="badge badge-info">Baseline</span>' : '<span class="badge badge-neutral">Update</span>'}</td>
              <td>${statusBadge(p.status)}</td>
              <td><button class="btn btn-sm" data-arg0="${esc(p.proposal_id)}" onclick="event.stopPropagation();inspectProposal(this.dataset.arg0)">Replay &amp; Review</button></td>
            </tr>`).join('')
          : '<tr><td colspan="5" class="muted" style="text-align:center;padding:20px;">No ruleset proposals yet.</td></tr>';
      } catch (e) { showError(e.message); }
    }

    window.inspectProposal = async function(id) {
      showError('');
      try {
        const p = await api(`/api/proposals/${encodeURIComponent(id)}`);
        const isAdmin = state.app?.actor?.role === 'admin';
        const canSign = isAdmin && p.author !== state.app.actor.staff_id && !p.reviewers.includes(state.app.actor.staff_id);
        const isPending = p.status === 'UNAPPROVED RULESET' || p.status === 'pending';
        const diffRows = (p.diff || []).map(d => `<tr>
          <td class="mono"><strong>${esc(d.request_id)}</strong></td>
          <td>${verdictBadge(d.before)} → ${verdictBadge(d.after)}</td>
          <td>${(d.fields || []).map(f => {
            const codes = sides => sides.flatMap(s => s.findings || []).map(s => esc(s.code)).join(', ') || 'No findings';
            return '<div><strong>' + esc(f.field) + '</strong> · ' + codes(f.before) + ' → ' + codes(f.after) + '</div>';
          }).join('') || '—'}
          ${d.saved_snapshot ? '<small>Archived snapshot ' + esc(d.saved_snapshot.slice(0,12)) + '</small>' : ''}</td>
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
          <p>Author <strong>${esc(p.author)}</strong> · Reviewers <strong>${p.reviewers.map(esc).join(', ') || 'none yet'}</strong></p>
          ${p.alias_suggestion?.case_origin ? '<p>Source case <strong>' + esc(p.alias_suggestion.case_origin.request_id) + '</strong> · ' + p.alias_suggestion.case_origin.audit_sources.map(esc).join(', ') + '</p>' : ''}
          <p class="muted mono">Hash: ${esc(p.hash)} · Base: ${esc(p.base_hash || 'none (baseline)')}</p>
          ${p.changes.length ? reportTable(['Setting', 'Before', 'Proposed'], p.changes.map(change =>
            [esc(change.path), esc(JSON.stringify(change.from)), esc(JSON.stringify(change.to))]), '') : ''}
          ${p.alias_suggestion ? `<div class="banner banner-info">Alias suggestion: <strong>${esc(p.alias_suggestion.label)}</strong> → <strong class="mono">${esc(p.alias_suggestion.field)}</strong></div>` : ''}
          <div class="table-wrap" style="margin-bottom:14px;">
            <table>
              <thead><tr><th>Request ID</th><th>Verdict Impact</th><th>Affected Fields</th></tr></thead>
              <tbody>${diffRows || '<tr><td colspan="3" class="muted" style="text-align:center;padding:18px;">No validation outcome changes across current &amp; archived cases.</td></tr>'}</tbody>
            </table>
          </div>
          ${isAdmin && isPending ? `
            <div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;">
              <button class="btn btn-success" ${canSign ? '': 'disabled'} data-arg0="${esc(p.proposal_id)}" onclick="approveProposal(this.dataset.arg0, this)">Approve Proposal</button>
              <input id="rejectReason" class="input" style="max-width:320px;" placeholder="Rejection reason…" />
              <button class="btn btn-danger" data-arg0="${esc(p.proposal_id)}" onclick="rejectProposal(this.dataset.arg0, this)">Reject Proposal</button>
            </div>` : ''}
        `;
        card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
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

    // Alias Ranker (debounced live + button)
    let aliasTimer = null;
    async function runAliasRanker(btn = null) {
      const label = $('aliasLabel').value.trim();
      if (!label) return;
      showError('');
      await withBusy(btn, 'Ranking…', async () => {
        try {
          const res = await api('/api/aliases/suggest', {
            method: 'POST',
            body: JSON.stringify({ label, source: $('aliasSource').value || null })
          });
          const cands = (res.candidates || []).map(c => `
            <div style="margin-bottom:14px;padding:10px 12px;border:1px solid var(--border);border-radius:10px;background:var(--surface-alt);">
              <div style="display:flex;justify-content:space-between;font-size:13px;align-items:center;">
                <span><strong class="mono">${esc(c.field)}</strong> <span class="muted">matched "${esc(c.matched_label)}"</span></span>
                <strong class="mono num">${(c.score * 100).toFixed(1)}%</strong>
              </div>
              <div class="bar-track"><div class="bar-fill" style="width:${Math.round(c.score * 100)}%"></div></div>
              ${(c.shared_words || []).length ? `<div class="pipeline" style="margin-top:6px;"><span class="muted" style="font-size:11px;">Shared:</span>${c.shared_words.map(w => `<span class="chip">${esc(w)}</span>`).join('')}</div>` : ''}
            </div>`).join('');
          const proposeBtn = (res.can_propose && res.recommended_field && res.base_hash)
            ? `<button class="btn btn-primary btn-sm" data-value0="${esc(res.label)}" data-value1="${esc(res.recommended_field)}" data-value2="${esc(res.base_hash)}" data-value3="${esc(res.source || '')}" onclick="proposeAlias(this.dataset.value0,this.dataset.value1,this.dataset.value2,this.dataset.value3, this)">Propose Alias to Rule Replay →</button>`
            : '';
          $('aliasResultCard').innerHTML = `
            <div class="card-title">
              <span>Ranked Candidates</span>
              ${statusBadge(res.status)}
            </div>
            <p style="margin-top:0;">${esc(res.reason)}</p>
            ${res.recommended_field ? `<div class="banner banner-pass">Recommended: <strong class="mono">${esc(res.recommended_field)}</strong> (lead margin ${esc(res.score_margin)})</div>` : ''}
            ${cands || '<p class="muted">No candidates scored above 0.</p>'}
            ${proposeBtn}
          `;
        } catch (err) { showError(err.message); }
      });
    }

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

    function renderSessionTokens() {
      const box = $('sessionTokensList');
      if (!state.sessionTokens.length) { box.innerHTML = ''; return; }
      box.innerHTML = `<div class="muted" style="font-weight:600;margin-bottom:6px;">Issued This Session</div>` +
        state.sessionTokens.map(t => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 10px;border:1px solid var(--border);border-radius:8px;margin-bottom:6px;">
            <span class="mono">${esc(t.token_id.slice(0, 14))} · ${t.revoked ? '<span class="badge badge-exc">Revoked</span>' : '<span class="badge badge-pass">Active</span>'}</span>
            ${t.revoked ? '' : `<button class="btn btn-danger btn-sm" data-value0="${esc(t.token_id)}" onclick="revokeById(this.dataset.value0, this)">Revoke</button>`}
          </div>`).join('');
    }

    window.revokeById = async function(id, btn) {
      showError('');
      await withBusy(btn, 'Revoking…', async () => {
        try {
          await api(`/api/tokens/${encodeURIComponent(id)}`, { method: 'DELETE' });
          state.sessionTokens.forEach(t => { if (t.token_id === id) t.revoked = true; });
          renderSessionTokens();
          toast('Token revoked', 'ok');
        } catch (e) { showError(e.message); }
      });
    };

    // Command Palette
    function buildCommands() {
      const cmds = [
        { cat: 'Navigate', label: 'Cases & Validation Queue', run: () => { switchTab('cases'); closeCaseDetail(); } },
        { cat: 'Navigate', label: 'Ruleset Lifecycle & Replay', run: () => switchTab('rules') },
        { cat: 'Navigate', label: 'Alias Intelligence Ranker', run: () => switchTab('aliases') },
        { cat: 'Navigate', label: 'Audit & Admin Controls', run: () => switchTab('admin') },
        { cat: 'Action', label: 'Toggle Dark / Light Theme', run: toggleTheme },
        { cat: 'Action', label: state.app?.actor ? 'Sign Out' : 'Sign In to Workbench', run: () => $('authBtn').click() },
        { cat: 'Action', label: 'Refresh Workspace State', run: () => refreshAll().then(() => toast('Refreshed', 'ok')) }
      ];
      if (!state.isPreview && state.app?.actor) {
        cmds.push({ cat: 'Action', label: 'Run All Validations', run: () => $('runAllBtn').click() });
        cmds.push({ cat: 'Action', label: 'Export Cases CSV', run: () => $('exportCsvBtn').click() });
        cmds.push({ cat: 'Action', label: 'Verify Audit Ledger', run: () => { switchTab('admin'); $('verifyBtn').click(); } });
      }
      state.cases.forEach(c => {
        cmds.push({ cat: 'Case', label: `Inspect ${c.request_id} (${c.result?.verdict || ''})`, run: () => { switchTab('cases'); openCase(c.request_id); } });
      });
      return cmds;
    }

    let filteredCmds = [];
    function openCmdPalette() {
      $('cmdInput').value = '';
      state.cmdIndex = 0;
      renderCmdList();
      $('cmdModal').classList.add('open');
      $('cmdInput').focus();
    }

    function renderCmdList() {
      const q = $('cmdInput').value.trim().toLowerCase();
      filteredCmds = buildCommands().filter(c => !q || c.label.toLowerCase().includes(q) || c.cat.toLowerCase().includes(q));
      state.cmdIndex = Math.min(state.cmdIndex, Math.max(filteredCmds.length - 1, 0));
      $('cmdList').innerHTML = filteredCmds.length
        ? filteredCmds.map((c, i) => `
          <div class="cmd-item ${i === state.cmdIndex ? 'selected' : ''}" onclick="execCmd(${i})">
            <span>${esc(c.label)}</span>
            <span class="cmd-cat">${esc(c.cat)}</span>
          </div>`).join('')
        : '<div class="muted" style="padding:18px;text-align:center;">No matching commands.</div>';
    }

    window.execCmd = function(i) {
      const item = filteredCmds[i];
      $('cmdModal').classList.remove('open');
      if (item) item.run();
    };

    function caseLink(id) {
      return '<button type="button" class="btn btn-sm" data-case="' + esc(id) + '">' + esc(id) + '</button>';
    }

    function reportTable(headings, rows, empty) {
      if (!rows.length) return '<p class="muted">' + esc(empty) + '</p>';
      return '<div class="table-wrap"><table><thead><tr>' +
        headings.map(h => '<th scope="col">' + esc(h) + '</th>').join('') +
        '</tr></thead><tbody>' + rows.map(row => '<tr>' + row.map(cell => '<td>' + cell + '</td>').join('') +
        '</tr>').join('') + '</tbody></table></div>';
    }

    async function loadAnalytics(role) {
      state.analyticsRole = role;
      const isMaker = role === 'maker';
      const panel = $('analyticsReport');
      $('makerMetrics').setAttribute('aria-pressed', String(isMaker));
      $('checkerMetrics').setAttribute('aria-pressed', String(!isMaker));
      panel.textContent = 'Loading your records…';
      try {
        const data = await api('/api/analytics/' + role);
        if (state.analyticsRole !== role) return;
        const metrics = isMaker ? [
          ['Submissions', data.submitted_count, 'submissions'], ['Cases', data.unique_case_count, 'submissions'],
          ['Intake refusals', data.intake_failure_count, 'refusals']
        ] : [
          ['Awaiting your review', data.pending_case_count, 'queue'],
          ['Exceptions', data.exception_case_count, 'exceptions'], ['Findings', data.finding_count, 'findings']
        ];
        const cards = metrics.map(([name, count, target]) =>
          '<a class="kpi" href="#analytics-' + target + '"><div class="kpi-label">' + name +
          '</div><div class="kpi-val">' + esc(count) + '</div></a>').join('');
        const heading = (key, label) => '<h2 id="analytics-' + key + '" tabindex="-1">' + label + '</h2>';
        const queueRows = rows => rows.map(r => [caseLink(r.request_id), verdictBadge(r.verdict),
          esc(r.validation_age_hours), esc(r.approvals_remaining)]);
        const queueHead = ['Request', 'Verdict', 'Age in hours', 'Signatures left'];
        panel.innerHTML = '<div class="grid-kpi">' + cards + '</div>' + (isMaker ?
          heading('submissions', 'Your submissions') + reportTable(['Request', 'Submission', 'Review status', 'Submitted'],
            data.submissions.map(r => [r.status === 'Archived' ? esc(r.request_id) : caseLink(r.request_id), esc(r.submission_id), statusBadge(r.status),
            esc(new Date(r.submitted_at).toLocaleString())]), 'Your submitted cases will appear here.') +
          heading('refusals', 'Intake refusals') + reportTable(['Request', 'Reason', 'When'],
            data.intake_failures.map(r => [esc(r.request_id || 'Unavailable'), esc(r.reason), esc(new Date(r.at).toLocaleString())]),
            'No intake refusals recorded.') :
          heading('queue', 'Cases you can review') + reportTable(queueHead, queueRows(data.queue), 'Your review queue is clear.') +
          heading('exceptions', 'Cases with exceptions') + reportTable(queueHead, queueRows(data.queue.filter(r => r.verdict === 'EXCEPTION')), 'No exceptions in your queue.') +
          heading('findings', 'Findings by reason') + reportTable(['Reason', 'Findings', 'Cases'],
            data.findings_by_reason.map(r => [esc(r.reason), esc(r.finding_count), r.request_ids.map(caseLink).join(' ')]), 'No findings recorded.') +
          heading('fields', 'Affected fields') + reportTable(['Field', 'Findings', 'Cases'],
            data.findings_by_field.map(r => [esc(r.field), esc(r.finding_count), r.request_ids.map(caseLink).join(' ')]), 'No affected fields.'));
      } catch (err) { if (state.analyticsRole === role) panel.textContent = err.message; }
    }

    $('makerMetrics').onclick = () => loadAnalytics('maker');
    $('checkerMetrics').onclick = () => loadAnalytics('checker');
    $('analyticsReport').onclick = event => {
      const button = event.target.closest('[data-case]');
      if (button) { switchTab('cases'); openCase(button.dataset.case); }
    };

    async function reviewCaseAliases(c, button) {
      const box = $('caseAliasResults');
      const path = '/api/cases/' + encodeURIComponent(c.request_id) + '/aliases';
      await withBusy(button, 'Ranking…', async () => {
        try {
          const result = await api(path);
          if (result.run_id !== c.run_id || result.result_hash !== c.result_hash) throw new Error('Case changed. Refresh before reviewing suggestions.');
          box.replaceChildren();
          if (!result.suggestions.length) box.textContent = 'No unmapped audit fields in this run.';
          for (const item of result.suggestions) {
            const block = document.createElement('div');
            block.innerHTML = '<h3>' + esc(item.finding_label) + '</h3><p>' + esc(item.reason) + '</p><p class="muted">' +
              item.audit_sources.map(esc).join(', ') + '</p>' + reportTable(['Candidate', 'Similarity'],
              item.candidates.map(x => [esc(x.field), esc(x.score)]), 'No ranked candidates.');
            if (item.recommended_field) {
              const propose = document.createElement('button');
              propose.className = 'btn btn-primary';
              propose.textContent = 'Propose ' + item.recommended_field;
              propose.onclick = () => withBusy(propose, 'Submitting…', async () => {
                try {
                  const proposal = await api(path, {method: 'POST', body: JSON.stringify({
                    label: item.finding_label, field: item.recommended_field, run_id: result.run_id, result_hash: result.result_hash
                  })});
                  switchTab('rules');
                  await inspectProposal(proposal.proposal_id);
                } catch (err) { showError(err.message); }
              });
              block.append(propose);
            }
            box.append(block);
          }
        } catch (err) { box.textContent = err.message; }
      });
    }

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

    $('themeToggleBtn').addEventListener('click', toggleTheme);
    $('cmdTriggerBtn').addEventListener('click', openCmdPalette);
    $('cmdModal').addEventListener('click', (e) => { if (e.target === $('cmdModal')) $('cmdModal').classList.remove('open'); });
    $('cmdInput').addEventListener('input', () => { state.cmdIndex = 0; renderCmdList(); });
    $('cmdInput').addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); state.cmdIndex = Math.min(state.cmdIndex + 1, Math.max(filteredCmds.length - 1, 0)); renderCmdList(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); state.cmdIndex = Math.max(state.cmdIndex - 1, 0); renderCmdList(); }
      else if (e.key === 'Enter' && filteredCmds[state.cmdIndex]) { e.preventDefault(); execCmd(state.cmdIndex); }
    });

    $('refreshTopBtn').addEventListener('click', () => refreshAll().then(() => toast('Workspace refreshed', 'ok')));

    $('authBtn').addEventListener('click', async () => {
      if (state.app?.actor) {
        await api('/api/auth/logout', { method: 'POST' });
        window.location.reload();
      } else {
        openLogin();
      }
    });

    $('cancelLoginBtn').addEventListener('click', () => $('loginModal').classList.remove('open'));
    $('loginModal').addEventListener('click', (e) => { if (e.target === $('loginModal')) $('loginModal').classList.remove('open'); });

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
    $('verdictFilter').addEventListener('change', () => { state.kpiFilter = null; renderKpisAndCharts(); renderCasesTable(); });
    $('statusFilter').addEventListener('change', () => { state.kpiFilter = null; renderKpisAndCharts(); renderCasesTable(); });
    $('clearFiltersBtn').addEventListener('click', () => { $('searchInput').value = ''; applyKpiFilter('ALL'); });

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openCmdPalette();
      } else if (e.key === 'Escape') {
        if ($('cmdModal').classList.contains('open')) $('cmdModal').classList.remove('open');
        else if ($('loginModal').classList.contains('open')) $('loginModal').classList.remove('open');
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

    $('exportCsvBtn').addEventListener('click', () => { window.location.href = '/api/export.csv'; });

    function updateRuleStats() {
      const val = $('ruleText').value || '';
      const lines = val ? val.split(/\\r?\\n/).length : 0;
      $('ruleStats').textContent = `${lines} lines · ${new Blob([val]).size} B`;
    }
    $('ruleText').addEventListener('input', updateRuleStats);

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
      updateRuleStats();
      toast(`Loaded ${file.name}`, 'ok');
    }

    document.querySelectorAll('.rule-preset').forEach(btn => {
      btn.addEventListener('click', async () => {
        showError('');
        try {
          const res = await api('/api/rules/inbox');
          let text = res.text || '';
          if (btn.dataset.preset === 'dual_checker') {
            text = text.includes('min_checkers:')
              ? text.replace(/min_checkers:\\s*\\d+/, 'min_checkers: 2')
              : text + '\\nmin_checkers: 2\\n';
            toast('Applied preset: min_checkers: 2 — click Submit Proposal to preview in Rule Replay', 'ok');
          } else if (btn.dataset.preset === 'optional_evidence') {
            text = text.replace(/evidence_required:\\s*true/i, 'evidence_required: false');
            toast('Applied preset: relaxed evidence_required — click Submit Proposal to see Rule Replay impact', 'ok');
          }
          $('ruleText').value = text;
          $('ruleFormat').value = 'yaml';
          updateRuleStats();
        } catch (err) { showError(err.message); }
      });
    });

    $('editInboxBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Loading…', async () => {
        try {
          const res = await api('/api/rules/inbox');
          $('ruleText').value = res.text || '';
          $('ruleFormat').value = res.kind || 'yaml';
          updateRuleStats();
          toast('Loaded code/config/ruleset.yaml into editor — edit any rule and click Submit Proposal', 'ok');
          $('ruleText').focus();
        } catch (err) { showError(err.message); }
      });
    });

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
        runAliasRanker();
      });
    });
    $('aliasLabel').addEventListener('input', () => {
      clearTimeout(aliasTimer);
      aliasTimer = setTimeout(() => { if ($('aliasLabel').value.trim().length >= 2) runAliasRanker(); }, 320);
    });
    $('aliasSource').addEventListener('change', () => { if ($('aliasLabel').value.trim()) runAliasRanker(); });
    $('suggestAliasBtn').addEventListener('click', (e) => runAliasRanker(e.currentTarget));

    $('verifyBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Verifying…', async () => {
        try {
          const res = await api('/api/verify');
          const activity = await api('/api/audit');
          $('auditActivity').innerHTML = '<h2>Recent activity</h2>' + reportTable(['When', 'Staff', 'Event'],
            activity.events.map(e => [esc(new Date(e.at).toLocaleString()), esc(e.actor), esc(e.action)]), 'No activity yet.');
          const count = res.entries ?? res.count ?? 'verified';
          const head = res.head || '';
          $('verifyResult').innerHTML = `
            <div class="banner banner-pass" style="margin-bottom:10px;">
              <strong>HMAC Audit Chain Verified</strong>
              ${head ? `<button class="copy-btn" data-value0="${esc(head)}" onclick="copyText(this.dataset.value0,'Chain head copied')">Copy Head</button>` : ''}
            </div>
            <div class="chain-viz">
              <div class="chain-block"><div class="muted" style="font-size:10px;">GENESIS</div><div class="mono"><strong>SEAL #0</strong></div></div>
              <span class="chain-link">━━▶</span>
              <div class="chain-block"><div class="muted" style="font-size:10px;">ENTRIES</div><div class="mono num"><strong>${esc(count)}</strong></div></div>
              <span class="chain-link">━━▶</span>
              <div class="chain-block"><div class="muted" style="font-size:10px;">HEAD SEAL</div><div class="mono"><strong>${esc(head ? head.slice(0, 14) + '…' : 'VALID')}</strong></div></div>
            </div>`;
          toast('Audit chain verified', 'ok');
        } catch (err) {
          $('verifyResult').innerHTML = `<div class="banner banner-exc">${esc(err.message)}</div>`;
        }
      });
    });

    document.querySelectorAll('.token-preset').forEach(btn => {
      btn.addEventListener('click', () => { $('tokenMinutes').value = btn.dataset.min; });
    });

    $('issueTokenBtn').addEventListener('click', async (e) => {
      showError('');
      await withBusy(e.currentTarget, 'Issuing…', async () => {
        try {
          const res = await api('/api/tokens', {
            method: 'POST',
            body: JSON.stringify({ minutes: parseInt($('tokenMinutes').value, 10) || 60 })
          });
          state.sessionTokens.unshift({ token_id: res.token_id, expires: res.expires, revoked: false });
          renderSessionTokens();
          $('issuedTokenBox').innerHTML = `
            <div class="banner banner-pass" style="display:block;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>Token Issued (shown once)</strong>
                <button class="btn btn-sm" data-arg0="${esc(res.token)}" onclick="copyText(this.dataset.arg0,'Token copied')">Copy Token</button>
              </div>
              <div class="mono" style="word-break:break-all;margin:6px 0;">${esc(res.token)}</div>
              <div class="muted mono">ID: ${esc(res.token_id)} · Expires: ${esc(res.expires)}</div>
            </div>`;
          toast('Scoped agent token issued', 'ok');
        } catch (err) { showError(err.message); }
      });
    });

    $('revokeTokenBtn').addEventListener('click', async (e) => {
      const id = $('revokeTokenId').value.trim();
      if (!id) return;
      await revokeById(id, e.currentTarget);
      $('revokeTokenId').value = '';
    });

    refreshAll();
  </script>
</body>
</html>
"""
