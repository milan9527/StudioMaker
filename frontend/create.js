// 自由创作: a conversation with the creation agent, everything it makes on the stage beside it. The API keeps what lasts (events); the live line (WebSocket) brings words while they are written.
import { createBoard } from "/board.js";
import { make, media, question, sources, upload } from "/conversation.js";
import { markdown } from "/skills.js";
import { createKit } from "/create-kit.js";
import { createStage } from "/create-stage.js";

const $ = (id) => document.getElementById(id), root = $("studio");
const KEY = "studiomaker_tokens";
const [AUTH, { api: BASE }] = await Promise.all(["/config.json", "/director.json"].map((f) => fetch(f, { cache: "no-store" }).then((r) => r.json())));
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
async function token() {
  if (!AUTH.clientId) return "local";
  const t = JSON.parse(localStorage.getItem(KEY) || "null");
  if (!t) return location.assign("/");
  if (Date.now() < t.expires_at - 60000) return t.access_token;
  const r = await fetch(`${AUTH.authDomain}/oauth2/token`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams({ client_id: AUTH.clientId, grant_type: "refresh_token", refresh_token: t.refresh_token || "" }) });
  if (!r.ok) return location.assign("/");
  const n = await r.json();
  localStorage.setItem(KEY, JSON.stringify({ ...t, ...n, expires_at: Date.now() + n.expires_in * 1000 }));
  return n.access_token;
}
async function api(path, body) {
  const r = await fetch(`${BASE}/${path}`, { method: body ? "POST" : "GET", headers: { Authorization: `Bearer ${await token()}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "没有成功，请重试");
  return data;
}
const problem = (text) => { $("problem").textContent = text || ""; };

// ---------------------------------------------------------------- state
const VERBS = { Bash: "执行", Read: "查看", Write: "编写", Edit: "修改", Glob: "查找", Grep: "查找", WebFetch: "读网页", web_search: "搜索", duckduckgo: "搜索", commons_images: "找图", archives: "查资料库", propose_sources: "整理资料", save_reference: "存参考", Skill: "翻手册", show_user: "给你看", save_model: "存模型", show_board: "上镜头板", publish: "交片", save_reusable: "整理流程", own: "工具", Agent: "派任务", ToolSearch: "准备" };
let P = null;          // the open project: { id, meta, after, nodes, socket, ... }
const fresh = () => ({ flow: null, team: null, models: [], kit: [], off: { skills: [], tools: [] }, files: [], links: [], marks: [] });
let draft = fresh();          // what goes with the next message
const stage = createStage({ root, ask: (m) => tell(m), mark: (path, small) => { draft.marks.push({ path, small }); chips(); $("words").focus(); }, stopTask: () => tell({ op: "stop" }), esc });
const board = createBoard({ box: $("board"), problem, apply: async (changes) => { try { await api(`projects/${P.id}/edit`, changes); await catchUp(); listen(); return true; } catch (e) { problem(e.message); return false; } } });
const kit = createKit({ api, dialog: $("sheet"), esc, token, begin: (text) => { open(null); $("words").value = text; grow(); $("words").focus(); } });

// ---------------------------------------------------------------- the live line
/** Open the line to the session while it works; it may break at any time, then the API is asked. */
function listen() {
  const p = P;
  if (!p || p.socket || p.opening) return;
  p.opening = true;
  api(`projects/${p.id}/live`).then(({ url }) => {
    if (p !== P) return;
    const s = new WebSocket(url);
    p.socket = s;
    s.onopen = () => { p.opening = false; p.tries = 0; for (const m of p.waiting.splice(0)) s.send(JSON.stringify(m)); };
    s.onmessage = (ev) => { if (p === P) heard(JSON.parse(ev.data)); };
    s.onclose = () => {
      if (p.socket === s) p.socket = null;
      p.opening = false;
      if (p !== P) return;
      catchUp().then(() => { if (p === P && active() && ++p.tries < 40) setTimeout(listen, Math.min(1500 * p.tries, 12000)); });
    };
  }).catch(() => { p.opening = false; });
}
/** Ask the session for something; wakes it when it sleeps. */
function tell(m) {
  if (!P) return;
  if (P.socket?.readyState === 1) P.socket.send(JSON.stringify(m));
  else { P.waiting.push(m); if (m.op !== "stop") stage.hint("正在唤醒这个项目，约半分钟"); listen(); }
}
const active = () => ["working", "asking"].includes(P?.meta.status);
function heard(m) {
  if (m.t === "words") { writing(m.by || "").textContent += m.text; scroll(); now({ what: "write", by: m.by }); }
  else if (m.t === "event") { add([m.e]); }
  else if (m.t === "amend") amend(m.d);
  else if (m.t === "meta") { Object.assign(P.meta, m.d); state(); }
  else if (m.t === "now") now(m);
  else if (m.t === "hello") { Object.assign(P.meta, { tasks: m.tasks, todo: m.todo }); for (const [by, text] of Object.entries(m.writing)) writing(by).textContent = text; if (!m.busy && !m.tasks.length && P.meta.status === "working") catchUp(); state(); stage.hint(""); }
  else if (m.t === "fetch") catchUp();
  else stage.heard(m);
}
async function catchUp() {
  const p = P;
  try {
    const { meta, events } = await api(`projects/${p.id}?after=${p.after}`);
    if (p !== P) return;
    p.meta = meta; add(events); state();
    if (events.length >= 600) return catchUp();
  } catch (e) { if (p === P) problem(e.message); }
}
setInterval(() => { if (P && active() && !P.socket && !document.hidden) { catchUp(); listen(); } }, 6000);

// ---------------------------------------------------------------- the conversation
const box = $("feed");
let low = true;
box.onscroll = () => { low = box.scrollHeight - box.scrollTop - box.clientHeight < 90; };
const scroll = () => { if (low) box.scrollTop = box.scrollHeight; };
/** Where something said or done by this speaker belongs: the conversation, or the card of a role. */
const place = (by) => (by && P.roles.get(by)?.inside) || box;
function writing(by) {
  let w = P.writing.get(by);
  if (!w) { w = make("div", { className: "fc-ev said writing" }); w.style.whiteSpace = "pre-wrap"; P.writing.set(by, w); place(by).append(w); P.group.delete(by); }
  return w;
}
function prose(text) {
  const d = make("div", { className: "said" }); d.innerHTML = markdown(text, esc);
  for (const c of d.querySelectorAll("code")) if (/^[\w\-./\u4e00-\u9fff]+\.(jpe?g|png|webp|mp4|webm|wav|mp3|glb|md|json|py|txt|srt|html)$/i.test(c.textContent) && !c.closest("pre")) { c.classList.add("file"); c.title = "在画面里打开"; c.onclick = () => stage.open(c.textContent.replace(/^\.?\//, "")); }
  return d;
}
const thumb = (f, text) => { const s = media(f), m = s.querySelector?.("img") || s, b = make("button", { type: "button", onclick: () => stage.show(f, text) }); if (m.tagName === "IMG" || m.tagName === "VIDEO") { m.controls = false; m.onload = scroll; b.append(m); if (m.tagName === "VIDEO") b.className = "play"; } else { b.className = "plain"; b.textContent = decodeURIComponent(f.split("/").pop()).replace(/^\d{10,13}-/, ""); } return b; };
function step(e) {
  const d = make("details", { className: "step" }), took = make("span", { className: "took" });
  d.append(make("summary", {}, make("span", { className: "verb", textContent: VERBS[e.tool] || e.tool }), make("span", { className: "what", textContent: e.text || "" }), took));
  d.ontoggle = () => { if (d.open && !d.querySelector("pre")) { const n = P?.nodes.get(e.n)?.e || e; for (const t of [n.detail, n.out]) if (t) d.append(make("pre", { textContent: t })); if (!n.detail && !n.out) d.append(make("pre", { textContent: n.seconds == null ? "还在进行" : "没有输出" })); } };
  const paint = (x) => { const running = x.seconds == null && P && P.live(x); d.classList.toggle("running", running); d.classList.toggle("wrong", x.ok === false); took.textContent = running ? (x.background ? "后台进行中" : "进行中") : x.seconds > .9 ? `${x.seconds < 90 ? Math.round(x.seconds) + " 秒" : Math.round(x.seconds / 60) + " 分钟"}` : ""; };
  paint(e);
  return { el: d, paint };
}
function role(e) {
  const took = make("span", { className: "took" }), inside = make("div", { className: "inside" }, make("div", { className: "brief", textContent: e.detail || "" }));
  const el = make("details", { className: "role", open: false }, make("summary", {}, make("b", { textContent: e.title }), make("span", { className: "what", textContent: e.text }), took), inside);
  const paint = (x) => { const running = x.seconds == null && P && P.live(x); el.classList.toggle("running", running); took.textContent = running ? "在做" : x.seconds == null ? "" : `${x.ok === false ? "没做成" : "做完了"}，用了 ${x.seconds < 90 ? Math.round(x.seconds) + " 秒" : Math.round(x.seconds / 60) + " 分钟"}`; };
  paint(e); P.roles.set(e.title, { inside, e });
  return { el, paint };
}
function add(events) {
  for (const e of events) {
    P.after = Math.max(P.after, e.at);
    const key = e.sk || (e.kind === "user" || e.kind === "answer" ? `u${e.at}` : e.n);          // the page may hear of an event twice
    if (P.seen.has(key) || (typeof key === "string" && key.startsWith("e#") && P.seen.has(e.n))) continue;
    P.seen.add(key); if (!/^u/.test(String(key))) P.seen.add(e.n);
    draw(e, events);
  }
  scroll();
}
function amend(d) { const n = P.nodes.get(d.n); if (!n) return; Object.assign(n.e, d); n.paint(n.e); if (n.e.kind === "role") stage.plan(P.meta, [...P.nodes.values()].map((x) => x.e)); }
function draw(e) {
  const by = e.by || "", home = place(by), item = make("div", { className: "fc-ev" });
  if (e.kind === "say") { P.writing.get(by)?.remove(); P.writing.delete(by); }
  const closed = [...P.asked].pop(); if ((e.kind === "answer" || (e.kind === "user" && P.meta.status !== "asking")) && closed) { closed.el.replaceWith(closed.again()); P.asked.delete(closed); }
  if (e.kind === "step") {
    let g = P.group.get(by);
    if (!g) { g = make("div", { className: "fc-steps" }); home.append(g); P.group.set(by, g); }
    const s = step(e); g.append(s.el); P.nodes.set(e.n, { e, ...s });
    const rows = [...g.querySelectorAll(":scope > .step")];
    if (rows.length > 4) { for (const r of rows.slice(0, -3)) r.classList.add("old"); let m = g.querySelector(".more-steps"); if (!m) { m = make("button", { type: "button", className: "more-steps", onclick: () => { g.classList.toggle("all"); label(); } }); g.prepend(m); } const label = () => { m.textContent = g.classList.contains("all") ? "收起前面的步骤" : `前面还有 ${g.querySelectorAll(".step.old").length} 步`; }; label(); m.onclick = () => { g.classList.toggle("all"); label(); }; }
    return;
  }
  P.group.delete(by);
  if (e.kind === "role") { const r = role(e); home.append(r.el); P.nodes.set(e.n, { e, ...r }); r.el.classList.add("fc-ev"); stage.plan(P.meta, [...P.nodes.values()].map((x) => x.e)); return; }
  if (e.kind === "user") {
    if (e.text) item.append(make("div", { className: "fc-me", textContent: e.text }));
    if (e.files?.length) item.append(make("div", { className: "thumbs" }, ...e.files.map((f) => thumb(f, "我上传的"))));
    if (e.links?.length) item.append(make("div", { className: "fc-me", textContent: e.links.join("\n") }));
  } else if (e.kind === "answer") item.append(make("div", { className: "fc-me", textContent: e.auto ? `（自动选择）${Object.values(e.answers || {}).join("；")}` : e.text || Object.values(e.answers || {}).join("；") }));
  else if (e.kind === "say") item.append(prose(e.text));
  else if (e.kind === "note") item.append(make("p", { className: "aside-line", textContent: e.text }));
  else if (e.kind === "error") item.append(make("p", { className: "problem-line", textContent: e.text }));
  else if (e.kind === "show") { item.append(make("div", { className: "thumbs" }, ...e.files.map((f) => thumb(f, e.caption))), make("p", { className: "fc-caption", textContent: e.caption })); }
  else if (e.kind === "ask" || e.kind === "sources") {
    const build = (open) => e.kind === "ask" ? question(e, open, (answers) => answer({ answers }), problem) : sources(e, open, (choice, text) => answer({ sources: choice, text })), open = !e.auto;
    const el = build(open); item.append(el); if (open) P.asked.add({ el, again: () => build(false) });
  }
  else if (e.kind === "board") { board.show(e); stage.tab("board", true); item.append(make("p", { className: "fc-caption" }, make("b", { textContent: `${e.stage === "draft" ? "小样" : "成片"}第 ${e.version} 版` }), ` 上了镜头板。${e.note || ""}`)); }
  else if (e.kind === "model") item.append(model(e));
  else if (e.kind === "kit") item.append(offer(e));
  else if (e.kind === "video") {
    item.append(make("div", { className: "done" }, make("button", { type: "button", className: "fc-poster", ariaLabel: `播放${e.title}`, onclick: () => stage.show(e.video, e.title) }, make("img", { src: e.thumbnail, alt: "" })), make("div", {}, make("b", { textContent: e.title }), make("p", { textContent: (e.summary || "").replaceAll("**", "") }),
      make("a", { href: e.video, download: "", textContent: "下载" }), ...(e.sources ? [make("a", { href: e.sources, target: "_blank", rel: "noopener", textContent: "依据与来源" })] : []))));
  } else return;
  home.append(item); stage.event(e);
}
function model(e) {
  const b = make("button", { type: "button", className: "quiet", textContent: "存入模型库", onclick: async () => { b.disabled = true; try { await api(`projects/${P.id}/keep`, { n: e.n, title: e.title }); b.textContent = "已存入模型库"; } catch (x) { b.disabled = false; problem(x.message); } } });
  return make("div", {}, make("div", { className: "thumbs" }, make("button", { type: "button", className: "plain", textContent: "转动看模型", onclick: () => stage.show(e.web, e.title) }), ...e.pictures.map((f) => thumb(f, e.title))), make("div", { className: "row" }, make("b", { textContent: e.title }), e.note || e.about || "", b));
}
function offer(e) {
  const names = { flow: "流程", skill: "技能", template: "模版" };
  const b = make("button", { type: "button", className: "go", textContent: "存进我的工具箱", onclick: async () => { b.disabled = true; try { await api(`projects/${P.id}/keep_kit`, { n: e.n }); b.textContent = "已存进工具箱"; kit.forget(); } catch (x) { b.disabled = false; problem(x.message); } } });
  return make("div", { className: "offer" }, make("b", { textContent: `${names[e.type]}：${e.title}` }), make("p", { textContent: e.summary }), make("div", { className: "row" }, b, make("button", { type: "button", className: "quiet", textContent: "看内容", onclick: () => stage.text(`${e.name}/SKILL.md`, e.body) })));
}

// ---------------------------------------------------------------- what is going on
const DOING = { think: "正在想", write: "正在写", Bash: "正在执行", Read: "正在看", Write: "正在编写", Edit: "正在修改", Agent: "正在派任务", web_search: "正在搜索", duckduckgo: "正在搜索" };
/** How long something has been running, once that is worth saying. */
const lasts = (since) => { const m = Math.floor((Date.now() / 1000 - since) / 60); return since && m >= 1 ? `（${m} 分钟）` : ""; };
setInterval(() => { if (P?.meta.tasks?.length && P.meta.status === "working") state(); }, 20000);
function now(m) { P.doing = m; state(); }
function state() {
  const { meta } = P, tasks = meta.tasks || [], n = $("now"), work = meta.status === "working", talking = work && !(meta.talk && tasks.length && !P.doing);
  const words = [];
  if (meta.status === "asking") words.push("等你选择，也可以直接写");
  else if (meta.status === "failed") words.push("中断了，发一条消息就能接着做");
  else if (work && !P.first) words.push("正在准备创作环境，约一分钟");
  else if (work && P.doing) words.push(`${P.doing.by ? P.doing.by : ""}${DOING[P.doing.what] || `正在${VERBS[P.doing.what] || "工作"}`}`);
  else if (work && !tasks.length) words.push("正在工作");
  if (tasks.length) words.push(`后台在做：${tasks.map((t) => t.text + lasts(t.since)).join("、")}。可以继续说话`);
  n.replaceChildren(...(words.length ? [...(meta.status === "asking" || meta.status === "failed" ? [] : [make("i")]), words.join("；")] : [])); n.classList.toggle("hidden", !words.length); n.classList.toggle("calm", !talking);
  $("stop").classList.toggle("hidden", !work); $("cost").textContent = meta.cost ? `$${Number(meta.cost).toFixed(2)}` : "";
  if (document.activeElement !== $("title")) $("title").value = meta.title;
  $("way").textContent = meta.flow ? `流程：${meta.flow.title}` : "";
  document.title = `${work ? "● " : ""}${meta.title} · 自由创作`;
  board.busy(work); stage.plan(meta, [...P.nodes.values()].map((x) => x.e));
  if (meta.status !== P.was) { P.was = meta.status; if (!work) { P.doing = null; for (const w of P.writing.values()) w.classList.remove("writing"); for (const x of P.nodes.values()) x.paint(x.e); } list(); }
}

// ---------------------------------------------------------------- saying something
async function answer(body) {
  try { await api(`projects/${P.id}/answer`, body); P.meta.status = "working"; await catchUp(); listen(); } catch (e) { problem(e.message); }
}
async function gather(id) {          // files of this computer and of earlier projects, now files of this one
  const own = await upload(api, id, draft.files, problem), lent = draft.links.length ? (await api(`projects/${id}/borrow`, { links: draft.links.map((l) => l.link) })).files : [];
  if (own.length < draft.files.length && !confirm("有文件没有传上去，仍然继续吗？")) throw new Error("没有发送");
  problem(""); return [...own, ...lent];
}
async function say() {
  const text = $("words").value.trim(), marks = draft.marks.map((m) => `@${m.path}`).join(" "), full = [marks, text].filter(Boolean).join("\n");
  if (!full && !draft.files.length && !draft.links.length && !draft.flow && !draft.kit.length && !draft.models.length) return $("words").focus();
  $("send").disabled = true; problem("");
  try {
    if (!P) {
      if (!full) throw new Error("先写一句想做什么");
      const { id } = await api("projects", { text: full, mode: "free", auto: $("auto").checked, flow: draft.flow?.id || draft.flow?.name, team: draft.team, models: draft.models.map((m) => m.id), kit: draft.kit.map((k) => k.id), off: draft.off, draft: true });
      await api(`projects/${id}/start`, { files: await gather(id) });
      clearDraft(); await open(id);
    } else {
      const files = await gather(P.id);
      if (draft.flow || draft.kit.length || draft.models.length) {
        await api(`projects/${P.id}/add`, { flow: draft.flow?.id || draft.flow?.name, team: draft.team, models: draft.models.map((m) => m.id), kit: draft.kit.map((k) => k.id), text: files.length ? "" : full });
        if (files.length) await api(`projects/${P.id}/message`, { text: full, files });
      } else await api(`projects/${P.id}/message`, { text: full, files });
      clearDraft(); low = true; await catchUp(); listen();
    }
  } catch (e) { problem(e.message); }
  $("send").disabled = false;
}
function clearDraft() { draft = fresh(); $("words").value = ""; grow(); chips(); problem(""); }
function chips() {
  const chip = (kind, name, off, img) => make("span", {}, ...(img ? [make("img", { src: img, alt: "" })] : []), ...(kind ? [make("em", { textContent: kind })] : []), name, make("button", { type: "button", textContent: "✕", ariaLabel: `去掉${name}`, onclick: () => { off(); chips(); } }));
  const without = draft.off.skills.length + draft.off.tools.length, cut = (k, i) => () => draft[k].splice(i, 1);
  $("chips").replaceChildren(...(draft.flow ? [chip("流程", draft.flow.title + (draft.team ? `（${draft.team.length} 个角色）` : ""), () => { draft.flow = draft.team = null; })] : []), ...draft.marks.map((m, i) => chip("说的是", m.path.split("/").pop(), cut("marks", i), m.small)), ...draft.models.map((m, i) => chip("模型", m.title, cut("models", i))),
    ...draft.links.map((l, i) => chip("素材", l.text || "以前的作品", cut("links", i))), ...draft.kit.map((k, i) => chip({ flow: "流程", skill: "技能", template: "模版", tool: "工具" }[k.type], k.title, cut("kit", i))), ...(without ? [chip("", `关掉 ${without} 项技能和工具`, () => { draft.off = { skills: [], tools: [] }; })] : []), ...draft.files.map((f, i) => chip("文件", f.name, cut("files", i))));
  for (const b of $("ideas").querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.id === (draft.flow?.id || draft.flow?.name)));
}
const grow = () => { const w = $("words"); w.style.height = "auto"; w.style.height = `${Math.min(w.scrollHeight + 2, innerHeight * .34)}px`; };
$("words").oninput = grow;
$("words").onkeydown = (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); say(); } else if (ev.key === "Escape" && P?.meta.status === "working") halt(); };
$("words").onpaste = (ev) => { const f = [...ev.clipboardData.files]; if (f.length) { ev.preventDefault(); draft.files.push(...f); chips(); } };
$("talk").ondragover = (ev) => ev.preventDefault();
$("talk").ondrop = (ev) => { ev.preventDefault(); draft.files.push(...ev.dataTransfer.files); chips(); };
$("composer").onsubmit = (ev) => { ev.preventDefault(); say(); };
$("addFile").onclick = () => $("file").click();
$("file").onchange = () => { draft.files = [...draft.files, ...$("file").files].slice(0, 20); $("file").value = ""; chips(); };
$("addFlow").onclick = async () => { const c = await kit.flows(draft.flow, draft.team); if (c) { draft.flow = c.flow; draft.team = c.team; chips(); } };
$("addMaterial").onclick = async () => { const c = await kit.material(draft, P?.id); if (c) { draft.models = c.models; draft.links = c.links; chips(); } };
$("addKit").onclick = async () => {
  const p = P, c = await kit.tools(p ? { off: p.meta.off, kit: (p.meta.kit || []).filter((k) => ["skill", "tool"].includes(k.type)) } : draft, !!p);
  if (!c) return;
  if (!p) { draft.off = c.off; draft.kit = c.kit; return chips(); }
  try { await api(`projects/${p.id}/choose`, { off: c.off, kit: c.kit.map((k) => k.id), titles: c.titles }); if (p === P) { low = true; await catchUp(); } } catch (e) { problem(e.message); }
};
$("kitOpen").onclick = () => kit.manage();
async function halt() { try { await api(`projects/${P.id}/stop`, {}); await catchUp(); } catch (e) { problem(e.message); } }
$("stop").onclick = halt;
$("title").onchange = () => api(`projects/${P.id}/rename`, { title: $("title").value }).then(() => { P.meta.title = $("title").value; list(); }).catch((e) => problem(e.message));

// ---------------------------------------------------------------- my creations
async function list() {
  const every = await api("projects"), all = every.filter((p) => p.mode === "free");
  $("older").classList.toggle("hidden", !every.some((p) => ["video", "drama"].includes(p.mode)));
  const word = (p) => p.status === "working" ? "正在做" : p.status === "asking" ? "等你选择" : p.status === "failed" ? "中断了" : new Date(1000 * (p.updated || p.created)).toLocaleDateString("zh-CN", { month: "long", day: "numeric" });
  $("projects").replaceChildren(...all.map((p) => { const b = make("button", { type: "button", className: ["working", "asking"].includes(p.status) ? "live" : "", onclick: () => open(p.pk) }, make("span", { textContent: p.title }), make("small", { textContent: word(p) })); b.setAttribute("aria-current", String(p.pk === P?.id)); return b; }));
}
async function open(id) {
  if (id !== P?.id) { draft = fresh(); chips(); }
  P?.socket?.close(); root.classList.remove("show-side", "show-stage", "with-stage");
  P = id ? { id, meta: { status: "", title: "" }, after: 0, nodes: new Map(), roles: new Map(), writing: new Map(), group: new Map(), seen: new Set(), asked: new Set(), waiting: [], tries: 0, doing: null, get first() { return this.nodes.size || this.writing.size || this.doing || this.seen.size > 1; }, live: (x) => P.meta.status === "working" && (!x.background || (P.meta.tasks || []).length > 0) } : null;
  history.replaceState(null, "", id ? `#${id}` : location.pathname);
  for (const x of ["hello", "ideas", "autoRow"]) $(x).classList.toggle("hidden", !!id);
  for (const x of ["top", "feed", "stage"]) $(x).classList.toggle("hidden", !id);
  if (!id) $("now").classList.add("hidden"), $("stop").classList.add("hidden");
  $("send").textContent = id ? "发送" : "开始"; $("words").placeholder = id ? "说说想改什么，或者接下来做什么" : "例如：做一支 30 秒的水墨动画，一只鹤飞过雪山";
  root.classList.toggle("with-stage", !!id); box.replaceChildren(); board.clear(); stage.clear(); low = true; problem(""); document.title = "自由创作 · StudioMaker";
  list().catch((e) => problem(e.message));
  if (!id) return;
  await catchUp();
  if (active()) listen();
}
$("new").onclick = () => { open(null); $("words").focus(); };
$("menu").onclick = () => root.classList.toggle("show-side");
$("stageOpen").onclick = () => root.classList.add("show-stage"); $("stageClose").onclick = () => root.classList.remove("show-stage");
$("talk").onclick = () => root.classList.remove("show-side"); $("menu").addEventListener("click", (ev) => ev.stopPropagation());

/** Ways to begin: the flows that exist. Without one the agent works freely. */
async function ideas() {
  const flows = await kit.ways();
  $("ideas").replaceChildren(make("h2", { textContent: "也可以按一个现成的流程来做" }), ...flows.map((f) => { const b = make("button", { type: "button", onclick: async () => { if ((draft.flow?.id || draft.flow?.name) === (f.id || f.name)) draft.flow = draft.team = null; else if (f.roles?.length) { const c = await kit.flows(f, null); if (c) { draft.flow = c.flow; draft.team = c.team; } } else { draft.flow = f; draft.team = null; } chips(); $("words").focus(); } }, make("b", { textContent: f.title }), make("span", { textContent: f.summary })); b.dataset.id = f.id || f.name; b.setAttribute("aria-pressed", "false"); return b; }));
}
const wanted = new URLSearchParams(location.search);          // brought along from 经验库 or 模型库; open() tidies the address
await open(location.hash.slice(1) || null);
ideas().catch(() => {});
if (!P && wanted.get("flow")) kit.ways().then((all) => { const f = all.find((x) => x.name === wanted.get("flow")); if (f) { draft.flow = f; chips(); } });
if (!P && wanted.get("skill")) fetch("/skills.json").then((r) => r.json()).then(({ skills }) => { const s = skills.find((x) => x.name === wanted.get("skill")); if (!s) return; if (s.flow) return kit.ways().then((all) => { draft.flow = all.find((f) => f.name === s.name); chips(); }); $("words").value = `（用经验「${s.title}」${s.name}）\n`; grow(); $("words").focus(); }).catch(() => {});
if (!P && wanted.get("models")) api("models").then(({ own, public: open }) => { draft.models = [...own, ...open].filter((m, i, a) => wanted.get("models").split(",").includes(m.pk) && a.findIndex((x) => x.pk === m.pk) === i).map((m) => ({ id: m.pk, title: m.title })); chips(); }).catch(() => {});
if (!P) $("words").focus();
