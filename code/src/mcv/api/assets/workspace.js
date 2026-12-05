"use strict";
const $ = id => document.getElementById(id);
const {role, page, staff} = document.body.dataset;
const enc = encodeURIComponent;
const esc = v => String(v ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date = v => new Date(v).toLocaleString();
const human = s => String(s ?? "").replaceAll("_"," ");
const tag = v => `<span class="tag ${["PASS","Approved","ruleset_published","published","valid","Match","Matched"].includes(v)?"good":["EXCEPTION","Investigate","rule_rejected","rejected","Value differs","Invalid value","Needs correction"].includes(v)?"warn":""}">${esc(human(v))}</span>`;
const meta = v => `<span class="mono">${esc(v)}</span>`;
const empty = message => `<p class="empty">${esc(message)}</p>`;
const panel = (title, content) => `<section class="panel"><h2>${esc(title)}</h2>${content}</section>`;
const details = (title, data) => `<details><summary>${esc(title)}</summary><pre>${esc(JSON.stringify(data,null,2))}</pre></details>`;
const stats = entries => `<div class="stats">${entries.map(([k,v])=>`<div class="stat"><small>${esc(k)}</small><strong>${esc(v)}</strong></div>`).join("")}</div>`;
const table = (headers, rows, message="No records yet.") => rows.length ? `<div class="table-scroll"><table><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(cell=>`<td>${cell}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : empty(message);
let noticeTimer;
function notify(message, error=false) {
    clearTimeout(noticeTimer);
    const box=$("notice");
    box.className=error?"notice error":"notice";
    box.textContent=message;
    noticeTimer=setTimeout(()=>{box.textContent="";box.className="";},error?14000:7000);
}
async function api(path, method="GET", payload) {
    const options={method,cache:"no-store",credentials:"same-origin"};
    if(payload!==undefined){options.headers={"Content-Type":"application/json"}; options.body=JSON.stringify(payload);}
    const r=await fetch(path,options);
    const data=await r.json();
    if(!r.ok){
        if(r.status===401 && page!=="signin") location.replace("/signin/"+role);
        throw new Error(typeof data.detail==="string"?data.detail:`Request failed (${r.status}).`);
    }
    return data;
}
function listen(id, event, fn) {
    const el=$(id);
    if(!el)return;
    el.addEventListener(event,async e=>{
        if(event==="submit")e.preventDefault();
        const button=event==="submit"?e.submitter:el.tagName==="BUTTON"?el:null;
        if(button)button.disabled=true;
        try {await fn(e,el);}
        catch(err){const feedback=el.querySelector(".feedback");if(feedback)feedback.textContent=err.message;else notify(err.message,true);}
        finally {if(button)button.disabled=false;}
    });
}
const home={maker:"intake",checker:"review",admin:"approvals"};
if(page==="signin")listen("login","submit",async (_,form)=>{
    form.querySelector(".feedback").textContent="";
    await api("/api/auth/login","POST",{workspace:role,username:form.username.value.trim(),password:form.password.value});
    form.password.value="";
    location.replace(`/workspace/${role}/${home[role]}`);
});
listen("logout","click",async()=>{await api("/api/auth/logout","POST");location.replace("/");});
const root=$("page-content");
const proposalPath=id=>"/api/proposals/"+enc(id);
const url=new URL(location.href);
const setQuery=(key,value)=>{url.searchParams.set(key,value);history.replaceState(null,"",url);};
async function updates(){
    const box=$("updates");if(!box)return;
    try{
        const data=await api("/api/updates");
        box.innerHTML=data.updates.length?`<ul class="feed">${data.updates.map(x=>`<li>${x.proposal_id?`<a href="?proposal=${enc(x.proposal_id)}">${esc(x.message)}</a>`:esc(x.message)}<time datetime="${esc(x.at)}">${esc(date(x.at))}</time></li>`).join("")}</ul>`:empty("Rule proposals and published rule or alias changes will appear here.");
    }catch(err){box.textContent=err.message;}
}
function encodedFile(file){return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve({name:file.name,content:reader.result.split(",")[1]});
    reader.onerror=()=>reject(new Error("Could not read "+file.name));
    reader.readAsDataURL(file);
});}
function fieldInstructions(name, spec, tables) {
    const actions = [];
    const examples = [];
    const simple = {
        trim: ["Remove spaces at the ends", '" Mail " becomes "Mail"'],
        upper: ["Convert letters to uppercase", '"y" becomes "Y"'],
        lower: ["Convert letters to lowercase", '"YES" becomes "yes"'],
        digits_only: ["Remove spaces, hyphens and periods from the number, and reject other non-digit characters", '"12-34" becomes "1234"']
    };
    for (const step of spec.normalise) {
        if (typeof step === "string") {
            const [action, example] = simple[step];
            actions.push(action);
            examples.push(example);
        } else if (step.decode) {
            actions.push("Translate a known code to its label, or accept the label itself");
            const mappings = Object.entries(tables[step.decode].values).slice(0, 2);
            examples.push(mappings.map(([code, label]) => `"${code}" means "${label}"`).join(" and "));
        } else if (step.zero_pad !== undefined) {
            actions.push(`Fit the number to ${step.zero_pad} digits by adding or removing leading zeros. Reject it if a significant digit would be lost`);
            if (Number(step.zero_pad) === 9) examples.push('"0121000248" becomes "121000248"');
        } else if (step.left_pad !== undefined) {
            actions.push(`Add leading zeros until the value is at least ${step.left_pad} characters long`);
        }
    }
    if (spec.format === "aba_routing") actions.push("Verify the nine-digit ABA routing checksum");
    if (spec.format === "digits") actions.push("Require one or more digits");
    if (typeof spec.format === "object" && spec.format?.length !== undefined) actions.push(`Require exactly ${spec.format.length} characters`);
    if (spec.compare === "exact") {
        actions.push("Compare the resulting text exactly");
        if (!examples.length) examples.push('At comparison, "0012" and "12" differ');
    } else {
        actions.push(`Accept a numeric difference of up to ${spec.compare.number_within}, including the limit`);
        if (!examples.length) examples.push(`At comparison, 0 and ${spec.compare.number_within} are within the limit`);
    }
    const label = name === "ach_hold" ? "ACH hold" : human(name).replace(/^./, c => c.toUpperCase());
    return [esc(label), esc(actions.join(". ") + "."), esc(examples.at(-1) + ".")];
}

function approvedRules(rules, hash) {
    const pair = table(["CSV", "Request ID", "Customer ID", "Field", "Value"], [
        [meta("source_request.csv"), "REQ-1001", "CUST-9001", meta("DELIVERY_METHOD"), "Mail"],
        [meta("actual_results.csv"), "REQ-1001", "CUST-9001", meta("DELIVERY_METHOD"), "01"]
    ]);
    const pairing = panel("How the CSV rows are paired", `
        <p>The Checker finds the same request, customer and field in both files. Rows can appear in any order. Approved aliases let two names refer to the same field.</p>
        <h3>Example from the sample CSVs</h3>${pair}
        <p>The request gives the expected value in ${meta("requested_value")}. The Maker’s result gives the recorded value in ${meta("new_value")}. The field rules below explain how the Checker compares the pair.</p>
        <p class="mini">The results file can call the customer ID ${meta("company_id")}. If either file includes a customer ID, both must include it. If both omit it, the Checker pairs by request ID and field.</p>`);
    const fields = Object.entries(rules.fields).map(([name, spec]) => fieldInstructions(name, spec, rules.code_tables));
    fields.push(["Other fields", "Compare the original text exactly, including spaces, case and leading zeros.", 'Requested "0012" and recorded "12" differ.']);
    const checks = panel("How each field is checked", table(["Field", "What the Checker does to both values", "Example"], fields));
    const flags = panel("What the Checker flags", `<p>A case receives PASS when all fields and required evidence checks pass. A failed check produces EXCEPTION.</p>` +
        table(["Flag", "When it appears"], [
            ["Duplicate key", "Either CSV has more than one entry for the same request, customer and field. The Checker cannot choose a unique pair."],
            ["Unrequested result", "The Maker recorded a field change with no corresponding customer request."],
            ["Missing result", "The customer requested a field change and the results contain no entry for it."],
            ["Invalid value", "One or both values fail a field rule, such as an unrecognised code in a lookup table or a number that fails its format check."],
            ["Missing evidence", "Required evidence could not be verified against the server register for this request and change ID."],
            ["Value differs", "Both entries exist and pass their format checks, but the compared values differ."]
        ]));
    const publication = `<section class="panel"><p>Published ruleset ${meta(rules.ruleset_version)}</p>
        <details><summary>Technical details</summary><p>Configuration hash ${meta(hash)}</p>
        <h3>Full approved configuration</h3><pre>${esc(JSON.stringify(rules, null, 2))}</pre></details></section>`;
    return `<div class="stack">${pairing}${checks}${flags}${publication}</div>`;
}

async function library(){
    const {rules,hash}=await api("/api/rules/active");
    if (page === "rules") {
        root.innerHTML = approvedRules(rules, hash);
        return;
    }
    const fields=Object.entries(rules.fields??{});
    const maps=[];
    for(const [name,spec] of fields){
        const append=(scope,labels)=>{for(const label of labels??[])maps.push([esc(label),meta(name),esc(scope)]);};
        if(Array.isArray(spec.aliases))append("All sources",spec.aliases);
        else for(const [scope,labels] of Object.entries(spec.aliases??{}))append(scope,labels);
        for(const [scope,labels] of Object.entries(spec.source_aliases??{}))append(scope,labels);
    }
    root.innerHTML=`<div class="stack">${panel("Approved field names",table(["Label in the file","Field the Checker uses","Applies to"],maps))}
        ${panel("Published version",`<p>Ruleset ${esc(rules.ruleset_version)} &nbsp; ${tag("published")}</p>
            <details><summary>Technical details</summary>
                <p>Configuration fingerprint</p>
                <div class="row">${meta(hash)}<button type="button" id="copy-fingerprint" aria-label="Copy fingerprint">Copy</button></div>
                <p id="copy-status" class="mini" role="status"></p>
            </details>`)}</div>`;
    listen("copy-fingerprint", "click", async () => {
        const status = $("copy-status");
        try {
            await navigator.clipboard.writeText(hash);
            status.textContent = "Fingerprint copied.";
        } catch {
            status.textContent = "Clipboard unavailable. Select the fingerprint and copy it manually.";
        }
    });
}
function breakdown(title, rows) {
    const largest = Math.max(1, ...rows.map(([, count]) => count));
    const chart = rows.map(([label, count]) =>
        `<div class="distribution"><span>${esc(human(label))}</span><span class="track" aria-hidden="true"><i style="width:${100 * count / largest}%"></i></span><strong>${esc(count)}</strong></div>`
    ).join("");
    return panel(title, chart || empty("No activity to chart yet."));
}
function submissionChart(days, counts) {
    const total = counts.reduce((sum, count) => sum + count, 0);
    const peak = Math.max(...counts);
    const top = peak <= 1 ? 1 : Math.ceil(peak / 2) * 2;
    const x = i => 38 + i * 388 / (days.length - 1);
    const y = count => 116 - 94 * count / top;
    const label = day => day.toLocaleDateString(undefined, {month:"short", day:"numeric"});
    const points = counts.map((count, i) => `${x(i)},${y(count)}`).join(" ");
    const ticks = top === 1 ? [0, 1] : [0, top / 2, top];
    const grid = ticks.map(value => `<line x1="38" x2="426" y1="${y(value)}" y2="${y(value)}"/>
        <text x="30" y="${y(value)+4}" text-anchor="end">${value}</text>`).join("");
    const dates = [0, Math.floor(days.length / 2), days.length - 1].map((i, n) =>
        `<text x="${x(i)}" y="140" text-anchor="${["start","middle","end"][n]}">${esc(label(days[i]))}</text>`).join("");
    const markers = counts.map((count, i) => `<circle cx="${x(i)}" cy="${y(count)}" r="${days.length === 7 ? 3.5 : 2}">
        <title>${esc(label(days[i]))} · ${count} batches</title></circle>`).join("");
    const graph = `<svg class="volume-chart" viewBox="0 0 440 150" role="img" aria-label="Daily submissions, ${total} batches in this period. Peak daily count: ${peak}.">
        <g class="chart-grid">${grid}${dates}</g>
        <polygon points="38,116 ${points} 426,116" fill="#e2f1e9"/>
        <polyline points="${points}" fill="none" stroke="#1e705c" stroke-width="2.8"/>
        <g fill="#1e705c">${markers}</g></svg>`;
    const data = days.map((day, i) => [esc(label(day)), counts[i]]);
    return panel("Daily submissions", `<p class="mini">CSV batches submitted per day</p>${graph}
        ${total ? "" : '<p class="mini">No batches submitted during this period.</p>'}
        <details><summary>View daily counts</summary>${table(["Date","Batches"], data)}</details>`);
}

const batchStatuses = ["Waiting for review", "Approved", "Needs correction", "Awaiting comparison", "Investigate"];

function batchStatusChart(counts) {
    const total = counts.reduce((sum, count) => sum + count, 0);
    const colors = ["#47738a", "#28745b", "#ab631c", "#746884", "#944b48"];
    let offset = 0;
    const segments = counts.map((count, i) => {
        const start = offset;
        offset += total ? 100 * count / total : 0;
        return `${colors[i]} ${start}% ${offset}%`;
    });
    const ring = total ? `conic-gradient(${segments.join(",")})` : "#e5eae6";
    const legend = batchStatuses.map((label, i) => `<li><i style="background:${colors[i]}" aria-hidden="true"></i>${label}<b>${counts[i]}</b></li>`).join("");
    return panel("Batch review status", `<p class="mini">Current status of batches submitted in this period</p>
        <div class="status-ring" style="background:${ring}"><div><strong>${total}</strong><span>${total === 1 ? "batch" : "batches"}</span></div></div>
        <ul class="status-legend">${legend}</ul>`);
}

function drawMakerCharts(batches) {
    const period = Number($("chart-period").value);
    const today = new Date();
    const days = Array.from({length:period}, (_, i) =>
        new Date(today.getFullYear(), today.getMonth(), today.getDate() - period + 1 + i));
    const indexes = new Map(days.map((day, i) => [day.getTime(), i]));
    const counts = days.map(() => 0);
    const statuses = Object.fromEntries(batchStatuses.map(status => [status, 0]));
    for (const batch of batches) {
        const submitted = new Date(batch.at);
        const i = indexes.get(submitted.setHours(0, 0, 0, 0));
        if (i === undefined) continue;
        counts[i]++;
        statuses[batch.status]++;
    }
    $("maker-charts").innerHTML = submissionChart(days, counts) + batchStatusChart(Object.values(statuses));
}

async function analytics(){
    if (role === "checker") return checkerAnalytics();
    const selectedPeriod = $("chart-period")?.value ?? "7";
    const [d,batches]=await Promise.all([api("/api/analytics/"+role),api("/api/batches")]);
    const metric=[["Submissions",d.submitted_count],["Distinct cases",d.unique_case_count],["Intake refusals",d.intake_failure_count]];
    const batchCounts=batchStatuses.map(status=>[status,batches.filter(r=>r.status===status).length]);
    const charts = `<div class="chart-toolbar"><h2>My CSV batches</h2><div class="chart-filter"><label for="chart-period">Period</label>
        <select id="chart-period"><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select></div></div>
        <div id="maker-charts" class="batch-charts"></div>
        <details class="all-time-counts"><summary>All-time batch totals</summary>${table(["Review status","Batches"],batchCounts)}</details>`;
    root.innerHTML=charts+'<details class="all-time-counts"><summary>Cases from other data sources</summary>'+stats(metric)+'<div class="stack">'+
        breakdown("Cases by review status",Object.entries(d.cases_by_status)) +
        panel("Submission history",table(["Request","Review status","Verdict","Submitted"],d.submissions.map(r=>[esc(r.request_id),tag(r.status),tag(r.verdict),esc(date(r.submitted_at))]),"You have not submitted any cases."))+
        panel("Intake refusals",table(["Request","Reason","When"],d.intake_failures.map(r=>[esc(r.request_id),esc(human(r.reason)),esc(date(r.at))]),"No refused submissions."))+"</div></details>";
    $("chart-period").value = selectedPeriod;
    drawMakerCharts(batches);
    listen("chart-period", "change", () => drawMakerCharts(batches));
}
async function refreshAuditAlerts() {
    const region = $("audit-alerts");
    if (!region) return;
    try {
        const {alerts} = await api("/api/audit/alerts");
        if (!alerts.length) { region.innerHTML = ""; return; }
        const latest = alerts[0];
        const content = page === "audit"
            ? table(["Time", "Reported by", "Error"], alerts.map(a => [esc(date(a.at)), meta(a.staff), esc(a.reason)]))
            : `<p>Latest failure · ${esc(date(latest.at))} · <a href="/workspace/admin/audit">View audit alerts</a></p>`;
        region.innerHTML = panel("Audit verification failures", content);
    } catch (err) {
        region.innerHTML = panel("Audit verification failures", `<p class="error">${esc(err.message)}</p>`);
    }
}

async function audit() {
    const failureKey = "audit-verification-failure:" + staff;
    const showFailure = message => {
        const result = $("integrity");
        result.className = "verification-failed";
        result.innerHTML = `<strong>Verification failed</strong> · ${esc(message)}`;
    };
    if (!$("verify")) {
        root.innerHTML = panel(role === "admin" ? "System activity" : "My activity",
            `<p class="mini">Read-only · newest first</p><div id="audit-events"></div><button id="older-events" hidden>Load older events</button>
            <div class="row"><button id="verify">Verify audit chain</button><span id="integrity" role="status" aria-atomic="true"></span></div>`);
        const previousFailure = sessionStorage.getItem(failureKey);
        if (previousFailure) showFailure(previousFailure);
        listen("verify", "click", async () => {
            const result = $("integrity");
            result.className = "";
            result.textContent = "Verifying…";
            try {
                const d = await api("/api/verify");
                result.textContent = `${d.entries} entries verified · ${d.head.slice(0,16)}`;
                sessionStorage.removeItem(failureKey);
            } catch (err) {
                const message = err instanceof TypeError ? "Unable to confirm delivery to Admin. Check your connection and retry." : err.message;
                showFailure(message);
                sessionStorage.setItem(failureKey, message);
                if (role === "admin") void refreshAuditAlerts();
            }
        });
    }
    const history = [];
    const older = $("older-events");
    async function loadEvents() {
      older.disabled = true;
      try {
        const cursor = history.length ? "?before=" + history[history.length - 1].seq : "";
        const {events} = await api("/api/audit" + cursor);
        history.push(...events);
        older.hidden = events.length < 100;
        $("audit-events").innerHTML = table(["Sequence","Time","Staff","Event","Resource","Outcome"], history.map(e =>
            [esc(e.seq),esc(date(e.at)),meta(e.actor),esc(human(e.operation || e.action)),esc(Object.values(e.resource || {}).join(" / ")),esc(e.status == null ? (e.outcome || "") : "HTTP " + e.status)]));
      } catch (err) {
        $("audit-events").insertAdjacentHTML("beforeend", `<p class="error">Activity could not be loaded. ${esc(err.message)}</p>`);
      } finally {
        older.disabled = false;
      }
    }
    older.onclick = loadEvents;
    await loadEvents();
}

function approvalRequests(rows,selected){
    const group=(key,label,fold=false)=>{
        const items=rows.filter(p=>p.review_group===key);
        if(!items.length)return key==="pending" ? '<p class="inbox-clear">You have no requests to approve.</p>' : "";
        const list=items.map(p=>{
            const current=p.proposal_id===selected;
            const type=p.baseline?"Initial ruleset":p.kind;
            return `<li><a class="inbox-request" ${current?'aria-current="true"':""}
                href="?proposal=${enc(p.proposal_id)}"><span><strong>${esc(p.title)}</strong>
                <small>${esc(type)} · ${esc(date(p.at))}${p.version?" · "+esc(p.version):""}</small></span>
                ${key==="history"?tag(proposalStatus(p.status)):`<span class="request-action">${key==="pending"?"Review request":"View details"} <b aria-hidden="true">→</b></span>`}</a></li>`;
        }).join("");
        const heading=`${esc(label)} (${items.length})`;
        return fold ? `<details class="inbox-group" ${items.some(p=>p.proposal_id===selected)?"open":""}><summary>${heading}</summary><ul>${list}</ul></details>` :
            `<section class="inbox-group"><h3>${heading}</h3><ul>${list}</ul></section>`;
    };
    return group("pending","Needs your approval")+group("independent","Needs another Admin")+
        group("stale","Needs a fresh replay",true)+group("history","Decision history",true);
}
function proposalStatus(status){
    const names={pending:"Awaiting Admin review","UNAPPROVED RULESET":"Awaiting Admin review",ruleset_published:"Published",rule_rejected:"Rejected",rule_superseded:"Superseded"};
    return names[status] ?? human(status);
}
function findingReason(f){
    const reasons=f.replayed_fields.flatMap(field=>{
        const evidence=field.evidence || [];
        if(field.status==="Match")return evidence;
        const descriptions={"Value differs":"Requested and recorded values differ","Missing result":"Requested field is missing from the results","Unrequested result":"Recorded change has no matching request"};
        return [(descriptions[field.status] || field.status)+" ("+field.field+")",...evidence];
    });
    return [...new Set(reasons)].join(". ") || f.finding;
}
function impactCases(findings){
    return findings.map(f=>`<details class="impact-case"><summary><strong>${esc(f.request_id)}</strong>
        <span>${esc(f.finding==="Resolved"?"Resolved in replay":findingReason(f))}</span></summary>
        <p class="mini">Customer ${esc(f.customer_id||"—")} · Batch ${meta(f.batch_id)}</p>
        <div class="impact-comparison"><div><h4>Published rule · ${tag(f.before)}</h4>${replayFields(f.original_fields)}</div>
        <div><h4>Proposed rule · ${tag(f.after)}</h4>${replayFields(f.replayed_fields)}</div></div></details>`).join("");
}
function adminBatchImpact(r){
    const rate=r.relevant ? (r.resolved/r.relevant).toLocaleString(undefined,{style:"percent",maximumFractionDigits:2}) : "—";
    const outstanding=r.findings.filter(f=>f.finding!=="Resolved");
    const resolved=r.findings.filter(f=>f.finding==="Resolved");
    const mapping=r.kind==="Field alias" ? `<div class="impact-mapping"><div><small>Label in actual results</small><strong>${esc(r.label)}</strong></div>
        <span aria-hidden="true">→</span><div><small>Approved dictionary field</small><strong>${esc(r.field)}</strong></div></div>` : "";
    return `<h3>${r.kind==="Field alias"?"Recognize an alternative field name":esc(replayTitle(r))}</h3>${mapping}
        <section class="impact-outcome"><div><h4>Replay result</h4>
        <strong class="impact-rate">${esc(rate)}</strong> <span>of relevant exceptions resolved</span>
        <progress aria-label="Relevant cases resolved" value="${esc(r.resolved)}" max="${esc(r.relevant||1)}"></progress>
        <p>${esc(r.resolved)} of ${esc(r.relevant)} distinct cases would pass.</p></div>
        <div><h4>Effect on other checks</h4><strong class="impact-control">${r.regressions ? esc(r.regressions)+" regressions found" : "No new problems found"}</strong>
        <p>Tested on ${esc(r.cases)} case records across ${esc(r.batches)} uploaded batches.</p></div></section>
        <p class="mini">Submission requires more than 90% resolved, at least 3 distinct relevant cases and zero regressions.</p>
        ${outstanding.length ? `<section class="impact-followup"><h4>Still needs review (${esc(outstanding.length)})</h4>${impactCases(outstanding)}</section>` : ""}
        ${resolved.length ? `<details class="impact-resolved"><summary>View resolved findings (${esc(resolved.length)})</summary>${impactCases(resolved)}</details>` : ""}`;
}
function otherProposalImpact(p){
    const ml=p.alias_suggestion, diff=p.diff||[], g=p.generation;
    const title=ml ? `Recognize “${ml.label}” as ${ml.selected_field ?? ml.recommended_field}` : p.baseline?"Set the initial validation rules":"Change the validation rules";
    const changed=diff.filter(row=>row.before!==row.after).length;
    return `<h3>${esc(title)}</h3>${ml?`<p>${esc(ml.reason)}</p>`:""}
        ${g?`<p>Generated for ${esc(g.field)}. Replay covered ${esc(g.current_cases)} current cases and ${esc(g.archived_cases)} saved case versions.</p>`:""}
        <h4>Replay result</h4><p>${diff.length ? `${esc(changed)} of ${esc(diff.length)} affected case records changed verdict.` : "No case verdicts or findings changed."}</p>
        ${diff.length?`<details><summary>View affected case records (${esc(diff.length)})</summary>${table(["Request","Before","After","Affected fields","Input"],diff.map(d=>[esc(d.request_id),tag(d.before??"New"),tag(d.after),esc(d.fields.map(f=>f.field).join(", ")||"Case findings"),esc(d.saved_snapshot?"Historical":"Current")]))}</details>`:""}`;
}
async function proposals(){
    const list=await api("/api/proposals");
    const rows=[...list.proposals].reverse();
    const active=rows.find(p=>p.proposal_id===url.searchParams.get("proposal"));
    const selected=active?.proposal_id;
    $("proposal-list").closest("section").hidden=Boolean(active);
    $("admin-settings").hidden=Boolean(active);
    if(!active){
        $("proposal-list").innerHTML=approvalRequests(rows);
        $("proposal-detail").innerHTML=url.searchParams.has("proposal")?empty("This request could not be found. Choose a request from the inbox."):"";
        return;
    }
    const p=await api(proposalPath(selected)), pending=p.status==="UNAPPROVED RULESET";
    document.querySelector(".page-heading h1").textContent=active.title;
    document.querySelector(".page-heading p").innerHTML='<a class="back-inbox" href="/workspace/admin/approvals">← All approval requests</a>';
    const canSign=pending&&active.review_group==="pending"&&p.author!==staff&&!p.reviewers.includes(staff)&&!(p.selected_by??[]).includes(staff);
    const technical=`<details class="impact-technical"><summary>Technical details</summary>
        <p>Proposal ID · ${meta(p.proposal_id)}</p><p>Submitted by ${meta(p.author)} · Rule classification: ${esc(p.direction)}</p>
        <p>Reviewers · ${esc(p.reviewers.join(", ")||"None yet")}</p>
        ${p.batch_replay?.ranking?aliasScores(p.batch_replay.ranking):""}${p.alias_suggestion?details("Alias ranking and source",p.alias_suggestion):""}
        ${p.generation?details("Generation details",p.generation):""}${details("Rule changes",p.changes)}
        ${p.diff?.length?details("Replay findings",p.diff):""}${details("Candidate ruleset",p.candidate)}</details>`;
    const reviewNotice=pending && !canSign ? `<p class="review-notice">${active.review_group==="stale"?"This test result is out of date. The rule needs to be tested again before an Admin can approve it.":"Another Admin must approve this request to keep the review independent."}</p>` : "";
    const decision=role==="admin" && pending ? `<div class="impact-decision"><h4>Admin decision</h4>
        ${canSign?`<p>${p.baseline?"The initial ruleset needs two independent Admin signatures.":"Approval publishes this rule for future validations. Saved case decisions keep their original results."}</p>`:""}
        <div class="row"><button id="approve" class="primary" ${canSign?"":"disabled"}>Approve proposal</button>
        <button id="show-reject" type="button" aria-expanded="false" aria-controls="reject">Reject proposal</button></div>
        <form id="reject" hidden><label>Reason for rejection<input name="reason" required maxlength="2000"></label>
        <button>Submit rejection</button><p class="feedback" role="alert"></p></form></div>` : "";
    $("proposal-detail").innerHTML=`<section class="panel impact-panel"><header><h2>Proposal impact</h2>
        <span class="tag ${pending?"warn":p.status==="ruleset_published"?"good":""}">${esc(pending?({pending:"Needs your approval",independent:"Needs another Admin",stale:"Needs a fresh replay"}[active.review_group]||proposalStatus(p.status)):proposalStatus(p.status))}</span></header>
        ${reviewNotice}${p.batch_replay?adminBatchImpact(p.batch_replay):otherProposalImpact(p)}${decision}${technical}</section>`;
    listen("show-reject","click",(_,button)=>{
        const form=$("reject");
        form.hidden=!form.hidden;
        button.setAttribute("aria-expanded",String(!form.hidden));
        if(!form.hidden)form.elements.reason.focus();
    });
    listen("approve","click",async()=>{const r=await api(proposalPath(selected)+"/approve","POST");notify(human(r.status));await proposals();});
    listen("reject","submit",async(_,f)=>{await api(proposalPath(selected)+"/reject","POST",{reason:f.reason.value});notify("Proposal rejected.");await proposals();});
}
function inboxPanels(){return panel(role==="admin"?"Approval requests":"Rule Replay requests",'<div id="proposal-list">Loading requests…</div>')+'<div id="proposal-detail"></div>';}
async function admin(){
    const state=await api("/api/state");
    root.innerHTML='<div class="stack">'+(!state.startup?.active_ruleset?panel("Initial ruleset",'<p>The first ruleset requires an author and two independent Admin signatures.</p><button id="baseline">Propose configured baseline</button>'):"")+inboxPanels()+
    `<details id="admin-settings" class="panel"><summary>Advanced administration</summary><form id="rollback"><label><input style="width:auto;display:inline" type="checkbox" required> Confirm revert to the previous manually published ruleset</label><button>Revert ruleset</button></form>
    <form id="issue"><label>Agent token lifetime (minutes)<input name="minutes" type="number" min="1" max="1440" value="60" required></label><button>Issue token</button><output id="issued" class="mono"></output></form>
    <form id="revoke"><label>Token ID<input name="tokenId" required></label><button>Revoke token</button></form></details>`+"</div>";
    listen("baseline","click",async()=>{const p=await api("/api/proposals/baseline","POST",{use_inbox:true});setQuery("proposal",p.proposal_id);await admin();});
    listen("rollback","submit",async()=>{await api("/api/rules/revert","POST");notify("Ruleset reverted.");await admin();});
    listen("issue","submit",async(_,f)=>{const d=await api("/api/tokens","POST",{minutes:Number(f.minutes.value)});$("issued").textContent=` ID ${d.token_id} · Token (shown once) ${d.token}`;});
    listen("revoke","submit",async(_,f)=>{await api("/api/tokens/"+enc(f.tokenId.value.trim()),"DELETE");notify("Token revoked.");f.reset();});
    await proposals();
}

/* Admin rules editor: edit one rule at a time, or import a whole JSON/YAML rule set (like an env-var editor). */
const stepText=s=>typeof s==="string"?s:Object.entries(s).map(([k,v])=>`${k}: ${v}`).join("");
const stepParse=t=>{const [k,...v]=t.split(":");return v.length?{[k.trim()]:v.join(":").trim()}:k.trim();};
const listText=a=>(a??[]).join(", ");
const listParse=t=>t.split(",").map(x=>x.trim()).filter(Boolean);
function flatRules(obj,prefix="",out={}){
    for(const [k,v] of Object.entries(obj??{})){
        const path=prefix?prefix+"."+k:k;
        if(v&&typeof v==="object"&&!Array.isArray(v))flatRules(v,path,out);else out[path]=JSON.stringify(v);
    }
    return out;
}
function ruleChanges(before,after){
    const a=flatRules(before),b=flatRules(after);
    return [...new Set([...Object.keys(a),...Object.keys(b)])].sort().filter(k=>a[k]!==b[k]).map(k=>({path:k,from:a[k],to:b[k]}));
}
async function rulesEditor(){
    const {rules:active,hash}=await api("/api/rules/active");
    let draft=structuredClone(active),editing=null;
    root.innerHTML='<div class="stack"><div id="rules-panel"></div><div id="rules-changes"></div></div>';
    function render(){
        const changed=new Set(ruleChanges(active,draft).map(c=>c.path.split(".").slice(0,2).join(".")));
        const row=(key,name,summary,form)=>`<div class="env-row${changed.has(key)?" changed":""}">
            <div class="env-key">${meta(name)}${changed.has(key)?' <span class="tag warn">Modified</span>':""}</div>
            <div class="env-value">${summary}</div>
            <div class="env-actions">${editing===key?"":`<button type="button" data-edit="${esc(key)}">Edit</button>`}</div>
            ${editing===key?`<form class="env-form" id="env-form">${form}<div class="row"><button class="primary">Save</button><button type="button" id="env-cancel">Cancel</button></div><p class="feedback" role="alert"></p></form>`:""}</div>`;
        const fields=Object.entries(draft.fields??{}).map(([name,f])=>row("fields."+name,name,
            `<div>${(f.normalise??[]).map(st=>`<span class="chip">${esc(stepText(st))}</span>`).join('<span class="mini"> → </span>')}</div>
             <div class="mini">compare ${esc(f.compare??"exact")}${f.format?` · format ${esc(f.format)}`:""}${f.evidence_required==="true"?" · evidence required":""} · aliases: ${esc(listText(f.aliases))}</div>`,
            `<label>Aliases (comma-separated)<input name="aliases" value="${esc(listText(f.aliases))}"></label>
             <label>Normalise steps, in order (comma-separated, e.g. trim, digits_only, zero_pad: 9)<input name="normalise" value="${esc((f.normalise??[]).map(stepText).join(", "))}"></label>
             <label>Compare<input name="compare" value="${esc(f.compare??"exact")}"></label>
             <label>Format check (blank for none)<input name="format" value="${esc(f.format??"")}"></label>
             <label class="check"><input type="checkbox" name="evidence" ${f.evidence_required==="true"?"checked":""}> Supporting document required</label>`)).join("");
        const pol=draft.policies??{};
        const policies=row("policies","policies",`<div class="mini">old value must match: ${esc(pol.old_value_must_match??"false")} · minimum Checkers: ${esc(pol.min_checkers??"1")}</div>`,
            `<label class="check"><input type="checkbox" name="old" ${pol.old_value_must_match==="true"?"checked":""}> Old value must match the request's current value</label>
             <label>Minimum Checkers<input name="min" type="number" min="1" max="5" value="${esc(pol.min_checkers??"1")}"></label>`);
        const tables=Object.entries(draft.code_tables??{}).map(([name,t])=>row("code_tables."+name,name,
            `<div class="mini">${esc(Object.entries(t.values??{}).map(([k,v])=>`${k} = ${v}`).join(" · "))}</div>`,
            `<label>Codes (comma-separated, e.g. 01=Mail, 03=Email)<input name="codes" value="${esc(Object.entries(t.values??{}).map(([k,v])=>`${k}=${v}`).join(", "))}"></label>`)).join("");
        $("rules-panel").innerHTML=panel("Validation rules",`<div class="row env-toolbar">
            <label class="button">Import .json / .yaml<input id="rules-file" type="file" accept=".json,.yaml,.yml,application/json,application/yaml" hidden></label>
            <button type="button" id="demo-set-1">Load rule set 1 (JSON)</button><button type="button" id="demo-set-2">Load rule set 2 (YAML)</button>
            <span class="mini">Live: ${esc(draft===active?active.ruleset_version:active.ruleset_version)} · ${meta(hash.slice(0,19))}</span></div>
            <p class="mini">Draft version ${meta(draft.ruleset_version)}. Nothing changes until an independent Admin approves the replayed proposal.</p>
            <h3>Fields</h3><div class="env-list">${fields}</div><h3>Policies</h3><div class="env-list">${policies}</div>
            <h3>Code tables</h3><div class="env-list">${tables}</div>
            <details><summary>Edit as JSON</summary><textarea id="rules-raw" rows="14">${esc(JSON.stringify(draft,null,2))}</textarea>
            <div class="row"><button type="button" id="rules-raw-apply">Apply JSON</button></div></details>`);
        const changes=ruleChanges(active,draft);
        $("rules-changes").innerHTML=panel(`Pending changes (${changes.length})`,changes.length?
            table(["Rule","Live","Draft"],changes.map(c=>[meta(c.path),esc(c.from??"—"),`<strong>${esc(c.to??"(removed)")}</strong>`]))+
            `<div class="row"><button class="primary" id="rules-submit">Replay and send for approval</button><button type="button" id="rules-discard">Discard changes</button></div>`:
            empty("No changes yet. Edit a rule, or import a rule set."));
        root.querySelectorAll("[data-edit]").forEach(b=>b.onclick=()=>{editing=b.dataset.edit;render();});
        listen("env-cancel","click",()=>{editing=null;render();});
        listen("env-form","submit",async(_,form)=>{
            const next=structuredClone(draft),[group,name]=editing.split(".");
            if(group==="fields"){
                const f=next.fields[name];
                f.aliases=listParse(form.aliases.value);f.normalise=listParse(form.normalise.value).map(stepParse);
                f.compare=form.compare.value.trim()||"exact";
                if(form.format.value.trim())f.format=form.format.value.trim();else delete f.format;
                if(form.evidence.checked)f.evidence_required="true";else delete f.evidence_required;
            } else if(group==="policies"){
                next.policies={...next.policies,old_value_must_match:form.old.checked?"true":"false",min_checkers:String(form.min.value)};
            } else {
                next.code_tables[name].values=Object.fromEntries(listParse(form.codes.value).map(x=>x.split("=").map(y=>y.trim())));
            }
            await api("/api/rules/preview","POST",{text:JSON.stringify(next),kind:"json"});
            draft=next;editing=null;render();
        });
        listen("rules-raw-apply","click",()=>load($("rules-raw").value,"json"));
        listen("demo-set-1","click",async()=>load(await (await fetch("/assets/rules-set-1.json")).text(),"json","Rule set 1"));
        listen("demo-set-2","click",async()=>load(await (await fetch("/assets/rules-set-2.yaml")).text(),"yaml","Rule set 2"));
        listen("rules-file","change",async(_,input)=>{
            const file=input.files[0];if(!file)return;
            await load(await file.text(),/\.json$/i.test(file.name)?"json":"yaml",file.name);
        });
        listen("rules-discard","click",()=>{draft=structuredClone(active);editing=null;render();});
        listen("rules-submit","click",async()=>{
            const p=await api("/api/proposals","POST",{text:JSON.stringify(draft,null,2),kind:"json",base_hash:hash});
            location.assign("/workspace/admin/approvals?proposal="+enc(p.proposal_id));
        });
    }
    async function load(text,kind,label){
        const {rules}=await api("/api/rules/preview","POST",{text,kind});
        draft=rules;editing=null;render();
        if(label)notify(`${label} loaded. Review the pending changes below.`);
    }
    render();
}

function replayFields(fields){
    return fields.map(f=>`<div><strong>${esc(f.field)}</strong> · ${esc(f.status)}<br>${esc(f.rule)} ${f.evidence.map(esc).join(" ")}</div>`).join("");
}
function replayFindingTable(findings){
    return table(["Batch", "Request", "Customer", "Before", "After", "Finding"], findings.map(f=>[
        role==="checker" ? `<a href="/workspace/checker/review?batch=${enc(f.batch_id)}">${esc(f.batch_id.slice(0,8))}</a>` : esc(f.batch_id.slice(0,8)),
        esc(f.request_id),esc(f.customer_id||"—"),tag(f.before)+replayFields(f.original_fields),tag(f.after)+replayFields(f.replayed_fields),esc(f.finding)
    ]),"No relevant exceptions.");
}
function replayTitle(r){
    return r.kind==="Field alias" ? `Map “${r.label}” to ${r.field} in actual results` :
        `Restore leading zeros to ${r.width} digits for ${r.field}`;
}
function batchImpact(r){
    const rate=r.relevant ? (100*r.resolved/r.relevant).toFixed(2)+"%" : "—";
    const ranking = r.ranking ? `<details><summary>How the field name was suggested</summary>${aliasScores(r.ranking)}</details>` : "";
    return `<h3>${esc(replayTitle(r))}</h3>${ranking}<p>${esc(r.resolved)} of ${esc(r.relevant)} distinct relevant cases resolved (${esc(rate)}). Regressions: ${esc(r.regressions)}.</p>
    <details><summary>Case findings (${esc(r.findings.length)})</summary>${replayFindingTable(r.findings)}</details>`;
}
function aliasScores(ranking){
    return table(["Dictionary field","Closest label","Similarity (0–1)"],
        ranking.candidates.map(c=>[esc(c.field),esc(c.matched_label),esc(c.score)]),"No similar dictionary entry.");
}
let displayedReplay="";
async function suggestions(){
    if (!$("alias-workbench")) {
        root.innerHTML = '<div id="batch-report"></div><details><summary>Compare column names manually</summary><div id="alias-workbench"></div></details>';
        $("alias-workbench").innerHTML = panel("Compare column names", `
            <form id="alias-compare"><label>Actual audit column<input name="label" required maxlength="128" placeholder="Settlement Rtg"></label>
            <label>Expected column to compare<input name="comparison" required maxlength="128" placeholder="Settlement Routing"></label>
            <button>Compare and rank aliases</button><p class="feedback" role="alert"></p></form>
            <div id="alias-matches" aria-live="polite"></div>`);
        const form = $("alias-compare"), matches = $("alias-matches");
        let revision = 0;
        form.oninput = () => { revision++; matches.replaceChildren(); };
        listen("alias-compare","submit",async () => {
            const current = ++revision;
            matches.replaceChildren();
            const query = {label:form.elements.label.value.trim(), comparison:form.elements.comparison.value.trim(), source:"change_log"};
            const result = await api("/api/aliases/suggest","POST",query);
            if (current !== revision) return;
            form.querySelector(".feedback").textContent = "";
            if (!result.can_propose) throw new Error("A published ruleset is required.");
            matches.innerHTML = `<p>Column-name similarity: <strong>${esc(result.pair_score)}</strong> (0–1)</p>
                <p>${esc(result.reason)}</p>`;
            if (!result.candidates.length) return;
            matches.insertAdjacentHTML("beforeend", `<form id="alias-selection"><fieldset><legend>Select a dictionary field for ${esc(result.label)}</legend>
                ${result.candidates.map(c=>`<label><input type="radio" name="field" required value="${esc(c.field)}"> ${esc(c.field)} · score ${esc(c.score)} · matched ${esc(c.matched_label)}</label>`).join("")}
                </fieldset><button>Run replay and send to Admin</button><p class="feedback" role="alert"></p></form>`);
            listen("alias-selection","submit",async (_,selection)=>{
                const submitted = await api("/api/aliases/propose","POST",{...query,field:selection.elements.field.value,base_hash:result.base_hash});
                notify("Alias proposal sent for Admin review.");
                if (current !== revision) return;
                matches.textContent = "Replay complete. Awaiting Admin review · " + submitted.proposal_id;
                const replay = await api(proposalPath(submitted.proposal_id));
                if (current === revision) matches.insertAdjacentHTML("beforeend", table(["Request","Before","After"],
                    replay.diff.map(d=>[esc(d.request_id),tag(d.before),tag(d.after)]),"Replay found no changed cases."));
            });
        });
    }
    const r=await api("/api/batch-replay");
    const revision=JSON.stringify([r.at,r.pending,r.history]);
    if(revision===displayedReplay && root.querySelector("#batch-replay-report"))return;
    displayedReplay=revision;
    const reasons=Object.entries(r.reasons);
    const history=r.history.length ? panel("Sent to Admin",table(["Rule","Field","Resolved","Sent","Status"],
        r.history.map(p=>[esc(p.kind),esc(p.field),esc(p.resolved+" / "+p.relevant),esc(date(p.at)),tag(human(p.status))]))) : "";
    const statsPanel=panel("Rules tested on uploaded batches",stats([["Batches checked",r.batches],["Cases checked",r.cases],["Cases with exceptions",r.exceptions]])+
        `<p>${r.pending?"New inputs are awaiting automatic replay.":r.at?"Last checked "+esc(date(r.at))+".":"Waiting for batch submissions."}</p>
        <p>Admin receives a rule only when it resolves more than 90% of at least ${esc(r.minimum_cases)} distinct relevant cases and introduces zero regressions across the uploaded batches.</p>`);
    const held=(r.rankings || []).filter(ranking=>!ranking.selected_field).map(ranking=>
        `<article><h3>${esc(ranking.label)}</h3><p>${esc(ranking.reason)}</p>${aliasScores(ranking)}</article>`).join("");
    const edits=r.candidates.map(c=>`<article class="detail">${tag(c.status)}${batchImpact(c)}
        ${c.status==="Withheld" ? `<p>${esc(c.regressions?"Replay found a regression.":c.relevant<r.minimum_cases?"Too few distinct relevant cases.":"The resolution rate did not exceed 90%.")}</p>`:""}</article>`).join("");
    $("batch-report").innerHTML='<div class="stack" id="batch-replay-report">'+statsPanel+(held?panel("Aliases held before replay",held):"")+panel("Proposed rules",edits||empty("No supported rule change was found in the batches checked."))+
        panel("Exception findings",table(["Finding","Field occurrences"],reasons.map(([reason,count])=>[esc(reason),esc(count)]),"No exception findings.")+
        '<p>Review individual exceptions in <a href="/workspace/checker/review">Review a batch</a>. A replay leaves the original decisions in place.</p>')+history+"</div>";
}
async function loadPage(){
    if(!root)return;
    if(role==="admin")void refreshAuditAlerts();
    try{await ({intake:batchIntake,review:batchReview,rules:library,aliases:library,analytics,audit,replay:suggestions,approvals:admin,ruleset:rulesEditor}[page])();}
    catch(err){root.innerHTML=panel("Unable to load this page",`<p class="error">${esc(err.message)}</p><p>Use Refresh to try again.</p>`);}
}
listen("refresh","click",()=>page==="intake" && $("batch-history") ? batchHistory() : loadPage());
if(root){
    void loadPage();
    if(role==="admin")setInterval(()=>{if(!document.hidden)void refreshAuditAlerts();},30000);
    if(page==="replay")setInterval(()=>{if(!document.hidden)void loadPage();},15000);
    if($("updates")){
        void updates();
        setInterval(()=>{if(!document.hidden)void updates();},30000);
        document.addEventListener("visibilitychange",()=>{if(!document.hidden)void updates();});
    }
}

window.addEventListener("pageshow", event => { if(event.persisted) location.reload(); });
