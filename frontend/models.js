// The model library (buildings, scenes, props, creatures) and the workbench, where a model is made in a conversation. Talks to the API of the director.
import { STATES, createFeed, make, upload } from "/conversation.js";

export const KINDS = { building: "建筑", scene: "场景", prop: "道具", nature: "动植物", sculpture: "雕塑" };
const NAMES = { ...KINDS, person: "人物" };          // people are made on the other half of the library
const EXAMPLES = { building: "例如：宋代风格的木结构八角亭，朱红柱子、灰瓦，檐角微微翘起，亭内有石桌石凳", scene: "例如：雨后的江南小巷，青石板路，两侧白墙黑瓦，一盏红灯笼", prop: "例如：唐代鎏金银香囊，镂空卷草纹，可以打开",
  nature: "例如：一棵两百年的老银杏，深秋，叶子金黄，树下落了一层", sculpture: "例如：汉白玉石狮子，明代风格，蹲坐，右爪踩绣球" };

export function createModelStudio({ esc, toast, token }) {
  const $ = (id) => document.getElementById(id);
  const M = { base: null, own: [], public: [], works: [], filter: "all", kind: "building", files: [], from: null, view: null, viewer: null, timer: null, generation: 0, part: null, versions: [], shown: null, feed: null, after: 0 };

  async function api(path, body) {
    if (!await available()) throw new Error("建模服务暂时连不上，请稍后重试");
    const r = await fetch(`${M.base}/${path}`, { method: body ? "POST" : "GET", headers: { Authorization: `Bearer ${await token()}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || "请求失败，请稍后重试");
    return data;
  }
  /** Where the director's API is; false on sites without it. */
  async function available() {
    if (M.base === null) { try { const r = await fetch("/director.json", { cache: "no-store" }); M.base = r.ok ? (await r.json()).api : ""; } catch { M.base = ""; } }
    return !!M.base;
  }
  async function load() {
    const [models, works] = await Promise.all([api("models"), api("projects")]);
    M.own = models.own; M.public = models.public.filter((m) => !models.own.some((o) => o.pk === m.pk)); M.works = works.filter((p) => p.mode === "model");
  }
  const size = (m) => m.info?.size ? m.info.size.map((x) => x >= 10 ? Math.round(x) : Math.round(x * 100) / 100).join(" × ") + " 米" : "";
  const page = (name) => { for (const id of ["modelHome", "modelDetail", "modelBench"]) $(id).classList.toggle("hidden", id !== name); };
  function leave() { M.generation++; clearTimeout(M.timer); M.viewer?.close(); M.viewer = null; M.part = null; M.shown = null; M.view = null; }
  async function viewer(box, pick) {
    const mine = M.generation, { createViewer, LOOKS } = await import("/viewer.js");
    if (mine !== M.generation) return null;          // another page was opened meanwhile
    try { M.viewer = createViewer(box, { pick }); } catch { box.replaceChildren(make("p", { className: "hint", textContent: "这个浏览器不能显示 3D 画面，请看下面的渲染图。" })); return null; }
    return LOOKS;
  }
  function lights(row, looks) {
    row.replaceChildren(...Object.entries(looks).map(([id, [name]]) => { const b = make("button", { type: "button", textContent: name, onclick: () => { M.viewer.light(id); for (const x of row.children) x.setAttribute("aria-pressed", String(x === b)); } }); b.setAttribute("aria-pressed", String(id === "noon")); return b; }));
  }

  // ---------------------------------------------------------------- the library
  const card = (m, sub) => `<article class="figure-card"><button type="button" class="figure-picture" data-open="${esc(m.pk)}" aria-label="查看${esc(m.title)}">${(m.pictures?.[0] || m.thumbnail) ? `<img src="${esc(m.pictures?.[0] || m.thumbnail)}" alt="" loading="lazy">` : m.status === "working" ? '<span class="spinner"></span>' : '<span class="hint">还没有画面</span>'}</button>
    <div class="figure-foot"><span><b>${esc(m.title)}</b><small>${esc(sub)}</small></span></div></article>`;
  function renderHome() {
    const show = (list) => list.filter((m) => M.filter === "all" || m.kind === M.filter);
    const line = (m) => [NAMES[m.kind], size(m)].filter(Boolean).join(" · ");
    $("modelFilters").innerHTML = [["all", "全部"], ...Object.entries(NAMES).filter(([id]) => KINDS[id] || [...M.own, ...M.public].some((m) => m.kind === id))].map(([id, name]) => `<button type="button" data-filter="${id}" aria-pressed="${id === M.filter}">${name}</button>`).join("");
    $("modelOwn").innerHTML = show(M.own).map((m) => card(m, line(m) + (m.public ? " · 已公开" : ""))).join("") || '<p class="hint">还没有。做好的模型点「存入模型库」就会出现在这里。</p>';
    $("modelPublic").innerHTML = show(M.public).map((m) => card(m, line(m))).join("") || '<p class="hint">这一类还没有公开的模型。</p>';
    $("modelWorks").innerHTML = M.works.map((p) => card(p, `${KINDS[p.kind] || "模型"} · ${STATES[p.status] || ""}`)).join("");
    $("modelWorksHead").classList.toggle("hidden", !M.works.length);
    $("modelKinds").innerHTML = Object.entries(KINDS).map(([id, name]) => `<button type="button" data-kind="${id}" aria-pressed="${id === M.kind}">${name}</button>`).join("");
    $("modelFrom").innerHTML = M.from ? `<span class="chosen-actor"><img src="${esc(M.from.pictures[0])}" alt="">在「${esc(M.from.title)}」的基础上改<button type="button" id="modelNoFrom" aria-label="不用这个模型做基础">✕</button></span>` : "";
    $("modelWish").placeholder = M.from ? "想改哪里？例如：屋顶换成绿色琉璃瓦，四周加一圈栏杆" : EXAMPLES[M.kind];
    $("modelFiles").textContent = M.files.length ? `已选 ${M.files.length} 个文件：${M.files.map((f) => f.name).join("、")}` : "";
  }
  async function openHome() {
    leave(); page("modelHome"); renderHome();
    const mine = M.generation;
    try { await load(); if (mine === M.generation) renderHome(); } catch (e) { toast(e.message, "err"); }
  }
  async function create() {
    const text = $("modelWish").value.trim();
    if (text.length < 2) { $("modelWish").focus(); return toast("先写下想要什么模型", "err"); }
    const b = $("modelCreate"); b.disabled = true;
    try {
      const { id } = await api("projects", { mode: "model", kind: M.kind, text, draft: true, models: M.from ? [M.from.pk] : [] });
      const files = await upload(api, id, M.files, (t) => { $("modelFiles").textContent = t; });
      if (files.length < M.files.length && !confirm("有参考图没有传上去，仍然开始吗？")) return;
      await api(`projects/${id}/start`, { files });
      $("modelWish").value = ""; M.files = []; M.from = null;
      location.hash = `#/models/${id}`;
    } catch (e) { toast(e.message, "err"); } finally { b.disabled = false; renderHome(); }
  }

  // ---------------------------------------------------------------- one model of the library
  async function openModel(id) {
    leave(); page("modelDetail"); $("modelTitle").textContent = "正在加载…"; $("modelBody").classList.add("hidden");
    const mine = M.generation;
    try { const m = await api(`models/${id}`); if (mine !== M.generation) return; M.view = m; }
    catch (e) { toast(e.message, "err"); location.hash = "#/models"; return; }
    renderModel(); $("modelBody").classList.remove("hidden");
    if (!M.view.web) return;
    const looks = await viewer($("modelStage"), (part) => { $("modelPart").textContent = part ? `选中：${part}` : "拖动旋转，滚轮缩放，点一下看部位名称"; });
    if (!looks || mine !== M.generation) return;
    lights($("modelLights"), looks); $("modelPart").textContent = "正在载入 3D 模型…";
    try { await M.viewer.load(M.view.web); $("modelPart").textContent = "拖动旋转，滚轮缩放，点一下看部位名称"; } catch { $("modelPart").textContent = "3D 模型没有载入，请刷新重试"; }
  }
  function renderModel() {
    const m = M.view;
    $("modelTitle").textContent = m.title; $("modelText").textContent = m.note || "";
    $("modelFacts").textContent = [NAMES[m.kind], size(m), m.web && `第 ${m.version} 版`, m.info?.triangles ? `${(m.info.triangles / 1e4).toFixed(m.info.triangles < 1e5 ? 1 : 0)} 万个面` : "", m.public ? "所有人可用" : "只有您能用"].filter(Boolean).join(" · ");
    $("modelPictures").innerHTML = m.pictures.map((u) => `<a href="${esc(u)}" target="_blank"><img src="${esc(u)}" alt="" loading="lazy"></a>`).join("");
    $("modelSources").classList.toggle("hidden", !m.sources?.length); $("modelSourceList").replaceChildren(...(m.sources || []).map((s) => make("li", { textContent: s })));
    for (const id of ["modelRename", "modelShare", "modelDelete"]) $(id).classList.toggle("hidden", !m.own);
    $("modelShare").textContent = m.public ? "改为仅自己可用" : "公开给所有人";
    $("modelFilesRow").classList.toggle("hidden", !m.web); if (m.web) { $("modelBlend").href = m.blend; $("modelGlb").href = m.web; }
    for (const id of ["modelStage", "modelStageBar", "modelChange"]) $(id).classList.toggle("hidden", !m.web);
  }
  async function change(body, done) {
    try { M.view = await api(`models/${M.view.pk}/update`, body); renderModel(); toast(done); } catch (e) { toast(e.message, "err"); }
  }

  // ---------------------------------------------------------------- the workbench
  async function openBench(id) {
    leave(); page("modelBench"); M.after = 0; M.versions = []; M.project = id;
    $("benchTitle").textContent = "正在加载…"; $("benchEmpty").classList.remove("hidden"); $("benchTools").classList.add("hidden"); $("benchVersions").replaceChildren(); $("benchState").textContent = "";
    M.feed = createFeed({ box: $("benchFeed"), problem: (t) => { $("benchState").textContent = t; }, answer: (answers) => send("answer", { answers }), model: version }); M.feed.clear();
    const mine = M.generation, looks = await viewer($("benchStage"), select);
    if (mine !== M.generation) return;
    if (looks) lights($("benchLights"), looks);
    poll(mine);
  }
  function select(part) {
    M.part = part;
    $("benchPart").textContent = part ? `已选中「${part}」，接下来的话只针对它` : "点模型的一个部位，可以只改那里";
    $("benchPart").classList.toggle("on", !!part); $("benchPartClear").classList.toggle("hidden", !part);
  }
  function version(e) {
    M.versions.push(e);
    return make("button", { type: "button", className: "version", onclick: () => showVersion(e) }, make("img", { src: e.pictures[0], alt: "" }), make("span", {}, make("b", { textContent: `${e.title} · 第 ${e.version} 版` }), make("small", { textContent: e.note || e.about || "" })));
  }
  async function showVersion(e) {
    const again = M.shown && M.shown.name === e.name; M.shown = e; select(null);
    $("benchEmpty").classList.add("hidden"); $("benchTools").classList.remove("hidden");
    $("benchVersions").replaceChildren(...M.versions.map((v) => { const b = make("button", { type: "button", textContent: M.versions.some((x) => x.name !== v.name) ? `${v.title} ${v.version}` : `第 ${v.version} 版`, onclick: () => showVersion(v) }); b.setAttribute("aria-pressed", String(v === e)); return b; }));
    $("benchFacts").textContent = [size(e), e.info?.parts?.length ? `${e.info.parts.length} 个部位` : ""].filter(Boolean).join(" · ");
    try { await M.viewer?.load(e.web, again); } catch { toast("3D 模型没有载入，请再点一次版本", "err"); }
  }
  async function poll(mine) {
    try {
      const { meta, events } = await api(`projects/${M.project}?after=${M.after}`);
      if (mine !== M.generation) return;
      const box = $("benchFeed"), low = box.scrollHeight - box.scrollTop - box.clientHeight < 160, had = M.versions.length;
      M.feed.add(events, meta.status); for (const e of events) M.after = Math.max(M.after, e.at);
      if (events.length && low) box.scrollTop = box.scrollHeight;
      $("benchTitle").textContent = M.versions.at(-1)?.title || meta.title;
      $("benchState").replaceChildren(...(meta.status === "working" ? [make("span", { className: "spinner" })] : []), meta.status === "working" && !M.versions.length ? "正在做第一版，大约 10 分钟，可以离开页面" : STATES[meta.status] || "");
      $("benchStop").classList.toggle("hidden", meta.status !== "working");
      if (M.versions.length > had) showVersion(M.versions.at(-1));
    } catch (e) { if (mine === M.generation) $("benchState").textContent = e.message; }
    if (mine === M.generation) M.timer = setTimeout(() => poll(mine), document.hidden ? 15000 : 3000);
  }
  async function send(action, body) {
    try { await api(`projects/${M.project}/${action}`, body); clearTimeout(M.timer); poll(M.generation); return true; } catch (e) { $("benchState").textContent = e.message; return false; }
  }
  const context = () => (M.shown && M.shown !== M.versions.at(-1) ? `\n[我看的是第 ${M.shown.version} 版]` : "") + (M.part ? `\n[选中的部位: ${M.part}]` : "");
  async function talk() {
    const text = $("benchWords").value.trim();
    if (text && await send("message", { text: text + context() })) { $("benchWords").value = ""; M.viewer?.select(null); select(null); }
  }
  async function keep() {
    if (!M.shown) return;
    const b = $("benchKeep"); b.disabled = true; b.textContent = "正在存入…";
    try { const m = await api(`projects/${M.project}/keep`, { n: M.shown.n, title: M.shown.title }); toast(`「${m.title}」已存入模型库`); } catch (e) { toast(e.message, "err"); }
    b.disabled = false; b.textContent = "存入模型库";
  }

  // ---------------------------------------------------------------- choosing models for a film
  function bind() {
    const on = (id, find, act) => { $(id).onclick = (e) => { const b = e.target.closest(find); if (b) act(b); }; };
    on("modelFilters", "[data-filter]", (b) => { M.filter = b.dataset.filter; renderHome(); });
    on("modelKinds", "[data-kind]", (b) => { M.kind = b.dataset.kind; renderHome(); });
    on("modelFrom", "#modelNoFrom", () => { M.from = null; renderHome(); });
    for (const id of ["modelOwn", "modelPublic", "modelWorks"]) on(id, "[data-open]", (b) => { location.hash = `#/models/${b.dataset.open}`; });
    $("modelCreate").onclick = create;
    $("modelAttach").onclick = () => $("modelFile").click();
    $("modelFile").onchange = () => { M.files = [...M.files, ...$("modelFile").files].slice(0, 12); $("modelFile").value = ""; renderHome(); };
    $("modelUse").onclick = () => { location.href = `/director.html?models=${encodeURIComponent(M.view.pk)}`; };
    $("modelChange").onclick = () => { M.from = M.view; M.kind = M.view.kind; location.hash = "#/models"; setTimeout(() => $("modelWish").focus(), 300); };
    $("modelRename").onclick = () => { const title = prompt("新的名字", M.view.title)?.trim(); if (title) change({ title }, "已改名"); };
    $("modelShare").onclick = () => { if (M.view.public || confirm("公开后，所有用户都能在作品里使用这个模型。确定公开吗？")) change({ public: !M.view.public }, M.view.public ? "已改为仅自己可用" : "已公开"); };
    $("modelDelete").onclick = async () => { if (!confirm(`删除模型「${M.view.title}」？已经用它的作品不受影响。`)) return; try { await api(`models/${M.view.pk}/delete`, {}); location.hash = "#/models"; } catch (e) { toast(e.message, "err"); } };
    $("benchTalk").onsubmit = (e) => { e.preventDefault(); talk(); };
    $("benchWords").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); talk(); } };
    $("benchAttach").onclick = () => $("benchFile").click();
    $("benchFile").onchange = async () => { const files = [...$("benchFile").files]; $("benchFile").value = ""; const paths = await upload(api, M.project, files, (t) => { $("benchState").textContent = t; }); if (paths.length) send("message", { text: `我上传了参考文件（用 uploads 命令取回）：\n${paths.join("\n")}${context()}` }); };
    $("benchPartClear").onclick = () => { M.viewer?.select(null); select(null); };
    $("benchShot").onclick = () => send("message", { text: `从我现在看的角度渲染一张高清图。\n[视角 ${JSON.stringify({ ...M.viewer.view(), name: M.shown.name, version: M.shown.version })}]` });
    $("benchKeep").onclick = keep;
    $("benchStop").onclick = () => send("stop", {});
  }
  return { bind, available, open: (id) => id?.startsWith("m-") ? openModel(id) : id?.startsWith("p-") ? openBench(id) : openHome(), close: leave };
}
