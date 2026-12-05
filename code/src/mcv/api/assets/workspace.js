"use strict";
const $ = id => document.getElementById(id);
const {role, page, staff} = document.body.dataset;
const enc = encodeURIComponent;
const esc = v => String(v ?? "—").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const date = v => new Date(v).toLocaleString();
const human = s => String(s ?? "").replaceAll("_"," ");
const tag = v => `<span class="tag ${["PASS","Approved","ruleset_published","published","valid"].includes(v)?"good":["EXCEPTION","Investigate","rule_rejected","rejected"].includes(v)?"warn":""}">${esc(human(v))}</span>`;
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
const casePath=id=>"/api/cases/"+enc(id);
const proposalPath=id=>"/api/proposals/"+enc(id);
const caseHref=id=>`/workspace/checker/source-review?case=${enc(id)}`;
const reviewLink=id=>`<a href="${esc(caseHref(id))}">${esc(id)}</a>`;
const url=new URL(location.href);
const setQuery=(key,value)=>{url.searchParams.set(key,value);history.replaceState(null,"",url);};
const caseOptions=(cases,selected)=>cases.map(c=>`<option ${c.request_id===selected?"selected":""} value="${esc(c.request_id)}">${esc(c.request_id)} · ${esc(c.result.verdict)}</option>`).join("");
function feedPanel(){return panel("Updates",'<div id="updates">Loading updates…</div>');}
async function updates(){
    const box=$("updates");if(!box)return;
    try{
        const data=await api("/api/updates");
        box.innerHTML=data.updates.length?`<ul class="feed">${data.updates.slice(0,8).map(x=>`<li>${x.proposal_id?`<a href="?proposal=${enc(x.proposal_id)}">${esc(x.message)}</a>`:esc(x.message)}<time datetime="${esc(x.at)}">${esc(date(x.at))}</time></li>`).join("")}</ul>`:empty("New submissions, reviews and published rules will appear here.");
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
    const flags = panel("What the Checker flags", `<p>A request is a Match when every field matches. Any flagged field makes the request an Exception.</p>` +
        table(["Flag", "When it appears"], [
            ["Duplicate key", "Either CSV has more than one entry for the same request, customer and field. The Checker cannot choose a unique pair."],
            ["Unrequested result", "The Maker recorded a field change with no corresponding customer request."],
            ["Missing result", "The customer requested a field change and the results contain no entry for it."],
            ["Invalid value", "One or both values fail a field rule, such as an unrecognised code in a lookup table or a number that fails its format check."],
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
    root.innerHTML=`<div class="stack">${panel("Approved word maps",table(["Source label","Canonical field","Source scope"],maps))}
        ${panel("Published version",`<p>Ruleset ${esc(rules.ruleset_version)} &nbsp; ${tag("published")}</p>${meta(hash)}`)}</div>`;
}
function breakdown(title, rows) {
    const largest = Math.max(1, ...rows.map(([, count]) => count));
    const chart = rows.map(([label, count]) =>
        `<div class="distribution"><span>${esc(human(label))}</span><span class="track" aria-hidden="true"><i style="width:${100 * count / largest}%"></i></span><strong>${esc(count)}</strong></div>`
    ).join("");
    return panel(title, chart || empty("No activity to chart yet."));
}
async function analytics(){
    const d=await api("/api/analytics/"+role),maker=role==="maker";
    const metric=maker?[["Submissions",d.submitted_count],["Distinct cases",d.unique_case_count],["Intake refusals",d.intake_failure_count]]:
        [["Awaiting review",d.pending_case_count],["Cases with exceptions",d.exception_case_count],["Findings",d.finding_count]];
    const batches=await api("/api/batches");
    const batchCounts=["Awaiting check","Approved","Needs correction"].map(status=>[status,batches.filter(r=>r.status===status).length]);
    root.innerHTML=panel("CSV batches",stats(batchCounts))+'<h2 class="source-metrics">Other source cases</h2>'+stats(metric)+'<div class="stack">'+(maker?
        breakdown("Cases by review status",Object.entries(d.cases_by_status)) +
        panel("Submission history",table(["Request","Review status","Verdict","Submitted"],d.submissions.map(r=>[esc(r.request_id),tag(r.status),tag(r.verdict),esc(date(r.submitted_at))]),"You have not submitted any cases."))+
        panel("Intake refusals",table(["Request","Reason","When"],d.intake_failures.map(r=>[esc(r.request_id),esc(human(r.reason)),esc(date(r.at))]),"No refused submissions.")):
        breakdown("Queue by verdict",[["PASS",d.queue.filter(r=>r.verdict==="PASS").length],["EXCEPTION",d.exception_case_count]]) +
        panel("Eligible queue",table(["Request","Verdict","Age (hours)","Signatures left"],d.queue.map(r=>[reviewLink(r.request_id),tag(r.verdict),esc(r.validation_age_hours),esc(r.approvals_remaining)]),"Your review queue is clear."))+
        ["reason","field"].map(key=>panel("Findings by "+key,table([key==="field"?"Field":"Reason","Count","Requests"],d["findings_by_"+key].map(r=>[esc(r[key]),esc(r.finding_count),r.request_ids.map(reviewLink).join(", ")])))).join(""))+"</div>";
}
async function audit(){
    const {events}=await api("/api/audit");
    root.innerHTML=panel(role==="admin"?"System activity":"My activity",`<p class="mini">Read-only · most recent 100 events</p>${table(["Sequence","Time","Staff","Event"],events.map(e=>[esc(e.seq),esc(date(e.at)),meta(e.actor),esc(human(e.action))]))}<div class="row"><button id="verify">Verify audit chain</button><span id="integrity" role="status"></span></div>`);
    listen("verify","click",async()=>{const d=await api("/api/verify");$("integrity").textContent=`${d.entries} entries verified · ${d.head.slice(0,16)}`;});
}

function side(value){
    if(!value)return '<span class="mini">Unavailable</span>';
    return `<strong>${esc(value.raw)}</strong><div class="mini">Normalised · ${esc(value.normalised)}</div>
    ${value.old?`<div class="mini">Previous · ${esc(value.old.raw)}</div>`:""}<div class="mini">${esc(value.source)}</div>`;
}
function findings(items){
    return (items??[]).map(x=>`<div class="detail"><strong>${esc(x.code)}</strong> ${meta(x.rule)}
    <p>${esc(x.reason??x.side??"")}</p>${x.detail?`<p>${esc(x.detail)}</p>`:""}</div>`).join("");
}
let reviewGeneration=0;
async function review(){
    const {cases}=await api("/api/cases");
    const selected=url.searchParams.get("case");
    root.innerHTML=`<div class="stack">${panel("Case queue",`<label>Open a case<select id="case-select">${caseOptions(cases,selected)}</select></label>
    <div class="row"><a class="button" href="/api/export.csv">Export queue CSV</a></div>`)}
    <div id="case-detail" class="stack"></div>${feedPanel()}</div>`;
    void updates();
    listen("case-select","change",()=>openCase($("case-select").value));
    if(cases.length)await openCase($("case-select").value);
    else $("case-detail").innerHTML=empty("No validated cases are available.");
}
async function openCase(id){
    const epoch=++reviewGeneration,box=$("case-detail");
    box.textContent="Opening case…";setQuery("case",id);
    const c=await api(casePath(id));if(epoch!==reviewGeneration)return;
    const r=c.result,fields=r.fields??[],info=c.can_inspect_values;
    const docsPath=`${casePath(id)}/runs/${enc(c.run_id)}/documents`;
    const columns=["Field","Result","Expected","Actual","Checks applied"];
    box.innerHTML=panel(id,`<div class="row">${tag(r.verdict)} ${tag(c.status)} <span>${esc(c.approvals)} of ${esc(c.required_checkers)} signatures</span></div>
    <p>Customer ${esc(c.customer_id_masked)}</p>${!info?'<p class="mini">Values and supporting documents are available to an eligible independent Checker after submission.</p>':""}`)+
    stats([["Fields reviewed",fields.length],["Passed",fields.filter(f=>f.result==="PASS").length],["Exceptions",fields.filter(f=>f.result==="EXCEPTION").length],["Evidence records",r.summary?.documents??0]])+
    panel("Field comparison",table(columns,fields.map(f=>[meta(f.field),tag(f.result),side(f.expected),side(f.actual),esc((f.checks_run??[]).join(", "))])))+
    panel("Findings & evidence",findings(r.case_findings)+fields.map(f=>`<details class="detail" ${f.result==="EXCEPTION"?"open":""}><summary>${esc(f.field)} · ${esc(f.result)}</summary>
    ${findings(f.findings)||'<p>No field exceptions.</p>'}${table(["Evidence reference","Integrity","SHA-256","Source"],(f.evidence??[]).map(e=>[esc(e.document_ref),tag(e.status),meta(e.document_sha256),esc(e.source)]),"No register entries to display.")}
    <p class="mini">${esc((f.labels??[]).join(" · "))}</p>${info?details("Full field trace",f):""}</details>`).join("")+
    (info?'<h3>Maker attachments</h3><div id="docs">Loading documents…</div>':""))+
    panel("Review decision",table(["Staff","Decision","Note","Recorded"],(c.decisions??[]).map(d=>[meta(d.actor),tag(d.choice),esc(d.note),esc(date(d.at))]),"No decisions recorded on this run.")+
    (c.can_decide?`<form id="decision"><label>Decision note<textarea name="note" maxlength="2000" placeholder="Explain your review. A reason is required to approve an exception."></textarea></label>
    <div class="row"><button class="primary" value="Approve">Approve case</button><button value="Investigate">Investigate</button></div><p class="feedback" role="alert"></p></form>`:""))+
    panel("Run record",`<div class="row"><a class="button" href="${esc(casePath(id))}/packet" target="_blank" rel="noopener">Open audit packet</a>
    <a class="button" href="/workspace/checker/replay?case=${enc(id)}">Suggestions & replay →</a></div>${details("Run, input and ruleset fingerprints",{run:c.run_id,input:c.input_hash,result:c.result_hash,ruleset:c.ruleset_hash,engine:c.engine_hash})}`);
    listen("decision","submit",async(e,form)=>{
        const choice=e.submitter.value;
        await api(casePath(id)+"/decide","POST",{choice,note:form.note.value,run_id:c.run_id,result_hash:c.result_hash});
        notify("Decision recorded.");await openCase(id);await updates();
    });
    if(info){
        const docs=await api(docsPath);if(epoch!==reviewGeneration)return;
        $("docs").innerHTML=table(["Document","Bytes","SHA-256"],docs.map((d,i)=>[`<a href="${esc(docsPath)}/${i}" download>${esc(d.name)}</a>`,esc(d.size),meta(d.sha256)]),"This validation run has no attached documents.");
    }
}
const proposalLink=p=>`<a href="/workspace/${role}/${role==="admin"?"approvals":"replay"}?proposal=${enc(p.proposal_id)}">${esc(p.proposal_id.slice(0,12))}</a>`;
async function proposals(){
    const list=await api("/api/proposals");
    const rows=[...list.proposals].reverse();
    if(role==="admin")rows.sort((a,b)=>Number(b.status==="pending")-Number(a.status==="pending"));
    const selected=url.searchParams.get("proposal")??rows[0]?.proposal_id;
    $("proposal-list").innerHTML=table(["Request","Type","Submitted by","State"],rows.map(p=>[proposalLink(p),esc(p.baseline?"Baseline":p.kind),meta(p.author),tag(p.status)]),"No approval requests have been submitted.");
    if(!selected)return;
    const p=await api(proposalPath(selected)), pending=p.status==="UNAPPROVED RULESET";
    const ml=p.alias_suggestion;
    const canSign=pending&&p.author!==staff&&!p.reviewers.includes(staff)&&!(p.selected_by??[]).includes(staff);
    const diff=p.diff??[];
    $("proposal-detail").innerHTML=panel("Proposal impact",`<p>${meta(p.proposal_id)} &nbsp;${tag(p.status)}</p>
    <h3>${ml?"ML alias mapping":p.baseline?"Baseline ruleset":"Rule change"}</h3>
    ${p.generation?`<p>Validation proposed ${esc(human(p.generation.kind))} for <strong>${esc(p.generation.field)}</strong> from ${esc(p.generation.case_ids.join(", "))}.</p>
    <p>Rule Replay checked ${esc(p.generation.current_cases)} current cases and ${esc(p.generation.archived_cases)} saved case versions across ${esc(p.generation.archived_snapshots)} archived snapshots.</p>`:""}
    ${ml?`<p>${esc(ml.label)} → <strong>${esc(ml.recommended_field)}</strong> · ${esc(ml.source??"All sources")}</p><p>${esc(ml.reason)}</p>${details("Ranking and originating case",ml)}`:""}
    <p>Submitted by ${meta(p.author)} · ${esc(p.direction)} · ${new Set(diff.map(d=>d.request_id)).size} affected case(s)</p>
    ${table(["Request","Before","After","Affected fields","Input"],diff.map(d=>[esc(d.request_id),tag(d.before??"New"),tag(d.after),esc(d.fields.map(f=>f.field).join(", ")||"Case findings"),esc(d.saved_snapshot?"Historical":"Current")]),"Replay found no change to case outcomes or findings.")}
    ${details("Rule changes and replay findings",{changes:p.changes,diff})}${details("Candidate ruleset",p.candidate)}
    <p>Reviewers · ${esc(p.reviewers.join(", ")||"None yet")}</p>
    ${role==="admin"&&pending?`<div class="row"><button id="approve" class="primary" ${canSign?"":"disabled"}>Approve proposal</button></div>
    ${!canSign?'<p class="mini">An independent Admin must sign this request.</p>':""}
    <form id="reject"><label>Reason for rejection<input name="reason" required maxlength="2000"></label><button>Reject proposal</button><p class="feedback" role="alert"></p></form>`:""}`);
    listen("approve","click",async()=>{const r=await api(proposalPath(selected)+"/approve","POST");notify(human(r.status));await proposals();});
    listen("reject","submit",async(_,f)=>{await api(proposalPath(selected)+"/reject","POST",{reason:f.reason.value});notify("Proposal rejected.");await proposals();});
}
function inboxPanels(){return panel(role==="admin"?"Approval requests":"Rule Replay requests",'<div id="proposal-list">Loading requests…</div>')+'<div id="proposal-detail"></div>';}
async function admin(){
    const state=await api("/api/state");
    root.innerHTML='<div class="stack">'+(!state.startup?.active_ruleset?panel("Initial ruleset",'<p>The first ruleset requires an author and two independent Admin signatures.</p><button id="baseline">Propose configured baseline</button>'):"")+inboxPanels()+
    panel("Administration",`<details><summary>Ruleset rollback and agent access</summary><form id="rollback"><label><input style="width:auto;display:inline" type="checkbox" required> Confirm revert to the previous manually published ruleset</label><button>Revert ruleset</button></form>
    <form id="issue"><label>Agent token lifetime (minutes)<input name="minutes" type="number" min="1" max="1440" value="60" required></label><button>Issue token</button><output id="issued" class="mono"></output></form>
    <form id="revoke"><label>Token ID<input name="tokenId" required></label><button>Revoke token</button></form></details>`)+feedPanel()+"</div>";
    void updates();
    listen("baseline","click",async()=>{const p=await api("/api/proposals/baseline","POST",{use_inbox:true});setQuery("proposal",p.proposal_id);await admin();});
    listen("rollback","submit",async()=>{await api("/api/rules/revert","POST");notify("Ruleset reverted.");await admin();});
    listen("issue","submit",async(_,f)=>{const d=await api("/api/tokens","POST",{minutes:Number(f.minutes.value)});$("issued").textContent=` ID ${d.token_id} · Token (shown once) ${d.token}`;});
    listen("revoke","submit",async(_,f)=>{await api("/api/tokens/"+enc(f.tokenId.value.trim()),"DELETE");notify("Token revoked.");f.reset();});
    await proposals();
}

async function suggestions(){
    const [casesResponse,active,draftResponse]=await Promise.all([api("/api/cases"),api("/api/rules/active"),api("/api/rules/drafts")]);
    const cases=casesResponse.cases, drafts=draftResponse.drafts;
    root.innerHTML='<div class="stack">'+panel("Case suggestions",`<label>Validation case<select id="ml-case">${caseOptions(cases,url.searchParams.get("case"))}</select></label>
    <div id="ml-results"></div><div class="row"><button id="run-replay" ${cases.length?"":"disabled"}>Replay validation run</button><span id="replayed" role="status"></span></div>`)+
    panel("Rule suggestions",drafts.length?drafts.map((d,i)=>`<div class="detail"><strong>${esc(human(d.kind))}</strong> · ${meta(d.target)}
    <p>${esc(d.rationale)}</p><p class="mini">${esc(d.case_ids.join(", "))}</p>${d.change&&Object.keys(d.change).length?`<button data-draft="${i}">Review in editor</button>`:""}</div>`).join(""):empty("No rule changes were suggested for the current findings."))+
    panel("Propose a rule change",`<details id="editor"><summary>Open ruleset editor</summary><form id="rule-form"><label>Candidate ruleset (JSON)<textarea name="candidate" rows="9" required></textarea></label>
    <button class="primary">Replay and send for approval</button><p class="feedback" role="alert"></p></form></details>`)+
    inboxPanels()+"</div>";
    const form=$("rule-form");
    const edit=raw=>{form.candidate.value=JSON.stringify(raw,null,2);};
    edit(active.rules);
    root.querySelectorAll("[data-draft]").forEach(b=>b.onclick=()=>{
        const draft=drafts[Number(b.dataset.draft)],raw=structuredClone(active.rules);
        const field=Object.keys(raw.fields).find(name=>draft.target.startsWith("fields."+name+".")&&draft.target.split(".").slice(1,-1).join(".")===name);
        const spec=raw.fields[field];
        if(spec&&draft.kind==="zero_pad")spec.normalise=[...(spec.normalise??[]),draft.change.add_step];
        else if(spec&&draft.kind==="code_table_entry"){
            const decode=(spec.normalise??[]).find(step=>step?.decode)?.decode;
            if(!raw.code_tables?.[decode]?.values){notify("Select the target code table in the editor.",true);}
            else raw.code_tables[decode].values[draft.change.code]=draft.change.meaning;
        }
        edit(raw);$("editor").open=true;form.candidate.focus();
    });
    async function submitted(p){
        setQuery("proposal",p.proposal_id);notify("Proposal sent to the Admin inbox.");
        await proposals();$("proposal-detail").scrollIntoView({block:"start"});
    }
    listen("rule-form","submit",async()=>{
        await submitted(await api("/api/proposals","POST",{text:form.candidate.value,kind:"json",base_hash:active.hash}));
    });
    const select=$("ml-case");
    async function rank(){
        const id=select.value,box=$("ml-results");box.textContent="Ranking unmapped fields…";$("replayed").textContent="";setQuery("case",id);
        const path=casePath(id)+"/aliases";
        const r=await api(path);
        if(select.value!==id)return;
        box.innerHTML=r.suggestions.map((s,i)=>`<div class="detail"><h3>${esc(s.finding_label)}</h3><p>${esc(s.reason)}</p>
        ${table(["Candidate field","Matched label","Similarity"],s.candidates.map(c=>[meta(c.field),esc(c.matched_label),esc(c.score)]),"No eligible candidates.")}
        ${s.recommended_field?`<button class="primary" id="ml-${i}">Propose ${esc(s.recommended_field)}</button>`:""}</div>`).join("")||empty("This case has no unmapped audit labels.");
        r.suggestions.forEach((s,i)=>listen("ml-"+i,"click",async()=>{await submitted(await api(path,"POST",{label:s.finding_label,field:s.recommended_field,run_id:r.run_id,result_hash:r.result_hash}));}));
    }
    listen("ml-case","change",rank);
    listen("run-replay","click",async()=>{
        const c=cases.find(x=>x.request_id===select.value);
        const d=await api("/api/runs/"+enc(c.run_id)+"/replay","POST");
        $("replayed").textContent=d.matches?"Replay matches the saved result.":"Replay differs · "+human(d.status);
    });
    await Promise.all([proposals(),cases.length?rank():Promise.resolve()]);
}
async function loadPage(){
    if(!root)return;
    try{await ({intake:batchIntake,review:batchReview,"source-review":review,rules:library,aliases:library,analytics,audit,replay:suggestions,approvals:admin}[page])();}
    catch(err){root.innerHTML=panel("Unable to load this page",`<p class="error">${esc(err.message)}</p><p>Use Refresh to try again.</p>`);}
}
listen("refresh","click",()=>page==="intake" && $("batch-history") ? batchHistory() : loadPage());
if(root){
    void loadPage();
    if(["source-review","source-intake","approvals"].includes(page)){
        setInterval(()=>{if(!document.hidden)void updates();},30000);
        document.addEventListener("visibilitychange",()=>{if(!document.hidden)void updates();});
    }
}

window.addEventListener("pageshow", event => { if(event.persisted) location.reload(); });
