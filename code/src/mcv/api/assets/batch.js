const batchesApi="/api/batches";
const purposes=["source_request","actual_results"];
const batchPath=id=>batchesApi+"/"+enc(id);
const batchLabel=r=>`${r.names[0]} · ${date(r.at)} · ${r.id.slice(0,8)}`;
const batchHref=id=>`?batch=${enc(id)}`;
function rawTables(tables){
    return tables.map((t,i)=>panel(i===0?"Source request":"Audit event",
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
    const pick=(name,title,hint)=>`<label class="batch-upload">${title}<input type="file" name="${name}" accept=".csv,text/csv" required><span class="mini">${hint}</span></label>`;
    root.innerHTML='<div class="stack"><div id="details-panel"></div><details class="panel"><summary>Upload CSV files instead</summary>'+panel("Batch files",`<form id="batch-form">
    <div class="batch-pair">${pick("source_request","Source requests CSV","One row per requested change.")}${pick("actual_results","Actual results CSV","One row per recorded audit event.")}</div>
    <details><summary>Sample CSV files</summary><p>Download the sample records, or use both files in the form. Upload UTF-8 CSVs up to 4 MiB combined.</p>
    <div class="row"><a download href="/assets/source_request.csv">source_request.csv</a><a download href="/assets/actual_results.csv">actual_results.csv</a></div></details>
    <div class="row"><button class="primary">Send batch to Checker</button><button id="sample-batch" type="button">Use sample CSVs</button></div>
    <p class="feedback" role="alert"></p><div id="batch-receipt" role="status"></div></form>`)+
    '<div class="stack" id="file-preview"></div></details>'+panel("My batches",'<div id="batch-history">Loading batches…</div>')+'<div class="stack" id="batch-detail"></div></div>';
    const form=$("batch-form");
    let key=crypto.randomUUID();
    async function payload(){
        if(purposes.reduce((sum,p)=>sum+form.elements[p].files[0].size,0)>4*1024*1024)
            throw new Error("The two CSV files must total 4 MiB or less.");
        return {submission_id:key,files:await Promise.all(purposes.map(async p=>({...await encodedFile(form.elements[p].files[0]),purpose:p})))};
    }
    function reset(){
        key=crypto.randomUUID();
        $("batch-receipt").replaceChildren();$("file-preview").replaceChildren();form.querySelector(".feedback").textContent="";
    }
    async function previewFiles(){
        reset();
        if(!purposes.every(p=>form.elements[p].files.length))return;
        const generation=key;
        try{
            const tables=await api(batchesApi+"/preview","POST",await payload());
            if(key===generation)$("file-preview").innerHTML=rawTables(tables);
        } catch(err){if(key===generation)form.querySelector(".feedback").textContent=err.message;}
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
    listen("batch-form","submit",async()=>{
        const batch=await api(batchesApi,"POST",await payload());
        form.reset();reset();$("batch-receipt").textContent="Batch sent. Awaiting Checker review.";
        await batchHistory();await batchDetail(batch.id);
    });
    await detailsForm();
    await batchHistory();
    if(url.searchParams.get("batch"))await batchDetail(url.searchParams.get("batch"));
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
    catch(err){box.innerHTML=panel("Customer details",empty(err.message+" Use the CSV upload below."));return;}
    const input=(f,i)=>DETAIL_CHOICES[f.data_type]
        ?`<select name="entry-${i}" aria-label="New ${esc(f.field_label)}"><option value="">(not changed)</option>${DETAIL_CHOICES[f.data_type].map(o=>`<option${o===f.entered_value?" selected":""}>${esc(o)}</option>`).join("")}</select>`
        :`<input name="entry-${i}" aria-label="New ${esc(f.field_label)}" value="${esc(f.entered_value)}" maxlength="64" placeholder="(not changed)" autocomplete="off">`;
    box.innerHTML=panel("Customer details",`<p>${tag(req.label)} ${esc(req.customer_name)} · ${meta(req.customer_id)} · approved request ${meta(req.request_id)}</p>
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
        $("details-receipt").textContent="Sent. Awaiting Checker review.";
        await batchHistory();await batchDetail(batch.id);
    });
}

async function batchReview(selected){
    const rows=await api(batchesApi);
    const pending=rows.filter(r=>r.status==="Awaiting check"),done=rows.filter(r=>r.status!=="Awaiting check");
    const id=selected||url.searchParams.get("batch")||pending[0]?.id;
    root.innerHTML='<div class="stack">'+panel("Waiting for review",pending.length?
        `<label>Choose a batch<select id="batch-select"><option value="">Select a batch</option>${pending.map(r=>`<option value="${esc(r.id)}">${esc(batchLabel(r))}</option>`).join("")}</select></label>`:
        empty("No batches are waiting. New submissions appear here after the Maker sends both CSVs."))+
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
    const d=await api(batchPath(id));
    if(generation!==batchGeneration||!box.isConnected)return;
    setQuery("batch",id);
    const pending=d.status==="Awaiting check";
    const records=rawTables(d.tables);
    if(role!=="checker" || !d.comparison){
        box.innerHTML=records+panel("Review status",`${tag(d.status)} <p>${esc(d.note)}</p>`+
            (role==="checker"&&pending?'<button class="primary" id="run-comparison">Run comparison</button>':""));
        listen("run-comparison","click",async()=>{
            await api(batchPath(id)+"/compare","POST");
            if(generation===batchGeneration)await batchDetail(id);
        });
        return;
    }
    const comparison=d.comparison;
    box.innerHTML=panel("Comparison",`<p>${esc(d.names[0])} and ${esc(d.names[1])}</p>
        ${stats([["Requests",comparison.requests],["Matched",comparison.requests-comparison.exceptions],["With exceptions",comparison.exceptions]])}
        <label>Show requests<select id="batch-filter"><option value="all">All requests</option><option value="exceptions">With exceptions only</option></select></label>
        <div id="batch-rows"></div><div class="row" id="batch-pager"></div>`) +
        (pending&&role==="checker"?panel("Batch decision",`<form id="batch-decision">
        ${comparison.exceptions?'<p>Send the exceptions to the Maker for correction.</p>':""}
        <label>Note to Maker <span class="mini">(required for corrections)</span><textarea name="note" maxlength="600" rows="2"></textarea></label>
        <div class="row"><button class="primary" value="Approved" ${comparison.exceptions?"disabled":""}>Approve batch</button>
        <button value="Needs correction">Request correction</button></div><p class="feedback" role="alert"></p></form>`):
        panel("Review status",`${tag(d.status)} <p>${esc(d.note)}</p>`));
    box.insertAdjacentHTML("beforeend", '<details class="panel"><summary>Original CSV records</summary>'+records+'</details>');
    let pageIndex=0;
    function renderRows(){
        const cases=$("batch-filter").value==="all"?comparison.cases:comparison.cases.filter(c=>!c.matches);
        const renderValues=values=>values.length?values.map(v=>`<div>${esc(v.value===""?"(empty)":v.value)} <span class="mini">· row ${esc(v.row)}</span></div>`).join(""):"—";
        $("batch-rows").innerHTML=cases.slice(pageIndex*15,pageIndex*15+15).map(c=>`<details class="detail"><summary>${esc(c.request_id)} ${c.customer_id?" · "+esc(c.customer_id):""} · ${c.matches?"Matched":"Exception"}</summary>
        ${table(["Field","Requested","Actual","Result"],c.fields.map(f=>[esc(f.field),renderValues(f.expected),renderValues(f.actual),tag(f.status)]))}</details>`).join("")||empty("No requests in this view.");
        $("batch-pager").innerHTML=cases.length>15?`<button id="batch-prev" ${pageIndex===0?"disabled":""}>Previous</button><span>Page ${pageIndex+1} of ${Math.ceil(cases.length/15)}</span><button id="batch-next" ${(pageIndex+1)*15>=cases.length?"disabled":""}>Next</button>`:"";
        listen("batch-prev","click",()=>{pageIndex--;renderRows();});listen("batch-next","click",()=>{pageIndex++;renderRows();});
    }
    listen("batch-filter","change",()=>{pageIndex=0;renderRows();});renderRows();
    listen("batch-decision","submit",async(e,form)=>{
        const status=e.submitter.value,note=form.elements.note.value.trim();
        if(status==="Needs correction"&&!note)throw new Error("Tell the Maker what needs correcting.");
        await api(batchPath(id)+"/decision","POST",{status,note});await batchReview(id);notify("Decision recorded.");
    });
}
