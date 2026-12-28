const $ = (id) => document.getElementById(id),
  esc = (x) =>
    String(x ?? "—").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";"),
  money = (x) =>
    x == null || !Number.isFinite(x)
      ? "Unknown"
      : "$" + x.toLocaleString("en-US", { maximumFractionDigits: 12 }),
  entries = Object.entries;
const secret = location.hash.slice(1) || sessionStorage.getItem("session");
sessionStorage.setItem("session", secret);
history.replaceState(null, "", "/");
let current, timer, paused = false, generation = 0;
async function call(op, obj = {}) {
  let r = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Session": secret },
    body: JSON.stringify({ op, id: current?.id, rev: current?.rev, ...obj }),
  });
  let v = await r.json();
  if (!r.ok) throw Error(v.error || "Request failed");
  return v;
}
function fail(e) {
  $("notice").textContent = e.message || "Check the selected inputs.";
}
function bind(id, fn) {
  if ($(id))
    $(id).onclick = async () => {
      try {
        $("notice").textContent = "";
        await fn();
      } catch (e) {
        fail(e);
      }
    };
}
function table(head, rows) {
  return (
    '<div class="scroll" tabindex="0"><table><thead><tr>' +
    head.map((h) => "<th>" + esc(h) + "</th>").join("") +
    "</tr></thead><tbody>" +
    rows
      .map(
        (row) =>
          "<tr>" + row.map((c) => "<td>" + esc(c) + "</td>").join("") + "</tr>",
      )
      .join("") +
    "</tbody></table></div>"
  );
}
function baselineView(a, b) {
  const coverage = n => n == null ? "Unknown" : n + " / " + b.requests;
  const partial = [b.traced_requests, b.timed_requests].some(n => n != null && n < b.requests);
  return "<section><h2>" + (a.historical ? "Historical evidence" : "Final answers only") +
    "</h2><p>" + [a.source, a.revision, a.as_of].filter(Boolean).map(esc).join(" · ") +
    "</p><p>Read-only baseline. No model choice or investment decision is available.</p>" +
    (partial ? "<p><strong>Incomplete coverage.</strong> Totals cover recorded calls only.</p>" : "") +
    (b.truncated_calls ? "<p><strong>Output limit reached.</strong> Check the final answer before grading.</p>" : "") +
    (a.historical ? "<p>Published prices are excluded. Grade counts describe this benchmark only.</p>" : "") +
    tiles({"Requests": b.requests, "Accepted": b.accepted, "Model calls": b.calls, "Truncated calls": b.truncated_calls,
      "Requests traced": coverage(b.traced_requests), "Requests timed": coverage(b.timed_requests),
      "Input tokens": b.input_tokens, "Output tokens": b.output_tokens,
      "Observed USD": money(b.usd), "Elapsed ms": b.ms, "Score": b.score});
}
function tiles(obj) {
  return (
    '<div class="grid">' +
    entries(obj)
      .map(
        ([k, v]) =>
          "<article><small>" +
          esc(k) +
          "</small><b>" +
          esc(v) +
          "</b></article>",
      )
      .join("") +
    "</div>"
  );
}
function download(data, name, type = "application/json") {
  let link = document.createElement("a");
  link.href = URL.createObjectURL(
    new Blob(
      [type === "application/json" ? JSON.stringify(data, null, 2) : data],
      { type },
    ),
  );
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 5000);
}
function line(title, items) {
  let max = Math.max(...items.map((x) => x[1] || 0));
  return (
    "<h3>" +
    esc(title) +
    "</h3>" +
    items
      .map(
        ([k, v]) =>
          "<p>" +
          esc(k) +
          " · " +
          money(v) +
          (v == null ? "" : '<span class="strip" style="width:' +
          (max ? (100 * v) / max : 0) + '%"></span>') + "</p>",
      )
      .join("")
  );
}
async function home(empty = null) {
  generation++;
  clearTimeout(timer);
  current = empty;
  $("view").innerHTML = "";
  let a = await call("list");
  $("home").innerHTML =
    '<section><h2>New assessment</h2><p>Import a read-only summary, use a redacted owner recording or connect to a test application. Opening a project makes no model calls.</p><div class="grid"><label>Project ID<input id="title" required placeholder="Short label without spaces"></label><label>Recorded runs or scope<input type="file" id="file" accept=".json"></label></div><div class="row"><button id="new">New assessment</button><button id="import" class="primary">Import recorded runs</button><button id="connect" ' +
    (a.connected ? "" : "disabled") +
    ">Test connection</button><button id=cancel hidden>Cancel discovery</button></div><small>" +
    (a.connected
      ? "Reads permissions and stage metadata only."
      : "For live testing, launch with --source and your authorised UAT adapter URL.") +
    "</small></section><section><h2>Resume</h2>" +
    a.projects
      .map(
        (p, i) =>
          '<p><button id="pr' +
          i +
          '">' +
          esc(p.title) +
          "</button> · Revision " +
          p.rev + " · " + esc(p.source) + " · " + esc(p.state) +
          " · " + esc(p.next) + (p.recovered ? " · Recovered" : "") +
          " · " +
          new Date(p.updated * 1000).toLocaleString() +
          "</p>",
      )
      .join("") +
    "<small>" +
    esc(a.storage) +
    "</small></section>";
  a.projects.forEach((p, i) =>
    bind("pr" + i, async () => show(await call("open", { id: p.id }))),
  );
  if (empty) {
    $("title").value = empty.title;
    $("title").readOnly = true;
    $("new").textContent = "All assessments";
    $("view").innerHTML = "<p>Draft saved locally. Attach an owner recording or test the connection.</p>" +
      '<button id="discard">Remove draft</button>';
    bind("discard", async () => {
      if (confirm("Remove draft?")) { await call("delete"); await home(); }
    });
  }
  bind("new", async () => home(empty ? null : await call("new", { title: $("title").value })));
  bind("connect", async () => {
    const request = crypto.randomUUID();
    $("cancel").hidden = false;
    $("connect").disabled = true;
    bind("cancel", () => call("cancel", {request}));
    let p;
    try {
      p = await call("connect", { request, title: $("title").value, attach: empty?.id });
    } finally {
      if ($("cancel")) $("cancel").hidden = true;
      if ($("connect")) $("connect").disabled = false;
    }
    if (p.notice) throw Error(p.notice);
    show(p);
  });
  bind("import", async () => {
    let file = $("file").files[0];
    if (!file) throw Error("Choose a recording from your application.");
    const result = await call("import", {
      title: $("title").value,
      text: await file.text(), attach: empty?.id,
    });
    if (result.notice) throw Error(result.notice);
    show(result);
  });
}
function reviewTransfer({ id, evidence, result }) {
  const scope = evidence.scope,
    proposed = result.candidate;
  const details = proposed
    ? Object.entries(scope.plans[proposed]).flatMap(([group, bindings]) =>
        Object.entries(bindings)
          .filter(
            ([stage, model]) =>
              scope.plans[scope.incumbent][group][stage] !== model,
          )
          .map(([stage, model]) => [
            group,
            stage,
            scope.plans[scope.incumbent][group][stage],
            model,
          ]),
      )
    : [];
  const qualified = result.status === "qualified";
  const gain = qualified
    ? result.validation[scope.incumbent].usd_per_accepted -
      result.validation[proposed].usd_per_accepted
    : null;
  return (
    "<h3>Review before sending · Routing Decider</h3><p>Plan " +
    esc(id) +
    " · " +
    esc(scope.revision) +
    " · " +
    esc(scope.source) +
    " · " +
    esc(scope.as_of) +
    "</p>" +
    (result.handoff
      ? "<h4>Evidence for the receiving team</h4><p>Pricing revision · " +
        esc(result.handoff.pricing_revision) +
        ". Direct amounts and metered amounts are supplied by the application. Verify them against owner billing.</p>" +
        table(["Phase", "Requests", "Direct amounts", "Priced from usage", "Missing charges",
               "Model calls missing usage", "Missing evaluation costs", "Input tokens", "Output tokens"],
          ["selection", "holdout"].map(k => {
            const a = result.handoff[k];
            return [k, a.requests, a.direct_amounts, a.metered_amounts, a.missing_amounts,
                    a.incomplete_usage, a.missing_evaluation, a.input_tokens ?? "Unknown", a.output_tokens ?? "Unknown"];
          }))
      : "<p>Pricing revision unavailable in this recording. Confirm the source before relying on the amounts.</p>") +
    (result.entry
      ? "<p>One entry observation per request · " + esc(result.entry.source) + " / " +
        esc(result.entry.revision) + " · " + esc(result.entry.mode) +
        ". Owner evidence, independently checked for consistency. Single model · " +
        esc(result.entry.single_status) + ".</p>" +
        table(["Comparison", "Execution saving / accepted"],
          entries(result.entry.savings_per_accepted).map(([k, v]) =>
            [k.replaceAll("_", " "), v == null ? "Unavailable" : money(v)])) +
        table(["Plan", "Class", "Defaulted", "Retries", "Fallbacks", "USD / accepted"],
          entries(result.validation).flatMap(([name, v]) => entries(v.groups).map(([g, row]) =>
            [name,g,row.defaulted,row.retries,row.fallbacks,money(row.usd_per_accepted)]))) +
        "<p>Includes entry event IDs, class labels, source, revision, default reasons and any supplied reference or cohort IDs.</p>"
      : "<p>Legacy request groups. Entry classification is unverified. Supply entry observations before recommending class-based routing.</p>") +
    (details.length
      ? table(["Group", "Binding", "Current", "Proposed"], details)
      : "<p>No changed bindings.</p>") +
    (qualified
      ? "<p>Execution reduction vs current · " +
        money(gain) +
        " per accepted answer. Best fixed plan · " +
        esc(result.fixed) +
        ". Review setup, future evaluation and upkeep separately.</p>"
      : "<p>Diagnostics only. Resolve missing or failed evidence upstream.</p>") +
    "<p>Use opaque IDs only. Excludes prompts, responses and credentials. Use Save assessment for separate installations.</p>"
  );
}
function shortlist(report) {
  const c = report.coverage;
  const roles = {current: "Current", no_routing: report.entry ? "Single model" : "Legacy baseline", best_fixed: "Best fixed",
    best_variable: "Best variable", candidate: "Selected"};
  return '<h3>Selection · ' + esc(report.status.replaceAll("_", " ")) +
    '</h3><p>' + esc(report.objective) + '. ' + c.observed + ' observed, ' +
    c.untested + ' untested, ' + c.incomplete.length + ' incomplete. ' +
    'Only matched holdout results can qualify a candidate.</p>' +
    table(["Rank", "Plan", "Roles", "USD / accepted", "Selection checks"],
      report.plans.map(v => [v.position ?? "Excluded", v.plan,
        v.roles.map(k => roles[k]).join(" · ") || (v.fixed ? "Fixed" : "Variable"),
        money(v.usd_per_accepted), v.errors.join(", ") || "Passed"])) +
    '<details><summary>Model assignments and charge breakdown</summary>' +
    table(["Plan", "Request group", "Binding", "Deployment"],
      report.plans.flatMap(v => entries(v.assignments).flatMap(([g,m]) =>
        entries(m).map(([slot, model]) => [v.plan, g, slot, model])))) +
    table(["Plan", "Charge", "USD / accepted"],
      report.plans.flatMap(v => entries(v.execution).map(([k,n]) =>
        [v.plan, k, money(n)]))) +
    '<p>Failed attempts count towards execution. Grading and investment are separate.</p></details>';
}
function inspectCase(d) {
  const s = d.scope;
  const ids = [...new Set([...d.selection, ...d.holdout].map(x => x.case))];
  if (!ids.length) return;
  const picker = $("caseId");
  const prior = picker.value;
  picker.replaceChildren(...ids.map(id => new Option(id, id)));
  const failed = d.selection.find(x => !x.accepted || Object.values(x.checks).includes(false));
  picker.value = ids.includes(prior) ? prior : failed?.case ?? ids[0];
  picker.onchange = () => {
    const id = picker.value;
    const phase = Object.hasOwn(s.cases.selection, id) ? "selection" : "holdout";
    const group = s.cases[phase][id], entry = s.entry?.events[id], r = d.packet?.result;
    const cases = d[phase].filter(x => x.case === id);
    const roles = {Current: s.incumbent, Single: s.no_routing, Fixed: r?.fixed, Optimized: r?.optimized, Selected: r?.candidate};
    $("caseTrace").innerHTML = tiles({"Phase":phase, "Assigned class":group, "Observed label":entry?.label,
      "Default reason":entry?.reason || "None", "Evaluation cohort":entry?.cohort, "Reference":entry?.reference,
      "Entry observation":entry?.id, "Entry ms":entry?.ms, "Observed":entry?.at, "Entry cost":entry?.basis === "included" ? "Included" : money(entry?.usd)}) +
      table(["Plan", "Role", "Final grade", "Failed checks", "Result", "Observed at"], cases.map(x =>
        [x.plan, entries(roles).filter(([,k])=>k===x.plan).map(([k])=>k).join(" · ") || "Alternative",
         x.score, entries(x.checks).filter(([,ok])=>!ok).map(([k])=>k).join(", ") || "None",
         x.accepted ? "Accepted" : "Rejected", x.observed_at])) +
      table(["Plan","Stage","Approved","Observed","Attempt","Outcome"], cases.flatMap(x =>
        x.attempts.map(a => [x.plan,a.stage,s.plans[x.plan][group][s.stages[a.stage].binding],
          a.deployment,a.id,a.kind+" · "+a.status])).slice(0,500));
  };
  picker.onchange();
}

function decisionReview(s, r) {
  const fixed = s.plans[r.fixed], candidate = s.plans[r.candidate];
  const costs = r.entry?.savings_per_accepted;
  const roles = [["Current",s.incumbent],["Single model",s.no_routing],
                 ["Global fixed",r.fixed],["Optimized Routing",r.optimized]];
  return '<section id="outcome"><div class="over">Matched validation · execution only</div>' +
    '<h2>' + (r.status === "qualified" ? "Review the qualified plan" :
              r.status === "no_gain" ? "Keep the current assignment" : "Resolve the failed checks") +
    '</h2><p>Investment still needs separate review in Routing Decider.</p>' +
    tiles({"Nominated": r.candidate, "Saving vs current / accepted": money(costs?.current_to_candidate),
      "Optimized vs fixed / accepted": money(costs?.fixed_to_optimized)}) +
    table(["Comparison","Plan","USD / accepted","Checks"], roles.map(([role,k]) =>
      [role,k,money(r.validation[k]?.usd_per_accepted),r.validation[k]?.errors.join(" · ") ||
        (r.validation[k] ? "Passed" : role==="Single model" ? r.single_status : "Unmeasured")])) +
    (candidate ? table(["Class","Stage","Current","Global fixed","Nominated","Change vs current / fixed"],
      entries(candidate).flatMap(([g, row]) => entries(s.stages).filter(([,stage])=>stage.binding)
        .map(([name,stage]) => {
          const slot = stage.binding, cur = s.plans[s.incumbent][g][slot], alt = fixed?.[g][slot];
          return [g,name,cur,alt,row[slot], (row[slot]===cur?"Same":"Changed")+" / "+
                  (alt == null ? "Unknown" : row[slot]===alt?"Same":"Changed")];
        }))) : "") +
    '<p>Review the grade and any rejected alternatives under Inspect results.</p></section>';
}

function impactView(v) {
  if (!v) return "";
  return '<h3>Retest scope</h3><p>Original nomination ' + esc(v.previous) +
    '. Your original remains saved. Changed requests need all stages and a new final grade.</p>' +
    tiles({"Selection reused": v.reused, "Selection to rerun": v.rerun.length,
           "New holdout cases": v.fresh_cases, "Prior spend in evidence": money(v.previous_usd)}) +
    '<details><summary>Why retest these requests?</summary>' +
    table(["Case","Class","Plan","Reason"],v.rerun.slice(0,200).map(x=>[x.case,x.group,x.plan,x.reason])) +
    '</details>';
}

function comparison(packet, ranking) {
  let { result: r, evidence: e } = packet,
    s = e.scope,
    win = r.candidate;
  const legacyVariable = !r.entry && r.holdout.some(k =>
    Object.values(s.plans[k]).some(m => entries(m).some(([slot, model]) =>
      model !== Object.values(s.plans[k])[0][slot])));
  let rows = Object.entries(r.validation),
    points = rows
      .map(([name, v]) => [
        name,
        v.usd_per_accepted,
        Object.values(v.groups).map((g) => g.score),
      ])
      .filter((x) => x[1] != null && x[2].length);
  let max = Math.max(...points.map((x) => x[1]), 1e-9),
    top = Math.max(...points.flatMap((x) => x[2]), 1e-9);
  return (
    decisionReview(s, r) +
    '<section><div class="over">Execution cost · ' +
    (ranking.coverage.exhaustive
      ? "All permitted assignments measured"
      : "Limited selection coverage") +
    "</div><h2>" +
    esc(r.status) +
    " · " +
    esc(win) +
    '</h2><p class="' +
    (r.status === "qualified" ? "good" : "warn") +
    '">' +
    esc(
      r.reasons.join(" · ") ||
        "Quality and service checks passed. Investment still needs review.",
    ) +
    "</p>" +
    tiles({
      Current: s.incumbent,
      "No routing": s.no_routing,
      "Best fixed": r.fixed,
      "Benchmark spend": money(r.experiment.total_usd),
    }) +
    (r.handoff && [r.handoff.selection,r.handoff.holdout].some(h=>h.metered_amounts)
      ? "<p>Includes estimates from measured usage and rates. Confirm final charges with the provider.</p>" : "") +
    shortlist(ranking) +
    (points.length ? '<h3>Held-out results · cost versus final score</h3><svg viewBox="0 0 530 195" role="img" aria-label="Cost increases to the right, group scores increase upwards. Exact values below."><path d="M42 12 V160 H510" fill="none" stroke="#7794ac"/><text x="0" y="12" font-size="11">Score</text><text x="300" y="186" font-size="12">USD per accepted answer →</text>' +
    points
      .map(([k, v, ys]) =>
        ys
          .map(
            (y) =>
              '<circle fill="' +
              (k === win ? "#007365" : "#2968b8") +
              '" cx="' +
              (45 + (440 * v) / max) +
              '" cy="' +
              (155 - (130 * y) / top) +
              '" r="6"><title>' +
              esc(k) +
              " · " +
              y +
              "</title></circle>",
          )
          .join(""),
      )
      .join("") +
    "</svg>" : "<p>No priced, accepted holdout answers to plot. Review the checks below.</p>") +
    table(
      [
        "Plan",
        "Cost / accepted",
        "Group",
        "Final score",
        "Accepted",
        "P95 ms",
        "Checks",
      ],
      rows.flatMap(([k, v]) =>
        entries(v.groups).map(([g, y]) => [
          k,
          money(v.usd_per_accepted),
          g,
          y.score,
          y.accepted + "/" + y.n,
          y.p95_ms,
          v.errors.join(", ") || "Passed",
        ]),
      ),
    ) +
    reviewTransfer(packet) +
    '<details id="manifest"><summary>Inspect exactly what will be sent</summary>' +
    '<pre class="scroll" id="payload">Loading reviewed export…</pre></details>' +
    '<details><summary>Review a reassessment request</summary><label>Reference from Routing Decider<input id="recheckFile" type="file" accept=".json"></label><button id="reviewRequest">Check reference</button><p id="reference" role="status"></p></details>' +
    '<div class="row"><button id="export">Save assessment</button><button id="send" class="primary" ' +
    (r.status === "qualified" && !legacyVariable ? "" : "disabled") +
    '>Open in Routing Decider</button><button id="change">Change models</button></div><p role="status" id="receipt"></p><small>Transfers redacted case IDs, assignments, checks, usage and charges. Excludes implementation and support costs. No deployment.</small></section>'
  );
}
function policyView(d) {
  const s = d.scope, e = s.entry, search = d.access?.search;
  const bindings = Object.keys(s.stages).filter(k => s.stages[k].binding);
  const rows = entries(s.plans).flatMap(([name, plan]) => {
    const byRow = new Map();
    for (const [group, values] of entries(plan)) {
      const row = bindings.map(k => values[s.stages[k].binding]);
      const id = JSON.stringify(row);
      if (!byRow.has(id)) byRow.set(id, {row, groups: []});
      byRow.get(id).groups.push(group);
    }
    return [...byRow.values()].map(({groups, row}) => [name, groups.join(", "), byRow.size, ...row]);
  });
  return '<h3>Entry classification</h3>' + (e ?
    '<p>Observed by ' + esc(e.source) + ' · revision ' + esc(e.revision) +
    ' · default ' + esc(e.default ?? "none") + ' · exceptions ' +
    Object.values(e.events).filter(x => x.reason).length + '</p>' :
    '<p>No verified entry signal. Use a global fixed plan. Class-specific evidence requires a new owner recording.</p>') +
    (search ? tiles({"Search": search.method, "Possible fixed": search.fixed, "Possible policies": search.possible,
      "Proposed": search.proposed, "Outside shortlist": search.excluded}) +
      '<p>Generated locally from owner permissions. Request and spend limits reserve validation first. Untested plans have no measured rank.</p>' :
      '<p>Owner list only. No other combinations are authorised.</p>') +
    table(["Plan", "Classes sharing this row", "Distinct rows", ...bindings.map(k => k + " · " + s.stages[k].binding)], rows);
}

function choices(d) {
  const s = d.original, slots = new Map();
  for (const [name, stage] of entries(s.stages)) {
    if (!stage.binding) continue;
    if (!slots.has(stage.binding)) slots.set(stage.binding, {stage, names: []});
    slots.get(stage.binding).names.push(name);
  }
  let controls = "";
  for (const [slot, {stage, names}] of slots) {
    const groups = Object.keys(s.groups);
    for (const group of stage.signal ? groups : [groups[0]]) {
      const pool = [...new Set(Object.values(s.plans).map(plan => plan[group][slot]))];
      const selected = d.bindings?.[group][slot] || stage.current;
      controls += '<label>' + esc(names.join(" + ")) + (names.length > 1 ? " · shared" : "") +
        " · " + (stage.signal ? esc(group) : "all groups") +
        '<select class="slot" data-slot="' + esc(slot) + '" data-group="' +
        esc(stage.signal ? group : "") + '" ' + (pool.length === 1 ? "disabled" : "") + '>' +
        pool.map(v => "<option " + (v === selected ? "selected" : "") + ">" + esc(v) +
          "</option>").join("") + "</select>" +
        (pool.length === 1 ? "<small>" + esc(stage.reason || "Only one approved deployment") +
          "</small>" : "") + "</label>";
    }
  }
  return '<h3>Choose a deployment by stage</h3><p>Pick one permitted assignment here and include any additional plans below. Shared stages use one choice. Only exact owner-approved combinations can run.</p><div class="grid">' +
    controls + '</div><p role="status" id="match"></p>';
}

function selection(scope) {
  return Object.fromEntries(Object.keys(scope.groups).map(group => [group,
    Object.fromEntries([...document.querySelectorAll(".slot")]
      .filter(f => !f.dataset.group || f.dataset.group === group)
      .map(f => [f.dataset.slot, f.value]))]));
}

function match(d) {
  const picked = selection(d.scope);
  const found = entries(d.original.plans).find(([, plan]) => entries(picked)
    .every(([g, m]) => entries(m).every(([b, v]) => plan[g][b] === v)));
  $("match").textContent = found ? "Approved combination · " + found[0] :
    "Combination unavailable. Choose an approved mapping shown above.";
  $("validate").disabled = $("save").disabled = !found;
}

function show(p) {
  paused = false; generation++;
  if (p.data.state === "empty") return home(p);
  if (p.data.state === "aggregate") {
    clearTimeout(timer);
    current = p;
    const a = p.data.access, b = a.baseline;
    $("home").innerHTML = '<button id="back">All projects</button><button id="remove">Remove</button>';
    $("view").innerHTML = baselineView(a, b) +
      (a.source && a.as_of ? '<button id="baseline">Download read-only summary</button>' : "") +
      "</section>";
    bind("baseline", async () => download(await call("baseline"), "routing-baseline.json"));
    bind("back", () => home());
    bind("remove", async () => { if (confirm("Remove?")) { await call("delete"); await home(); } });
    return;
  }
  clearTimeout(timer);
  current = p;
  let d = p.data,
    s = d.scope,
    items = [...d.selection, ...d.holdout],
    running = ["queued", "running", "stopping"].includes(d.state),
    draft = d.state === "draft";
  $("home").innerHTML =
    '<div class="row"><button id="back">All projects</button><b>' +
    esc(p.title) +
    "</b><small>Revision " +
    p.rev +
    " · " +
    esc(s.application) +
    " / " +
    esc(s.revision) +
    '</small><button id="copy">Save a copy</button><button id="remove" class="danger">Remove</button></div>';
  $("view").innerHTML =
    (d.state === "interrupted" ? '<p class="warn">Run interrupted. Check permissions and pricing with the owner, then review limits again.</p>' : "") +
    (p.recovered ? '<p class="good">Recovered your last saved revision locally.</p>' : "") +
    (d.state === "read_only" ? '<p class="warn">Read only. No authorised alternatives, price revision or enforced caps. Request an updated scope from the owner.</p>' : "") +
    (d.state === "draft" ? '<p><a href="#requirements">Review grades and cases</a> · <a href="#requests">Check request and spend limits</a></p>' : "") +
    (d.state === "partial" ? '<p class="warn">Partial recording. Supply the remaining cases and frozen validation upstream. No dispatch.</p>' : "") +
    '<section><div class="over">01 · Read-only application</div><h2>Workflow and eligible assignments</h2><p>' +
    esc(s.source) +
    " · " +
    esc(s.as_of) +
    "</p>" + tiles({
      "Access": d.authorised ? "Authorised variants · rechecked at start" : "Observation only",
      "Reported fields": d.access?.fields?.join(", ") || "See recorded attempts",
      "Price revision": d.access?.pricing_revision || "No live rate reference",
      "Selection / holdout cases": Object.keys(s.cases.selection).length + " / " + Object.keys(s.cases.holdout).length
    }) +
    '<div class="grid">' +
    entries(s.stages)
      .map(
        ([k, v]) =>
          "<article><small>" +
          esc(v.kind) + (v.conditional ? " · Conditional" : "") +
          " · " +
          esc(v.binding || "Locked") +
          "</small><b>" +
          esc(k) +
          "</b>" +
          esc(v.current || v.kind) +
          "<br>" +
          esc(
            v.eligible?.length > 1
              ? v.eligible.join(", ")
              : v.reason || "Locked by owner",
          ) +
          "</article>",
      )
      .join("") +
    "</div>" +
    policyView(d) +
    '<details id="requirements"><summary>Evaluation requirements · ' +
    esc(s.protocol.rubric) +
    "</summary>" +
    table(["Group", "Selection cases", "Held-out cases"], Object.keys(s.groups).map(g =>
      [g, ...["selection", "holdout"].map(part => Object.values(s.cases[part]).filter(x => x === g).length)])) +
    table(
      [
        "Group",
        "Share",
        "Min score",
        "Min acceptance",
        "P95 limit ms",
        "Min cases",
      ],
      entries(s.protocol.rules).map(([k, v]) => [
        k,
        s.groups[k],
        v.min_score,
        v.min_acceptance,
        v.max_ms,
        v.min_cases,
      ]),
    ) +
    "Independent grader · " +
    esc(s.protocol.scorer) +
    '</details></section><section><div class="over">02 · ' +
    esc(d.state) +
    "</div><h2>Benchmark</h2>" +
    (draft
      ? choices(d) + '<p>Select only owner-approved assignments. Comparators stay locked.</p><div class="grid">' +
        Object.keys(d.original?.plans ?? s.plans)
          .map(
            (k) =>
              '<label class="check"><input type="checkbox" class="choose" ' +
              (Object.hasOwn(s.plans, k) ? "checked " : "") +
              'value="' +
              esc(k) +
              '" ' +
              ([s.incumbent, s.no_routing].includes(k) ? "disabled" : "") +
              ">" +
              esc(k) +
              "</label>",
          )
          .join("") +
        '</div><div class="grid">' +
        entries({
          requests: "Maximum requests",
          usd: "Spend cap USD",
          seconds: "Seconds",
          per_request_usd: "USD per request including grades",
        })
          .map(
            ([k, v]) =>
              "<label>" +
              v +
              '<input type="number" min="0" id="' +
              k +
              '" value="' +
              esc(s.limits?.[k] ?? "") +
              '"></label>',
          )
          .join("") +
        '</div><button id="save">Save configuration</button>'
      : "") +
    (d.state === "reconcile"
      ? '<p class="warn">Uncertain receipt. No retry issued.</p><button id="resolve">Reconcile with owner</button>'
      : "") +
    (["draft", "stopped", "interrupted"].includes(d.state)
      ? ' <button id="validate">Validate configuration</button><div id="review"></div>'
      : "") +
    (running ? '<button id="stop">Stop after current request</button>' : "") +
    (running ? '<button id="pause">Pause live view</button><span id="connection" role="status">Connected</span>' : "") +
    '<div id="live" role="status"></div></section>'  +
    (d.packet ? comparison(d.packet, p.ranking) : "") +
    '<details id="inspect"><summary>Inspect results · latest 200 runs, up to 500 rows per table</summary><label>Request ID<select id="caseId"></select></label><div id="caseTrace"></div><div id="events"></div></details>';
  update(p);
  bind("back", () => home());
  bind("remove", async () => {
    if (confirm("Remove this local project?")) {
      await call("delete");
      await home();
    }
  });
  bind("copy", async () => {
    let title = prompt("New project ID");
    if (title) show(await call("fork", { title }));
  });
  let requestDoc;
  bind("reviewRequest", async () => {
    requestDoc = undefined;
    $("reference").textContent = "";
    const file = $("recheckFile").files[0];
    if (!file) throw Error("Choose a request file");
    requestDoc = await call("recheck", {text:await file.text()});
    $("reference").textContent = "Matched · " + requestDoc.reason +
      ". Review permissions and supply fresh validation. No authority to execute.";
  });
  if ($("recheckFile")) $("recheckFile").onchange = () => {
    requestDoc = undefined;
    $("reference").textContent = "";
  };
  bind("change", async () => {
    if ($("recheckFile").files.length && !requestDoc) throw Error("Check the reference first.");
    if ((await call("list")).connected) {
      let title = prompt(
        "New assessment ID. The owner must provide fresh holdout cases.",
      );
      if (!title) return;
      const next = await call("connect", { title, prior: p.id, request_doc: requestDoc });
      if (next.notice) throw Error(next.notice);
      show(next);
      return;
    }
    alert(
      "New deployments require fresh evidence and unseen holdout cases. Reconnect to a revised assessment or import a new run. Your original remains saved.",
    );
    await home();
  });
  async function save() {
    let limits = Object.fromEntries(
      ["requests", "usd", "seconds", "per_request_usd"].map((k) => [
        k,
        $(k).valueAsNumber,
      ]),
    );
    let plans = [...document.querySelectorAll(".choose:checked")].map(
      (x) => x.value,
    );
    const buttons = ["back", "save", "validate", "remove", "copy"].map($);
    for (const button of buttons) button.disabled = true;
    try {
      show(await call("configure", { plans, limits, bindings: selection(s) }));
    } finally {
      for (const button of buttons) button.disabled = false;
    }
  }
  $("view").oninput = null;
  if (draft) match(d);
  if (draft)
    $("view").oninput = () => {
      match(d);
      if ($("review")) $("review").innerHTML = "";
    };
  bind("save", save);
  bind("validate", async () => {
    if (draft) {
      for (const k of ["requests", "seconds", "usd", "per_request_usd"]) {
        const f = $(k);
        if (f.value === "" || f.valueAsNumber > d.original.limits[k] || f.valueAsNumber < 0 ||
          (["seconds", "requests"].includes(k) && !f.valueAsNumber) ||
          (k === "requests" && !Number.isInteger(f.valueAsNumber))) {
          f.focus();
          throw Error("Supply a valid limit within the owner cap of " + d.original.limits[k]);
        }
      }
      await save();
    }
    let a = await call("validate");
    $("review").innerHTML =
      impactView(a.impact) +
      "<h3>Review paid owner run</h3><p>Only start after checking the owner rate revision and all caps. Final bills are unknown until receipts arrive. Stopping prevents future calls only.</p>" +
      table(["Exact plan", "Group", "Deployments"], entries(a.manifest).flatMap(([k, m]) =>
        entries(m).map(([g, slots]) => [k, g, entries(slots).map(([slot, v]) => slot + " → " + v).join(", ")]))) +
      tiles({
        "Rate revision": a.pricing, "Settled USD": money(a.settled_usd),
        "Remaining seconds": a.remaining_seconds,
        "New requests up to": a.additional_requests, "New spend up to": money(a.additional_usd),
        "Requests up to": a.max_requests,
        "Max USD": money(a.max_usd),
        "Time limit (s)": a.seconds,
      }) + '<button id="start" class="primary">' + (a.impact ? "Run again" : "Start benchmark") + "</button>";
    bind("start", async () => {
      if (confirm("Authorise the reviewed UAT limits?"))
        show(await call("start", { approval: a }));
    });
  });
  bind("pause", () => {
    paused = !paused;
    clearTimeout(timer);
    generation++;
    $("pause").textContent = paused ? "Resume live view" : "Pause live view";
    $("connection").textContent = paused ? "View paused · benchmark continues" : "Reconnecting";
    if (!paused) update(current);
  });
  bind("stop", async () => {
    await call("stop");
  });
  bind("resolve", async () => show(await call("reconcile")));
  if ($("manifest")) {
    const manifest = $("manifest"), payload = $("payload");
    manifest.ontoggle = async () => {
      if (!manifest.open) return;
      try {
        // Display the original serialization, including numbers outside JS integer precision.
        payload.textContent = (await call("export")).text;
      } catch (err) {
        payload.textContent = "Review failed. Reopen the assessment.";
        fail(err);
      }
    };
  }
  bind("export", async () =>
    download(
      (await call("export")).text,
      "nomination.json",
      "application/json;charset=utf-8",
    ),
  );
  bind("send", async () => {
    $("receipt").textContent = "Ready for confirmation";
    if (!confirm("Send this nomination and the listed evidence locally?")) {
      $("receipt").textContent = "Cancelled";
      return;
    }
    let r;
    try {
      r = await call("send");
    } catch (err) {
      $("receipt").textContent = "Unavailable · use Save assessment";
      throw err;
    }
    $("receipt").textContent =
      r.state === "waiting"
        ? "Waiting for confirmation in Routing Decider"
        : r.state;
    while (r.state === "waiting" && current?.id === p.id) {
      await new Promise((ok) => setTimeout(ok, 1000));
      if (current?.id !== p.id) return;
      r = await call("receipt");
      if (current?.id !== p.id) return;
      $("receipt").textContent = r.state === "unavailable"
        ? "Unconfirmed · retry or use Save assessment" : r.state;
    }
  });
}
function update(p) {
  current = p;
  let d = p.data,
    s = d.scope,
    rows = [...d.selection, ...d.holdout],
    sum = rows.reduce(
      (x, r) =>
        x +
        r.evaluation_usd +
        r.attempts.reduce(
          (v, a) =>
            v +
            (a.usd ??
              (a.input_tokens * a.input_per_million) / 1e6 +
                (a.output_tokens * a.output_per_million) / 1e6),
          0,
        ),
      0,
    );
  if (d.packet) {
    // Use the same reconciled total as the exported evidence, including unknowns.
    sum = d.packet.result.experiment.total_usd;
  } else if (s.entry) {
    for (const cid of new Set(rows.map(r => r.case))) {
      const event = s.entry.events[cid];
      if (event.basis === "separate") sum += event.usd ?? NaN;
    }
  }
  const plans = Object.keys(s.plans);
  const expected = (part, names) => Object.keys(s.cases[part]).reduce((n, id) =>
    n + (s.entry?.events[id]?.reason && !s.entry.default
      ? names.filter(k => new Set(Object.values(s.plans[k]).map(row =>
          JSON.stringify(entries(row).sort()))).size === 1).length : names.length), 0);
  const max = expected("selection", plans) + (d.packet ?
    expected("holdout", d.packet.result.holdout) :
    Object.keys(s.cases.holdout).length * Math.min(4, plans.length));
  const last = rows[rows.length - 1];
  const tested = new Set(d.selection.map(r => r.plan)).size;
  $("live").innerHTML =
    (d.pending ? '<p class="warn">One outstanding reservation. Total spend is unknown until settlement.</p>' : "") +
    tiles({
      "State": d.state, "Run": d.run || "Local snapshot",
      "Last observation": last?.observed_at, "New receipts": d.run ? d.events.filter(e=>!e.reused).length : null,
      "Reused selection":d.impact?.reused,
      "Tested / planned policies": tested + " / " + plans.length,
      "Untested in scope": plans.length - tested, "Reserved USD": money(d.pending?.cap_usd),
      "Outstanding request": d.pending?.id, "Recorded runs": rows.length + " / " + max,
      "Observed spend": money(
        !d.pending && rows.length && Number.isFinite(sum) && rows.every((r) => r.evaluation_usd != null)
          ? sum
          : null,
      ),
      "Budget remaining": money(
        s.limits && !d.pending && rows.length &&
          Number.isFinite(sum) &&
          rows.every((r) => r.evaluation_usd != null)
          ? s.limits.usd - sum
          : null,
      ),
      Phase: d.packet ? "Recommendation · " + d.packet.result.status :
        d.frozen ? "Final validation" : !last ? "Workflow profile" :
        last.plan === s.incumbent ? "Baseline" : "Alternative assignment",
    }) +
    '<progress value="' +
    rows.length +
    '" max="' +
    max +
    '"></progress>';
  inspectCase(d);
  const paths = rows.slice(-200).flatMap(r => {
    const counts = new Map();
    for (const a of r.attempts) counts.set(a.stage, (counts.get(a.stage) || 0) + 1);
    return [
      ...entries(r.skipped || {}).map(([name, reason]) => [r.case, r.plan, name, "Skipped", reason]),
      ...[...counts].filter(([, n]) => n > 1).map(([name, n]) => [r.case, r.plan, name, "Repeated", n + " attempts"]),
    ];
  }).slice(-500);
  const focused = [...$("events").querySelectorAll(".scroll")].indexOf(document.activeElement);
  $("events").innerHTML = (paths.length ? '<h3>Observed paths</h3>' +
    table(["Case", "Plan", "Stage", "Status", "Evidence"], paths) : "") + "<p>Observed by the application. A dash means unavailable. Missing token counts or timings are never estimated.</p>" + table(
    [
      "Observed at", "Case", "Group", "Attempt", "Effective deployment",
      "Plan",
      "Stage",
      "Status",
      "Input",
      "Output",
      "ms",
      "Bill USD",
      "Score",
    ],
    rows
      .slice(-200)
      .flatMap((r) =>
        r.attempts.map((a) => [
          r.observed_at, r.case, s.cases.selection[r.case] ?? s.cases.holdout[r.case], a.id, a.deployment,
          r.plan,
          a.stage,
          a.kind + " · " + a.status,
          a.input_tokens,
          a.output_tokens,
          a.ms,
          money(
            a.usd ??
              (a.input_tokens * a.input_per_million +
                a.output_tokens * a.output_per_million) /
                1e6,
          ),
          r.score,
        ]),
      ).slice(-500),
  );
  if (focused >= 0) $("events").querySelectorAll(".scroll")[focused]?.focus({preventScroll: true});
  if (!["queued", "running", "stopping"].includes(d.state) || paused) return;
  const epoch = generation;
  const active = () => epoch === generation && current?.id === p.id && !paused;
  async function follow() {
    if (!active()) return;
    try {
      const cursor = d.events.length;
      const page = await call("events", {cursor, run: d.run});
      if (!active()) return;
      if (page.run !== d.run || page.project !== p.id || page.cursor < cursor ||
          page.events.some((e, i) => e.sequence !== cursor+i+1)) throw Error("Refresh the saved run");
      $("connection").textContent = "Connected · receipt " + page.confirmed;
      if (page.confirmed === cursor && page.state === d.state && page.pending?.id === d.pending?.id) {
        timer = setTimeout(follow, 500);
        return;
      }
      const v = await call("open");
      if (!active() || v.rev < current.rev) return;
      if (["queued", "running", "stopping"].includes(v.data.state)) update(v);
      else {
        const opened = $("inspect").open, selection = $("caseId").value;
        const focused = document.activeElement === $("caseId");
        show(v);
        $("inspect").open = opened;
        if (selection && [...$("caseId").options].some(option => option.value === selection)) {
          $("caseId").value = selection;
          $("caseId").onchange();
        }
        if (focused) $("caseId").focus({preventScroll:true});
      }
    } catch (e) {
      if (!active()) return;
      $("connection").textContent = "Disconnected · retrying read only";
      timer = setTimeout(follow, 1500);
    }
  }
  timer = setTimeout(follow, 500);
}
home().catch(fail);
