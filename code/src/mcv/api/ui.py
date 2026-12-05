"""Server-rendered entry points for authenticated role workspaces."""

from html import escape

PAGES = {
    "maker": {"intake": "Submit a batch", "rules": "Approved rules", "aliases": "Alias dictionary",
              "analytics": "My analytics", "audit": "Audit log"},
    "checker": {"review": "Review a batch", "replay": "Suggestions & replay", "analytics": "Review analytics",
                "audit": "Audit log"},
    "admin": {"approvals": "Approval inbox", "ruleset": "Rules", "audit": "Audit log"},
}
DESCRIPTIONS = {"maker": "Submit the customer requests and the changes you made.",
                "checker": "Review differences and decide which cases need follow-up.",
                "admin": "Decide which rules the system should use for future batches."}
INTRO = {"intake": "Send the two CSVs together. Matching cases are approved automatically. A Checker reviews the exceptions.",
         "rules": "The Checker service applies these rules when you submit both CSVs.",
         "aliases": "Find the name the Checker uses for each label in your files.",
         "review": "Open a case to compare what the customer requested with what was recorded. Matching cases already have an automatic approval.",
         "replay": "See which rule changes were tested on your batches and which went to Admin.",
         "approvals": "Choose a request to see what would change before you approve or reject it.",
         "ruleset": "Edit each rule, or import a JSON or YAML rule set. Rule Replay shows the impact, and an independent Admin signs before it goes live.",
         "audit": "See who took each action and when. Verify the audit chain to check the recorded history."}
ICONS = {
    "maker": "M4 17v3h16v-3 M12 15V4 M7 9l5-5 5 5",
    "checker": "M10 4a6 6 0 1 0 .01 0 M15 15l5 5 M7.5 10l1.8 1.8 3.5-3.6",
    "admin": "M12 3l8 3v5c0 5-4 8-8 10-4-2-8-5-8-10V6z M8.5 11.5l2.5 2.5 4.5-5",
    "rules": "M5 4h14v16H5z M8 8h8 M8 12h8 M8 16h5",
    "aliases": "M4 7h14l-3-3 M20 17H6l3 3 M18 7l-3 3 M6 17l3-3",
    "analytics": "M4 20h16 M6 16v-4 M12 16V5 M18 16V9",
    "audit": "M4 6h16 M4 12h16 M4 18h16",
    "replay": "M4 10a8 8 0 1 1 1 8 M4 4v6h6",
    "arrow": "M5 12h14 M13 6l6 6-6 6",
    "refresh": "M20 11a8 8 0 1 0-2.3 5.7 M20 4v7h-7",
}
PAGE_ICONS = {"intake": "maker", "review": "checker", "approvals": "admin", "ruleset": "rules"}


def home(role):
    return f"/workspace/{role}/{next(iter(PAGES[role]))}"


def icon(name):
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{ICONS[name]}"/></svg>')


def brand():
    return '<a class="brand" href="/"><span class="mark" aria-hidden="true"><i></i><i></i></span>Counterpart</a>'


def shell(title, body, role="", page="", staff=""):
    charts = '<script src="/assets/checker-analytics.js" defer></script>' if (role, page) == ("checker", "analytics") else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#f6f2e9"><title>{escape(title)} · Counterpart</title>
<link rel="preload" href="/assets/plex-sans.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/newsreader.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/workspace.css"><script src="/assets/batch.js" defer></script>{charts}<script src="/assets/workspace.js" defer></script></head>
<body data-role="{role}" data-page="{page}" data-staff="{escape(staff, quote=True)}">
<a class="skip" href="#mainWorkspace">Skip to content</a>{body}
<div id="notice" aria-live="polite"></div></body></html>"""


def landing(role=None):
    header = f'<header class="mast">{brand()}</header>'
    if role:
        content = f"""<main id="mainWorkspace" class="signin" role="main">
<a class="subtle back" href="/">{icon("arrow")}All workspaces</a><div class="panel login"><span class="role-icon {role}">{icon(role)}</span>
<h1>{role.title()} sign in</h1><p>{DESCRIPTIONS[role]}</p>
<form id="login"><label>Username<input name="username" autocomplete="username" required maxlength="64" autofocus></label>
<label>Password<input name="password" type="password" autocomplete="current-password" required maxlength="1024"></label>
<button class="primary">Sign in to {role.title()} {icon("arrow")}</button><p class="feedback" role="alert"></p></form></div></main>"""
        return shell(role.title() + " sign in", header + content, role, "signin")
    cards = "".join(f"""<a class="role-row {r}" href="/signin/{r}"><span class="role-icon {r}">{icon(r)}</span>
<h2>{r.title()}</h2><p>{DESCRIPTIONS[r]}</p><span class="card-link">Sign in as {r.title()} {icon("arrow")}</span></a>""" for r in PAGES)
    body = f"""{header}<main class="landing" id="mainWorkspace" role="main">
<section class="hero"><div>
<h1>Choose your <br><em>workspace.</em></h1><p>Sign in to prepare a submission, check a case or approve a rule change.</p></div>
<div class="diagram" aria-label="Customer requests and Maker results feed an independent review">
<div class="paper back"><small>SOURCE REQUESTS</small><i></i><i></i></div>
<div class="paper front"><small>ACTUAL RESULTS</small><i></i><i></i><i></i></div>
<div class="seal">{icon("checker")} Independent review</div></div></section>
<section class="roles" aria-label="Workspace sign in"><p class="roles-note">Each person signs in to one workspace. Nobody checks their own work.</p>{cards}</section></main>"""
    return shell("Maker–Checker validation", body)


def workspace(actor, role, page):
    def link(key, label):
        current = ' aria-current="page"' if key == page else ''
        return (f'<a href="/workspace/{role}/{key}"{current}>'
                f'{icon(PAGE_ICONS.get(key, key))}{escape(label)}</a>')

    links = [link(key, label) for key, label in PAGES[role].items()]
    nav = "".join(links)
    title = PAGES[role][page]
    alert_region = '<div id="audit-alerts" aria-live="polite"></div>' if role == "admin" else ""
    sub = INTRO.get(page, "Track your submissions and intake outcomes." if role == "maker" else "Monitor eligible cases, exceptions and review workload.")
    feed = ('<section class="panel"><h2>Updates</h2><div id="updates">Loading updates…</div></section>'
            if page == next(iter(PAGES[role])) else "")
    body = f"""<div class="layout"><aside>{brand()}<div class="desk"><span class="role-icon {role}">{icon(role)}</span>
<div><small>WORKSPACE</small><strong>{role.title()} desk</strong></div></div><nav aria-label="{role.title()} pages">{nav}</nav>
<div class="account"><strong>{escape(actor.user)}</strong><small>{escape(actor.staff_id)}</small><button id="logout">Sign out</button></div>
</aside><main id="mainWorkspace" role="main"><header class="bar"><span>{role.title()} workspace &nbsp; / &nbsp; {escape(title)}</span>
</header><div class="content">
<div class="page-heading"><div><h1>{escape(title)}</h1><p>{sub}</p></div><button id="refresh">{icon("refresh")}Refresh</button></div>
{alert_region}<div id="page-content" aria-live="polite"><p>Loading records…</p></div>{feed}</div></main></div>"""
    return shell(title, body, role, page, actor.staff_id)
