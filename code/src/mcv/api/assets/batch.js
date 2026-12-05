const batchesApi="/api/batches";
const purposes=["source_request","actual_results"];
const batchPath=id=>batchesApi+"/"+enc(id);
const batchLabel=r=>`${r.names[0]} · ${date(r.at)} · ${r.id.slice(0,8)}`;
const batchHref=id=>`?batch=${enc(id)}`;
const decisionLabel=d=>d.checker==="checker-service" && d.choice==="Approve" ? "Auto-approved" : d.choice;
function rawTables(tables){
    return tables.map((t,i)=>panel(i===0?"Customer requests":"Recorded changes",
        `<p>${esc(t.name)} · ${esc(t.count)} rows${t.count>t.rows.length?` · first ${t.rows.length} shown`:""}</p>
        <div class="raw-csv">${table(t.headers,t.rows.map(row=>row.map(esc)))}</div>`)).join("");
}
async function batchHistory(){
    const box=$("batch-history");
    if(!box)return;
    const rows=await api(batchesApi);
    box.innerHTML=table(["Batch","Review status","Checker’s note"],rows.map(r=>[
        `<a href="${batchHref(r.id)}">${esc(batchLabel(r))}</a>`,tag(r.status),esc(r.note||"—")
    ]),"Submitted batches will appear here.");
}

async function batchIntake(){
    const selected=url.searchParams.get("batch");
    if(selected){
        document.querySelector(".page-heading h1").textContent="Submitted batch";
        document.querySelector(".page-heading p").innerHTML='<a class="back-inbox" href="/workspace/maker/intake">← My batches and uploads</a>';
        root.innerHTML='<div class="stack" id="batch-detail"></div>';
        await batchDetail(selected);
        return;
    }
    const pick=(name,title,hint)=>`<label class="batch-upload">${title}<input type="file" name="${name}" accept=".csv,text/csv" required><span class="mini">${hint}</span></label>`;
    root.innerHTML='<div class="stack">'+panel("Upload your two CSVs",`<form id="batch-form">
    <div class="batch-pair">${pick("source_request","What the customer requested","source_request.csv · One row per requested change.")}${pick("actual_results","What the Maker recorded","actual_results.csv · One row per completed change.")}</div>
    <p id="upload-status" role="status">Choose both files to submit the batch.</p>
    <details><summary>Sample CSV files</summary><p>Download the sample records, or use both files in the form. Upload UTF-8 CSVs up to 4 MiB combined.</p>
    <div class="row"><a download href="/assets/source_request.csv">source_request.csv</a><a download href="/assets/actual_results.csv">actual_results.csv</a></div></details>
    <div class="row"><button id="send-batch" class="primary" disabled>Send batch to Checker</button><button id="sample-batch" type="button">Use sample CSVs</button></div>
    <p class="feedback" role="alert"></p><div id="batch-receipt" role="status"></div></form>`)+
    '<div class="stack" id="file-preview"></div><details class="panel"><summary>Enter an assigned customer update</summary><div id="details-panel"></div></details>'+panel("My batches",'<div id="batch-history">Loading batches…</div>')+'<div class="stack" id="batch-detail"></div></div>';
    const form=$("batch-form");
    let key=crypto.randomUUID();
    async function payload(){
        if(purposes.reduce((sum,p)=>sum+form.elements[p].files[0].size,0)>4*1024*1024)
            throw new Error("The two CSV files must total 4 MiB or less.");
        return {submission_id:key,files:await Promise.all(purposes.map(async p=>({...await encodedFile(form.elements[p].files[0]),purpose:p})))};
    }
    function reset(){
        key=crypto.randomUUID();
        $("send-batch").disabled=true;
        $("upload-status").textContent="Choose both files to submit the batch.";
        $("batch-receipt").replaceChildren();$("file-preview").replaceChildren();form.querySelector(".feedback").textContent="";
    }
    async function previewFiles(){
        reset();
        const missing=purposes.filter(p=>!form.elements[p].files.length);
        if(missing.length){
            if(missing.length===1)$("upload-status").textContent=missing[0]==="source_request"?"Choose the customer requests CSV to continue.":"Choose the recorded changes CSV to continue.";
            return;
        }
        $("upload-status").textContent="Checking the CSV files…";
        const generation=key;
        try{
            const tables=await api(batchesApi+"/preview","POST",await payload());
            if(key!==generation)return;
            $("file-preview").innerHTML='<details class="panel"><summary>Preview uploaded rows</summary>'+rawTables(tables)+'</details>';
            $("upload-status").textContent="Both files are ready to send.";
            $("send-batch").disabled=false;
        } catch(err){if(key===generation){$("upload-status").textContent="Check the files before submitting.";form.querySelector(".feedback").textContent=err.message;}}
    }
    listen("batch-form","change",previewFiles);
    listen("sample-batch","click",async()=>{
        const samples=await Promise.all(purposes.map(async purpose=>{
            const name=purpose+".csv";
            const response=await fetch("/assets/"+name);
            if(!response.ok)throw new Error("Could not load "+name);
            return new File([await response.blob()],name,{type:"text/csv"});
        }));
        purposes.forEach((p,i)=>{
            const group=new DataTransfer();group.items.add(samples[i]);form.elements[p].files=group.files;
        });
        await previewFiles();
    });
    form.addEventListener("submit",async event=>{
        event.preventDefault();
        if($("send-batch").disabled)return;
        const controls=[...purposes.map(p=>form.elements[p]),$("sample-batch"),$("send-batch")];
        controls.forEach(el=>el.disabled=true);
        $("upload-status").textContent="Sending files for comparison…";
        try{
            const batch=await api(batchesApi,"POST",await payload());
            form.reset();reset();$("batch-detail").replaceChildren();
            $("batch-receipt").innerHTML=`<a href="${batchHref(batch.id)}">Batch submitted</a>. ${batch.status==="Approved"?"Every case passed and was approved automatically.":batch.status==="Waiting for review"?"Comparison complete. A Checker will review the exceptions.":esc(batch.status)}`;
            url.searchParams.delete("batch");history.replaceState(null,"",url);
            await batchHistory();
        }catch(err){
            form.querySelector(".feedback").textContent=err.message;
            if(form.elements.source_request.files.length)$("upload-status").textContent="Submission could not be confirmed. Retry with the same files.";
        }finally{
            controls.forEach(el=>el.disabled=false);
            $("send-batch").disabled=!purposes.every(p=>form.elements[p].files.length);
        }
    });
    await detailsForm();
    await batchHistory();
}

const csvCell=v=>/[",\r\n]/.test(v)?`"${String(v).replaceAll('"','""')}"`:String(v);
const csvText=(headers,rows)=>[headers,...rows].map(r=>r.map(csvCell).join(",")).join("\r\n")+"\r\n";
const base64Text=text=>{let bin="";for(const b of new TextEncoder().encode(text))bin+=String.fromCharCode(b);return btoa(bin);};
const DETAIL_CHOICES={CODE:["Mail","Email"],BOOLEAN:["Y","N"]};

function detailCsvs(req,entries){
    const requestRows=req.fields.map((f,i)=>[i+1,req.request_id,req.customer_id,f.section_name,f.field_code,f.field_label,"UPDATE",
        f.current_value,f.requested_value,f.data_type,1,0,f.supporting_document_required,i+1]);
    const at=new Date().toISOString().replace(/\.\d+Z$/,"Z");
    const resultRows=req.fields.map((f,i)=>[f,entries[i]]).filter(([,v])=>v!=="")
        .map(([f,v],i)=>[i+1,req.request_id,req.customer_id,at,"CHANGE",f.log_column,f.current_value,v]);
    const stamp=at.replace(/[-:TZ]/g,"").slice(0,14);
    return [
        {purpose:"source_request",name:`${req.request_id}-request-${stamp}.csv`,content:base64Text(csvText(
            ["request_change_id","request_id","customer_id","section_name","field_code","field_label","change_action","current_value",
             "requested_value","data_type","is_required","secondary_approval_required","supporting_document_required","sequence_number"],requestRows))},
        {purpose:"actual_results",name:`${req.request_id}-entered-${stamp}.csv`,content:base64Text(csvText(
            ["audit_event_id","request_id","company_id","event_timestamp","action_type","updated column","old_value","new_value"],resultRows))}];
}

async function detailsForm(){
    const box=$("details-panel");
    let req;
    try{req=await api("/api/maker/request");}
    catch(err){box.innerHTML=panel("Customer details",empty(err.message+" Use the CSV upload above."));return;}
    const input=(f,i)=>DETAIL_CHOICES[f.data_type]
        ?`<select name="entry-${i}" aria-label="New ${esc(f.field_label)}"><option value="">(not changed)</option>${DETAIL_CHOICES[f.data_type].map(o=>`<option${o===f.entered_value?" selected":""}>${esc(o)}</option>`).join("")}</select>`
        :`<input name="entry-${i}" aria-label="New ${esc(f.field_label)}" value="${esc(f.entered_value)}" maxlength="64" placeholder="(not changed)" autocomplete="off">`;
    box.innerHTML=panel("Customer details",`<p>${esc(req.customer_name)} · ${meta(req.customer_id)} · approved request ${meta(req.request_id)}</p>
        <p class="mini">Enter each value as you updated it in the system. A Checker compares what you enter with the approved request.</p>
        <form id="details-form">${table(["Field","Current value","Approved new value","Value you entered"],
            req.fields.map((f,i)=>[esc(f.field_label),meta(f.current_value),meta(f.requested_value),input(f,i)]))}
        <div class="row"><button class="primary">Send to Checker</button><button id="details-reset" type="button">Reset to my entries</button></div>
        <p class="feedback" role="alert"></p><div id="details-receipt" role="status"></div></form>`);
    listen("details-reset","click",()=>detailsForm());
    listen("details-form","submit",async(_,form)=>{
        form.querySelector(".feedback").textContent="";
        const entries=req.fields.map((_,i)=>form.elements["entry-"+i].value.trim());
        if(entries.every(v=>v===""))throw new Error("Enter at least one updated value.");
        const batch=await api(batchesApi,"POST",{submission_id:crypto.randomUUID(),files:detailCsvs(req,entries)});
        $("details-receipt").textContent="Submitted · "+batch.status;
        await batchHistory();await batchDetail(batch.id);
    });
}

async function batchReview(selected){
    const rows=await api(batchesApi);
    const pending=rows.filter(r=>r.status==="Waiting for review");
    const processing=rows.filter(r=>r.status==="Awaiting comparison");
    const done=rows.filter(r=>["Approved", "Investigate", "Needs correction"].includes(r.status));
    const id=selected||url.searchParams.get("batch")||pending[0]?.id;
    root.innerHTML='<div class="stack">'+panel("Waiting for review",pending.length?
        `<label>Choose a batch<select id="batch-select"><option value="">Select a batch</option>${pending.map(r=>`<option value="${esc(r.id)}">${esc(batchLabel(r))}</option>`).join("")}</select></label>`:
        empty("No batches have exceptions awaiting a Checker’s decision."))+
        (processing.length?panel("Awaiting comparison",table(["Batch","Submitted"],processing.map(r=>[esc(r.names.join(", ")),esc(date(r.at))]))):"")+
        '<div class="stack" id="batch-detail"></div>'+(done.length?`<details class="panel"><summary>Completed reviews (${done.length})</summary>${table(["Batch","Status","Note"],done.map(r=>[
            `<a href="${batchHref(r.id)}">${esc(batchLabel(r))}</a>`,tag(r.status),esc(r.note||"—")]))}</details>`:"")+"</div>";
    listen("batch-select","change",(_,el)=>{if(el.value)return batchDetail(el.value);$("batch-detail").replaceChildren();++batchGeneration;});
    if(id&&rows.some(r=>r.id===id)){
        if($("batch-select"))$("batch-select").value=pending.some(r=>r.id===id)?id:"";
        await batchDetail(id);
    }
}

let batchGeneration=0;
async function batchDetail(id){
    const generation=++batchGeneration,box=$("batch-detail");
    box.textContent="Opening batch…";
    setQuery("batch",id);
    let d;
    try {
        d = await api(batchPath(id));
    } catch (err) {
        if(generation===batchGeneration && box.isConnected)
            box.innerHTML=panel("Batch could not be opened",`<p class="error">${esc(err.message)}</p><p>Use Refresh to retry.</p>`);
        return;
    }
    if(generation!==batchGeneration||!box.isConnected)return;
    const pending=d.status==="Waiting for review";
    const records=rawTables(d.tables);
    if(role!=="checker" || !d.comparison){
        const decisions = (d.case_decisions || []).map(item => [esc(item.request_id), esc(item.customer_id), tag(decisionLabel(item)), esc(item.note || "—")]);
        box.innerHTML=panel("Review status",`${tag(d.status)} <p>${esc(d.note)}</p>`+
            (decisions.length ? table(["Request","Customer","Decision","Checker’s note"], decisions) : ""))+'<details class="panel"><summary>Original CSV records</summary>'+records+'</details>';
        return;
    }
    const comparison=d.comparison;
    const saved = new Map((d.case_decisions || []).map(item => [JSON.stringify([item.request_id,item.customer_id]),item]));
    const current = comparison.case_review_version === 2;
    box.innerHTML=panel("Comparison",`<p>${esc(d.names[0])} and ${esc(d.names[1])}</p>
        <p>Batch verdict · ${tag(comparison.verdict || (comparison.exceptions ? "EXCEPTION" : "PASS"))}</p>
        ${current ? "" : '<p class="mini">Historical value-only comparison. Evidence was not checked in this run.</p>'}
        ${stats([["Cases",comparison.requests],["PASS",comparison.requests-comparison.exceptions],["EXCEPTION",comparison.exceptions]])}
        <p id="case-progress"></p>
        <label>Show requests<select id="batch-filter">${pending&&current?'<option value="undecided">Needs my decision</option>':""}<option value="all">All requests</option><option value="exceptions">With exceptions only</option></select></label>
        <div id="batch-rows"></div><div class="row" id="batch-pager"></div>`) +
        (pending ? "" : panel("Review status",`${tag(d.status)} <p>${esc(d.note)}</p>`));
    box.insertAdjacentHTML("beforeend", '<details class="panel"><summary>Original CSV records</summary>'+records+'</details>');
    let pageIndex=0;
    function renderRows(){
        const filter=$("batch-filter").value;
        const cases=comparison.cases.filter(c=>filter==="all" || (!c.matches && (filter==="exceptions" || !saved.has(JSON.stringify([c.request_id,c.customer_id])))));
        pageIndex=Math.min(pageIndex,Math.max(0,Math.ceil(cases.length/15)-1));
        const renderValues=(values,missing)=>values.length?values.map(v=>`<div><span class="csv-value">${esc(v.value===""?"(empty cell)":v.value)}</span> <span class="mini">· row ${esc(v.row)}</span></div>`).join(""):missing;
        const visible = cases.slice(pageIndex*15,pageIndex*15+15);
        $("case-progress").textContent=current ? `${comparison.requests-saved.size} awaiting a decision · ${saved.size} of ${comparison.requests} cases reviewed` : "";
        $("batch-rows").innerHTML=visible.map((c,i)=>{
            const verdict=c.verdict || (c.matches?"PASS":"EXCEPTION");
            const decision=saved.get(JSON.stringify([c.request_id,c.customer_id]));
            const issues=[...new Set(c.fields.filter(f=>f.verdict==="EXCEPTION" || (!f.verdict&&f.status!=="Match"))
                .map(f=>f.status==="Match"?"Evidence missing or invalid":f.status))];
            const rows=c.fields.map(f=>{
                const findings=f.findings || [];
                const exceptions=findings.map(item=>{
                    const location=[item.side, item.row ? "CSV row "+item.row : ""].filter(Boolean).join(" · ");
                    return `<li><strong>${esc(item.reason)}</strong> · ${esc(item.detail)}
                        <br><small>${esc([location,item.rule].filter(Boolean).join(" · "))}</small></li>`;
                }).join("");
                const evidence=(f.evidence || []).map(e=>{
                    const documents=e.documents.map(doc=>`${esc(doc.document_ref)} · ${esc(doc.status)}`).join(", ");
                    return `<div>${e.verdict==="PASS"?"Evidence verified · ":""}${esc(e.source)} · ${tag(e.verdict)} ${documents}</div>`;
                }).join("");
                const rules=[f.rule_applied,...new Set((f.evidence || []).map(e=>e.rule))];
                return [esc(f.field),renderValues(f.expected,"No request row"),renderValues(f.actual,"No result row"),
                    rules.map(esc).join("<br>"),tag(f.verdict || (f.status==="Match"?"PASS":"EXCEPTION")),
                    (exceptions ? `<ol aria-label="Field exceptions">${exceptions}</ol>` : esc(f.reason))+evidence];
            });
            let action="";
            if(decision) action=`<p>Decision · ${tag(decisionLabel(decision))} · ${esc(decision.checker)} · ${esc(date(decision.at))}</p><p>${esc(decision.note)}</p>`;
            else if(pending && current && verdict==="EXCEPTION") action=`<form id="case-decision-${i}"><p>Approve to accept this exception. Choose Investigate if it needs follow-up.</p><label>Decision note <span class="mini">(required)</span><textarea name="note" maxlength="600" rows="2"></textarea></label>
                <div class="row"><button class="primary" value="Approve">Approve</button><button value="Investigate">Investigate</button></div><p class="feedback" role="alert"></p></form>`;
            return `<details class="detail"><summary>${esc(c.request_id)} · ${esc(c.customer_id || "No customer ID")} · ${tag(verdict)}${decision ? " · "+esc(decisionLabel(decision)) : ""}${issues.length?`<span class="case-issue">${esc(issues.join(" · "))}</span>`:""}</summary>
                ${table(["Field","Expected value","Actual value","Rule applied","Result","Reason"],rows)}${action}</details>`;
        }).join("") || empty("No requests in this view.");
        visible.forEach((c,i)=>listen("case-decision-"+i,"submit",async(e,form)=>{
            const choice=e.submitter.value,note=form.elements.note.value.trim();
            if(!note && (choice==="Investigate" || c.verdict==="EXCEPTION"))throw new Error("Add a reason for this decision.");
            const response=await api(batchPath(id)+"/case-decisions","POST",{request_id:c.request_id,customer_id:c.customer_id,comparison_id:d.comparison_id,choice,note});
            if(generation!==batchGeneration || !box.isConnected)return;
            if(response.status==="Waiting for review"){
                const latest=await api(batchPath(id));
                if(generation!==batchGeneration || !box.isConnected)return;
                for(const item of latest.case_decisions)saved.set(JSON.stringify([item.request_id,item.customer_id]),item);
                renderRows();
            } else await batchReview(id);
            notify("Case decision recorded.");
        }));
        $("batch-pager").innerHTML=cases.length>15?`<button id="batch-prev" ${pageIndex===0?"disabled":""}>Previous</button><span>Page ${pageIndex+1} of ${Math.ceil(cases.length/15)}</span><button id="batch-next" ${(pageIndex+1)*15>=cases.length?"disabled":""}>Next</button>`:"";
        listen("batch-prev","click",()=>{pageIndex--;renderRows();});listen("batch-next","click",()=>{pageIndex++;renderRows();});
    }
    const target = url.searchParams.get("case_index");
    const index = target !== null && /^\d+$/.test(target) ? Number(target) : -1;
    const openCase = url.searchParams.get("comparison") === d.comparison_id && index >= 0 && index < comparison.cases.length;
    if (openCase){$("batch-filter").value="all";pageIndex=Math.floor(index/15);}
    listen("batch-filter","change",()=>{pageIndex=0;renderRows();});renderRows();
    if (openCase) {
        const detail = $("batch-rows").children[index % 15];
        detail.open = true;
        detail.querySelector("summary").focus();
    }
}
