import { addResponse, answerSource } from "./assistant-reply.js?v=1";

const $ = (s) => document.querySelector(s),
  root = $("#workspace"),
  dialog = $("dialog");
const pages = {
  overview: "Overview",
  enquiries: "Enquiries",
  assistant: "AI assistant",
  analytics: "Analytics",
  system: "System health",
  activity: "Activity log",
  settings: "Settings",
};
const icons = {
  overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  enquiries: "M3 5h18v14H3z M3 6l9 7 9-7",
  assistant: "M12 3l2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5Z",
  analytics: "M4 4v16h17M9 16v-5m5 5V5m5 11V9",
  system: "M2 12h5l3-8 4 16 3-8h5",
  activity: "M3 12a9 9 0 1 0 3-7L3 8m0-5v5h5m4 0v5l3 2",
  settings: "M3 7h6m4 0h8M3 17h11m4 0h3M9 5h4v4H9zM14 15h4v4h-4z",
};
const route = location.pathname.split("/")[2] || "overview";
let session,
  filters = { page: 1 },
  period = { count: 30, unit: "days", interval: "auto" },
  metric = "visitors",
  logPage = 1,
  timer,
  timeout,
  revision = 0;
const escape = (v) =>
  String(v ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const date = (v, utc = true) =>
  v
    ? new Date(utc ? v.replace(" ", "T") + "Z" : v + "+05:30").toLocaleString(
        "en-GB",
        { timeZone: "Asia/Kolkata", dateStyle: "medium", timeStyle: "short" },
      )
    : "—";
const fmt = (v) =>
  ({ ar: "Arabic", en: "English", neuro: "Neurology", other: "Other" })[v] ||
  String(v).replace(/^./, (c) => c.toUpperCase());
function notify(message) {
  clearTimeout(timeout);
  $("#notice").textContent = message;
  timeout = setTimeout(() => ($("#notice").textContent = ""), 5500);
}
function fail(error) {
  if (dialog.open) $("#warning").textContent = error.message;
  else notify(error.message);
}
async function api(op, data = {}) {
  let res = await fetch("/api/admin/" + op, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-BSCF-Admin": "1" },
    body: JSON.stringify(data),
    redirect: "manual",
    cache: "no-store",
  });
  if ([0, 401, 403].includes(res.status)) {
    dialog.close();
    root.innerHTML =
      '<main>Access expired. <a href="/admin">Sign in again</a></main>';
    throw Error("Sign in again to continue.");
  }
  if (!res.ok)
    throw Error(
      {
        409: "This record changed. Reopen it before saving.",
        429: "Too many tests. Wait a minute before trying again.",
        422:
          op === "overview"
            ? "Choose a range within 100 years. For more than 400 points, use Auto grouping."
            : op === "playground"
              ? "Check the question, language and selected context."
              : "Check the fields and add a date for required follow-ups.",
      }[res.status] || "Service unavailable. Please retry.",
    );
  return res.json();
}
async function logout() {
  if (session?.local) {
    location.replace("/");
    return;
  }
  document.body.hidden = true;
  fetch("/api/admin/logout", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-BSCF-Admin": "1" },
    body: "{}",
    keepalive: true,
    redirect: "manual",
  }).catch(() => {});
  location.replace("/cdn-cgi/access/logout");
}
function reset() {
  clearTimeout(timer);
  timer = setTimeout(logout, 1800000);
}
for (let e of ["keydown", "pointerdown", "scroll"]) addEventListener(e, reset);
reset();
addEventListener("pageshow", (e) => {
  if (e.persisted) location.reload();
});
function select(key, label, options, value = "", all = "All") {
  const entries = Array.isArray(options)
    ? options.map((x) => [x, fmt(x)])
    : Object.entries(options);
  return `<label>${label}<select name="${key}">${all ? `<option value="">${all}</option>` : ""}${entries.map(([v, l]) => `<option value="${escape(v)}" ${v === value ? "selected" : ""}>${escape(l)}</option>`).join("")}</select></label>`;
}
function layout() {
  root.innerHTML = `<aside><div class="logo"><img src="/static/mark.svg" width="44" alt=""><div>BSCF<small>ADMINISTRATION</small></div></div><nav>${Object.entries(
    pages,
  )
    .map(
      ([key, title]) =>
        `<a href="/admin${key == "overview" ? "" : "/" + key}" ${key === route ? 'aria-current="page"' : ""}><svg viewBox="0 0 24 24"><path d="${icons[key]}"/></svg>${title}${key === "enquiries" ? '<b id="unread"></b>' : ""}</a>`,
    )
    .join(
      "",
    )}</nav><a href="/" target="_blank" rel="noopener">View website ↗</a></aside>
<div class="body"><header><button id="menu" aria-label="Toggle menu">☰</button><span id="health">Checking API…</span><span class="account">${escape(session.actor)}</span><button id="logout">Sign out</button></header>
<main><div class="heading"><div><small>BANGALORE STEM CELL FOUNDATION</small><h1>${pages[route]}</h1></div><span>All times in IST</span></div><div id="content" aria-live="polite">Loading…</div></main></div>`;
  $("#unread").textContent = session.unread || "";
  if (session.local) $("#logout").textContent = "Exit dashboard";
  $("#logout").onclick = logout;
  $("#menu").onclick = () => root.classList.toggle("toggle");
  ping("/api/health").then((ok) => {
    $("#health").textContent = ok ? "● API online" : "API unavailable";
  });
}
async function ping(path) {
  try {
    const r = await fetch(path, { cache: "no-store" });
    return r.ok && (path === "/" || (await r.json()).status === "ok");
  } catch {
    return false;
  }
}
const empty = (message) => `<div class="empty">${message}</div>`;
function table(rows, due = false) {
  if (!rows.length)
    return empty(
      due ? "No follow-ups due today or overdue." : "No enquiries found.",
    );
  return `<div class="scroll"><table><thead><tr><th>Enquiry</th><th>Country</th><th>Interest</th><th>${due ? "Follow-up" : "Received"}</th><th>Status</th></tr></thead><tbody>${rows.map((r) => `<tr data-id="${r.id}"><td><button class="link">${r.is_read ? "" : "● "}<bdi>${escape(r.name)}</bdi></button><small>#${r.id} · ${fmt(r.kind)}</small></td><td dir="auto">${escape(r.country)}</td><td>${fmt(r.interest)}</td><td>${due ? date(r.due, false) : date(r.received_utc)}</td><td><span class="badge" data-state="${escape(r.status)}">${escape(r.status)}</span> ${r.spam ? "Spam" : ""}</td></tr>`).join("")}</tbody></table></div>`;
}
function card(title, body, extra = "") {
  return `<section><div class="line"><h2>${title}</h2>${extra}</div>${body}</section>`;
}
const listLink = (query, label) =>
  `<a href="/admin/enquiries?${query}">${label} →</a>`;
const metrics = {
  visitors: "Unique visitors",
  views: "Page views",
  n: "Enquiries",
};
const groupings = {
  auto: "Auto",
  day: "Daily",
  week: "Weekly",
  month: "Monthly",
  year: "Yearly",
};
const formatNumber = (value) =>
  value == null ? "—" : value.toLocaleString("en-IN");
const rangeLabel = ({ day, end }) => (day === end ? day : day + " – " + end);

function periodControls() {
  return `<form id="period">
    <label>Last<input name="count" type="number" min="1" step="1" required value="${period.count}"></label>
    ${select("unit", "Unit", ["days", "weeks", "months", "years"], period.unit, "")}
    ${select("interval", "Group by", groupings, period.interval, "")}
    <button class="primary">Apply</button>
    <div class="presets">${[7, 30, 90].map((n) => `<button type="button" data-days="${n}" aria-pressed="${period.unit === "days" && period.count === n}">${n} days</button>`).join("")}</div>
  </form>`;
}

function trend(d) {
  const rows = d.trend;
  const totals = { ...d, n: rows.reduce((sum, row) => sum + row.n, 0) };
  return `<section class="traffic">
    <div class="line"><h2>Website activity</h2><span>${rows[0].day} – ${d.today} · ${groupings[d.interval]} · IST</span></div>
    ${periodControls()}
    <div class="metrics">${Object.entries(metrics)
      .map(
        ([key, label]) =>
          `<button data-metric="${key}" aria-pressed="${key === metric}">${label}<strong>${formatNumber(totals[key])}</strong></button>`,
      )
      .join("")}</div>
    <div id="plot"></div>
    <p class="coverage">Visitors are distinct browsers that allowed statistics. Repeat visits count once per period. ${rows[0].day < d.started ? `Visitor data starts on ${d.started}. Earlier dates are unavailable.` : ""}</p>
    <details><summary>View data table</summary>
      <div class="scroll"><table><thead><tr><th>Period (IST)</th><th>Visitors</th><th>Page views</th><th>Enquiries</th></tr></thead>
      <tbody>${[...rows]
        .reverse()
        .map(
          (r) =>
            `<tr><td>${rangeLabel(r)}</td><td>${formatNumber(r.visitors)}</td><td>${formatNumber(r.views)}</td><td>${listLink("start=" + r.day + "&amp;end=" + r.end, formatNumber(r.n))}</td></tr>`,
        )
        .join("")}</tbody></table></div>
    </details></section>`;
}

function drawChart(rows) {
  const peak = Math.max(1, ...rows.map((r) => r[metric] || 0));
  const step = 900 / rows.length,
    width = Math.min(step * 0.76, 70);
  const bar = (row, i) => {
    const n = row[metric],
      h = n === null ? 0 : Math.max(2, (n * 150) / peak);
    const x = step * i;
    const rect = `<rect x="${x + (step - width) / 2}" y="${154 - h}" width="${width}" height="${h}" rx="2" fill="${n ? "#167363" : "#b4ccc4"}"/>`;
    const content = `<g data-index="${i}">${rect}<rect x="${x}" y="0" width="${step}" height="158" fill="transparent"/></g>`;
    return metric === "n"
      ? `<a href="/admin/enquiries?start=${row.day}&amp;end=${row.end}" aria-label="${rangeLabel(row)}, ${n} enquiries">${content}</a>`
      : content;
  };
  $("#plot").innerHTML =
    `<div class="line"><strong>${metrics[metric]}</strong><span id="reading"></span></div>
  <div class="plot-area"><small>${formatNumber(peak)}</small><svg class="trend" viewBox="0 0 900 158" preserveAspectRatio="none" role="img" aria-label="${metrics[metric]} over time, values in table below">
  ${[4, 54, 104, 154].map((y) => `<path d="M0 ${y}H900" stroke="#e3eae5"/>`).join("")}
  ${rows.map(bar).join("")}</svg></div>
  <div class="line"><span>${rows[0].day}</span><span>${rows.at(-1).end}</span></div>`;
  function inspect(i) {
    const r = rows[i];
    $("#reading").textContent =
      rangeLabel(r) +
      " · " +
      (r[metric] === null ? "Unavailable" : formatNumber(r[metric]));
    $(".trend .selected")?.classList.remove("selected");
    $(`.trend [data-index="${i}"]`).classList.add("selected");
  }
  const point = (e) => {
    const index = e.target.closest("[data-index]")?.dataset.index;
    if (index !== undefined) inspect(index);
  };
  $(".trend").onpointerover = point;
  $(".trend").onclick = point;
  inspect(rows.length - 1);
}

function bindTrend(d) {
  drawChart(d.trend);
  for (const button of document.querySelectorAll("[data-metric]")) {
    button.onclick = () => {
      metric = button.dataset.metric;
      $(".metrics [aria-pressed=true]").setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
      drawChart(d.trend);
    };
  }
  const form = $("#period");
  async function apply(next) {
    for (const button of form.querySelectorAll("button"))
      button.disabled = true;
    try {
      await overview(next);
    } catch (err) {
      fail(err);
    } finally {
      for (const button of form.querySelectorAll("button"))
        button.disabled = false;
    }
  }
  form.onsubmit = (e) => {
    e.preventDefault();
    const fields = Object.fromEntries(new FormData(form));
    apply({ ...fields, count: Number(fields.count) });
  };
  for (const button of form.querySelectorAll("[data-days]")) {
    button.onclick = () =>
      apply({
        count: Number(button.dataset.days),
        unit: "days",
        interval: "auto",
      });
  }
}

async function overview(next = period) {
  const d = await api("overview", next);
  period = next;
  const stats = [
    ["Total enquiries", d.total, ""],
    ["New", d.fresh, "status=New"],
    ["Pending follow-ups", d.pending, "view=Pending"],
    ["Resolved", d.resolved, "status=Resolved"],
  ];
  const chart = trend(d);
  const groups = Object.entries(d.groups).map(([key, rows]) =>
    card(
      {
        country: "Enquiries by country",
        interest: "Enquiries by treatment interest",
        language: "Enquiries by language",
        kind: "Enquiry type",
      }[key],
      rows
        .map(
          (r) =>
            `<div class="group"><span dir="auto">${escape(key === "country" ? r.label : fmt(r.label))}</span><meter max="${rows[0].n}" value="${r.n}"></meter><strong>${r.n}</strong></div>`,
        )
        .join("") || empty("No submissions in this period."),
    ),
  );
  $("#content").innerHTML =
    route == "analytics"
      ? chart + '<div class="grid">' + groups.join("") + "</div>"
      : `<div class="stats">${stats.map(([label, n, q]) => `<a href="/admin/enquiries?${q}">${label}<strong>${n}</strong></a>`).join("")}</div>${chart}${groups[0]}${card("Due today & overdue", table(d.due, true), listLink("view=Pending", "All follow-ups"))}${card("Recent enquiries", table(d.recent), listLink("", "View all"))}`;
  bindTrend(d);
}
function pager(page, more) {
  return `<div class="pager"><button id="prev" ${page <= 1 ? "disabled" : ""}>Previous</button>Page ${page}<button id="next" ${more ? "" : "disabled"}>Next</button></div>`;
}
function bindPager(fn) {
  $("#prev").onclick = () => fn(-1);
  $("#next").onclick = () => fn(1);
}
async function list() {
  const current = ++revision,
    d = await api("list", filters);
  if (current !== revision) return;
  const input = (k, l, type = "text") =>
    `<label>${l}<input name="${k}" type="${type}" value="${escape(filters[k])}"></label>`;
  const choose = (k, l, options) => select(k, l, options, filters[k]);
  $("#content").innerHTML =
    `<form id="filters"><div class="fields">${input("search", "Name, email, phone or ID")}${choose("status", "Status", session.statuses)}${choose("view", "Show", ["Unread", "Pending", "Today", "Overdue", "Spam"])}<button class="primary">Search</button></div>
<details ${["country", "language", "kind", "method", "interest", "start", "end"].some((k) => filters[k]) ? "open" : ""}><summary>More filters</summary><div class="fields">${input("country", "Country")}${choose("language", "Language", ["en", "ar"])}${choose("kind", "Type", ["general", "research", "international"])}${choose("method", "Contact", ["email", "phone"])}${choose("interest", "Interest", ["neuro", "pancreas", "fertility", "skin", "other"])}${input("start", "From", "date")}${input("end", "To", "date")}</div></details></form>${card(d.total + " enquiries", table(d.rows, ["Today", "Overdue", "Pending"].includes(filters.view)) + pager(filters.page, d.total > filters.page * 20), '<a href="/admin/enquiries">Reset filters</a>')}`;
  $("#filters").onsubmit = (e) => {
    e.preventDefault();
    filters = {
      page: 1,
      ...Object.fromEntries([...new FormData(e.target)].filter(([, v]) => v)),
    };
    history.replaceState(null, "", location.pathname);
    list().catch(fail);
  };
  bindPager((delta) => {
    filters.page += delta;
    list().catch(fail);
  });
}

function pairs(obj) {
  return `<dl>${Object.entries(obj)
    .map(([k, v]) => `<dt>${k}</dt><dd dir="auto">${escape(v)}</dd>`)
    .join("")}</dl>`;
}
function timeline(rows, key) {
  return (
    rows
      .map(
        (r) =>
          `<article><small>${date(r.created)} · ${escape(r.actor)}</small><p dir="auto">${escape(r[key])}</p></article>`,
      )
      .join("") || empty("No entries yet.")
  );
}
async function openRecord(id) {
  const { item: r, notes, history } = await api("detail", { id });
  dialog.innerHTML = `<div class="line"><strong>Enquiry #${id}</strong><button id="close">Close ×</button></div>
<h2 dir="auto">${escape(r.name)}</h2>${pairs({ "Received (IST)": date(r.received_utc), Country: r.country, Email: r.email, Phone: r.dial + " " + r.phone, Preferred: fmt(r.method) + " · " + fmt(r.language), Enquiry: fmt(r.kind) + " · " + fmt(r.interest), Consent: r.consent ? "Confirmed" : "No" })}
${r.consent ? '<button id="copy">Copy preferred contact</button>' : ""}
<article dir="auto">${escape(r.message)}</article>
<form id="edit"><h3>Staff actions</h3><div class="fields">${select("status", "Status", session.statuses, r.status, "")}<label>Next follow-up (IST)<input type="datetime-local" name="due" value="${escape(r.due)}"></label></div>
<p>Resolving, archiving or flagging spam clears the follow-up.</p>
<div class="checks"><label><input type="checkbox" name="is_read" ${r.is_read ? "checked" : ""}> Read</label><label><input type="checkbox" name="spam" ${r.spam ? "checked" : ""}> Spam</label></div>
<label>Private note<textarea name="note" maxlength="2000" rows="3"></textarea></label>
<p id="warning" role="alert"></p><button class="primary">Save changes</button></form>
<h3>Private notes</h3>${timeline(notes, "note")}<h3>Recent history</h3>${timeline(history, "action")}`;
  dialog.showModal();
  dialog.scrollTop = 0;
  $("#close").onclick = () => dialog.close();
  if (r.consent)
    $("#copy").onclick = async (e) => {
      const button = e.currentTarget;
      try {
        await navigator.clipboard.writeText(
          r.method === "phone" ? r.dial + r.phone : r.email,
        );
        button.textContent = "Copied";
      } catch {
        button.textContent = "Select and copy the contact above";
      }
    };
  $("#edit").onsubmit = async (e) => {
    e.preventDefault();
    const form = e.target,
      btn = form.querySelector("button"),
      data = Object.fromEntries(new FormData(form));
    btn.disabled = true;
    try {
      await api("save", {
        ...data,
        id,
        version: r.version,
        is_read: !!data.is_read,
        spam: !!data.spam,
      });
      dialog.close();
      notify("Enquiry saved");
      session = await api("session");
      $("#unread").textContent = session.unread || "";
      await (route === "overview" ? overview() : list());
    } catch (err) {
      fail(err);
    } finally {
      btn.disabled = false;
    }
  };
}
root.addEventListener("click", (e) => {
  let row = e.target.closest("[data-id]");
  if (row) openRecord(Number(row.dataset.id)).catch(fail);
});
async function activity() {
  const d = await api("activity", { page: logPage });
  $("#content").innerHTML = card(
    "Administrative actions",
    `<div class="scroll"><table><thead><tr><th>Time</th><th>Account</th><th>Action</th><th>Result</th></tr></thead><tbody>${d.rows.map((r) => `<tr><td>${date(r.created)}</td><td>${escape(r.actor)}</td><td>${r.enquiry_id ? "#" + r.enquiry_id + " · " : ""}${escape(r.action)}</td><td>${escape(r.outcome)}</td></tr>`).join("")}</tbody></table></div>` +
      pager(logPage, d.more),
  );
  bindPager((delta) => {
    logPage += delta;
    activity().catch(fail);
  });
}
function providerInfo(d) {
  return pairs({
    Provider: session.provider,
    Model: session.model || "—",
    "Local guide": session.guide ? "Available" : "Unavailable",
    "Last result": d.last
      ? d.last.outcome + " · " + d.last.latency_ms + " ms"
      : "Untested",
    Tested: date(d.last?.created),
    "Last success": date(d.success?.created),
  });
}
function playgroundAnswer(part) {
  const article = document.createElement("article");
  article.innerHTML = `<div class="line answer-meta"><span>Answer ID <code>${escape(part.topic)}</code></span><strong>${answerSource(part.mode)}</strong></div>`;
  const body = document.createElement("div");
  addResponse(body, part, { showSource: false, newTab: true });
  article.append(body);
  return article;
}

function playground(provider) {
  const ids = Object.fromEntries(session.answer_ids.map((id) => [id, id]));
  const samples = {
    en: "What should I check about my visa before travelling to Bangalore?",
    ar: "ما الذي يجب أن أتحقق منه بخصوص التأشيرة قبل السفر إلى بنغالور؟",
  };
  const controls = card(
    "Assistant playground",
    `<form id="play">
      <p>Use synthetic questions only. Live tests may send the question to the provider and incur charges.</p>
      <div class="fields">
        ${select("language", "Interface language", ["en", "ar"], "en", "")}
        ${select("country", "GCC country", session.countries, "", "None")}
      </div>
      <label>Question<textarea name="message" dir="auto" rows="4" maxlength="600" required>${samples.en}</textarea></label>
      <details><summary>Conversation context</summary>
        <div class="fields">
          ${select("topic", "Page topic", ids, "", "None")}
          ${select("previous", "Previous answer ID", ids, "", "None")}
        </div>
      </details>
      <label class="guide-only"><input type="checkbox" name="guide_only">Local guide only (skip provider)</label>
      <div class="line"><button class="primary" type="submit">Test assistant</button><button type="reset">Reset</button></div>
    </form>`,
  );
  const result = card(
    "Test result",
    `<p id="run-status" role="status">Run a test to inspect the answers and preview what visitors see.</p>
    <div id="result-views" role="group" aria-label="Result view" hidden>
      <button data-view="answers" aria-pressed="true">Answer IDs</button>
      <button data-view="preview" aria-pressed="false">Visitor preview</button>
      <button data-view="json" aria-pressed="false">JSON</button>
    </div>
    <div id="response"></div>`,
  );
  $("#content").innerHTML = `<div class="grid playground">${controls}${result}${provider}</div>`;

  const form = $("#play"),
    status = $("#run-status"),
    views = $("#result-views"),
    response = $("#response");
  let view = "answers",
    run;
  function render() {
    const { answers } = run.response;
    if (view === "answers") {
      response.replaceChildren(...answers.map(playgroundAnswer));
    } else if (view === "preview") {
      const reply = document.createElement("div");
      reply.className = "chat-message reply";
      for (const part of answers) addResponse(reply, part, { newTab: true });
      response.replaceChildren(reply);
    } else {
      const json = document.createElement("pre");
      json.textContent = JSON.stringify(run, null, 2);
      response.replaceChildren(json);
    }
  }
  function clear() {
    run = null;
    views.hidden = true;
    response.replaceChildren();
  }
  for (const button of views.querySelectorAll("button")) {
    button.onclick = () => {
      view = button.dataset.view;
      for (const option of views.children)
        option.setAttribute("aria-pressed", String(option === button));
      render();
    };
  }
  const initialStatus = status.textContent;
  form.elements.language.onchange = () => {
    const { message, language } = form.elements;
    if (Object.values(samples).includes(message.value))
      message.value = samples[language.value];
  };
  form.onreset = () => {
    clear();
    status.textContent = initialStatus;
    form.querySelector("details").open = false;
  };
  form.onsubmit = async (event) => {
    event.preventDefault();
    const request = Object.fromEntries(new FormData(form));
    request.guide_only = form.elements.guide_only.checked;
    for (const field of form.elements) field.disabled = true;
    clear();
    status.textContent = "Testing…";
    try {
      const data = await api("playground", request);
      run = { request, response: data };
      status.textContent = `${data.outcome} · ${data.ms} ms · IDs validated`;
      views.hidden = false;
      render();
    } catch (error) {
      status.textContent = error.message;
    } finally {
      for (const field of form.elements) field.disabled = false;
    }
  };
}
async function tools() {
  const d = await api("health");
  const provider = card(
    "Provider connection",
    `<div id="provider">${providerInfo(d)}</div><p>Live tests may incur provider charges. Responses over 5 seconds are marked slow.</p><button class="primary" id="probe">Test connection</button>`,
  );
  if (route === "system") {
    const [web, backend] = await Promise.all([ping("/"), ping("/api/health")]);
    $("#content").innerHTML =
      `<div class="grid">${card("Service checks", pairs({ Checked: date(d.checked), Website: web ? "Online" : "Unavailable", API: backend ? "Online" : "Unavailable", Database: d.database + " · Online", Submissions: d.n, "Last received": date(d.latest), "Email alerts": "Not configured" }), '<button id="refresh">Refresh</button>')}${provider}</div>`;
    $("#refresh").onclick = () => tools().catch(fail);
  } else {
    playground(provider);
  }
  $("#probe").onclick = async (e) => {
    const btn = e.target;
    btn.disabled = true;
    btn.textContent = "Testing…";
    try {
      await api("connection");
      $("#provider").innerHTML = providerInfo(await api("health"));
    } catch (err) {
      fail(err);
    } finally {
      btn.disabled = false;
      btn.textContent = "Test connection";
    }
  };
}
async function start() {
  session = await api("session");
  layout();
  if (route === "enquiries") {
    for (let [k, v] of new URLSearchParams(location.search))
      if (["status", "view", "start", "end"].includes(k)) filters[k] = v;
    await list();
  } else if (route === "activity") await activity();
  else if (route === "settings")
    $("#content").innerHTML = card(
      "Administrator",
      pairs({
        "Signed in as": session.actor,
        Access: session.local ? "Local development" : "Single administrator",
        "Time zone": "Asia/Kolkata (IST)",
        [session.local ? "Idle exit" : "Idle sign-out"]: "30 minutes",
      }) +
        (session.local
          ? "<p>Using local SQLite data. Exiting returns to the website. Cloudflare sign-in is available on the deployed site.</p>"
          : "<p>Manage the sign-in policy, MFA and session duration in Cloudflare Access. Authentication events are recorded there.</p>"),
    );
  else if (["system", "assistant"].includes(route)) await tools();
  else await overview();
}
start().catch((err) => {
  if ($("#content")) $("#content").textContent = err.message;
  else if (!root.querySelector("a"))
    root.textContent =
      "Unable to open dashboard. Check access and database availability.";
});
