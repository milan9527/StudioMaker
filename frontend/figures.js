// Library of 3D characters: ready-made ones, own ones made from a wish, and the picker with which dramas and videos cast them.
export function createFigureStudio({ api, esc, toast, voices }) {
  const $ = (id) => document.getElementById(id);
  const F = { options: null, own: [], view: null, timer: null, filter: "all", form: { style: null, base: "", quality: "fine" }, picked: { create: [], drama: [] } };
  const TASKS = { design: "正在设计角色", draw: "正在制作新版本", film: "正在渲染动作预览" };
  const STATUS = { queued: "排队中", modeling: "建模中", "test render": "试渲染", fixing: "修正中", reviewing: "自审中", designing: "设计造型", "fitting the face": "还原五官", "joints and cloth": "绑定骨骼与布料", "painting back and hands": "绘制细节", rendering: "渲染预览", ready: "可选", failed: "失败" };
  const styleName = (id) => F.options.styles.find((s) => s.id === id)?.name || "";
  const human = (style) => style === "real3d";          // realistic people: one version at a time, not cast in dramas yet
  const film = (urls) => urls.find((u) => u.endsWith(".mp4")), stills = (urls) => urls.filter((u) => u.endsWith(".jpg"));

  async function load() {
    F.options ??= await api("/api/figures/options");
    F.form.style ??= F.options.styles[0]?.id;
    F.own = await api("/api/figures");
  }
  const available = () => !!F.options && (F.options.custom || F.options.ready.length > 0);
  // Everything that can be cast, in one form
  const everybody = () => [...F.own.filter((f) => f.cover && !human(f.style_id)).map((f) => ({ id: f.id, name: f.name, style: f.style_id, cover: f.cover, own: true })),
    ...F.options.ready.map((r) => ({ id: r.id, name: r.character.name, style: r.style_id, cover: stills(r.previews)[1] || stills(r.previews)[0], description: r.description }))];

  // ---------------------------------------------------------------- library page
  async function openList() {
    stop(); F.view = null;
    $("figureHome").classList.remove("hidden"); $("figureProject").classList.add("hidden");
    try { await load(); renderHome(); watch(); } catch (e) { toast(e.message, "err"); }
  }
  function card(f, extra = "") {
    return `<article class="figure-card"><button type="button" class="figure-picture" data-open="${esc(f.id)}" aria-label="查看${esc(f.name || "角色")}">${f.cover ? `<img src="${esc(f.cover)}" alt="" loading="lazy">` : '<span class="spinner"></span>'}</button>
      <div class="figure-foot"><span><b>${esc(f.name || "新角色")}</b><small>${esc(styleName(f.style || f.style_id))}</small></span>${extra}</div></article>`;
  }
  function renderHome() {
    const shown = F.filter === "all" ? F.options.ready : F.options.ready.filter((r) => r.style_id === F.filter);
    $("figureFilters").innerHTML = [["all", "全部"], ...F.options.styles.map((s) => [s.id, s.name])].map(([id, name]) => `<button type="button" data-filter="${id}" aria-pressed="${id === F.filter}">${esc(name)}</button>`).join("");
    $("figureReady").innerHTML = shown.map((r) => card({ id: r.id, name: r.character.name, style: r.style_id, cover: stills(r.previews)[1] || stills(r.previews)[0] })).join("") || '<p class="hint">这种画风还没有现成角色，可以在上面定制一个。</p>';
    $("figureOwn").innerHTML = F.own.map((f) => card(f, f.task ? `<span class="pill run">${TASKS[f.task] || "制作中"}</span>` : f.error ? '<span class="pill err">需要处理</span>' : "")).join("") || '<p class="hint">还没有自己的角色。</p>';
    const base = F.options.ready.find((r) => r.id === F.form.base);
    $("figureBase").innerHTML = base ? `<span class="chosen-actor"><img src="${esc(stills(base.previews)[1] || "")}" alt="">在「${esc(base.character.name)}」的基础上改<button type="button" id="figureNoBase" aria-label="不用这个角色做基础">✕</button></span>` : "";
    $("figureStyles").innerHTML = F.options.styles.map((s) => `<button type="button" class="style-tile" data-style="${s.id}" ${base ? "disabled" : ""} aria-pressed="${s.id === (base?.style_id || F.form.style)}"><div class="sw">${s.swatch.slice(0, 4).map((c) => `<i style="background:${c}"></i>`).join("")}</div><span>${esc(s.name)}</span></button>`).join("");
    $("figureWish").placeholder = base ? "想改哪里？例如：换成红色斗篷，头发剪短" : "例如：二十多岁的女侠，银色长发，墨绿色劲装，腰间挂一只酒葫芦，表情冷淡";
    $("figureHumanHint").classList.toggle("hidden", !human(base?.style_id || F.form.style));
    $("figureQualityField").classList.toggle("hidden", human(base?.style_id || F.form.style));
    $("figureQuality").value = F.form.quality;
    $("figureForm").classList.toggle("hidden", !F.options.custom);
  }
  function watch() {
    stop();
    if (!F.own.some((f) => f.task)) return;
    F.timer = setTimeout(async () => { try { F.own = await api("/api/figures"); renderHome(); } catch { /* try again */ } watch(); }, 8000);
  }
  async function create() {
    const wish = $("figureWish").value.trim();
    if (wish.length < 2) { $("figureWish").focus(); return toast("先写下对角色的要求", "err"); }
    $("figureCreate").disabled = true;
    try {
      const made = await api("/api/figures", { body: { wish, name: $("figureName").value.trim(), style_id: F.form.style, base: F.form.base, quality: F.form.quality } });
      $("figureWish").value = $("figureName").value = ""; F.form.base = "";
      location.hash = `#/figures/${made.figure.id}`;
    } catch (e) { toast(e.message, "err"); }
    $("figureCreate").disabled = false;
  }

  // ---------------------------------------------------------------- one character
  async function openOne(id) {
    stop();
    $("figureHome").classList.add("hidden"); $("figureProject").classList.remove("hidden"); $("figureBody").innerHTML = '<p class="hint">正在加载…</p>'; $("figureTitle").textContent = ""; $("figureText").textContent = "";
    try {
      if (!F.options) await load();
      const ready = F.options.ready.find((r) => r.id === id);
      F.view = ready ? { ready } : await api(`/api/figures/${id}`);
      render(); poll();
    } catch (e) { toast(e.message, "err"); location.hash = "#/figures"; }
  }
  function stop() { clearTimeout(F.timer); F.timer = null; }
  function poll() {
    stop();
    if (!F.view?.figure?.task) return;
    const id = F.view.figure.id;
    F.timer = setTimeout(async () => {
      try {
        const view = await api(`/api/figures/${id}`);
        if (F.view?.figure?.id !== id) return;
        F.view = view;
        if (!view.figure.task) toast(view.figure.error || "做好了", view.figure.error ? "err" : "");
        if (!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) render();
      } catch { /* try again */ }
      poll();
    }, 5000);
  }
  const usable = (style) => human(style) ? '<p class="hint">画风：写实国漫。这种角色暂时还不能用来拍短剧和做视频，正在接入。</p>' : `<div class="figure-use"><button class="btn" type="button" data-act="drama">用来拍短剧</button><button class="btn secondary" type="button" data-act="video">用来做视频</button></div><p class="hint">画风：${esc(styleName(style))}。同一部作品里的 3D 角色需要是同一种画风。</p>`;
  const media = (urls, name) => `${film(urls) ? `<video src="${esc(film(urls))}" poster="${esc(stills(urls)[0] || "")}" controls loop playsinline preload="none"></video>` : ""}<div class="stills">${stills(urls).map((u, i) => `<img src="${esc(u)}" data-zoom alt="${esc(name)} ${["全身", "近景", "半身"][i] || ""}" loading="lazy">`).join("")}</div>`;
  function voicePicker(value) {
    const list = voices().filter((v) => v.language === "zh-CN").sort((a, b) => !!b.role - !!a.role);
    return `<div class="figure-voice"><select class="input" id="figureVoice" aria-label="声音">${list.map((v) => `<option value="${esc(v.id)}" ${v.id === value ? "selected" : ""}>${esc(v.name)}</option>`).join("")}</select><button type="button" class="btn secondary small" data-act="listen">试听</button></div>`;
  }
  function render() {
    const { ready, figure: f, takes = [] } = F.view, busy = !!f?.task;
    $("figureTitle").textContent = ready?.character.name || f.name || "新角色";
    $("figureText").textContent = ready?.description || f.wish;
    $("figureDelete").classList.toggle("hidden", !!ready);
    $("figureDelete").disabled = busy;
    $("figureState").className = `status-line ${busy ? "" : "err"}`;
    $("figureState").innerHTML = busy ? `<span class="spinner"></span>${TASKS[f.task] || "制作中"}，可以离开页面` : esc(f?.error || "");
    if (ready) {
      $("figureBody").innerHTML = `<div class="figure-detail">${media(ready.previews, ready.character.name)}</div>${usable(ready.style_id)}<button class="btn secondary" type="button" data-act="base">在这个角色上改一个新的</button>`;
      return;
    }
    const chosen = takes.find((t) => t.chosen), disabled = busy ? "disabled" : "";
    $("figureBody").innerHTML = `${chosen ? `${usable(f.style_id)}<div class="drama-card"><div class="figure-fields"><label>名字<input class="input" id="figureRename" maxlength="20" value="${esc(f.name)}"></label><label>声音${voicePicker(f.character.voice)}</label><button class="btn secondary" type="button" data-act="save" ${disabled}>保存</button></div></div>
        <div class="figure-again"><input class="input" id="figureNote" maxlength="500" placeholder="想改哪里？例如：头发再长一点，外套换成深蓝"><button class="btn secondary" type="button" data-act="change" ${disabled}>按要求修改</button><button class="btn quiet" type="button" data-act="more" ${disabled}>重新设计一版</button></div>` : busy ? '<p class="hint">建模、试渲染和自审通常需要 10–20 分钟。</p>' : `<button class="btn" type="button" data-act="more">再试一次</button>`}
      <div class="takes wide">${takes.map((t) => `<article class="take ${t.chosen ? "chosen" : ""}" data-number="${t.number}">${t.previews.length ? media(t.previews, f.name) : '<div class="ph"></div>'}
        <div class="take-foot"><span><b>${t.number} 号</b>${t.score != null ? `<span class="score ${t.score >= 75 ? "good" : t.score < 60 ? "bad" : ""}">${t.score} 分</span>` : ""}</span><span class="row">${t.status !== "ready" ? `<span class="pill ${t.status === "failed" ? "err" : "run"}">${esc(STATUS[t.status] || t.status)}</span>`
          : t.chosen ? `${film(t.previews) ? "" : `<button class="btn secondary small" type="button" data-act="film" ${disabled}>看动作</button>`}<span class="pill ok">已选用</span>` : `<button class="btn secondary small" type="button" data-act="choose" ${disabled}>选用</button>`}</span></div>
        ${t.note ? `<p class="hint">要求：${esc(t.note)}</p>` : ""}${t.remarks || t.error ? `<p class="hint">${esc(t.error || t.remarks)}</p>` : ""}</article>`).join("")}</div>`;
  }
  const player = new Audio();
  async function onAct(b) {
    const id = F.view.ready?.id || F.view.figure.id, call = async (path, options, done) => { b.disabled = true; try { F.view = await api(`/api/figures/${id}${path}`, options); if (done) toast(done); } catch (e) { toast(e.message, "err"); } render(); poll(); };
    switch (b.dataset.act) {
      case "drama": F.picked.drama = [id]; location.hash = "#/drama"; return;
      case "video": F.picked.create = [id]; location.hash = "#/create"; return;
      case "base": F.form.base = id; location.hash = "#/figures"; return setTimeout(() => $("figureWish").focus(), 300);
      case "listen": player.src = `/voice-${$("figureVoice").value}.mp3`; return player.play().catch(() => toast("播放失败", "err"));
      case "save": return call("", { method: "PATCH", body: { name: $("figureRename").value.trim() || undefined, voice: $("figureVoice").value } }, "已保存");
      case "change": { const note = $("figureNote").value.trim(); if (!note) { $("figureNote").focus(); return toast("先写下想改哪里", "err"); } return call("/steps", { body: { step: "draw", note, count: 1 } }); }
      case "more": return call("/steps", { body: { step: "draw", count: F.view.takes.length ? 1 : 0 } });
      case "film": return call("/steps", { body: { step: "film" } });
      case "choose": return call("/choose", { body: { number: Number(b.closest("[data-number]").dataset.number) } });
    }
  }

  // ---------------------------------------------------------------- casting: a row of chosen characters and a dialog, used by dramas and videos
  function renderPicked(where) {
    const row = $(`${where}Actors`);
    if (!row) return;
    const all = F.options ? everybody() : [], people = F.picked[where].map((id) => all.find((f) => f.id === id)).filter(Boolean);
    row.innerHTML = people.map((f) => `<span class="chosen-actor"><img src="${esc(f.cover)}" alt="">${esc(f.name)}<button type="button" data-drop="${esc(f.id)}" aria-label="移除${esc(f.name)}">✕</button></span>`).join("")
      + (people.length < 4 ? `<button type="button" class="btn secondary small" data-cast>${people.length ? "＋ 再选一位" : "＋ 选择人物"}</button>` : "");
  }
  function pick(where, changed) {
    const chosen = F.picked[where], all = everybody(), style = all.find((f) => f.id === chosen[0])?.style, d = $("actorDialog");
    const list = all.filter((f) => !style || f.style === style);
    $("actorHint").textContent = style ? `只显示「${styleName(style)}」的角色，同一部作品需要统一画风。` : "选定后，画风会跟着角色走。";
    $("actorList").innerHTML = list.filter((f) => !chosen.includes(f.id)).map((f) => `<button type="button" class="actor" data-actor="${esc(f.id)}"><img src="${esc(f.cover)}" alt="" loading="lazy"><b>${esc(f.name)}</b><small>${esc(styleName(f.style))}${f.own ? " · 我的" : ""}</small></button>`).join("") || '<p class="hint">没有更多可选的角色。</p>';
    $("actorList").onclick = (e) => { const b = e.target.closest("[data-actor]"); if (!b) return; F.picked[where].push(b.dataset.actor); d.close(); renderPicked(where); changed(); };
    d.showModal();
  }
  /** Connect a row (id: <where>Actors). changed() is called after every choice. */
  function attach(where, changed) {
    $(`${where}Actors`).onclick = async (e) => {
      const drop = e.target.closest("[data-drop]");
      if (drop) { F.picked[where] = F.picked[where].filter((id) => id !== drop.dataset.drop); renderPicked(where); return changed(); }
      if (e.target.closest("[data-cast]")) { try { await load(); pick(where, changed); } catch (x) { toast(x.message, "err"); } }
    };
  }
  async function show(where, changed) {
    try { await load(); } catch { return; }
    $(`${where}ActorField`).classList.toggle("hidden", !available() || !everybody().length);
    renderPicked(where); changed();
  }

  function bind() {
    $("figureFilters").onclick = (e) => { const b = e.target.closest("[data-filter]"); if (b) { F.filter = b.dataset.filter; renderHome(); } };
    $("figureStyles").onclick = (e) => { const b = e.target.closest("[data-style]"); if (b) { F.form.style = b.dataset.style; renderHome(); } };
    $("figureBase").onclick = (e) => { if (e.target.closest("#figureNoBase")) { F.form.base = ""; renderHome(); } };
    $("figureQuality").onchange = (e) => { F.form.quality = e.target.value; };
    $("figureCreate").onclick = create;
    for (const id of ["figureReady", "figureOwn"]) $(id).onclick = (e) => { const b = e.target.closest("[data-open]"); if (b) location.hash = `#/figures/${b.dataset.open}`; };
    $("figureBody").onclick = (e) => { const b = e.target.closest("[data-act]"), zoom = e.target.closest("[data-zoom]"); if (zoom) return window.open(zoom.src, "_blank", "noopener"); if (b && !b.disabled) onAct(b); };
    $("figureDelete").onclick = async () => { if (!confirm(`删除角色「${F.view.figure.name}」？已经用它做好的短剧和视频不受影响。`)) return; try { await api(`/api/figures/${F.view.figure.id}`, { method: "DELETE" }); F.own = F.own.filter((f) => f.id !== F.view.figure.id); location.hash = "#/figures"; } catch (e) { toast(e.message, "err"); } };
    $("actorClose").onclick = () => $("actorDialog").close();
  }
  return {
    bind, attach, show, load, available, has3d: (style) => !!F.options?.styles.some((s) => s.id === style),
    open: (id) => (id ? openOne(id) : openList()), close: () => { stop(); player.pause(); },
    picked: (where) => [...F.picked[where]], clear: (where) => { F.picked[where] = []; renderPicked(where); },
    style: (where) => everybody().find((f) => f.id === F.picked[where][0])?.style || null,
  };
}
