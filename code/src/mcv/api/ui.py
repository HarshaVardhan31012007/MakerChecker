"""Self-contained advanced HTML/CSS/JS Maker-Checker Validation Workbench UI."""


def render_workbench_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Maker–Checker Validation Workbench</title>
  <style>
    :root {
      --bg: #f3f6fb;
      --bg-mesh: radial-gradient(at 0% 0%, rgba(59, 130, 246, 0.08) 0px, transparent 48%),
                 radial-gradient(at 100% 0%, rgba(99, 102, 241, 0.07) 0px, transparent 42%);
      --surface: #ffffff;
      --surface-elevated: #ffffff;
      --surface-alt: #f1f5f9;
      --surface-hover: #f8fafc;
      --sidebar-bg: linear-gradient(180deg, #0b1120 0%, #101b33 100%);
      --sidebar-text: #cbd5e1;
      --sidebar-muted: #64748b;
      --sidebar-hover: rgba(255, 255, 255, 0.07);
      --sidebar-active: linear-gradient(135deg, #2563eb 0%, #4f46e5 100%);
      --text: #0f172a;
      --text-secondary: #334155;
      --text-muted: #64748b;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --primary: #2563eb;
      --primary-2: #4f46e5;
      --primary-hover: #1d4ed8;
      --primary-soft: rgba(37, 99, 235, 0.1);
      --pass: #10b981;
      --pass-bg: #ecfdf5;
      --pass-fg: #047857;
      --pass-bd: #a7f3d0;
      --exc: #f43f5e;
      --exc-bg: #fff1f2;
      --exc-fg: #be123c;
      --exc-bd: #fecdd3;
      --warn: #f59e0b;
      --warn-bg: #fffbeb;
      --warn-fg: #b45309;
      --warn-bd: #fde68a;
      --info-bg: #eff6ff;
      --info-fg: #1d4ed8;
      --info-bd: #bfdbfe;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      --radius: 12px;
      --radius-sm: 8px;
      --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
      --shadow: 0 4px 16px -4px rgba(15, 23, 42, 0.07), 0 1px 3px rgba(15, 23, 42, 0.04);
      --shadow-lg: 0 24px 48px -12px rgba(15, 23, 42, 0.25);
    }

    [data-theme="dark"] {
      --bg: #080d18;
      --bg-mesh: radial-gradient(at 0% 0%, rgba(37, 99, 235, 0.14) 0px, transparent 48%),
                 radial-gradient(at 100% 0%, rgba(99, 102, 241, 0.12) 0px, transparent 42%);
      --surface: #111827;
      --surface-elevated: #162033;
      --surface-alt: #1e293b;
      --surface-hover: #1a2438;
      --sidebar-bg: linear-gradient(180deg, #060a12 0%, #0b1222 100%);
      --text: #f1f5f9;
      --text-secondary: #cbd5e1;
      --text-muted: #94a3b8;
      --border: #1f2d42;
      --border-strong: #334155;
      --primary: #3b82f6;
      --primary-hover: #2563eb;
      --primary-soft: rgba(59, 130, 246, 0.16);
      --pass-bg: rgba(16, 185, 129, 0.13);
      --pass-fg: #34d399;
      --pass-bd: rgba(16, 185, 129, 0.32);
      --exc-bg: rgba(244, 63, 94, 0.14);
      --exc-fg: #fb7185;
      --exc-bd: rgba(244, 63, 94, 0.34);
      --warn-bg: rgba(245, 158, 11, 0.14);
      --warn-fg: #fbbf24;
      --warn-bd: rgba(245, 158, 11, 0.32);
      --info-bg: rgba(59, 130, 246, 0.15);
      --info-fg: #60a5fa;
      --info-bd: rgba(59, 130, 246, 0.35);
      --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.3);
      --shadow: 0 6px 20px -4px rgba(0, 0, 0, 0.45);
      --shadow-lg: 0 24px 48px -12px rgba(0, 0, 0, 0.65);
    }

    * { box-sizing: border-box; }
    html, body { height: 100%; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      background-image: var(--bg-mesh);
      background-attachment: fixed;
      color: var(--text);
      line-height: 1.5;
      display: flex;
      min-height: 100vh;
      -webkit-font-smoothing: antialiased;
    }

    .num { font-variant-numeric: tabular-nums; }
    .mono { font-family: var(--mono); font-size: 12px; }
    .muted { color: var(--text-muted); font-size: 12.5px; }
    .hidden { display: none !important; }
    .icon { width: 16px; height: 16px; display: inline-block; vertical-align: -3px; flex-shrink: 0; }
    .icon-sm { width: 14px; height: 14px; vertical-align: -2px; }
    .icon-lg { width: 20px; height: 20px; }

    /* Sidebar */
    .sidebar {
      width: 264px;
      background: var(--sidebar-bg);
      color: #f8fafc;
      display: flex;
      flex-direction: column;
      flex-shrink: 0;
      padding: 20px 14px;
      border-right: 1px solid rgba(255, 255, 255, 0.06);
      position: sticky;
      top: 0;
      height: 100vh;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 11px;
      padding: 4px 10px 20px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      margin-bottom: 18px;
    }
    .brand-logo {
      width: 36px;
      height: 36px;
      border-radius: 10px;
      background: linear-gradient(135deg, #3b82f6 0%, #6366f1 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #fff;
      box-shadow: 0 6px 16px rgba(59, 130, 246, 0.35);
      flex-shrink: 0;
    }
    .brand-title { font-weight: 700; font-size: 15px; letter-spacing: -0.02em; color: #fff; }
    .brand-sub { font-size: 11px; color: #94a3b8; margin-top: 1px; }

    .nav-section {
      font-size: 10.5px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #64748b;
      padding: 0 12px 8px;
    }
    .nav { display: flex; flex-direction: column; gap: 4px; flex: 1; }
    .nav-btn {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      width: 100%;
      padding: 10px 12px;
      border: 0;
      border-radius: 10px;
      background: transparent;
      color: var(--sidebar-text);
      font-size: 13.5px;
      font-weight: 500;
      cursor: pointer;
      text-align: left;
      transition: all 0.16s ease;
    }
    .nav-btn-left { display: flex; align-items: center; gap: 10px; }
    .nav-btn:hover { background: var(--sidebar-hover); color: #ffffff; transform: translateX(2px); }
    .nav-btn.active {
      background: var(--sidebar-active);
      color: #ffffff;
      box-shadow: 0 6px 16px -4px rgba(37, 99, 235, 0.5);
    }
    .nav-count {
      font-size: 11px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.12);
      color: #f8fafc;
      font-variant-numeric: tabular-nums;
    }
    .sidebar-foot {
      border-top: 1px solid rgba(255, 255, 255, 0.08);
      padding-top: 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .mode-pill {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 9px 11px;
      border-radius: 9px;
      background: rgba(255, 255, 255, 0.05);
      border: 1px solid rgba(255, 255, 255, 0.08);
      font-size: 12px;
      color: #cbd5e1;
    }
    .kbd-hint {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 11.5px;
      color: #94a3b8;
      padding: 0 4px;
    }
    kbd {
      font-family: var(--mono);
      font-size: 10.5px;
      padding: 2px 6px;
      border-radius: 5px;
      background: rgba(255, 255, 255, 0.09);
      border: 1px solid rgba(255, 255, 255, 0.14);
      color: #e2e8f0;
    }

    /* Main Layout */
    .main {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
    }
    .topbar {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 12px 26px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      position: sticky;
      top: 0;
      z-index: 25;
      backdrop-filter: blur(10px);
    }
    .topbar-left, .topbar-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .cmd-trigger {
      display: inline-flex;
      align-items: center;
      gap: 10px;
      padding: 6px 12px;
      border-radius: 9px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-muted);
      font-size: 12.5px;
      cursor: pointer;
      transition: all 0.15s;
      min-width: 210px;
      justify-content: space-between;
    }
    .cmd-trigger:hover { border-color: var(--primary); color: var(--text); background: var(--surface); }
    .cmd-trigger kbd { background: var(--surface); border-color: var(--border-strong); color: var(--text-muted); }

    .status-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      display: inline-block;
      background: currentColor;
      box-shadow: 0 0 0 3px currentColor;
      opacity: 0.85;
      animation: pulseDot 2.2s infinite;
    }
    @keyframes pulseDot {
      0%, 100% { box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.45); }
      50% { box-shadow: 0 0 0 5px rgba(16, 185, 129, 0); }
    }

    .content {
      padding: 24px 26px 44px;
      max-width: 1380px;
      width: 100%;
      margin: 0 auto;
    }

    /* Cards & Grids */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      padding: 20px 22px;
      margin-bottom: 18px;
      animation: riseIn 0.22s ease-out;
    }
    @keyframes riseIn {
      from { opacity: 0; transform: translateY(6px); }
      to { opacity: 1; transform: translateY(0); }
    }
    .card-title {
      font-size: 15px;
      font-weight: 700;
      letter-spacing: -0.01em;
      margin: 0 0 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      flex-wrap: wrap;
    }
    .card-title-left { display: flex; align-items: center; gap: 8px; }
    .split { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
    .dash-top { display: grid; grid-template-columns: 1.75fr 1fr; gap: 18px; margin-bottom: 18px; }

    /* KPI Grid */
    .grid-kpi {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
    }
    .kpi {
      position: relative;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 15px 17px;
      box-shadow: var(--shadow-sm);
      cursor: pointer;
      transition: transform 0.15s ease, border-color 0.15s ease, box-shadow 0.15s ease;
      text-align: left;
      overflow: hidden;
    }
    .kpi::before {
      content: "";
      position: absolute;
      left: 0;
      top: 0;
      bottom: 0;
      width: 4px;
      background: var(--kpi-accent, var(--primary));
      opacity: 0.75;
    }
    .kpi:hover { transform: translateY(-2px); border-color: var(--primary); box-shadow: var(--shadow); }
    .kpi.active { border-color: var(--primary); box-shadow: 0 0 0 3px var(--primary-soft); }
    .kpi-top { display: flex; align-items: center; justify-content: space-between; }
    .kpi-label { font-size: 11px; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.06em; font-weight: 700; }
    .kpi-val { font-size: 28px; font-weight: 800; letter-spacing: -0.03em; margin-top: 6px; color: var(--text); }
    .kpi-sub { font-size: 11.5px; color: var(--text-muted); margin-top: 2px; }

    /* Analytics Donut Card */
    .analytics-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      padding: 18px 20px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .donut-wrap {
      display: flex;
      align-items: center;
      gap: 20px;
      margin: 6px 0 12px;
    }
    .donut-svg { width: 116px; height: 116px; flex-shrink: 0; }
    .donut-seg { cursor: pointer; transition: opacity 0.15s, stroke-width 0.15s; }
    .donut-seg:hover { opacity: 0.85; stroke-width: 15; }
    .legend { display: flex; flex-direction: column; gap: 7px; flex: 1; }
    .legend-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 12.5px;
      padding: 4px 8px;
      border-radius: 7px;
      cursor: pointer;
      transition: background 0.12s;
    }
    .legend-item:hover { background: var(--surface-alt); }
    .legend-dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; margin-right: 7px; }
    .health-bar {
      height: 8px;
      border-radius: 999px;
      background: var(--surface-alt);
      overflow: hidden;
      display: flex;
      gap: 2px;
    }

    /* Badges */
    .badge {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 11.5px;
      font-weight: 700;
      border: 1px solid transparent;
      white-space: nowrap;
      letter-spacing: 0.01em;
    }
    .badge-pass { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }
    .badge-exc { background: var(--exc-bg); color: var(--exc-fg); border-color: var(--exc-bd); }
    .badge-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }
    .badge-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); }
    .badge-neutral { background: var(--surface-alt); color: var(--text-secondary); border-color: var(--border); }

    /* Buttons */
    .btn {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 7px;
      padding: 8px 14px;
      border-radius: 9px;
      font-size: 13px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .btn:hover:not(:disabled) { background: var(--surface-alt); border-color: var(--border-strong); }
    .btn:active:not(:disabled) { transform: scale(0.97); }
    .btn:disabled { opacity: 0.48; cursor: not-allowed; }
    .btn-primary {
      background: linear-gradient(135deg, var(--primary) 0%, var(--primary-2) 100%);
      color: #fff;
      border-color: transparent;
      box-shadow: 0 4px 12px -2px rgba(37, 99, 235, 0.35);
    }
    .btn-primary:hover:not(:disabled) { filter: brightness(1.06); box-shadow: 0 6px 16px -2px rgba(37, 99, 235, 0.45); }
    .btn-success {
      background: linear-gradient(135deg, #059669 0%, #10b981 100%);
      color: #fff;
      border-color: transparent;
      box-shadow: 0 4px 12px -2px rgba(16, 185, 129, 0.35);
    }
    .btn-success:hover:not(:disabled) { filter: brightness(1.06); }
    .btn-danger {
      background: linear-gradient(135deg, #e11d48 0%, #f43f5e 100%);
      color: #fff;
      border-color: transparent;
      box-shadow: 0 4px 12px -2px rgba(244, 63, 94, 0.35);
    }
    .btn-danger:hover:not(:disabled) { filter: brightness(1.06); }
    .btn-ghost { background: transparent; border-color: transparent; }
    .btn-ghost:hover:not(:disabled) { background: var(--surface-alt); }
    .btn-sm { padding: 5px 11px; font-size: 12px; border-radius: 8px; }
    .btn-icon { padding: 7px 9px; }
    .btn-pill { border-radius: 999px; }
    .btn-pill.active { background: var(--primary); color: #fff; border-color: var(--primary); }

    /* Inputs */
    .input, .select, .textarea {
      width: 100%;
      padding: 9px 12px;
      border: 1px solid var(--border);
      border-radius: 9px;
      font-size: 13px;
      font-family: inherit;
      background: var(--surface);
      color: var(--text);
      transition: border-color 0.15s, box-shadow 0.15s;
    }
    .textarea { font-family: var(--mono); font-size: 12.5px; min-height: 148px; resize: vertical; line-height: 1.55; }
    .input:focus, .select:focus, .textarea:focus {
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 3px var(--primary-soft);
    }

    .toolbar { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
    .search-box { position: relative; flex: 1; min-width: 220px; max-width: 340px; }
    .search-box .icon { position: absolute; left: 11px; top: 50%; transform: translateY(-50%); color: var(--text-muted); pointer-events: none; }
    .search-box .input { padding-left: 34px; }
    .toolbar .select { max-width: 175px; }

    /* Tables */
    .table-wrap { overflow-x: auto; border: 1px solid var(--border); border-radius: 10px; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 11px 14px; border-bottom: 1px solid var(--border); vertical-align: middle; }
    tbody tr:last-child td { border-bottom: 0; }
    th {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-muted);
      font-weight: 700;
      background: var(--surface-alt);
      white-space: nowrap;
    }
    th.sortable { cursor: pointer; user-select: none; }
    th.sortable:hover { color: var(--text); }
    tr.row-click { cursor: pointer; transition: background 0.12s ease; }
    tr.row-click:hover td { background: var(--surface-hover); }

    .mini-bar {
      width: 86px;
      height: 6px;
      border-radius: 999px;
      background: var(--surface-alt);
      overflow: hidden;
      display: flex;
      margin-top: 5px;
    }
    .approval-dots { display: inline-flex; align-items: center; gap: 4px; margin-right: 6px; }
    .adot { width: 8px; height: 8px; border-radius: 50%; background: var(--border-strong); display: inline-block; }
    .adot.filled { background: var(--pass); box-shadow: 0 0 0 2px var(--pass-bg); }

    /* Banners */
    .banner {
      padding: 13px 16px;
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
    .banner-warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }
    .banner-info { background: var(--info-bg); color: var(--info-fg); border-color: var(--info-bd); }
    .banner-exc { background: var(--exc-bg); color: var(--exc-fg); border-color: var(--exc-bd); }
    .banner-pass { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }

    /* Pipeline & Diff Chips */
    .pipeline { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; }
    .chip {
      display: inline-flex;
      align-items: center;
      padding: 2px 8px;
      border-radius: 6px;
      background: var(--surface-alt);
      border: 1px solid var(--border);
      font-size: 11px;
      font-family: var(--mono);
      color: var(--text-secondary);
    }
    .pipe-arrow { color: var(--text-muted); font-size: 11px; }
    .diff-val {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 6px;
      font-family: var(--mono);
      font-size: 12px;
      font-weight: 600;
    }
    .diff-match { background: var(--pass-bg); color: var(--pass-fg); }
    .diff-mismatch { background: var(--exc-bg); color: var(--exc-fg); }

    /* Quick Chips & Dropzone */
    .demo-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
    .demo-chip {
      padding: 5px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-secondary);
      font-size: 12px;
      font-weight: 500;
      cursor: pointer;
      transition: all 0.14s;
    }
    .demo-chip:hover { border-color: var(--primary); color: var(--primary); background: var(--info-bg); transform: translateY(-1px); }

    .dropzone {
      border: 1.5px dashed var(--border-strong);
      border-radius: 10px;
      padding: 14px;
      text-align: center;
      font-size: 12.5px;
      color: var(--text-muted);
      margin-bottom: 12px;
      cursor: pointer;
      background: var(--surface-alt);
      transition: all 0.15s;
    }
    .dropzone:hover, .dropzone.dragover {
      border-color: var(--primary);
      background: var(--info-bg);
      color: var(--primary);
    }

    /* Readiness Checklist */
    .checklist { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 12px; }
    .check-item {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 11.5px;
      font-weight: 600;
      padding: 3px 9px;
      border-radius: 999px;
      background: var(--surface-alt);
      color: var(--text-muted);
      border: 1px solid var(--border);
    }
    .check-item.ok { background: var(--pass-bg); color: var(--pass-fg); border-color: var(--pass-bd); }
    .check-item.warn { background: var(--warn-bg); color: var(--warn-fg); border-color: var(--warn-bd); }

    /* Chain Visualizer */
    .chain-viz {
      display: flex;
      align-items: center;
      gap: 8px;
      overflow-x: auto;
      padding: 12px 4px;
    }
    .chain-block {
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid var(--pass-bd);
      background: var(--pass-bg);
      color: var(--pass-fg);
      min-width: 128px;
      flex-shrink: 0;
    }
    .chain-link { color: var(--pass); font-weight: 700; font-size: 16px; }

    /* Progress Bars */
    .bar-track { height: 9px; background: var(--surface-alt); border-radius: 999px; overflow: hidden; margin-top: 6px; }
    .bar-fill {
      height: 100%;
      background: linear-gradient(90deg, var(--primary) 0%, var(--primary-2) 100%);
      border-radius: 999px;
      transition: width 0.4s cubic-bezier(0.22, 1, 0.36, 1);
    }

    .copy-btn {
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--text-muted);
      border-radius: 6px;
      padding: 2px 7px;
      font-size: 11px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.12s;
    }
    .copy-btn:hover { color: var(--primary); border-color: var(--primary); background: var(--info-bg); }

    /* Modals & Command Palette */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(8, 13, 24, 0.6);
      backdrop-filter: blur(4px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 16px;
      z-index: 60;
    }
    .modal-backdrop.open { display: flex; animation: fadeBg 0.14s ease-out; }
    @keyframes fadeBg { from { opacity: 0; } to { opacity: 1; } }
    .modal {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      max-width: 460px;
      width: 100%;
      padding: 24px 26px;
      box-shadow: var(--shadow-lg);
      animation: riseIn 0.18s ease-out;
    }
    .modal h2 { margin: 0 0 6px; font-size: 18px; letter-spacing: -0.02em; }
    .form-group { margin-bottom: 13px; }
    .form-group label { display: block; font-size: 12px; font-weight: 600; margin-bottom: 5px; color: var(--text-secondary); }

    .cmd-modal { max-width: 560px; padding: 0; overflow: hidden; align-self: flex-start; margin-top: 9vh; }
    .cmd-input-wrap {
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 14px 18px;
      border-bottom: 1px solid var(--border);
    }
    .cmd-input {
      border: 0;
      background: transparent;
      color: var(--text);
      font-size: 15px;
      width: 100%;
      outline: none;
    }
    .cmd-list { max-height: 340px; overflow-y: auto; padding: 8px; }
    .cmd-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 10px 12px;
      border-radius: 9px;
      cursor: pointer;
      font-size: 13.5px;
      color: var(--text);
      transition: background 0.1s;
    }
    .cmd-item:hover, .cmd-item.selected { background: var(--primary-soft); color: var(--primary); }
    .cmd-cat { font-size: 11px; color: var(--text-muted); font-weight: 600; text-transform: uppercase; }

    /* Toast Stack */
    .toast-stack {
      position: fixed;
      bottom: 22px;
      right: 22px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      z-index: 80;
      max-width: 400px;
    }
    .toast-item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 16px;
      border-radius: 10px;
      background: #0f172a;
      color: #f8fafc;
      font-size: 13px;
      font-weight: 500;
      box-shadow: var(--shadow-lg);
      border: 1px solid rgba(255, 255, 255, 0.1);
      animation: riseIn 0.18s ease-out;
    }
    .toast-item.toast-ok { background: #065f46; border-color: #10b981; }
    .toast-item.toast-err { background: #9f1239; border-color: #fb7185; }
    .toast-close { background: transparent; border: 0; color: inherit; opacity: 0.7; cursor: pointer; font-size: 16px; line-height: 1; }
    .toast-close:hover { opacity: 1; }

    @media (max-width: 1080px) {
      .dash-top { grid-template-columns: 1fr; }
      .grid-kpi { grid-template-columns: repeat(3, 1fr); }
    }
    @media (max-width: 860px) {
      body { flex-direction: column; }
      .sidebar {
        width: 100%;
        height: auto;
        position: static;
        flex-direction: row;
        align-items: center;
        justify-content: space-between;
        padding: 12px 14px;
        gap: 10px;
        overflow-x: auto;
      }
      .brand { border-bottom: 0; margin-bottom: 0; padding: 0; }
      .nav-section, .sidebar-foot { display: none; }
      .nav { flex-direction: row; flex: 0; }
      .split { grid-template-columns: 1fr; }
      .grid-kpi { grid-template-columns: repeat(2, 1fr); }
      .cmd-trigger { min-width: auto; }
    }
    h1 {font-family: Georgia, serif; font-weight: 500; font-size: clamp(30px, 4vw, 44px); letter-spacing: -.035em; margin: 6px 0 18px;}
    h2 {font-size: 18px;}
    :focus-visible {outline: 3px solid #16857d; outline-offset: 3px;}
    .card, .split > *, .toolbar > * {min-width: 0;}
    .card .mono {overflow-wrap: anywhere;}
    button[aria-pressed=true] {background: var(--primary); color: white;}
    @media (max-width:860px) {
      .sidebar {display:block;} .nav {display:flex;overflow-x:auto;gap:4px;margin-top:8px;}
      .nav-btn {width:auto;flex:none;white-space:nowrap;} .brand-sub {display:none;}
      .content {padding:14px;} .topbar {position:static;padding:10px 14px;}
      .grid-kpi {grid-template-columns:repeat(2,minmax(0,1fr));}
      .card {padding:14px;} .split {grid-template-columns:minmax(0,1fr);}
      .banner {flex-wrap:wrap;} .toolbar {flex-wrap:wrap;}
    }
    @media (prefers-reduced-motion: reduce) {*,*::before,*::after {animation:none!important;transition:none!important;}}
    .skip-link {
      position: absolute;
      left: -9999px;
      top: 8px;
      z-index: 100;
      padding: 8px 14px;
      border-radius: 8px;
      background: var(--primary);
      color: #fff;
      font-weight: 700;
      text-decoration: none;
    }
    .skip-link:focus { left: 12px; }
    @media print {
      .sidebar, .topbar, .no-print, .modal-backdrop, .toast-stack { display: none !important; }
      body { background: #fff !important; color: #000 !important; display: block !important; }
      .content { padding: 0 !important; max-width: 100% !important; }
      .card { box-shadow: none !important; border: 1px solid #cbd5e1 !important; break-inside: avoid; }
    }
  </style>
</head>
<body>
  <a href="#mainWorkspace" class="skip-link">Skip to main workspace</a>
  <aside class="sidebar">
    <div class="brand">
      <div class="brand-logo" aria-hidden="true">
        <svg class="icon-lg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>
      </div>
      <div>
        <div class="brand-title">Maker–Checker</div>
        <div class="brand-sub">Validation Workbench</div>
      </div>
    </div>

    <div class="nav-section">Workspace</div>
    <nav class="nav" aria-label="Primary">
      <button class="nav-btn active" data-tab="cases">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/></svg>
          <span>Cases &amp; Queue</span>
        </span>
        <span id="navCasesCount" class="nav-count">0</span>
      </button>
      <button class="nav-btn hidden" id="analyticsNav" data-tab="analytics">My analytics</button>
      <button class="nav-btn" data-tab="rules">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          <span>Ruleset Lifecycle</span>
        </span>
        <span id="navRulesCount" class="nav-count hidden"></span>
      </button>
      <button class="nav-btn" data-tab="aliases">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.9 5.8a2 2 0 0 1-1.3 1.3L3 12l5.8 1.9a2 2 0 0 1 1.3 1.3L12 21l1.9-5.8a2 2 0 0 1 1.3-1.3L21 12l-5.8-1.9a2 2 0 0 1-1.3-1.3L12 3z"/></svg>
          <span>Alias Intelligence</span>
        </span>
      </button>
      <button class="nav-btn" data-tab="admin">
        <span class="nav-btn-left">
          <svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
          <span>Audit &amp; Admin</span>
        </span>
      </button>
    </nav>

    <div class="sidebar-foot">
      <div class="mode-pill" id="sidebarFoot">Connecting…</div>
      <div class="mode-pill" style="border-color:rgba(245,158,11,0.35);color:#fbbf24;font-size:11px;">SIMULATED DATA &amp; ACCOUNTS</div>
      <div class="kbd-hint"><span>Command Palette</span><kbd>Ctrl K</kbd></div>
      <div class="kbd-hint"><span>Quick Search</span><kbd>/</kbd></div>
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
        <button id="cmdTriggerBtn" class="cmd-trigger" type="button" title="Open Command Palette (Ctrl+K)">
          <span style="display:flex;align-items:center;gap:7px;">
            <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <span>Jump or run command…</span>
          </span>
          <kbd>Ctrl K</kbd>
        </button>
        <button id="themeToggleBtn" class="btn btn-sm btn-icon" type="button" title="Toggle Dark/Light Theme" aria-label="Toggle theme">
          <svg id="themeIcon" class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
        </button>
        <button id="refreshTopBtn" class="btn btn-sm" type="button" title="Refresh workspace">
          <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>
          <span>Refresh</span>
        </button>
        <span id="actorBadge" class="badge badge-neutral">Not signed in</span>
        <button id="authBtn" class="btn btn-primary btn-sm" type="button">Sign In</button>
      </div>
    </header>

    <main id="mainWorkspace" class="content" role="main">
      <div id="globalBanner"></div>
      <div role="alert" id="errorBanner" class="banner banner-exc hidden"></div>

      <!-- TAB: CASES -->
      <section id="tab-cases">
        <div id="caseListView">
          <h1>Case workbench</h1>
          <div class="dash-top">
            <div class="grid-kpi" id="kpiGrid"></div>
            <div class="analytics-card" id="analyticsCard">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span style="font-size:13.5px;font-weight:700;">Verdict Distribution</span>
                <span class="muted" id="matchRateLabel">—</span>
              </div>
              <div class="donut-wrap" id="donutWrap"></div>
              <div>
                <div style="display:flex;justify-content:space-between;font-size:11.5px;margin-bottom:5px;">
                  <span class="muted">Field Match Accuracy</span>
                  <strong class="num" id="fieldAccPct">—</strong>
                </div>
                <div class="health-bar" id="fieldHealthBar"></div>
              </div>
            </div>
          </div>

          <div id="roleAnalyticsPanel" class="hidden"></div>

          <div class="card">
            <div class="card-title">
              <div class="card-title-left">
                <span>Validation Queue</span>
                <span class="badge badge-neutral num" id="visibleCountBadge">0 shown</span>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button id="runAllBtn" class="btn btn-primary btn-sm hidden" type="button">
                  <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><polygon points="5 3 19 12 5 21 5 3"/></svg>
                  <span>Run All Validations</span>
                </button>
                <a id="exportResults" class="btn btn-sm hidden" href="/api/results.json" download>Results JSON</a>
                <button id="exportCsvBtn" class="btn btn-sm hidden" type="button">
                  <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
                  <span>Export CSV</span>
                </button>
              </div>
            </div>
            <div class="toolbar">
              <div class="search-box">
                <svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
                <input aria-label="Search cases" id="searchInput" class="input" type="search" placeholder="Filter request ID or masked customer… (/)" />
              </div>
              <select aria-label="Filter by verdict" id="verdictFilter" class="select">
                <option value="ALL">All Verdicts</option>
                <option value="PASS">PASS</option>
                <option value="EXCEPTION">EXCEPTION</option>
                <option value="INCOMPLETE">INCOMPLETE</option>
              </select>
              <select id="statusFilter" aria-label="Filter by status" class="select">
                <option value="ALL">All Statuses</option>
                <option value="Pending">Pending</option>
                <option value="Approved">Approved</option>
                <option value="Investigate">Investigate</option>
                <option value="Validation incomplete">Validation incomplete</option>
              </select>
              <button id="clearFiltersBtn" class="btn btn-sm hidden" type="button">Clear Filters</button>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th class="sortable" data-sort="request_id">Request ID ↕</th>
                    <th>Customer</th>
                    <th>Scenario</th>
                    <th class="sortable" data-sort="verdict">Verdict ↕</th>
                    <th>Field Health (Match / Req / Exc)</th>
                    <th>Docs</th>
                    <th>Checker Progress</th>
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

      <section id="tab-analytics" class="hidden">
        <h1>My analytics</h1>
        <div class="toolbar" aria-label="Analytics views">
          <button class="btn" id="makerMetrics">Maker submissions</button>
          <button class="btn" id="checkerMetrics">Checker queue</button>
        </div>
        <div class="card" id="analyticsReport" aria-live="polite"></div>
      </section>
      <!-- TAB: RULES -->
      <section id="tab-rules" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">
              <span id="proposeCardTitle">Propose Ruleset Change</span>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <button id="editInboxBtn" class="btn btn-sm" type="button" title="Load code/config/ruleset.yaml into the editor below to tweak rules">Edit ruleset.yaml</button>
                <button id="proposeInboxBtn" class="btn btn-sm" type="button">Submit Inbox Directly</button>
              </div>
            </div>
            <p class="muted" style="margin-top:0;">
              Stricter human proposals auto-publish when safe; looser or baseline proposals require independent Admin approval (baseline requires 2 Admins).
            </p>
            <div id="ruleDropzone" class="dropzone">
              <strong>Drop a <code>.yaml</code>, <code>.yml</code>, or <code>.json</code> ruleset file here</strong>, or click to browse
              <input id="ruleFileInput" type="file" accept=".yaml,.yml,.json" class="hidden" />
            </div>
            <div class="form-group">
              <label>One-Click Configurability Demo Presets</label>
              <div class="demo-chips" style="margin-top:4px;">
                <button type="button" class="demo-chip rule-preset" data-preset="dual_checker">Require 2 Checkers (min_checkers: 2)</button>
                <button type="button" class="demo-chip rule-preset" data-preset="optional_evidence">Relax Evidence Rule (What-If Demo)</button>
              </div>
            </div>
            <div class="form-group" style="display:flex;justify-content:space-between;align-items:center;gap:12px;">
              <div style="flex:1;">
                <label for="ruleFormat">Format</label>
                <select id="ruleFormat" class="select">
                  <option value="yaml">YAML</option>
                  <option value="json">JSON</option>
                </select>
              </div>
              <div class="muted mono" id="ruleStats" style="padding-top:18px;">0 lines · 0 B</div>
            </div>
            <div class="form-group">
              <label for="ruleText">Ruleset Definition</label>
              <textarea id="ruleText" class="textarea" placeholder="Paste YAML or JSON ruleset here…"></textarea>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="submitRuleBtn" class="btn btn-primary" type="button">Submit Proposal</button>
              <button id="revertRuleBtn" class="btn btn-danger hidden" type="button">Revert to Previous Human-Approved</button>
            </div>
          </div>


          <div class="card">
            <div class="card-title">
              <span>Proposals Queue</span>
              <button id="refreshProposalsBtn" class="btn btn-sm" type="button">Refresh</button>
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
        <div id="ruleDraftsCard" class="card"></div>
        <div id="proposalDetailCard" class="card hidden"></div>
      </section>

      <!-- TAB: ALIASES -->
      <section id="tab-aliases" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">Alias Similarity Intelligence</div>
            <p class="muted" style="margin-top:0;">
              Offline character n-gram TF-IDF ranker over configured field dictionaries. Type any unmapped label for instant candidate scoring; abstains on weak or ambiguous matches.
            </p>
            <div class="form-group">
              <label for="aliasLabel">Unmapped Source Label</label>
              <input id="aliasLabel" class="input" placeholder="Start typing e.g. Settlement Rtg or Settlement Method…" />
              <div class="demo-chips">
                <button type="button" class="demo-chip alias-try" data-label="Settlement Rtg">Settlement Rtg</button>
                <button type="button" class="demo-chip alias-try" data-label="Settlement Method">Settlement Method</button>
                <button type="button" class="demo-chip alias-try" data-label="ACH Hold Flag">ACH Hold Flag</button>
                <button type="button" class="demo-chip alias-try" data-label="Delivery Pref">Delivery Pref</button>
              </div>
            </div>
            <div class="form-group">
              <label for="aliasSource">Source Scope (optional for global, required for source-aware rulesets)</label>
              <select id="aliasSource" class="select">
                <option value="">(None / Global)</option>
                <option value="request">request</option>
                <option value="change_log">change_log</option>
                <option value="request_header">request_header</option>
                <option value="evidence">evidence</option>
              </select>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
              <button id="suggestAliasBtn" class="btn btn-primary" type="button">Rank Candidates</button>
              <span class="muted" style="font-size:11.5px;">Live ranking updates automatically as you type</span>
            </div>
          </div>

          <div class="card" id="aliasResultCard">
            <div class="card-title">Ranked Candidates</div>
            <p class="muted">Click any sample chip or type a label on the left to inspect cosine similarity scores and shared terms.</p>
          </div>
        </div>
      </section>

      <!-- TAB: ADMIN -->
      <section id="tab-admin" class="hidden">
        <div class="split">
          <div class="card">
            <div class="card-title">
              <span>Tamper-Evident Audit Chain</span>
              <button id="verifyBtn" class="btn btn-primary btn-sm" type="button">Verify Ledger</button>
            </div>
            <p class="muted" style="margin-top:0;">Validates every HMAC-SHA256 seal across the append-only SQLite audit ledger.</p>
            <div id="verifyResult" class="muted">Click <strong>Verify Ledger</strong> while signed in to verify cryptographic integrity.</div>
            <div id="auditActivity"></div>
          </div>

          <div class="card">
            <div class="card-title">Scoped Agent Tokens (Admin Only)</div>
            <p class="muted" style="margin-top:0;">Agent tokens allow preview runs and rule proposals, never case approvals or rule publication.</p>
            <div class="form-group">
              <label for="tokenMinutes">Validity Duration (1–1440 minutes)</label>
              <input id="tokenMinutes" class="input num" type="number" min="1" max="1440" value="60" />
              <div class="demo-chips">
                <button type="button" class="demo-chip token-preset" data-min="15">15 min</button>
                <button type="button" class="demo-chip token-preset" data-min="60">1 hour</button>
                <button type="button" class="demo-chip token-preset" data-min="240">4 hours</button>
                <button type="button" class="demo-chip token-preset" data-min="1440">24 hours</button>
              </div>
            </div>
            <button id="issueTokenBtn" class="btn btn-primary btn-sm" type="button">Issue Agent Token</button>
            <div id="issuedTokenBox" style="margin-top:12px;"></div>
            <div id="sessionTokensList" style="margin-top:12px;"></div>
            <hr style="border:0;border-top:1px solid var(--border);margin:16px 0;" />
            <div class="form-group" style="margin-bottom:0;">
              <label for="revokeTokenId">Revoke Any Token ID</label>
              <div style="display:flex;gap:8px;">
                <input id="revokeTokenId" class="input mono" placeholder="Enter token_id…" />
                <button id="revokeTokenBtn" class="btn btn-danger btn-sm" type="button">Revoke</button>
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
      <h2 id="loginTitle">Sign In to Workbench <span class="badge badge-warn" style="vertical-align:2px;margin-left:6px;">SIMULATED</span></h2>
      <p class="muted" style="margin-top:0;">Authenticated sessions use Core's SIMULATED demo accounts (<code>users.yaml</code>) and salted scrypt verification.</p>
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
        <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:16px;">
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
        <input id="cmdInput" class="cmd-input" placeholder="Type a command, tab, or request ID…" autocomplete="off" />
        <kbd style="background:var(--surface-alt);color:var(--text-muted);border-color:var(--border);">Esc</kbd>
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
        ['ALL', 'Total Cases', total, 'All queued requests', '#3b82f6'],
        ['PASS', 'PASS', pass, total ? Math.round((pass / total) * 100) + '% clean' : '0%', '#10b981'],
        ['EXCEPTION', 'EXCEPTION', exc, 'Needs attention', '#f43f5e'],
        ['INCOMPLETE', 'INCOMPLETE', inc, 'Data/input gaps', '#f59e0b'],
        ['Pending', 'Pending Review', pending, 'Awaiting Checker', '#6366f1'],
        ['Approved', 'Approved', approved, 'Signed & sealed', '#059669']
      ];
      $('kpiGrid').innerHTML = cards.map(([k, l, v, sub, col]) =>
        `<button type="button" class="kpi ${state.kpiFilter === k ? 'active' : ''}" style="--kpi-accent:${col};" onclick="applyKpiFilter('${k}')">
          <div class="kpi-top"><span class="kpi-label">${l}</span></div>
          <div class="kpi-val num">${v}</div>
          <div class="kpi-sub">${sub}</div>
        </button>`
      ).join('');

      // SVG Donut Chart
      const r = 42, circ = 2 * Math.PI * r;
      const segs = [
        { key: 'PASS', label: 'PASS', val: pass, color: '#10b981' },
        { key: 'EXCEPTION', label: 'EXCEPTION', val: exc, color: '#f43f5e' },
        { key: 'INCOMPLETE', label: 'INCOMPLETE', val: inc, color: '#f59e0b' }
      ];
      let offset = 0;
      const circles = total ? segs.filter(s => s.val > 0).map(s => {
        const len = (s.val / total) * circ;
        const el = `<circle class="donut-seg" cx="58" cy="58" r="${r}" fill="none" stroke="${s.color}" stroke-width="12" stroke-dasharray="${len} ${circ - len}" stroke-dashoffset="${-offset}" transform="rotate(-90 58 58)" onclick="applyKpiFilter('${s.key}')"><title>${s.label}: ${s.val}</title></circle>`;
        offset += len;
        return el;
      }).join('') : `<circle cx="58" cy="58" r="${r}" fill="none" stroke="var(--border)" stroke-width="12" />`;

      const passPct = total ? Math.round((pass / total) * 100) : 0;
      $('matchRateLabel').textContent = `${passPct}% pass rate`;
      $('donutWrap').innerHTML = `
        <svg class="donut-svg" viewBox="0 0 116 116">
          <circle cx="58" cy="58" r="${r}" fill="none" stroke="var(--surface-alt)" stroke-width="12" />
          ${circles}
          <text x="58" y="55" text-anchor="middle" fill="var(--text)" font-size="20" font-weight="800" class="num">${total}</text>
          <text x="58" y="70" text-anchor="middle" fill="var(--text-muted)" font-size="10" font-weight="600">CASES</text>
        </svg>
        <div class="legend">
          ${segs.map(s => `
            <div class="legend-item" onclick="applyKpiFilter('${s.key}')">
              <span><span class="legend-dot" style="background:${s.color};"></span>${s.label}</span>
              <strong class="num">${s.val}</strong>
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
        <div style="width:${(fMatched / fTotal) * 100}%;background:#10b981;" title="Matched: ${fMatched}"></div>
        <div style="width:${(fExc / fTotal) * 100}%;background:#f43f5e;" title="Exceptions: ${fExc}"></div>
        <div style="width:${(fUnreq / fTotal) * 100}%;background:#f59e0b;" title="Unrequested: ${fUnreq}"></div>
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
          <div class="grid-kpi" style="grid-template-columns:repeat(auto-fit,minmax(120px,1fr));margin-top:16px;">
            <div class="kpi" style="cursor:default;--kpi-accent:#3b82f6;"><div class="kpi-label">Requested</div><div class="kpi-val num">${s.requested ?? 0}</div></div>
            <div class="kpi" style="cursor:default;--kpi-accent:#10b981;"><div class="kpi-label">Matched</div><div class="kpi-val num">${s.matched ?? 0}</div></div>
            <div class="kpi" style="cursor:default;--kpi-accent:#f43f5e;"><div class="kpi-label">Exceptions</div><div class="kpi-val num">${s.exceptions ?? 0}</div></div>
            <div class="kpi" style="cursor:default;--kpi-accent:#f59e0b;"><div class="kpi-label">Unrequested</div><div class="kpi-val num">${s.unrequested ?? 0}</div></div>
            <div class="kpi" style="cursor:default;--kpi-accent:#6366f1;"><div class="kpi-label">Documents</div><div class="kpi-val num">${s.documents ?? 0}</div></div>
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
