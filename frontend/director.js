// The director page: start a project, follow it, answer questions, talk to it. Uses the sign-in of the studio.
import { createBoard } from "/board.js";
import { STATES, createFeed, make, upload } from "/conversation.js";

const $ = (id) => document.getElementById(id);
const KEY = "studiomaker_tokens";
const [AUTH, { api: BASE }] = await Promise.all(["/config.json", "/director.json"].map((f) => fetch(f, { cache: "no-store" }).then((r) => r.json())));
const tokens = () => JSON.parse(localStorage.getItem(KEY) || "null");

async function token() {
  const t = tokens();
  if (!t) return location.assign("/");
  if (Date.now() < t.expires_at - 60000) return t.access_token;
  const r = await fetch(`${AUTH.authDomain}/oauth2/token`, { method: "POST", headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: AUTH.clientId, grant_type: "refresh_token", refresh_token: t.refresh_token || "" }) });
  if (!r.ok) return location.assign("/");
  const n = await r.json();
  localStorage.setItem(KEY, JSON.stringify({ ...t, ...n, expires_at: Date.now() + n.expires_in * 1000 }));
  return n.access_token;
}
async function api(path, body) {
  const r = await fetch(`${BASE}/${path}`, { method: body ? "POST" : "GET", headers: { Authorization: `Bearer ${await token()}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "请求失败，请稍后重试");
  return data;
}

let current = null, after = 0, timer = null, generation = 0;
const feed = createFeed({ box: $("feed"), problem: (t) => { $("status").textContent = t; }, answer: (answers) => send("answer", { answers }), choose: (sources, text) => send("answer", { sources, text }), model: savedModel,
  board: (e) => { $("board").classList.remove("hidden"); document.body.classList.add("with-board"); board.show(e); } });
const board = createBoard({ box: $("board"), problem: (t) => { $("status").textContent = t; }, apply: (changes) => send("edit", changes) });
const wanted = new URLSearchParams(location.search).get("skill");          // opened from the page 经验库
let chosen = new URLSearchParams(location.search).get("models")?.split(",") || [];          // models of the library for the new film; the library page may bring some along

/** A model the director has made for this film: it can go into the library. */
function savedModel(e) {
  const b = make("button", { type: "button", className: "quiet", textContent: "存入模型库", onclick: async () => {
    b.disabled = true;
    try { const m = await api(`projects/${current}/keep`, { n: e.n, title: e.title }); b.textContent = "已存入，点这里打开"; b.disabled = false; b.onclick = () => window.open(`/#/models/${m.pk}`, "_blank", "noopener"); }
    catch (err) { b.disabled = false; $("status").textContent = err.message; }
  } });
  return make("figure", {}, make("div", { className: "pics" }, ...e.pictures.map((p) => make("a", { href: p, target: "_blank" }, make("img", { src: p, alt: "", loading: "lazy" })))), make("figcaption", {}, `${e.title}：${e.note || e.about || ""} `, b));
}

/** Models of the library for the new film. */
async function showModels() {
  const people = await fetch("/api/figures", { headers: { Authorization: `Bearer ${await token()}` } }).then((r) => r.ok ? r.json() : []).catch(() => []);
  const { own, public: open } = await api("models"), all = [...people.filter((f) => f.cover).map((f) => ({ pk: f.id, title: f.name, pictures: [f.cover] })), ...own, ...open.filter((m) => !own.some((o) => o.pk === m.pk))];
  chosen = chosen.filter((id) => all.some((m) => m.pk === id));
  $("models").classList.toggle("hidden", !all.length);
  $("modelList").replaceChildren(...all.map((m) => {
    const b = make("button", { type: "button", className: "model", onclick: () => { chosen = chosen.includes(m.pk) ? chosen.filter((x) => x !== m.pk) : [...chosen, m.pk]; b.setAttribute("aria-pressed", String(chosen.includes(m.pk))); count(); } }, make("img", { src: m.pictures[0], alt: "", loading: "lazy" }), make("b", { textContent: m.title }));
    b.setAttribute("aria-pressed", String(chosen.includes(m.pk))); return b;
  }));
  const count = () => { $("modelCount").textContent = chosen.length ? `已选 ${chosen.length} 个` : "可以不选"; };
  count(); if (chosen.length) $("models").open = true;
}
async function poll(mine) {
  try {
    const { meta, events } = await api(`projects/${current}?after=${after}`);
    if (mine !== generation) return;
    const box = $("feed"), low = box.scrollHeight - box.scrollTop - box.clientHeight < 160;
    feed.add(events, meta.status); for (const e of events) after = Math.max(after, e.at);
    if (events.length && low) box.scrollTop = box.scrollHeight;
    board.busy(meta.status === "working");
    $("status").replaceChildren(...(meta.status === "working" ? [make("i")] : []), STATES[meta.status] || "");
    document.title = `${meta.title} · 导演`;
  } catch (err) { if (mine === generation) $("status").textContent = err.message; }
  if (mine === generation) timer = setTimeout(() => poll(mine), document.hidden ? 15000 : 4000);
}
async function send(action, body) {
  try { await api(`projects/${current}/${action}`, body); clearTimeout(timer); poll(generation); return true; }
  catch (err) { $("status").textContent = err.message; return false; }
}
async function list() {
  const all = (await api("projects")).filter((p) => !["model", "free"].includes(p.mode));
  $("projects").replaceChildren(...all.map((p) => { const b = make("button", { className: "p", onclick: () => open(p.pk) }, p.title, make("small", { textContent: `${p.mode === "drama" ? "短剧" : "短视频"} · ${STATES[p.status] || ""}` })); b.setAttribute("aria-current", String(p.pk === current)); return b; }));
}
function open(id) {
  clearTimeout(timer); generation++; current = id; after = 0;
  history.replaceState(null, "", id ? `#${id}` : location.pathname);
  $("start").classList.toggle("hidden", !!id); for (const x of ["feed", "bar"]) $(x).classList.toggle("hidden", !id);
  feed.clear(); board.clear(); $("board").classList.add("hidden"); document.body.classList.remove("with-board"); list(); if (!id) showModels().catch(() => {});
  if (id) poll(generation);
}
$("new").onclick = () => open(null);
let own = [];          // files for the new film
const ownFiles = () => $("ownList").replaceChildren(...own.map((f, i) => make("span", { className: "file" }, f.name, make("button", { type: "button", textContent: "✕", ariaLabel: `不用${f.name}`, onclick: () => { own.splice(i, 1); ownFiles(); } }))));
$("ownAdd").onclick = () => $("ownFile").click();
$("ownFile").onchange = () => { own = [...own, ...$("ownFile").files].slice(0, 20); $("ownFile").value = ""; ownFiles(); };
/** What the settings mean depends on each other. */
function settle(byMode) {
  const f = $("create");
  if (byMode) f.depth.value = f.mode.value === "drama" ? "quick" : "full";
  $("kinds").classList.toggle("hidden", f.depth.value === "none"); $("reviewRow").classList.toggle("hidden", f.depth.value === "none" || $("auto").checked);
}
$("create").onchange = (ev) => settle(ev.target.name === "mode");
settle(true);
$("create").onsubmit = async (ev) => {
  ev.preventDefault(); const b = ev.submitter; b.disabled = true; $("problem").textContent = "";
  const f = ev.target, depth = f.depth.value, lines = $("links").value.split(/\s+/).filter(Boolean), wrong = lines.find((l) => !/^https?:\/\//.test(l));
  if (wrong) { $("problem").textContent = `这不是网址：${wrong}`; b.disabled = false; return; }
  try {
    const { id } = await api("projects", { text: $("idea").value, mode: f.mode.value, auto: $("auto").checked, models: chosen, draft: true, links: lines, seconds: Number($("seconds").value) || 0,
      research: { depth, kinds: [...f.querySelectorAll("[name=kind]:checked")].map((k) => k.value), review: $("review").checked && !$("auto").checked } });
    const files = await upload(api, id, own, (t) => { $("problem").textContent = t; });
    if (files.length < own.length && !confirm("有文件没有传上去，仍然开始吗？")) return;
    await api(`projects/${id}/start`, { files });
    $("idea").value = $("links").value = ""; chosen = []; own = []; ownFiles(); $("problem").textContent = ""; open(id);
  }
  catch (err) { $("problem").textContent = err.message; } finally { b.disabled = false; }
};
$("talk").onsubmit = async (ev) => { ev.preventDefault(); const text = $("words").value.trim(); if (!text) return; $("words").value = ""; await send("message", { text }); };
$("words").onkeydown = (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); $("talk").requestSubmit(); } };
$("attach").onclick = () => $("file").click();
$("file").onchange = async () => {
  const paths = await upload(api, current, [...$("file").files], (t) => { $("status").textContent = t; });
  $("file").value = ""; if (paths.length) await send("message", { text: `我上传了参考文件（用 uploads 命令取回）：\n${paths.join("\n")}` });
};
open(location.hash.slice(1) || null);
if (wanted && !current) fetch("/skills.json").then((r) => r.json()).then(({ skills }) => { const s = skills.find((x) => x.name === wanted); if (s && !$("idea").value) { $("idea").value = `（按经验「${s.title}」${s.name} 来做）\n`; $("idea").focus(); } }).catch(() => {});
