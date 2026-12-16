"use strict";
// Board content is data. Never parse posts or evidence as HTML, URLs or instructions.
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const pairs = {
  members: ["Members", "Ekip"],
  all: ["Everyone", "Herkes"],
  board: ["Board", "Pano"],
  tasks: ["Tasks", "Görevler"],
  graph: ["Graph", "Grafik"],
  plan: ["Plan", "Plan"],
  details: ["Inspector", "Ayrıntılar"],
  close: ["Close", "Kapat"],
  follow: ["Follow", "Takip"],
  route: [
    "Posted to the local board. The coordinator relays messages.",
    "Yerel panoya yazılır. Mesajları koordinatör iletir.",
  ],
  local: ["Local session · Press ? for shortcuts", "Yerel oturum · Kısayollar için ?"],
  keys: ["Keyboard shortcuts", "Klavye kısayolları"],
  live: ["Live", "Canlı"],
  offline: ["Reconnecting", "Bağlanıyor"],
  denied: ["Reopen the private board URL", "Gizli pano bağlantısını yeniden aç"],
  search: ["Search this run", "Panoda ara"],
  write: ["Send a note…", "Bir not yaz…"],
  failed: ["Message not posted", "Mesaj gönderilemedi"],
  sent: ["Recorded on board", "Panoya kaydedildi"],
  progress: ["Progress", "İlerleme"],
  posts: ["Posts", "Mesaj"],
  active: ["Active", "Aktif"],
  inputs: ["Input", "Yanıt"],
  open: ["In progress", "Sürüyor"],
  done: ["Complete", "Tamamlandı"],
  queued: ["Queued", "Sırada"],
  working: ["Working", "Çalışıyor"],
  waiting: ["Standing by", "Bekliyor"],
  paused: ["Paused", "Durakladı"],
  retired: ["Retired", "Ayrıldı"],
  worker: ["Worker", "Üretici"],
  lead: ["Coordinator", "Koordinatör"],
  sentinel: ["Sentinel", "Gözetmen"],
  verifier: ["Verifier", "Doğrulayıcı"],
  explorer: ["Explorer", "Araştırmacı"],
  orchestrator: ["Orchestrator", "Yönetici"],
  monitor: ["Monitor", "Gözlemci"],
  critic: ["Critic", "Eleştirmen"],
  challenger: ["Challenger", "Sınayıcı"],
  auditor: ["Auditor", "Denetçi"],
  success: ["Success auditor", "Son denetçi"],
  any: ["All events", "Tüm kayıtlar"],
  anyTask: ["All tasks", "Tüm görevler"],
  message: ["Message", "Mesaj"],
  brief: ["Brief", "Görev"],
  opened: ["Opened", "Açıldı"],
  start: ["Started", "Başladı"],
  submit: ["Submitted", "Teslim"],
  pass: ["Passed", "Geçti"],
  fix: ["Needs work", "Düzeltme"],
  pause: ["Paused", "Durdu"],
  resumed: ["Resumed", "Sürüyor"],
  idle: ["Idle", "Sessiz"],
  pending: ["Pending", "Sırada"],
  review: ["For review", "İncelenecek"],
  reviewing: ["In review", "İnceleniyor"],
  rework: ["Rework", "Düzeltme"],
  completed: ["Verified", "Doğrulandı"],
  gate: ["Gate", "Denetim"],
  draft: ["Awaiting approval", "Onay bekliyor"],
  approved: ["Approved", "Onaylandı"],
  planned: ["Planned", "Planlandı"],
  running: ["Executing", "Uygulanıyor"],
  checking: ["Checking", "Denetleniyor"],
  cleared: ["Cleared", "Denetim geçti"],
  handoff: ["Handoff", "Devir"],
  final: ["Final audit", "Son denetim"],
  verified: ["Verified", "Doğrulandı"],
  scope: ["Scope", "Kapsam"],
  requirement: ["Requirements", "Gereksinimler"],
  integrity: ["Integrity", "Doğruluk kuralı"],
  roadmap: ["Milestones", "Aşamalar"],
  checkpoint: ["Checkpoint", "Aşama bitti"],
  begin: ["Milestone", "Aşama"],
  finished: ["Finished", "Tamamlandı"],
  noResults: ["No matching records", "Eşleşen kayıt yok"],
  load: ["Load more", "Daha fazla göster"],
  unread: ["New since last visit", "Son ziyaretten beri yeni"],
  owner: ["Owner", "Sorumlu"],
  avoid: ["Out of scope", "Kapsam dışı"],
  check: ["Acceptance check", "Kabul ölçütü"],
  evidence: ["Evidence", "Kanıt"],
  result: ["Result", "Çıktı"],
  history: ["History", "Geçmiş"],
  thread: ["View thread", "Yazışmaları gör"],
  team: ["Team", "Ekip"],
  round: ["Attempt", "Deneme"],
  requirements: ["Requirements", "Gereksinimler"],
  objective: ["Objective", "Hedef"],
  constraints: ["Constraints", "Kısıtlar"],
  acceptance: ["Acceptance", "Kabul"],
  approval: ["Approval", "Onay"],
  milestone: ["Milestone", "Aşama"],
  prompt: ["Request", "Talep"],
  gates: ["Review gates", "Denetim adımları"],
  path: ["Path", "Yöntem"],
  replay: ["Replay", "Oynat"],
  stop: ["Pause", "Duraklat"],
  graphHint: [
    "Arrows show mentions. Thicker lines mean more messages.",
    "Oklar hitap yönünü, kalınlık mesaj sayısını gösterir.",
  ],
  token: ["Reported tokens", "Bildirilen token"],
  noUsage: ["No measured usage", "Ölçüm yok"],
  assigned: ["Assigned tasks", "Atanan görevler"],
  jump: ["Jump to a post", "Mesaja git"],
  move: ["Move selection", "Seçimi taşı"],
  ends: ["First / last", "İlk / son"],
  inspect: ["Open details", "Ayrıntıyı aç"],
  panes: ["Change pane", "Bölmeyi değiştir"],
  zoom: ["Zoom pane", "Bölmeyi büyüt"],
  back: ["Go back", "Geri dön"],
  reply: ["Compose", "Mesaj yaz"],
  hide: ["Close panels", "Panelleri kapat"],
  mentions: ["Mentions", "Hitaplar"],
  capacity: ["Agents bound", "Bağlı ajan"],
  after: ["Depends on", "Bağımlılıklar"],
  locks: ["Exclusive access", "Özel erişim"],
  reason: ["Reason", "Neden"],
  question: ["Question", "Soru"],
  permission: ["Permission", "İzin"],
  quota: ["Quota", "Kota"],
  blocked: ["Blocked", "Engel"],
  joined: ["Joined", "Katıldı"],
  retire: ["Retired", "Ayrıldı"],
  resume: ["Resumed", "Devam"],
  audience: ["Audience", "Hedef kitle"],
  purpose: ["Purpose", "Amaç"],
  model: ["Model", "Model"],
  group: ["Group", "Grup"],
  within: ["This view", "Bu görünüm"],
  grouped: ["Group members", "Üyelere göre grupla"],
  expand: ["Individual nodes", "Tek tek göster"],
};
let lang = localStorage.getItem("sb-lang") || (navigator.language.startsWith("tr") ? "tr" : "en");
const t = (key) => (Object.hasOwn(pairs, key) ? pairs[key][lang === "tr" ? 1 : 0] : key);
function node(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}
const el = (p, tag, cls, text) => p.appendChild(node(tag, cls, text));
function btn(p, label, fn, cls = "tiny") {
  const n = el(p, "button", cls, label);
  n.type = "button";
  n.onclick = fn;
  return n;
}
function option(p, val, text) {
  const o = el(p, "option", "", text);
  o.value = val;
}
function empty(p) {
  el(p, "div", "empty", t("noResults"));
}
function pill(p, state) {
  return el(p, "span", "pill " + state, t(state));
}
function clock(stamp) {
  return new Date(stamp * 1000).toLocaleTimeString(lang === "tr" ? "tr-TR" : "en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}
function avatar(name) {
  const color =
    name === "coordinator" ? 0 : Array.from(name).reduce((n, c) => n + c.charCodeAt(0), 0) % 6;
  const av = node("div", "avatar a" + color, name.slice(0, 2).toUpperCase());
  const m = members.get(name);
  if (m) el(av, "i", m.state).title = t(m.state);
  return av;
}
const secret = location.hash.slice(1) || sessionStorage.getItem("sb-key");
if (location.hash) {
  sessionStorage.setItem("sb-key", secret);
  history.replaceState(null, "", location.pathname);
}
let state,
  members = new Map(),
  tasks = new Map(),
  events = [],
  etag = "",
  loading = false;
let view = "stream",
  selected = null,
  person = "",
  category = "",
  search = "",
  follow = true;
let amount = 100,
  cursor = 0,
  focus = 1,
  timer = null,
  replay = null,
  firstVisit = true,
  seen = 0,
  grouped = null;
const content = $("#content"),
  main = $("main"),
  feed = () => events[events.length - 1]?.seq || 0;
const bySeq = (n) => (events[n - 1]?.seq === n ? events[n - 1] : events.find((e) => e.seq === n));
const eventMatch = (e, name) =>
  !name ||
  e.sender === name ||
  e.targets.includes(name) ||
  (members.get(name)?.joined < e.seq &&
    (e.targets.includes("all") || e.targets.includes(members.get(name)?.grp)));
const eventTitle = (e) => "@" + e.sender + " · " + t(e.kind);
function select(sel, show = true) {
  selected = sel;
  if (show) {
    main.classList.remove("members");
    main.classList.add("inspector");
  }
  $$(".entry,.work-item,.person").forEach((n) =>
    n.classList.toggle("selected", n.dataset.key === sel),
  );
  drawDetails();
}
function setView(v) {
  if (v === "project" && !state?.team) return;
  stopPlay();
  replay = null;
  view = v;
  category = "";
  amount = 100;
  cursor = 0;
  search = "";
  $("#query").value = "";
  main.classList.remove("members", "inspector", "zoom");
  focus = 1;
  if (state) {
    draw();
    if (v === "stream" && follow) bottom();
    else content.scrollTop = 0;
  }
}
function filterMember(name) {
  person = name;
  setView("stream");
  select(name ? "m:" + name : null, false);
  drawPeople();
}
function strings() {
  document.documentElement.lang = lang;
  $$("[data-t]").forEach((n) => (n.textContent = t(n.dataset.t)));
  $("#language").textContent = lang === "en" ? "TR" : "EN";
  $("#query").placeholder = t("search");
  $("#message").placeholder = t("write");
  $("#keys").title = t("keys");
  $("#rosterButton").title = t("members");
  $("#zoomButton").title = t("zoom");
  const help = $("#help");
  help.replaceChildren();
  for (const [k, key] of [
    ["j / k · ↑ / ↓", "move"],
    ["g / G", "ends"],
    ["Enter / Space", "inspect"],
    ["[ / ]", "jump"],
    ["Tab / ⇧Tab", "panes"],
    ["f", "follow"],
    ["p / /", "search"],
    ["z", "zoom"],
    ["o", "thread"],
    ["m", "reply"],
    ["Esc / q", "hide"],
  ]) {
    const line = el(help, "div", "row");
    el(line, "kbd", "", k);
    el(line, "span", "", t(key));
  }
}
function drawHero() {
  const r = state.run;
  $("#title").textContent = r.title;
  $("#title").title = r.title;
  document.title = r.title + " · Swarm Board";
  $("#context").textContent = [r.client.toUpperCase(), t(r.stage || r.phase), r.milestone]
    .filter(Boolean)
    .join("  /  ");
  $("#mode").textContent = r.mode === "teamwork" ? "Teamwork" : "Swarm";
  $("#demo").hidden = r.client !== "demo";
  $("button[data-view=project]").hidden = !state.team;
  const s = $("#summary");
  s.replaceChildren();
  function metric(key, val) {
    const card = el(s, "div", "metric");
    el(card, "label", "", t(key));
    el(card, "b", "", val);
    return card;
  }
  const done = r.tasks.completed || 0,
    total = tasks.size;
  const bar = el(metric("progress", done + " / " + total), "progress");
  bar.max = total || 1;
  bar.value = done;
  bar.setAttribute("aria-label", t("progress"));
  metric("active", r.members.working || 0);
  metric("posts", r.seq);
  metric("inputs", r.pending_input + (r.stage === "draft" ? 1 : 0));
  $("#line").textContent = "@" + r.latest.sender + "  ·  " + r.latest.text;
}
function drawPeople() {
  const root = $("#rosterList"),
    old = root.scrollTop;
  root.replaceChildren();
  $("#people").textContent = members.size;
  const dest = $("#recipient"),
    prev = dest.value,
    names = new Set(["coordinator", "all"]);
  for (const st of ["working", "paused", "waiting", "queued", "retired"]) {
    const list = state.members.filter((m) => m.state === st);
    if (!list.length) continue;
    el(root, "h3", "group", t(st) + " · " + list.length);
    for (const m of list) {
      if (st !== "retired" && m.role !== "monitor") {
        names.add(m.name);
        if (m.grp) names.add(m.grp);
      }
      const a = btn(
        root,
        "",
        () => {
          select("m:" + m.name);
          dest.value = names.has(m.name) ? m.name : "coordinator";
        },
        "person" + (selected === "m:" + m.name ? " selected" : ""),
      );
      a.dataset.key = "m:" + m.name;
      a.append(avatar(m.name));
      const span = el(a, "div");
      el(span, "b", "", m.name);
      el(span, "small", "", [t(m.role), m.model || m.grp].filter(Boolean).join(" · "));
      const last = bySeq(m.last_post);
      if (last) el(a, "time", "", clock(last.stamp));
      a.title = [t(st), m.model, m.grp, last?.body].filter(Boolean).join(" · ");
    }
  }
  root.scrollTop = old;
  dest.replaceChildren();
  names.forEach((name) => option(dest, name, "@" + name));
  dest.value = names.has(prev) ? prev : "coordinator";
  $("#compose").hidden = state.run.phase === "done";
}
function drawTools() {
  $$("[data-view]").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === view);
    b.setAttribute("aria-pressed", b.dataset.view === view);
  });
  const f = $("#filter"),
    c = $("#category");
  $("#tools").hidden = !["stream", "work"].includes(view);
  f.hidden = !person;
  f.textContent = "@" + person + " ×";
  $("#follow").hidden = view !== "stream";
  $("#follow").setAttribute("aria-pressed", String(follow));
  c.replaceChildren();
  option(c, "", t(view === "stream" ? "any" : "anyTask"));
  const values = view === "stream" ? events.map((e) => e.kind) : state.tasks.map((e) => e.state);
  new Set(values).forEach((k) => option(c, k, t(k)));
  c.value = category;
  c.title = t("within");
}
function clickable(p, key, cls) {
  const a = el(p, "article", cls + (selected === key ? " selected" : ""));
  a.tabIndex = 0;
  a.role = "button";
  a.dataset.key = key;
  a.onclick = () => select(key);
  a.onkeydown = (e) => {
    if (["Enter", " "].includes(e.key)) {
      e.preventDefault();
      e.stopPropagation();
      select(key);
    }
  };
  return a;
}
function matches(...parts) {
  return !search || parts.join(" ").toLocaleLowerCase().includes(search);
}
function drawList() {
  const old = content.scrollTop,
    stream = view === "stream";
  const list = stream
    ? events.filter(
        (e) =>
          eventMatch(e, person) &&
          (!category || e.kind === category) &&
          matches(e.sender, e.body, e.task, e.targets.join(" "), t(e.kind), JSON.stringify(e.data)),
      )
    : state.tasks.filter(
        (tk) =>
          (!person || [tk.owner, tk.reviewer].includes(person)) &&
          (!category || category === tk.state) &&
          matches(...Object.values(tk)),
      );
  const fragment = document.createDocumentFragment();
  if (!list.length) empty(fragment);
  const more = () => {
    const above = content.scrollHeight;
    amount += 100;
    drawList();
    if (stream) content.scrollTop += content.scrollHeight - above;
  };
  if (stream && list.length > amount)
    btn(fragment, t("load") + " · " + (list.length - amount), more, "more");
  for (const item of stream ? list.slice(-amount) : list.slice(0, amount)) {
    if (stream && seen && item.seq === seen + 1) el(fragment, "div", "divider", t("unread"));
    const a = clickable(
      fragment,
      stream ? "e:" + item.seq : "t:" + item.id,
      stream ? "entry" : "work-item",
    );
    a.append(avatar(stream ? item.sender : item.owner));
    const box = el(a, "div", "text"),
      top = el(box, "div", "byline");
    el(top, "b", "", stream ? item.sender : item.id);
    pill(top, stream ? item.kind : item.state);
    if (stream) {
      el(
        top,
        "span",
        "target",
        item.targets
          .slice(0, 3)
          .map((x) => "@" + x)
          .join(" ") + (item.targets.length > 3 ? " +" + (item.targets.length - 3) : ""),
      );
      el(top, "time", "", clock(item.stamp));
      el(box, "p", "", item.kind === "start" ? t(item.body) : item.body);
      if (item.task) el(box, "small", "", "#" + item.task);
    } else {
      el(box, "p", "", item.title);
      el(box, "small", "", "@" + item.owner + " → @" + item.reviewer);
    }
  }
  if (!stream && list.length > amount)
    btn(fragment, t("load") + " · " + (list.length - amount), more, "more");
  content.replaceChildren(fragment);
  content.scrollTop = old;
}
function field(p, k, value) {
  if (value === undefined || value === null || value === "") return;
  el(p, "h3", "", t(k));
  el(p, "p", "copy", value);
}
function showTask(p, m) {
  const sec = el(p, "div", "rule");
  pill(sec, m.state);
  el(sec, "h2", "", m.title);
  el(sec, "small", "", "#" + m.id + " · " + t("round") + " " + m.round);
  field(p, "owner", "@" + m.owner + " → @" + m.reviewer);
  field(p, "avoid", m.avoid);
  field(p, "check", m.check);
  const original = bySeq(m.created);
  field(p, "after", original?.data.after?.join(", "));
  field(p, "locks", original?.data.locks?.join(", "));
  field(p, "result", m.result);
  field(p, "evidence", m.evidence);
  field(p, "milestone", m.milestone);
  el(p, "h3", "", t("history"));
  events
    .filter((e) => e.task === m.id)
    .forEach((e) => btn(p, clock(e.stamp) + " · " + eventTitle(e), () => select("e:" + e.seq)));
}
function showMember(p, m) {
  const row = el(p, "div", "row");
  row.append(avatar(m.name));
  pill(row, m.state);
  el(p, "h2", "", "@" + m.name);
  el(p, "p", "copy", t(m.role));
  btn(p, t("thread"), () => filterMember(m.name), "outline");
  field(p, "reason", t(m.reason));
  field(p, "model", m.model);
  field(p, "group", m.grp);
  el(p, "h3", "", t("assigned"));
  const items = state.tasks.filter((tk) => tk.owner === m.name || tk.reviewer === m.name);
  if (!items.length) el(p, "small", "", "—");
  for (const tk of items) btn(p, "#" + tk.id + " · " + t(tk.state), () => select("t:" + tk.id));
  const latest = bySeq(m.last_post);
  if (latest) field(p, clock(latest.stamp), latest.body);
}
function drawDetails() {
  const p = $("#detailBody"),
    old = p.dataset.key === selected ? p.scrollTop : 0;
  p.replaceChildren();
  p.dataset.key = selected || "";
  const key = selected?.slice(2);
  if (selected?.startsWith("m:") && members.has(key)) showMember(p, members.get(key));
  else if (selected?.startsWith("t:") && tasks.has(key)) showTask(p, tasks.get(key));
  else if (selected?.startsWith("e:") && bySeq(Number(key))) {
    const e = bySeq(Number(key)),
      row = el(p, "div", "row");
    row.append(avatar(e.sender));
    pill(row, e.kind);
    el(row, "time", "right", clock(e.stamp));
    el(p, "h2", "", "@" + e.sender);
    el(p, "small", "target", e.targets.map((x) => "@" + x).join(", "));
    el(p, "p", "copy", e.kind === "start" ? t(e.body) : e.body);
    if (e.task && tasks.has(e.task)) {
      const c = el(p, "div", "detail-card"),
        tk = tasks.get(e.task);
      btn(c, "#" + tk.id + " →", () => select("t:" + tk.id));
      field(c, "check", tk.check);
      field(c, "avoid", tk.avoid);
      field(c, "evidence", tk.evidence);
    }
    for (const [k, v] of Object.entries(e.data)) {
      if (e.task && ["check", "avoid"].includes(k)) continue;
      const val = Array.isArray(v)
        ? v.map((x) => (typeof x === "object" ? JSON.stringify(x) : x)).join(", ")
        : v;
      field(p, k, val);
    }
    if (members.has(e.sender)) btn(p, t("thread"), () => filterMember(e.sender), "outline");
  } else {
    const r = state.run;
    pill(p, r.stage || r.phase);
    el(p, "h2", "", r.title);
    field(p, "capacity", r.usage.agents);
    field(
      p,
      "token",
      r.usage.reported
        ? (r.usage.input + r.usage.output).toLocaleString() +
            " · " +
            r.usage.reported +
            " " +
            t("members")
        : t("noUsage"),
    );
    if (state.team) {
      field(p, "integrity", r.integrity);
      field(p, "milestone", r.milestone);
      btn(p, t("plan"), () => setView("project"), "outline");
    }
  }
  p.scrollTop = old;
}
function drawPlan() {
  const team = state.team,
    r = state.run,
    s = team.spec,
    old = content.scrollTop;
  content.replaceChildren();
  const p = el(content, "div", "project");
  el(p, "h2", "", t("prompt") + " · v" + r.revision);
  const rail = el(p, "div", "rail");
  pill(rail, r.stage);
  pill(rail, s.path);
  pill(rail, s.integrity);
  el(p, "p", "copy", s.objective);
  for (const k of ["purpose", "audience", "constraints"]) field(p, k, s[k]);
  el(p, "h3", "", t("requirements"));
  for (const req of s.requirements) {
    const c = el(p, "div", "detail-card");
    el(c, "b", "", req.id + " · " + req.text);
    el(c, "p", "copy", req.check);
  }
  field(p, "acceptance", s.acceptance);
  field(p, "approval", team.approval || t("draft"));
  field(p, "SHA-256", r.digest);
  el(p, "h3", "", t("roadmap"));
  for (const m of team.milestones) {
    const c = el(p, "div", "detail-card");
    pill(c, m.state);
    el(c, "p", "copy", m.title);
    el(c, "small", "", m.covers.join(" · ") + (m.manager ? " · @" + m.manager : ""));
    if (m.handoff) el(c, "p", "copy", m.handoff);
  }
  el(p, "h3", "", t("gates"));
  const checks = el(p, "div", "rail");
  for (const k of ["critic", "challenger", "auditor", "success"])
    el(
      checks,
      "span",
      "pill " + (r.gates.includes(k) ? "pass" : ""),
      (r.gates.includes(k) ? "✓ " : "") + t(k),
    );
  content.scrollTop = old;
}
function svg(p, tag, attrs, text) {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, String(v)));
  if (text !== undefined) n.textContent = text;
  p.append(n);
  return n;
}
function stopPlay() {
  if (timer) clearInterval(timer);
  timer = null;
}
function mapFrame() {
  content.replaceChildren();
  const canvas = el(content, "div", "canvas"),
    caption = el(canvas, "div", "row");
  el(caption, "small", "", t("graphHint"));
  if (grouped === null) grouped = members.size > 36;
  btn(
    caption,
    t(grouped ? "expand" : "grouped"),
    () => {
      grouped = !grouped;
      mapFrame();
    },
    "tiny right",
  );
  const map = svg(canvas, "svg", { class: "map", "aria-label": t("graph"), role: "group" });
  const defs = svg(map, "defs", {});
  const arrow = svg(defs, "marker", {
    id: "arrow",
    refX: 8,
    refY: 5,
    markerWidth: 8,
    markerHeight: 8,
    markerUnits: "userSpaceOnUse",
    orient: "auto",
    viewBox: "0 0 10 10",
  });
  svg(arrow, "path", { d: "M0 0 L10 5 L0 10Z", fill: "#668a7b" });
  const cutoff = replay ?? feed(),
    links = new Map(),
    names = new Map();
  const alias = (n) => {
    const m = members.get(n);
    if (grouped && m && n !== "coordinator" && n !== "monitor") return m.grp || "·" + t(m.role);
    return n;
  };
  const add = (n) => {
    const id = alias(n);
    if (!names.has(id)) names.set(id, new Set());
    names.get(id).add(n);
    return id;
  };
  add("coordinator");
  for (const m of state.members) if (m.joined < cutoff || cutoff === feed()) add(m.name);
  for (const e of events) {
    if (e.seq > cutoff) break;
    const a = add(e.sender);
    for (const target of e.targets) {
      const b = add(target);
      if (a === b) continue;
      const k = a + "→" + b,
        link = links.get(k) || { a, b, count: 0 };
      link.count++;
      link.last = e.seq;
      links.set(k, link);
    }
  }
  const nodes = Array.from(names.keys()).filter((k) => k !== "coordinator");
  const radius = Math.max(138, nodes.length * 13);
  const width = radius * 2 + 180,
    height = radius * 2 + 96;
  map.setAttribute("viewBox", "0 0 " + width + " " + height);
  const points = new Map();
  function place(n, x, y, r) {
    points.set(n, { x, y, r });
  }
  place("coordinator", width / 2, height / 2, 25);
  nodes.forEach((n, i) => {
    const a = (i * Math.PI * 2) / nodes.length - Math.PI / 2;
    place(n, width / 2 + radius * Math.cos(a), height / 2 + radius * Math.sin(a), 17);
  });
  const labels = [];
  links.forEach((link) => {
    const a = points.get(link.a),
      b = points.get(link.b),
      dx = b.x - a.x,
      dy = b.y - a.y;
    const len = Math.hypot(dx, dy),
      u = dx / len,
      v = dy / len;
    const bend = links.has(link.b + "→" + link.a) ? 20 : 7;
    const x1 = a.x + u * (a.r + 2),
      y1 = a.y + v * (a.r + 2),
      x2 = b.x - u * (b.r + 4),
      y2 = b.y - v * (b.r + 4);
    const mx = (x1 + x2) / 2 - v * bend,
      my = (y1 + y2) / 2 + u * bend;
    const line = svg(map, "path", {
      d: "M" + x1 + " " + y1 + " Q" + mx + " " + my + " " + x2 + " " + y2,
      stroke: link.last === cutoff ? "#12804e" : "#94b4a5",
      "stroke-width": 1 + Math.log2(link.count),
      "marker-end": "url(#arrow)",
      fill: "none",
      opacity: link.last === cutoff ? 1 : 0.72,
    });
    svg(line, "title", {}, link.a + " → " + link.b + " · " + link.count);
    if (link.count > 1) labels.push([mx + (v * bend) / 2, my - (u * bend) / 2, link.count]);
  });
  labels.forEach(([x, y, n]) => svg(map, "text", { x, y, class: "weight" }, n));
  points.forEach(({ x, y, r }, name) => {
    const g = svg(map, "g", { role: "button", tabindex: 0, "aria-label": name });
    const items = Array.from(names.get(name));
    const highlight = selected === "m:" + name;
    svg(g, "circle", {
      cx: x,
      cy: y,
      r,
      fill: name === "coordinator" ? "#164d3c" : highlight ? "#b8ee8e" : "#dff3e5",
      stroke: highlight ? "#19603f" : "#a5c8b4",
      "stroke-width": highlight ? 3 : 1,
    });
    svg(
      g,
      "text",
      { x, y: y + 4, class: "node-initial" + (name === "coordinator" ? " center-label" : "") },
      items.length > 1 ? items.length : name.replace("·", "").slice(0, 2).toUpperCase(),
    );
    svg(g, "text", { x, y: y + r + 15 }, name.length > 18 ? name.slice(0, 16) + "…" : name);
    svg(g, "title", {}, items.join(", "));
    const open = () => {
      if (items.length === 1 && members.has(name)) select("m:" + name);
      else {
        filterMember("");
        $("#query").value = name.replace("·", "");
        $("#query").dispatchEvent(new Event("input"));
      }
    };
    g.onclick = open;
    g.onkeydown = (e) => {
      if (e.key === "Enter") open();
    };
  });
  const current = bySeq(cutoff);
  if (current) el(canvas, "div", "small trim", eventTitle(current) + " · " + current.body);
  const controls = el(canvas, "div", "row replay");
  const seek = (n) => {
    stopPlay();
    replay = Math.max(1, Math.min(feed(), n));
    mapFrame();
  };
  btn(controls, "|‹", () => seek(1));
  btn(controls, "‹", () => seek(cutoff - 1));
  btn(
    controls,
    t(timer ? "stop" : "replay"),
    () => {
      if (timer) stopPlay();
      else {
        if (replay === null || replay === feed()) replay = 1;
        timer = setInterval(() => {
          if (replay >= feed()) {
            stopPlay();
            replay = null;
          } else replay++;
          mapFrame();
        }, 650);
      }
      mapFrame();
    },
    "outline",
  );
  const range = el(controls, "input");
  range.type = "range";
  range.min = 1;
  range.max = feed();
  range.value = cutoff;
  range.setAttribute("aria-label", t("replay"));
  range.oninput = () => (out.value = range.value + " / " + feed());
  range.onchange = () => seek(+range.value);
  const out = el(controls, "output", "", cutoff + " / " + feed());
  btn(controls, "›", () => seek(cutoff + 1));
  btn(
    controls,
    t("live"),
    () => {
      stopPlay();
      replay = null;
      mapFrame();
    },
    "outline",
  );
}
function draw() {
  drawHero();
  drawPeople();
  drawTools();
  drawDetails();
  if (view === "map") mapFrame();
  else if (view === "project") drawPlan();
  else drawList();
}
function bottom() {
  content.scrollTop = content.scrollHeight;
}
function connection(key) {
  $("#connection").textContent = t(key);
  $("#connection").classList.toggle("off", key !== "live");
}
async function update(force = false) {
  if (loading) return;
  if (!secret) {
    connection("denied");
    return;
  }
  loading = true;
  try {
    const res = await fetch("/api/state?after=" + feed(), {
      headers: { "X-Swarm-Key": secret, "If-None-Match": force ? "" : etag },
    });
    if (res.status === 403) {
      connection("denied");
      return;
    }
    if (res.status === 304) {
      connection("live");
      return;
    }
    if (!res.ok) throw Error();
    const next = await res.json(),
      before = feed();
    etag = res.headers.get("ETag") || "";
    state = next;
    events = events.concat(next.events);
    members = new Map(next.members.map((m) => [m.name, m]));
    tasks = new Map(next.tasks.map((t) => [t.id, t]));
    const k = "read-" + next.run.id;
    if (firstVisit) {
      seen = Number(localStorage.getItem(k) || 0);
      selected = next.events.length ? "e:" + feed() : null;
      firstVisit = false;
    }
    draw();
    if (view === "stream" && follow && feed() !== before) {
      bottom();
      localStorage.setItem(k, feed());
    }
    connection("live");
  } catch {
    connection("offline");
  } finally {
    loading = false;
  }
}
function pane(n) {
  focus = (n + 3) % 3;
  const panels = $$(".pane");
  panels.forEach((p, i) => p.classList.toggle("focused", focus === i));
  main.classList.toggle("inspector", focus === 2);
  main.classList.toggle("members", focus === 0);
  panels[focus].focus();
}
function zoom() {
  pane(focus);
  main.classList.toggle("zoom");
}
function filter() {
  search = $("#query").value.trim().toLocaleLowerCase();
  category = $("#category").value;
  amount = 100;
  drawList();
  if (follow && view === "stream") bottom();
}
function followChanges() {
  follow = !follow;
  drawTools();
  if (follow) {
    bottom();
    localStorage.setItem("read-" + state.run.id, feed());
  }
}
function closePanels() {
  if (main.matches(".zoom,.inspector,.members")) {
    main.classList.remove("zoom", "inspector", "members");
    focus = 1;
  } else if (person || category || search) filterMember("");
  else if (view !== "stream") setView("stream");
  else select(null, false);
}
function move(k) {
  if (view === "map" && ["[", "]", "j", "k", "ArrowUp", "ArrowDown", "g", "G"].includes(k)) {
    stopPlay();
    replay =
      k === "g"
        ? 1
        : k === "G"
          ? feed()
          : Math.max(
              1,
              Math.min(feed(), (replay ?? feed()) + (["[", "k", "ArrowUp"].includes(k) ? -1 : 1)),
            );
    mapFrame();
    return;
  }
  const roster = focus === 0;
  if (!roster && k === "g" && view === "stream" && amount < events.length) {
    amount = events.length;
    drawList();
  }
  if (!roster && k === "G" && view === "work" && amount < tasks.size) {
    amount = tasks.size;
    drawList();
  }
  const list = $$(roster ? ".person" : ".entry,.work-item");
  if (!list.length) return;
  const pos = list.findIndex((a) => a.dataset.key === selected);
  cursor = pos < 0 ? 0 : pos;
  if (k === "g") cursor = 0;
  else if (k === "G") cursor = list.length - 1;
  else if (["j", "ArrowDown", "]"].includes(k)) cursor = Math.min(list.length - 1, cursor + 1);
  else if (["k", "ArrowUp", "["].includes(k)) cursor = Math.max(0, cursor - 1);
  select(list[cursor].dataset.key, ["Enter", " "].includes(k));
  list[cursor].scrollIntoView({ block: "nearest" });
}
document.addEventListener("keydown", (e) => {
  if (e.metaKey || e.altKey || e.ctrlKey || $("#dialog").open || !state) return;
  const k = e.key,
    editing = e.target.matches("input,select,textarea");
  if (editing) {
    if (k === "Escape") e.target.blur();
    return;
  }
  if (e.target.matches("button") && [" ", "Enter"].includes(k)) return;
  if (k === "?") $("#dialog").showModal();
  else if (k === "Escape" || k === "q") closePanels();
  else if (k === "f" && view === "stream") followChanges();
  else if (k === "o") {
    const name = selected?.startsWith("m:")
      ? selected.slice(2)
      : selected?.startsWith("e:")
        ? bySeq(+selected.slice(2))?.sender
        : null;
    if (name) filterMember(name);
  } else if (k === "m") $("#message").focus();
  else if (k === "p" || k === "/") {
    if ($("#tools").hidden) setView("stream");
    $("#query").focus();
  } else if (k === "z") zoom();
  else if (k === "Tab" && e.target.matches("body,.pane,#content"))
    pane(focus + (e.shiftKey ? -1 : 1));
  else if (["j", "k", "[", "]", "ArrowUp", "ArrowDown", "g", "G", " ", "Enter"].includes(k))
    move(k);
  else return;
  e.preventDefault();
});
$$("[data-view]").forEach((b) => (b.onclick = () => setView(b.dataset.view)));
$("#filter").onclick = () => filterMember("");
$("#clear").onclick = () => filterMember("");
$("#rosterButton").onclick = () => main.classList.toggle("members");
$("#close").onclick = closePanels;
$("#follow").onclick = followChanges;
$("#zoomButton").onclick = zoom;
$("#keys").onclick = () => $("#dialog").showModal();
$("#language").onclick = () => {
  lang = lang === "tr" ? "en" : "tr";
  localStorage.setItem("sb-lang", lang);
  strings();
  if (state) draw();
  update(true);
};
$("#query").oninput = filter;
$("#category").onchange = filter;
content.addEventListener(
  "wheel",
  (e) => {
    if (e.deltaY < 0 && view === "stream" && follow) followChanges();
  },
  { passive: true },
);
let pending = null;
$("#compose").onsubmit = async (e) => {
  e.preventDefault();
  const input = $("#message"),
    submit = $("#compose button"),
    hint = $("#hint"),
    text = input.value.trim(),
    to = $("#recipient").value;
  if (!text || !to) return;
  if (!pending || pending.text !== text || pending.to !== to)
    pending = { text, to, key: crypto.randomUUID() };
  submit.disabled = true;
  try {
    const res = await fetch("/api/message", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Swarm-Key": secret },
      body: JSON.stringify(pending),
    });
    if (!res.ok) throw Error();
    input.value = "";
    pending = null;
    hint.textContent = t("sent") + " · @" + to;
    await update();
  } catch {
    hint.textContent = t("failed");
  } finally {
    submit.disabled = false;
  }
};
strings();
update();
setInterval(() => {
  if (!document.hidden) update();
}, 1800);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) update();
});
