"use strict";

const reviewColors = {
    pass: "#26705a", exception: "#aa5e24", automatic: "#69a28d",
    approved: "#355f7b", investigate: "#a85b25", trend: "#293f50"
};
const decisionCount = row => row.automatic + row.approved + row.investigate;
const reviewNumber = n => n.toLocaleString();
const reviewDate = iso => new Date(iso + "T00:00:00Z").toLocaleDateString(undefined,
    {month:"short", day:"numeric", timeZone:"UTC"});
const percent = (n, total) => total ? (100 * n / total).toLocaleString(undefined, {maximumFractionDigits:1}) + "%" : "—";

function reviewPie(title, subtitle, slices, unit, noData) {
    const total = slices.reduce((sum, s) => sum + s.count, 0);
    let angle = 0;
    const segments = slices.filter(s => s.count).map(s => {
        const start = angle;
        angle += 360 * s.count / total;
        return `${s.color} ${start}deg ${angle}deg`;
    });
    const legend = slices.map(s => `<li><i style="background:${s.color}"></i><span>${esc(s.label)}</span>
        <b>${reviewNumber(s.count)}</b><small>${percent(s.count,total)}</small></li>`).join("");
    const fill = total ? `background:conic-gradient(${segments.join(",")})` : "";
    return panel(title, `<p class="mini">${esc(subtitle)}</p><div class="review-pie" style="${fill}" aria-hidden="true">
        <div><strong>${reviewNumber(total)}</strong><span>${esc(unit)}</span></div></div>
        <ul class="review-key" aria-label="${esc(title)}">${legend}</ul>${total ? "" : empty(noData)}`);
}

function decisionTrend(history, period) {
    const visible = history.slice(-period);
    const moving = visible.map((_, i) => {
        const end = history.length - period + i + 1;
        return history.slice(end - 7, end).reduce((sum, day) => sum + decisionCount(day), 0) / 7;
    });
    const peak = Math.max(...visible.map(decisionCount), ...moving);
    const scale = Math.max(2, Math.ceil(peak / 2) * 2);
    const step = 560 / period;
    const x = i => 45 + step * (i + .5);
    const y = n => 156 - 134 * n / scale;
    const width = Math.min(36, step * .55);
    const grid = [0, scale / 2, scale].map(n => `<line x1="45" x2="605" y1="${y(n)}" y2="${y(n)}"/>
        <text x="37" y="${y(n)+4}" text-anchor="end">${n}</text>`).join("");
    const dates = [0, Math.floor(period / 2), period - 1].map((i,j) =>
        `<text x="${x(i)}" y="181" text-anchor="${["start","middle","end"][j]}">${esc(reviewDate(visible[i].date))}</text>`).join("");
    const bars = visible.map((d,i) => {
        const human = d.approved + d.investigate;
        return `<g><title>${esc(d.date)} · ${d.automatic} automatic, ${human} Checker decisions</title>
            <rect x="${x(i)-width/2}" y="${y(d.automatic)}" width="${width}" height="${y(0)-y(d.automatic)}" fill="${reviewColors.automatic}"/>
            <rect x="${x(i)-width/2}" y="${y(decisionCount(d))}" width="${width}" height="${y(d.automatic)-y(decisionCount(d))}" fill="${reviewColors.approved}"/></g>`;
    }).join("");
    const line = moving.map((n,i) => `${x(i)},${y(n)}`).join(" ");
    const graph = `<svg class="review-trend" viewBox="0 0 625 190" role="img" aria-label="Daily automatic and Checker decisions with a trailing seven-day average">
        <g class="chart-grid">${grid}${dates}</g>${bars}
        <polyline points="${line}" fill="none" stroke="${reviewColors.trend}" stroke-width="2.6" stroke-dasharray="6 4" stroke-linecap="round"/></svg>`;
    const counts = visible.map((d,i) => [esc(d.date), d.automatic, d.approved + d.investigate, moving[i].toFixed(1)]);
    return panel("Decision activity", `<p class="mini">Case decisions by day · UTC</p>
        <div class="trend-key"><span><i class="auto"></i>Automatic</span><span><i class="human"></i>Checker</span>
        <span><i class="average"></i>7-day average</span></div>${peak ? graph : empty("No decisions recorded in this period.")}
        <details><summary>View daily counts</summary>${table(["Date (UTC)","Automatic","Checker","7-day average"],counts)}</details>`);
}

function drawCheckerAnalytics(history) {
    const period = Number($("review-period").value);
    const days = history.slice(-period);
    const totals = {pass:0, exception:0, automatic:0, approved:0, investigate:0};
    const reasons = new Map();
    for (const day of days) {
        for (const key of Object.keys(totals)) totals[key] += day[key];
        for (const [reason,count] of Object.entries(day.causes)) reasons.set(reason, (reasons.get(reason) ?? 0) + count);
    }
    const cases = totals.pass + totals.exception;
    const slice = (label, key) => ({label, count:totals[key], color:reviewColors[key]});
    const causes = [...reasons].sort((a,b) => b[1]-a[1] || a[0].localeCompare(b[0]));
    const bars = causes.map(([reason,count]) => `<li><div><span>${esc(reason)}</span><b>${reviewNumber(count)}</b></div>
        <span class="reason-track" aria-hidden="true"><i style="width:${100*count/causes[0][1]}%"></i></span></li>`).join("");
    $("review-dates").textContent = reviewDate(days[0].date) + " – " + reviewDate(days.at(-1).date) + " · UTC";
    $("review-charts").innerHTML = stats([["Cases compared",reviewNumber(cases)],["Exception rate",percent(totals.exception,cases)],
        ["Automatic approvals",reviewNumber(totals.automatic)],["Checker decisions",reviewNumber(totals.approved+totals.investigate)]]) +
        '<div class="review-grid">' + decisionTrend(history,period) +
        reviewPie("Comparison verdicts","Latest saved comparison per batch",[slice("Pass","pass"),slice("Exception","exception")],
            "cases","No cases compared in this period.") +
        panel("Exception causes",`<p class="mini">Field checks flagged in those comparisons</p>${bars ? '<ul class="reason-bars">'+bars+'</ul>' : empty("No flagged field checks in this period.")}`) +
        reviewPie("Decision outcomes","Recorded on the day of the decision",[slice("Automatically approved","automatic"),
            slice("Checker approved","approved"),slice("Sent to investigate","investigate")],"decisions","No case decisions in this period.") + '</div>';
}

function pendingBatchCases(d) {
    if (!d.queue.length) return panel("Pending batch cases", empty("No uploaded batch cases are waiting for your decision."));
    const findings = ["reason","field"].map(key => panel("Findings by "+key, table(
        [key==="field" ? "Field" : "Reason","Findings","Affected cases"], d["findings_by_"+key].map(r =>
            [esc(r[key]),reviewNumber(r.finding_count),reviewNumber(r.case_count)]), "No outstanding findings."))).join("");
    return '<h2>Pending batch cases</h2><p class="mini">Uploaded CSV exceptions awaiting a Checker decision, across all dates.</p>' +
        stats([["Pending cases",d.pending_case_count],["Open batches",d.pending_batch_count],["Findings",d.finding_count]]) +
        panel("Cases awaiting review", '<div id="pending-case-table"></div><div class="row" id="pending-case-pager"></div>') +
        '<div class="review-findings">'+findings+'</div>';
}

function drawPendingCases(queue, pageIndex=0) {
    const pageSize = 15, start = pageIndex * pageSize;
    $("pending-case-table").innerHTML = table(["Request","Customer","Batch","Submitted","Findings"],queue.slice(start,start+pageSize).map(row => {
        const query = new URLSearchParams({batch:row.batch_id,comparison:row.comparison_id,case_index:String(row.case_index)});
        const link = `<a href="/workspace/checker/review?${esc(query.toString())}">${esc(row.request_id)}</a>`;
        return [link,esc(row.customer_id || "—"),meta(row.batch_id.slice(0,8)),esc(date(row.submitted_at)),reviewNumber(row.finding_count)];
    }));
    if (queue.length <= pageSize) return;
    $("pending-case-pager").innerHTML = `<button id="pending-prev" ${start ? "" : "disabled"}>Previous</button>
        <span>${start+1}–${Math.min(start+pageSize,queue.length)} of ${queue.length}</span>
        <button id="pending-next" ${start+pageSize>=queue.length ? "disabled" : ""}>Next</button>`;
    listen("pending-prev","click",() => drawPendingCases(queue,pageIndex-1));
    listen("pending-next","click",() => drawPendingCases(queue,pageIndex+1));
}

async function checkerAnalytics() {
    const selected = $("review-period")?.value ?? "7";
    const d = await api("/api/analytics/checker?scope=batches");
    root.innerHTML = `<section class="review-board"><div class="chart-toolbar"><div><h2>Batch reviews</h2>
        <p class="mini" id="review-dates"></p></div><label class="review-filter">Period
        <select id="review-period"><option value="7">Last 7 days</option><option value="30">Last 30 days</option></select></label></div>
        <div id="review-charts"></div></section><section class="review-source">${pendingBatchCases(d)}</section>`;
    if (d.queue.length) drawPendingCases(d.queue);
    $("review-period").value = selected;
    drawCheckerAnalytics(d.batch_activity);
    listen("review-period","change",() => drawCheckerAnalytics(d.batch_activity));
}
