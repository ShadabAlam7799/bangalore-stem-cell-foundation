"use strict";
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
  days = 30,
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
        422: "Check the fields and add a date for required follow-ups.",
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
function trend(data) {
  let max = Math.max(1, ...data.map((x) => x.n)),
    total = data.reduce((a, x) => a + x.n, 0),
    width = 700 / data.length;
  return `<p>${total} received · Daily peak ${Math.max(...data.map((x) => x.n))}</p><svg class="trend" viewBox="0 0 700 128" role="img" aria-label="Daily enquiries">${[0, 40, 80, 120].map((y) => `<path d="M0 ${y + 4}H700" stroke="#e8eee9"/>`).join("")}${data.map(({ day, n }, i) => `<a href="/admin/enquiries?start=${day}&amp;end=${day}"><rect x="${i * width + width * 0.12}" y="${124 - Math.max(2, (n * 120) / max)}" width="${width * 0.76}" height="${Math.max(2, (n * 120) / max)}" rx="2" fill="${n ? "#167363" : "#cadad4"}"><title>${day} · ${n}</title></rect></a>`).join("")}</svg><div class="line"><span>${data[0].day}</span><span>${data.at(-1).day}</span></div>`;
}
async function overview() {
  const d = await api("overview", { days }),
    stats = [
      ["Total enquiries", d.total, ""],
      ["New", d.fresh, "status=New"],
      ["Pending follow-ups", d.pending, "view=Pending"],
      ["Resolved", d.resolved, "status=Resolved"],
    ];
  const chart = card(
    "Enquiry volume",
    trend(d.trend),
    select(
      "days",
      "",
      { 7: "Last 7 days", 30: "Last 30 days", 90: "Last 90 days" },
      String(days),
      "",
    ),
  );
  const groups = Object.entries(d.groups).map(([key, rows]) =>
    card(
      {
        country: "Top countries",
        interest: "Treatment interest",
        language: "Language",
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
      : `<div class="stats">${stats.map(([label, n, q]) => `<a href="/admin/enquiries?${q}">${label}<strong>${n}</strong></a>`).join("")}</div><div class="grid overview">${chart}${groups[0]}</div>${card("Due today & overdue", table(d.due, true), listLink("view=Pending", "All follow-ups"))}${card("Recent enquiries", table(d.recent), listLink("", "View all"))}`;
  $("[name=days]").onchange = (e) => {
    days = Number(e.target.value);
    overview().catch(fail);
  };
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
function playgroundAnswer({ topic, mode, text, language }) {
  const source = mode === "ai" ? "AI assistant" : "BSCF guide";
  return `<article><div class="line answer-meta"><span>Answer ID <code>${escape(topic)}</code></span><strong>${source}</strong></div><div dir="auto" lang="${language === "ar" ? "ar" : "en"}">${escape(text)}</div></article>`;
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
    $("#content").innerHTML =
      `<div class="grid">${provider}${card("Assistant playground", `<form id="play"><p>Use synthetic questions only. The provider may receive this text.</p><div class="fields">${select("language", "Language", ["en", "ar"], "en", "")}${select("country", "GCC country", session.countries, "", "None")}</div><label>Question<textarea name="message" dir="auto" rows="4" maxlength="600" required>What should I prepare before visiting Bangalore?</textarea></label><button class="primary">Test assistant</button></form><div id="response"></div>`)}</div>`;
    $("#play").onsubmit = async (e) => {
      e.preventDefault();
      const form = e.target,
        btn = form.querySelector("button");
      btn.disabled = true;
      $("#response").textContent = "Testing…";
      try {
        const d = await api(
          "playground",
          Object.fromEntries(new FormData(form)),
        );
        $("#response").innerHTML =
          `<p>${escape(d.outcome)} · ${d.ms} ms · Validated</p>${d.answers.map(playgroundAnswer).join("")}`;
      } catch (err) {
        $("#response").textContent = err.message;
      } finally {
        btn.disabled = false;
      }
    };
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
