// The director page: start a project, follow it, answer questions, talk to it. Uses the sign-in of the studio.
const $ = (id) => document.getElementById(id);
const KEY = "studiomaker_tokens";
const make = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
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
  const r = await fetch(`${BASE}/${path}`, { method: body ? "POST" : "GET", headers: { Authorization: `Bearer ${await token()}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body) });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "请求失败，请稍后重试");
  return data;
}

/** A file as base64; pictures as JPEG of at most 2400 px. */
async function packed(f) {
  let blob = f;
  if (f.type.startsWith("image/")) {
    const image = await createImageBitmap(f), k = Math.min(1, 2400 / Math.max(image.width, image.height)), c = make("canvas", { width: image.width * k, height: image.height * k });
    c.getContext("2d").drawImage(image, 0, 0, c.width, c.height);
    blob = await new Promise((done) => c.toBlob(done, "image/jpeg", 0.88));
  }
  return new Promise((done, fail) => { const r = new FileReader(); r.onload = () => done(r.result.split(",")[1]); r.onerror = fail; r.readAsDataURL(blob); });
}

const STATES = { working: "正在工作", asking: "等您回答", waiting: "等您的消息", done: "已完成", failed: "中断了，发一条消息可以继续" };
const STEPS = { web_search: "搜索", duckduckgo: "搜索", commons_images: "找图", save_reference: "保存参考", WebFetch: "读网页", Read: "查看", Write: "编写", Edit: "修改", Skill: "查手册" };
let current = null, after = 0, timer = null, group = null, generation = 0;
const isVideo = (f) => /\.(mp4|webm|mov)$/i.test(f), isAudio = (f) => /\.(wav|mp3|m4a)$/i.test(f);
const media = (f) => isVideo(f) ? make("video", { src: f, controls: true, preload: "metadata" }) : isAudio(f) ? make("audio", { src: f, controls: true })
  : /\.(jpe?g|png|webp|gif)$/i.test(f) ? make("a", { href: f, target: "_blank" }, make("img", { src: f, alt: "", loading: "lazy" })) : make("a", { href: f, target: "_blank", textContent: decodeURIComponent(f.split("/").pop()) });

/** Text with **bold** as elements; everything else stays plain text. */
const rich = (text) => text.split(/\*\*(.+?)\*\*/g).map((part, i) => i % 2 ? make("b", { textContent: part }) : part);

function question(e, open) {
  const chosen = {}, card = make("div", { className: "card" });
  for (const q of e.questions || []) {
    card.append(make("h3", { textContent: q.question }));
    for (const o of q.options) {
      const b = make("button", { type: "button", className: "opt", disabled: !open }, make("b", { textContent: o.label }), make("span", { textContent: o.description || "" }));
      b.setAttribute("aria-pressed", "false");
      b.onclick = () => {
        const set = chosen[q.question] ??= new Set();
        if (!q.multiSelect) set.clear();
        set.has(o.label) ? set.delete(o.label) : set.add(o.label);
        for (const x of b.parentNode.querySelectorAll(".opt")) if (x.dataset.q === q.question) x.setAttribute("aria-pressed", String(set.has(x.dataset.o)));
      };
      b.dataset.q = q.question; b.dataset.o = o.label;
      card.append(b);
    }
  }
  if (open) card.append(make("div", { className: "row" }, make("button", { className: "go", textContent: "确定", onclick: async (ev) => {
    const answers = Object.fromEntries(Object.entries(chosen).filter(([, s]) => s.size).map(([k, s]) => [k, [...s].join(", ")]));
    if (Object.keys(answers).length < e.questions.length) return void ($("status").textContent = "请先选择，或在下面直接写您的意见");
    ev.target.disabled = true;
    await send("answer", { answers });
  } }), make("span", { textContent: "也可以在下面直接写意见" })));
  return card;
}
function draw(e, open) {
  if (e.kind === "step") {
    if (!group) { group = make("details", { className: "ev steps" }, make("summary"), make("ol")); $("feed").append(group); }
    const text = `${STEPS[e.tool] || (e.tool === "Bash" ? "执行" : e.tool)}：${e.text || ""}`;
    group.lastChild.append(make("li", { textContent: text }));
    group.firstChild.textContent = `${group.lastChild.children.length} 个步骤，最近：${text}`;
    return;
  }
  group = null;
  const box = make("div", { className: "ev" });
  if (e.kind === "user") box.append(make("div", { className: "me", textContent: e.text }));
  else if (e.kind === "answer") box.append(make("div", { className: "me", textContent: (e.auto ? "（自动）" : "") + (e.text || Object.values(e.answers || {}).join("；")) }));
  else if (e.kind === "say") box.append(make("div", { className: "said" }, ...rich(e.text)));
  else if (e.kind === "error") box.append(make("div", { className: "bad", textContent: e.text }));
  else if (e.kind === "show") box.append(make("figure", {}, make("div", { className: "pics" + (e.files.length === 1 ? " one" : "") }, ...e.files.map(media)), make("figcaption", { textContent: e.caption })));
  else if (e.kind === "ask") box.append(question(e, open));
  else if (e.kind === "video") box.append(make("div", { className: "film-card" }, make("video", { src: e.video, poster: e.thumbnail, controls: true }), make("div", {}, make("b", { textContent: e.title }), make("p", {}, ...rich(e.summary)),
    make("a", { href: e.video, download: "", textContent: "下载" }), ...(e.sources ? [" · ", make("a", { href: e.sources, target: "_blank", textContent: "依据与来源" })] : []))));
  $("feed").append(box);
}
async function poll(mine) {
  try {
    const { meta, events } = await api(`projects/${current}?after=${after}`);
    if (mine !== generation) return;
    const feed = $("feed"), low = feed.scrollHeight - feed.scrollTop - feed.clientHeight < 160;
    events.forEach((e, i) => { draw(e, e.kind === "ask" && !e.auto && meta.status === "asking" && !events.slice(i + 1).some((x) => x.kind === "answer")); after = Math.max(after, e.at); });
    if (events.length && low) feed.scrollTop = feed.scrollHeight;
    $("status").replaceChildren(...(meta.status === "working" ? [make("i")] : []), STATES[meta.status] || "");
    document.title = `${meta.title} · 导演`;
  } catch (err) { if (mine === generation) $("status").textContent = err.message; }
  if (mine === generation) timer = setTimeout(() => poll(mine), document.hidden ? 15000 : 4000);
}
async function send(action, body) {
  try { await api(`projects/${current}/${action}`, body); clearTimeout(timer); poll(generation); }
  catch (err) { $("status").textContent = err.message; }
}
async function list() {
  const all = await api("projects");
  $("projects").replaceChildren(...all.map((p) => { const b = make("button", { className: "p", onclick: () => open(p.pk) }, p.title, make("small", { textContent: `${p.mode === "drama" ? "短剧" : "短视频"} · ${STATES[p.status] || ""}` })); b.setAttribute("aria-current", String(p.pk === current)); return b; }));
}
function open(id) {
  clearTimeout(timer); generation++; current = id; after = 0; group = null;
  history.replaceState(null, "", id ? `#${id}` : location.pathname);
  $("start").classList.toggle("hidden", !!id); for (const x of ["feed", "bar"]) $(x).classList.toggle("hidden", !id);
  $("feed").replaceChildren(); list();
  if (id) poll(generation);
}
$("new").onclick = () => open(null);
$("create").onsubmit = async (ev) => {
  ev.preventDefault(); const b = ev.submitter; b.disabled = true; $("problem").textContent = "";
  try { const { id } = await api("projects", { text: $("idea").value, mode: ev.target.mode.value, auto: $("auto").checked }); $("idea").value = ""; open(id); }
  catch (err) { $("problem").textContent = err.message; } finally { b.disabled = false; }
};
$("talk").onsubmit = async (ev) => { ev.preventDefault(); const text = $("words").value.trim(); if (!text) return; $("words").value = ""; await send("message", { text }); };
$("words").onkeydown = (ev) => { if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); $("talk").requestSubmit(); } };
$("attach").onclick = () => $("file").click();
$("file").onchange = async () => {
  const paths = [];
  for (const f of $("file").files) {
    $("status").textContent = `正在上传 ${f.name}`;
    try { paths.push((await api(`projects/${current}/upload`, { name: f.type.startsWith("image/") ? f.name.replace(/\.\w+$/, "") + ".jpg" : f.name, data: await packed(f) })).path); }
    catch (err) { $("status").textContent = `${f.name}：${err.message}`; }
  }
  $("file").value = ""; if (paths.length) await send("message", { text: `我上传了参考文件（用 uploads 命令取回）：\n${paths.join("\n")}` });
};
open(location.hash.slice(1) || null);
