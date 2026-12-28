// Short-drama studio: plan -> looks -> script -> voices -> shots (several takes each) -> review -> finished episode.
export function createDramaStudio({ api, esc, toast, voices, figures }) {
  const $ = (id) => document.getElementById(id);
  const D = { options: null, list: [], view: null, step: "plan", episode: 1, draft: null, open: null, timer: null, form: { genre: null, style: null, episodes: 1, seconds: 60, aspect: "9:16", quality: "fine" } };
  const STEPS = [["plan", "策划"], ["looks", "造型"], ["script", "剧本"], ["voices", "配音"], ["shots", "镜头抽卡"], ["review", "审片"], ["film", "成片"]];
  const TASKS = { develop: "正在策划故事和人物", draw: "正在设计角色和场景", write: "正在写剧本并自审", speak: "正在配音", shoot: "正在制作镜头", finish: "正在完整渲染选中的镜头", audit: "正在审片", assemble: "正在合成", auto: "正在制作", retake: "正在重做不合格的镜头" };
  const TAKE = { queued: "排队中", drawing: "绘制中", "writing animation": "编排表演", modeling: "建模中", "test render": "试渲染", rendering: "渲染中", "re-rendering": "按审片修改", reviewing: "自审中", speaking: "配音中", fixing: "修正中", ready: "可选", failed: "失败" };
  const EMOTIONS = { calm: "平静", happy: "开心", angry: "愤怒", sad: "悲伤", scared: "害怕", surprised: "震惊", tender: "温柔" };
  const LEVEL = { must: ["必须改", "err"], should: ["建议改", "run"], ok: ["可保留", "ok"] };
  const taskText = (task) => { const [name, number] = (task || "").split(" "); return (TASKS[name] || "正在制作") + (number ? `（第 ${number} 集）` : ""); };
  const takeText = (s) => TAKE[s] || s.replace(/^rendering /, "渲染 ").replace(/^fixing.*/, "") || (s.startsWith("fixing") ? "修正中" : s);
  const episode = () => D.view?.episodes.find((e) => e.number === D.episode);
  const busy = () => D.view && (D.view.series.task || D.view.episodes.some((e) => e.task));
  const takes = (target) => D.view.takes.filter((t) => t.target === target);
  const chosen = (target) => takes(target).find((t) => t.chosen);
  const clip = (t) => t?.previews.find((u) => u.endsWith(".mp4"));       // 3D takes are stills until the chosen one is rendered

  async function act(work, done) {
    try { D.view = await work(); if (done) toast(done); } catch (e) { toast(e.message, "err"); }
    render(); poll();
  }
  const path = (rest = "") => `/api/dramas/${D.view.series.id}${rest}`;
  const step = (body, done) => act(() => api(path("/steps"), { body }), done);

  // ---------------------------------------------------------------- list and new project
  async function openList() {
    stop(); D.view = null; D.draft = null;
    $("dramaHome").classList.remove("hidden"); $("dramaProject").classList.add("hidden");
    try {
      D.options ??= await api("/api/dramas/options");
      D.form.genre ??= D.options.genres[0].id; D.form.style ??= D.options.genres[0].styles[0];
      renderForm(); figures.show("drama", castChanged);
      D.list = await api("/api/dramas"); renderList();
    } catch (e) { toast(e.message, "err"); }
  }
  // Library characters bring their style with them
  function castChanged() { const style = figures.style("drama"); if (style) D.form.style = style; renderForm(); }
  function renderForm() {
    const cast = figures.style("drama");
    const genre = D.options.genres.find((g) => g.id === D.form.genre);
    $("dramaGenres").innerHTML = D.options.genres.map((g) => `<button type="button" class="genre" data-genre="${g.id}" aria-pressed="${g.id === D.form.genre}"><b>${esc(g.name)}</b><span>${esc(g.description)}</span></button>`).join("");
    const styles = [...D.options.styles].sort((a, b) => rank(a.id) - rank(b.id));
    function rank(id) { const i = genre.styles.indexOf(id); return i < 0 ? 9 : i; }
    $("dramaStyles").innerHTML = styles.map((s) => `<button type="button" class="style-tile" data-style="${s.id}" ${cast && cast !== s.id ? "disabled" : ""} aria-pressed="${s.id === D.form.style}"><div class="sw">${s.swatch.slice(0, 4).map((c) => `<i style="background:${c}"></i>`).join("")}</div><span>${esc(s.name)}${genre.styles[0] === s.id ? " · 推荐" : ""}</span></button>`).join("");
    $("dramaIdea").placeholder = `例如：${genre.example}`;
    for (const [id, key] of [["dramaEpisodes", "episodes"], ["dramaSeconds", "seconds"], ["dramaAspect", "aspect"], ["dramaQuality", "quality"]]) $(id).value = D.form[key];
    $("dramaTakes").textContent = `每个角色、场景和镜头抽 ${{ standard: 1, fine: 2, ultra: 3 }[D.form.quality]} 个版本，之后可以再抽。`;
  }
  function renderList() {
    $("dramaList").innerHTML = D.list.length ? D.list.map((s) => `<a class="work" href="#/drama/${esc(s.id)}"><div class="body"><b>${esc(s.title)}</b><p class="hint">${esc(s.bible?.logline || s.idea)}</p>
      <span class="meta"><span>${esc(D.options.genres.find((g) => g.id === s.genre_id)?.name || "")} · ${s.episode_count} 集</span>${s.task ? `<span class="pill run">${esc(taskText(s.task))}</span>` : s.error ? '<span class="pill err">需要处理</span>' : ""}</span></div></a>`).join("")
      : '<p class="hint">还没有短剧。写下一个想法，从策划开始。</p>';
  }
  async function create(auto) {
    const idea = $("dramaIdea").value.trim();
    if (idea.length < 4) { $("dramaIdea").focus(); return toast("先写下故事的想法", "err"); }
    const f = D.form;
    for (const b of [$("dramaStart"), $("dramaAuto")]) b.disabled = true;
    try {
      const made = await api("/api/dramas", { body: { idea, genre_id: f.genre, style_id: f.style, aspect_ratio: f.aspect, episode_count: Number(f.episodes), seconds: Number(f.seconds), quality: f.quality, auto, actors: figures.picked("drama") } });
      figures.clear("drama"); $("dramaIdea").value = ""; location.hash = `#/drama/${made.series.id}`;
    } catch (e) { toast(e.message, "err"); }
    for (const b of [$("dramaStart"), $("dramaAuto")]) b.disabled = false;
  }

  // ---------------------------------------------------------------- project
  async function openProject(id) {
    stop(); D.draft = null; D.open = null;
    $("dramaHome").classList.add("hidden"); $("dramaProject").classList.remove("hidden"); $("dramaBody").innerHTML = '<p class="hint">正在加载…</p>';
    try {
      D.view = await api(`/api/dramas/${id}`); D.episode = 1; D.step = nextStep(); render(); poll();
    } catch (e) { toast(e.message, "err"); location.hash = "#/drama"; }
  }
  function stop() { clearTimeout(D.timer); D.timer = null; }
  function poll() {
    stop();
    if (!busy()) return;
    const id = D.view.series.id;
    D.timer = setTimeout(async () => {
      try {
        const view = await api(`/api/dramas/${id}`);
        if (D.view?.series.id !== id) return;
        const was = busy(); D.view = view;
        if (was && !busy()) toast(errorText() || "这一步完成了", errorText() ? "err" : "");
        if (!$("dramaBody").contains(document.activeElement) || !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) render(); else renderHead();
      } catch { /* try again */ }
      poll();
    }, 5000);
  }
  const errorText = () => D.view.series.error || episode()?.error || "";
  function complete(name) {
    const s = D.view.series, e = episode();
    if (name === "plan") return !!s.bible;
    if (!s.bible) return false;
    if (name === "looks") return targets("looks").every(chosen);
    if (name === "script") return !!e?.storyboard;
    if (!e?.storyboard) return false;
    if (name === "voices") return targets("voices").every(chosen);
    if (name === "shots") return targets("shots").every((t) => clip(chosen(t)));
    if (name === "review") return !!e.audit;
    return !!e.video_url;
  }
  const nextStep = () => (complete("film") ? "film" : STEPS.find(([name]) => !complete(name))?.[0] || "film");
  function targets(kind) {
    const b = D.view.series.bible, sb = episode()?.storyboard, n = D.episode;
    if (kind === "looks") return b ? [...b.characters.map((c) => `character:${c.id}`), ...b.places.map((p) => `place:${p.id}`)] : [];
    if (kind === "voices") return sb ? sb.shots.flatMap((s, i) => s.lines.map((_, k) => `line:${n}:${i}:${k}`)) : [];
    return sb ? sb.shots.map((_, i) => `shot:${n}:${i}`) : [];
  }

  function renderHead() {
    const s = D.view.series, task = s.task || episode()?.task, error = errorText();
    $("dramaTitle").textContent = s.title; $("dramaLogline").textContent = s.bible?.logline || s.idea;
    $("dramaState").innerHTML = task ? `<span class="spinner"></span>${esc(taskText(task))}，可以离开页面` : error ? esc(error) : "";
    $("dramaState").className = `status-line ${task ? "" : "err"}`;
    $("dramaSteps").innerHTML = STEPS.map(([name, label], i) => `<button type="button" role="tab" data-step="${name}" aria-selected="${name === D.step}" class="${complete(name) ? "complete" : ""}">${i + 1}. ${label}</button>`).join("");
    $("dramaEpisodeBar").innerHTML = s.episode_count > 1 && !["plan", "looks"].includes(D.step) ? D.view.episodes.map((e) => `<button type="button" data-episode="${e.number}" aria-pressed="${e.number === D.episode}">第 ${e.number} 集${e.video_url ? " ✓" : ""}</button>`).join("") : "";
    $("dramaRest").disabled = !!busy();
  }
  function render() {
    if (!D.view) return;
    renderHead();
    $("dramaBody").innerHTML = { plan, looks, script, voices: voiceStep, shots, review, film }[D.step]();
    if (busy()) document.querySelectorAll("#dramaBody [data-act], #dramaBody [data-edit]").forEach((el) => { if (!el.dataset.keep) el.disabled = true; });
  }
  const button = (act, label, extra = "", kind = "") => `<button type="button" class="btn ${kind || "secondary"} small" data-act="${act}" ${extra}>${label}</button>`;
  const need = (text) => `<div class="empty"><p>${text}</p></div>`;
  const area = (path, value, rows = 2, label = "") => `<textarea class="input" rows="${rows}" data-edit="${path}" ${label ? `aria-label="${label}"` : ""}>${esc(value)}</textarea>`;
  const field = (label, body) => `<div class="field"><span class="label">${label}</span>${body}</div>`;

  function plan() {
    const b = D.view.series.bible;
    if (!b) return need(busy() ? "编剧正在构思，通常需要一两分钟。" : "策划还没有完成。") + (busy() ? "" : button("develop", "重新策划", "", "primary"));
    return `<div class="drama-bar"><span class="hint">改完后保存。角色、场景的外形决定全剧画面；改动后需要重做造型。</span>${button("save-bible", "保存修改", "", "primary")}${button("develop", "换一个方案")}</div>
      <div class="drama-card">${field("剧名", `<input class="input" data-edit="title" value="${esc(b.title)}">`)}${field("一句话看点", area("logline", b.logline))}${field("故事线", area("storyline", b.storyline, 3))}${field("世界规则", area("rule", b.rule, 2))}</div>
      <h3>角色</h3><div class="cast-list">${b.characters.map((c, i) => `<article class="drama-card"><div class="character-head"><input class="input" data-edit="characters.${i}.name" value="${esc(c.name)}" aria-label="名字">
        <select class="input" data-edit="characters.${i}.voice" aria-label="声音">${voiceOptions(c.voice)}</select><button type="button" class="btn secondary small" data-play="/voice-${esc(c.voice)}.mp3" data-keep="1" aria-label="试听">▶</button></div>${area(`characters.${i}.look`, c.look, 4, "外形")}</article>`).join("")}</div>
      <h3>场景</h3><div class="cast-list">${b.places.map((p, i) => `<article class="drama-card"><input class="input" data-edit="places.${i}.name" value="${esc(p.name)}" aria-label="场景名">${area(`places.${i}.look`, p.look, 5, "场景描述")}</article>`).join("")}</div>
      <h3>分集</h3>${b.episodes.map((e, i) => `<article class="drama-card"><b>第 ${i + 1} 集　${esc(e.title)}</b>${field("剧情", area(`episodes.${i}.synopsis`, e.synopsis, 2))}<div class="three">${field("开场钩子", area(`episodes.${i}.hook`, e.hook))}${field("反转", area(`episodes.${i}.turn`, e.turn))}${field("结尾", area(`episodes.${i}.ending`, e.ending))}</div></article>`).join("")}`;
  }
  function voiceOptions(value) {
    const list = voices().filter((v) => v.language === D.view.series.language).sort((a, b) => !!b.role - !!a.role);
    return list.map((v) => `<option value="${esc(v.id)}" ${v.id === value ? "selected" : ""}>${esc(v.name)}</option>`).join("");
  }

  function takeCard(t, body) {
    return `<article class="take ${t.chosen ? "chosen" : ""}" data-target="${esc(t.target)}" data-number="${t.number}">${body}
      <div class="take-foot"><span><b>${t.number} 号${t.direction ? ` · ${esc(t.direction)}` : ""}</b>${t.score != null ? `<span class="score ${t.score >= 75 ? "good" : t.score < 60 ? "bad" : ""}">${t.score} 分</span>` : ""}</span>
      ${t.status === "ready" ? (t.chosen ? '<span class="pill ok">已选用</span>' : button("choose", "选用")) : `<span class="pill ${t.status === "failed" ? "err" : "run"}">${esc(takeText(t.status))}</span>`}</div>
      ${t.remarks || t.error ? `<p class="hint">${esc(t.error || t.remarks)}</p>` : ""}</article>`;
  }
  const again = (act, target, label = "再抽一个") => `<span class="again"><input class="input" data-note="${esc(target)}" placeholder="可写要求，例如：更年轻一点" maxlength="300">${button(act, label, `data-target="${esc(target)}"`)}</span>`;

  function looks() {
    const b = D.view.series.bible;
    if (!b) return need("先完成策划。");
    const group = (target, name) => { const list = takes(target); return `<section class="pick"><div class="pick-head"><h3>${esc(name)}</h3>${target.startsWith("character") && chosen(target) && figures.has3d(D.view.series.style_id) ? button("keep", "存入角色库", `data-target="${esc(target)}"`, "quiet") : ""}${again("draw", target)}</div><div class="takes ${target.startsWith("place") ? "" : "wide"}">${
      list.map((t) => takeCard(t, t.previews[0] ? `<img src="${esc(t.previews[0])}" data-zoom alt="${esc(name)} ${t.number} 号" loading="lazy">` : '<div class="ph"></div>')).join("") || '<p class="hint">还没有版本。</p>'}</div></section>`; };
    return `<div class="drama-bar"><span class="hint">选定后，全剧所有镜头都用这个造型。系统先按评分自动选，你可以改选或再抽。</span>${targets("looks").some((t) => !takes(t).length) ? button("draw-all", "开始设计", "", "primary") : ""}</div>
      ${b.characters.map((c) => group(`character:${c.id}`, c.name)).join("")}${b.places.map((p) => group(`place:${p.id}`, p.name)).join("")}`;
  }

  function script() {
    const e = episode(), b = D.view.series.bible;
    if (!b) return need("先完成策划。");
    if (!e?.storyboard) return need("这一集还没有剧本。") + button("write", "写剧本", "", "primary");
    const r = e.review, sb = e.storyboard, seconds = sb.shots.reduce((n, s) => n + Math.max(s.seconds, s.lines.reduce((m, l) => m + l.pause + l.text.length / 4.2, .75)), 0);
    return `<div class="drama-bar"><span class="hint">${sb.shots.length} 个镜头，约 ${Math.round(seconds)} 秒</span>${button("save-script", "保存修改", "", "primary")}<span class="again"><input class="input" data-note="write" placeholder="想怎么改？例如：反转再早一点" maxlength="500">${button("write", "重写")}</span></div>
      ${r ? `<div class="drama-card"><b>剧本审核</b><div class="scores">${[["hook", "开场"], ["conflict", "冲突"], ["turn", "反转"], ["dialogue", "台词"], ["ending", "结尾"], ["drawable", "可拍性"]].map(([k, n]) => `<span>${n}<b class="${r[k] >= 8 ? "good" : r[k] < 6 ? "bad" : ""}">${r[k]}</b></span>`).join("")}</div>${notes(r.notes)}</div>` : ""}
      <div class="shots">${sb.shots.map((s, i) => `<article class="drama-card"><div class="shot-line"><b>镜头 ${i + 1}</b><select class="input" data-edit="shots.${i}.place" aria-label="场景">${b.places.map((p) => `<option value="${esc(p.id)}" ${p.id === s.place ? "selected" : ""}>${esc(p.name)}</option>`).join("")}</select>
        <label>至少 <input class="input num" type="number" min="2" max="10" step="0.5" data-edit="shots.${i}.seconds" value="${s.seconds}"> 秒</label>${button("cut-shot", "删除", `data-i="${i}"`, "quiet")}</div>
        <div class="two">${area(`shots.${i}.scene`, s.scene, 5, "画面")}<div class="lines">${s.lines.map((l, k) => `<div class="line"><select class="input" data-edit="shots.${i}.lines.${k}.speaker" aria-label="角色">${b.characters.map((c) => `<option value="${esc(c.id)}" ${c.id === l.speaker ? "selected" : ""}>${esc(c.name)}</option>`).join("")}</select>
          <select class="input" data-edit="shots.${i}.lines.${k}.emotion" aria-label="情绪">${Object.entries(EMOTIONS).map(([v, n]) => `<option value="${v}" ${v === l.emotion ? "selected" : ""}>${n}</option>`).join("")}</select>
          <input class="input" data-lk="text" data-edit="shots.${i}.lines.${k}.text" value="${esc(l.text)}" aria-label="台词"><button class="del" type="button" data-act="cut-line" data-i="${i}" data-k="${k}" aria-label="删除台词">✕</button></div>`).join("")}${button("add-line", "添加台词", `data-i="${i}"`)}</div></div></article>`).join("")}</div>${button("add-shot", "添加镜头")}`;
  }
  const notes = (list) => list.length ? `<ul class="notes">${list.map((n) => `<li><span class="pill ${LEVEL[n.level][1]}">${LEVEL[n.level][0]}</span>${n.where ? `<b>镜头 ${esc(n.where)}</b>` : ""}<span>${esc(n.text)}</span></li>`).join("")}</ul>` : '<p class="hint">没有发现问题。</p>';

  function voiceStep() {
    const sb = episode()?.storyboard, names = Object.fromEntries((D.view.series.bible?.characters || []).map((c) => [c.id, c.name]));
    if (!sb) return need("先写好剧本。");
    const missing = targets("voices").filter((t) => !takes(t).length).length;
    return `<div class="drama-bar"><span class="hint">每句台词都可以多录几版，挑语气最合适的。</span>${missing ? button("speak", missing === targets("voices").length ? "开始配音" : `补录 ${missing} 句`, "", "primary") : button("speak", "更新改过的台词")}</div>
      ${sb.shots.map((s, i) => s.lines.length ? `<section class="pick"><h3>镜头 ${i + 1}</h3>${s.lines.map((l, k) => { const target = `line:${D.episode}:${i}:${k}`; return `<div class="say"><span><b>${esc(names[l.speaker] || l.speaker)}</b><small>${EMOTIONS[l.emotion]}</small>${esc(l.text)}</span><span class="say-takes">${takes(target).map((t) => `<span class="say-take ${t.chosen ? "chosen" : ""}" data-target="${target}" data-number="${t.number}">${
        t.status === "ready" ? `<button type="button" class="btn secondary small" data-play="${esc(t.previews[0])}" data-keep="1">▶ ${t.number} 号</button>${t.chosen ? "✓" : button("choose", "选用", "", "quiet")}` : `<span class="pill ${t.status === "failed" ? "err" : "run"}">${takeText(t.status)}</span>`}</span>`).join("")}${button("speak-one", "再录 2 版", `data-target="${target}"`, "quiet")}</span></div>`; }).join("")}</section>` : "").join("")}`;
  }

  function shots() {
    const sb = episode()?.storyboard;
    if (!sb) return need("先写好剧本。");
    if (!targets("looks").every(chosen)) return need("先选定全部角色和场景的造型。");
    if (!targets("voices").every(chosen)) return need("先完成配音，口型要跟着录音走。");
    const missing = targets("shots").filter((t) => !chosen(t)).length, unrendered = targets("shots").filter((t) => chosen(t) && !clip(chosen(t))).length;
    return `<div class="drama-bar"><span class="hint">同一个镜头用不同拍法各做一版，评分后自动选最高分，你可以改选。</span>${button("shoot", missing ? "制作全部镜头" : "重做有改动的镜头", "", missing ? "primary" : "")}${unrendered ? button("finish", `完整渲染选中的 ${unrendered} 个镜头`, "", missing ? "" : "primary") : ""}</div>
      ${unrendered ? '<p class="hint">3D 镜头先出三张静帧供挑选。选定后再完整渲染，每个镜头约需 5–20 分钟。</p>' : ""}
      ${sb.shots.map((s, i) => { const target = `shot:${D.episode}:${i}`, list = takes(target); return `<section class="pick"><div class="pick-head"><h3>镜头 ${i + 1}</h3><span class="hint">${esc(s.lines.map((l) => l.text).join(" ") || "无台词")}</span>${again("shoot-one", target)}</div>
        <div class="takes ${D.view.series.aspect_ratio === "9:16" ? "tall" : "wide"}">${list.map((t) => takeCard(t, clip(t) ? `<video src="${esc(clip(t))}" poster="${esc(t.previews[1] || "")}" controls playsinline preload="none"></video>`
          : t.previews.length ? `<div class="stills">${t.previews.map((u, n) => `<img src="${esc(u)}" data-zoom alt="静帧 ${n + 1}" loading="lazy">`).join("")}</div>` : '<div class="ph"></div>')).join("") || '<p class="hint">还没有版本。</p>'}</div></section>`; }).join("")}`;
  }

  function review() {
    const e = episode();
    if (!complete("shots")) return need("每个镜头都选定并渲染后才能审片。");
    const a = e.audit;
    return `<div class="drama-bar"><span class="hint">机器检查是否过期和超长，模型检查剧情、画面、连贯和内容规范，最后由你看片确认。</span>${button("audit", a ? "重新审片" : "开始审片", "", a ? "" : "primary")}</div>
      ${a ? `<div class="drama-card"><b>${a.passed ? "自动审片通过" : "有必须修改的问题"}</b>${notes(a.notes)}<div class="row">${button("approve", a.approved ? "已人工确认 ✓" : "我看过了，确认通过", a.approved ? "disabled" : "")}${button("redo", "重做「必须改」的镜头", a.notes.some((n) => n.level === "must" && /^\d+$/.test(n.where)) ? "" : "disabled")}</div></div>` : ""}
      <div class="takes tall">${targets("shots").map((t, i) => `<article class="take"><video src="${esc(chosen(t).previews[0])}" poster="${esc(chosen(t).previews[1] || "")}" controls playsinline preload="none"></video><div class="take-foot"><b>镜头 ${i + 1}</b><span class="hint">${chosen(t).seconds} 秒</span></div></article>`).join("")}</div>
      <p class="hint">这里的审核是制作质检。对外发行前，仍需按主管部门要求备案或送审。</p>`;
  }
  function film() {
    const e = episode();
    if (!complete("shots")) return need("每个镜头都选定并渲染后才能合成。");
    return `<div class="drama-bar"><span class="hint">加上配乐、环境声和音效，成片左上角带「AI 生成」标识。</span>${button("assemble", e.video_url ? "重新合成" : "合成成片", "", e.video_url ? "" : "primary")}</div>
      ${e.video_url ? `<div class="film"><video src="${esc(e.video_url)}" poster="${esc(e.thumbnail_url)}" controls playsinline></video><div class="row"><span class="meta">${e.duration} 秒${e.audit?.approved ? "，已人工确认" : "，还没有人工确认"}</span><a class="btn secondary" href="${esc(e.video_url)}" download="${esc(D.view.series.title)}-${e.number}.mp4">下载 MP4</a></div></div>` : ""}`;
  }

  // ---------------------------------------------------------------- events
  const player = new Audio();
  const set = (root, where, value) => { const keys = where.split("."), last = keys.pop(), target = keys.reduce((o, k) => o[k], root); target[last] = typeof target[last] === "number" ? Number(value) : value; };
  const noteFor = (target) => document.querySelector(`#dramaBody [data-note="${CSS.escape(target)}"]`)?.value.trim() || "";
  const saveScript = () => act(() => api(path(), { method: "PATCH", body: { number: D.episode, storyboard: episode().storyboard } }), "剧本已保存");
  function onAct(b) {
    const card = b.closest("[data-target]"), target = b.dataset.target || card?.dataset.target, number = D.episode, sb = episode()?.storyboard, i = Number(b.dataset.i);
    switch (b.dataset.act) {
      case "develop": return (!D.view.series.bible || confirm("重新策划会替换现在的角色、场景和分集，继续？")) && step({ step: "develop" });
      case "save-bible": return act(() => api(path(), { method: "PATCH", body: { bible: D.view.series.bible } }), "策划已保存");
      case "draw-all": return step({ step: "draw" });
      case "keep": return act(() => api("/api/figures/from-drama", { body: { series_id: D.view.series.id, character_id: target.split(":")[1] } }).then(() => D.view), "已存入角色库");
      case "draw": return step({ step: "draw", targets: [target], count: 1, note: noteFor(target) });
      case "write": return step({ step: "write", number, note: noteFor("write") });
      case "save-script": return saveScript();
      case "cut-shot": sb.shots.splice(i, 1); return render();
      case "cut-line": sb.shots[i].lines.splice(Number(b.dataset.k), 1); return render();
      case "add-line": sb.shots[i].lines.push({ speaker: D.view.series.bible.characters[0].id, text: "", emotion: "calm", pause: .3 }); return render();
      case "add-shot": sb.shots.push({ scene: "", narration: "", seconds: 3, lines: [], place: D.view.series.bible.places[0].id, ambience: "", music: "" }); return render();
      case "speak": return step({ step: "speak", number });
      case "speak-one": return step({ step: "speak", number, targets: [target], count: 2 });
      case "shoot": return step({ step: "shoot", number });
      case "shoot-one": return step({ step: "shoot", number, targets: [target], count: 1, note: noteFor(target) });
      case "finish": return step({ step: "finish", number });
      case "choose": return act(() => api(path("/choose"), { body: { target: card.dataset.target, number: Number(card.dataset.number) } }));
      case "audit": return step({ step: "audit", number });
      case "approve": return act(() => api(path(), { method: "PATCH", body: { number, approved: true } }), "已确认");
      case "redo": { const bad = episode().audit.notes.filter((n) => n.level === "must" && /^\d+$/.test(n.where));
        return step({ step: "shoot", number, targets: [...new Set(bad.map((n) => `shot:${number}:${n.where - 1}`))], count: 1, note: bad.map((n) => n.text).join(" ").slice(0, 500) }); }
      case "assemble": return step({ step: "assemble", number });
    }
  }
  function bind() {
    figures.attach("drama", castChanged);
    $("dramaGenres").onclick = (e) => { const b = e.target.closest("[data-genre]"); if (!b) return; D.form.genre = b.dataset.genre; D.form.style = figures.style("drama") || D.options.genres.find((g) => g.id === b.dataset.genre).styles[0]; renderForm(); };
    $("dramaStyles").onclick = (e) => { const b = e.target.closest("[data-style]"); if (b) { D.form.style = b.dataset.style; renderForm(); } };
    for (const [id, key] of [["dramaEpisodes", "episodes"], ["dramaSeconds", "seconds"], ["dramaAspect", "aspect"], ["dramaQuality", "quality"]]) $(id).onchange = (e) => { D.form[key] = e.target.value; renderForm(); };
    $("dramaStart").onclick = () => create(false); $("dramaAuto").onclick = () => create(true);
    $("dramaSteps").onclick = (e) => { const b = e.target.closest("[data-step]"); if (b) { D.step = b.dataset.step; render(); } };
    $("dramaEpisodeBar").onclick = (e) => { const b = e.target.closest("[data-episode]"); if (b) { D.episode = Number(b.dataset.episode); render(); } };
    $("dramaRest").onclick = () => step({ step: "auto" }, "已开始，剩下的步骤会自动完成");
    $("dramaDelete").onclick = async () => { if (!confirm(`删除「${D.view.series.title}」和它的全部素材？无法恢复。`)) return; try { await api(path(), { method: "DELETE" }); location.hash = "#/drama"; } catch (e) { toast(e.message, "err"); } };
    $("dramaBody").addEventListener("click", (e) => {
      const play = e.target.closest("[data-play]"), zoom = e.target.closest("[data-zoom]"), b = e.target.closest("[data-act]");
      if (play) { const same = player.src.endsWith(play.dataset.play) && !player.paused; player.pause(); if (!same) { player.src = play.dataset.play; player.play().catch(() => toast("播放失败", "err")); } return; }
      if (zoom) return window.open(zoom.src, "_blank", "noopener");
      if (b && !b.disabled) onAct(b);
    });
    $("dramaBody").addEventListener("input", (e) => {
      const where = e.target.dataset.edit; if (!where) return;
      set(D.step === "plan" ? D.view.series.bible : episode().storyboard, where, e.target.value);
      if (where.endsWith(".voice")) { const c = D.view.series.bible.characters[where.split(".")[1]]; c.voice_fixed = true; c.gender = voices().find((v) => v.id === c.voice).gender; render(); }
    });
  }
  return { bind, open: (id) => (id ? openProject(id) : openList()), close: () => { stop(); player.pause(); } };
}
