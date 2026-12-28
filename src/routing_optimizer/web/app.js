const $ = (id) => document.getElementById(id),
  esc = (x) =>
    String(x ?? "—").replace(/[&<>"']/g, (c) => "&#" + c.charCodeAt(0) + ";"),
  money = (x) =>
    x == null || !Number.isFinite(x)
      ? "Unknown"
      : "$" + x.toLocaleString("en-US", { maximumFractionDigits: 8 }),
  entries = Object.entries;
const secret = location.hash.slice(1) || sessionStorage.getItem("session");
sessionStorage.setItem("session", secret);
history.replaceState(null, "", "/");
let current, timer;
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
          '<span class="strip" style="width:' +
          (max ? (100 * v) / max : 0) +
          '%"></span></p>',
      )
      .join("")
  );
}
async function home() {
  clearTimeout(timer);
  current = null;
  $("view").innerHTML = "";
  let a = await call("list");
  $("home").innerHTML =
    '<section><h2>New assessment</h2><p>Use a redacted owner recording or connect to a test application. Opening a project makes no model calls.</p><div class="grid"><label>Project ID<input id="title" required placeholder="Short label without spaces"></label><label>Recorded runs or scope<input type="file" id="file" accept=".json"></label></div><div class="row"><button id="import" class="primary">Import recorded runs</button><button id="connect" ' +
    (a.connected ? "" : "disabled") +
    ">Test connection</button></div><small>" +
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
          p.rev +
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
  bind("connect", async () => {
    let p = await call("connect", { title: $("title").value });
    if (p.notice) throw Error(p.notice);
    show(p);
  });
  bind("import", async () => {
    let file = $("file").files[0];
    if (!file) throw Error("Choose a recording from your application.");
    show(
      await call("import", {
        title: $("title").value,
        text: await file.text(),
      }),
    );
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
  const roles = {current: "Current", no_routing: "No routing", best_fixed: "Best fixed",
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
function comparison(packet, ranking) {
  let { result: r, evidence: e } = packet,
    s = e.scope,
    win = r.candidate;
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
    shortlist(ranking) +
    '<h3>Held-out results · cost versus final score</h3><svg viewBox="0 0 530 195" role="img" aria-label="Cost increases to the right, group scores increase upwards. Exact values below."><path d="M42 12 V160 H510" fill="none" stroke="#7794ac"/><text x="0" y="12" font-size="11">Score</text><text x="300" y="186" font-size="12">USD per accepted answer →</text>' +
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
    "</svg>" +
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
    '<div class="row"><button id="export">Save assessment</button><button id="send" class="primary" ' +
    (r.status === "qualified" ? "" : "disabled") +
    '>Open in Routing Decider</button><button id="change">Change models</button></div><p role="status" id="receipt"></p><small>Transfers redacted case IDs, assignments, checks, usage and charges. Excludes implementation and support costs. No deployment.</small></section>'
  );
}
function show(p) {
  clearTimeout(timer);
  current = p;
  let d = p.data,
    s = d.scope,
    items = [...d.selection, ...d.holdout],
    running = ["running", "stopping"].includes(d.state),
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
    '<section><div class="over">01 · Read-only application</div><h2>Workflow and eligible assignments</h2><p>' +
    esc(s.source) +
    " · " +
    esc(s.as_of) +
    '</p><div class="grid">' +
    entries(s.stages)
      .map(
        ([k, v]) =>
          "<article><small>" +
          esc(v.kind) +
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
    table(
      ["Group", "Plan", "Approved bindings"],
      entries(s.plans).flatMap(([k, a]) =>
        entries(a).map(([g, m]) => [
          g,
          k,
          entries(m)
            .map(
              ([b, v]) =>
                b +
                " → " +
                v +
                (v !== s.plans[s.incumbent][g][b] ? " (changed)" : ""),
            )
            .join(" · "),
        ]),
      ),
    ) +
    "<details><summary>Evaluation requirements · " +
    esc(s.protocol.rubric) +
    "</summary>" +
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
      ? '<p>Select only owner-approved assignments. Comparators stay locked.</p><div class="grid">' +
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
    '<div id="live" role="status"></div></section>' +
    (d.packet ? comparison(d.packet, p.ranking) : "") +
    '<details id="inspect"><summary>Inspect results · latest 200 runs</summary><div id="events"></div></details>';
  update(p);
  bind("back", home);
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
  bind("change", async () => {
    if ((await call("list")).connected) {
      let title = prompt(
        "New assessment ID. The owner must provide fresh holdout cases.",
      );
      if (!title) return;
      const next = await call("connect", { title, prior: p.id });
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
    show(await call("configure", { plans, limits }));
  }
  if (draft)
    $("view").oninput = () => {
      if ($("review")) $("review").innerHTML = "";
    };
  bind("save", save);
  bind("validate", async () => {
    if (draft) await save();
    let a = await call("validate");
    $("review").innerHTML =
      tiles({
        "Requests up to": a.max_requests,
        "Max USD": money(a.max_usd),
        "Time limit (s)": a.seconds,
      }) + '<button id="start" class="primary">Start benchmark</button>';
    bind("start", async () => {
      if (confirm("Authorise the reviewed UAT limits?"))
        show(await call("start", { approval: a }));
    });
  });
  bind("stop", async () => {
    await call("stop");
  });
  bind("resolve", async () => show(await call("reconcile")));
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
      $("receipt").textContent = r.state;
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
  let max =
    Object.keys(s.cases.selection).length * Object.keys(s.plans).length +
    Object.keys(s.cases.holdout).length *
      (d.packet?.result.holdout.length ??
        Math.min(4, Object.keys(s.plans).length));
  $("live").innerHTML =
    tiles({
      "Recorded runs": rows.length + " / " + max,
      "Observed spend": money(
        Number.isFinite(sum) && rows.every((r) => r.evaluation_usd != null)
          ? sum
          : null,
      ),
      "Budget remaining": money(
        s.limits &&
          Number.isFinite(sum) &&
          rows.every((r) => r.evaluation_usd != null)
          ? s.limits.usd - sum
          : null,
      ),
      Phase: d.packet ? d.state : d.frozen ? "Final validation" : "Selection",
    }) +
    '<progress value="' +
    rows.length +
    '" max="' +
    max +
    '"></progress>';
  $("events").innerHTML = table(
    [
      "Case",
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
          r.case,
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
      ),
  );
  if (["running", "stopping"].includes(d.state))
    timer = setTimeout(async () => {
      try {
        let v = await call("open");
        if (current?.id !== p.id) return;
        if (["running", "stopping"].includes(v.data.state)) update(v);
        else show(v);
      } catch (e) {
        fail(e);
      }
    }, 500);
}
home().catch(fail);
