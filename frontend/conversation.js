// The conversation with the director or the model maker: their events as elements. Used by the director page and by the workbench of the model library.
export const make = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
export const STATES = { working: "正在工作", asking: "等您回答", waiting: "等您的消息", done: "已完成", failed: "中断了，发一条消息可以继续" };
const STEPS = { web_search: "搜索", duckduckgo: "搜索", commons_images: "找图", archives: "查资料库", propose_sources: "整理资料卡", save_reference: "保存参考", WebFetch: "读网页", Read: "查看", Write: "编写", Edit: "修改", Skill: "查手册", save_model: "保存模型", show_board: "更新镜头板" };
export const isVideo = (f) => /\.(mp4|webm|mov)$/i.test(f);
export const isAudio = (f) => /\.(wav|mp3|m4a)$/i.test(f);
export const media = (f) => isVideo(f) ? make("video", { src: f, controls: true, preload: "metadata" }) : isAudio(f) ? make("audio", { src: f, controls: true })
  : /\.(jpe?g|png|webp|gif)$/i.test(f) ? make("a", { href: f, target: "_blank" }, make("img", { src: f, alt: "", loading: "lazy" })) : make("a", { href: f, target: "_blank", textContent: decodeURIComponent(f.split("/").pop()) });

/** Text with **bold** as elements; everything else stays plain text. */
export const rich = (text) => text.split(/\*\*(.+?)\*\*/g).map((part, i) => i % 2 ? make("b", { textContent: part }) : part);

/** A file as base64; pictures as JPEG of at most 2400 px. */
export async function packed(f) {
  let blob = f;
  if (f.type.startsWith("image/")) {
    const image = await createImageBitmap(f), k = Math.min(1, 2400 / Math.max(image.width, image.height)), c = make("canvas", { width: image.width * k, height: image.height * k });
    c.getContext("2d").drawImage(image, 0, 0, c.width, c.height);
    blob = await new Promise((done) => c.toBlob(done, "image/jpeg", 0.88));
  }
  return new Promise((done, fail) => { const r = new FileReader(); r.onload = () => done(r.result.split(",")[1]); r.onerror = fail; r.readAsDataURL(blob); });
}

/** Upload files to a project; returns their paths. problem(text) is told what failed. */
export async function upload(api, project, files, problem) {
  const paths = [];
  for (const f of files) {
    problem(`正在上传 ${f.name}`);
    try {
      if (f.type.startsWith("image/")) { paths.push((await api(`projects/${project}/upload`, { name: f.name.replace(/\.\w+$/, "") + ".jpg", data: await packed(f) })).path); continue; }
      const { path, url, fields } = await api(`projects/${project}/upload_link`, { name: f.name }), form = new FormData();
      for (const [k, v] of Object.entries(fields)) form.append(k, v);
      form.append("file", f);
      if (!(await fetch(url, { method: "POST", body: form })).ok) throw new Error(f.size > 3e8 ? "文件超过 300 MB" : "没有传上去，请重试");
      paths.push(path);
    } catch (e) { problem(`${f.name}：${e.message}`); }
  }
  return paths;
}

const KINDS = { history: "史料", knowledge: "知识", picture: "图片", film: "视频" };
/** The sources the director has found. open: the user can still tick and answer; answer({ use, drop, more }, note) sends the choice. */
export function sources(e, open, answer) {
  const box = make("div", { className: "sources" }), ticks = new Map(), note = make("textarea", { rows: 2, maxLength: 3000, placeholder: "可以补充说明，例如：还想看清末的老照片" });
  if (e.summary) box.append(make("div", { className: "said" }, ...rich(e.summary)));
  for (const [kind, name] of Object.entries(KINDS)) {
    const cards = e.sources.filter((s) => s.kind === kind);
    if (!cards.length) continue;
    box.append(make("h4", { textContent: `${name} ${cards.length} 条` }), make("div", { className: "source-grid" }, ...cards.map((s) => {
      const tick = make("input", { type: "checkbox", checked: s.recommended, disabled: !open }); ticks.set(s.id, tick);
      const link = s.link ? [make("a", { href: s.link, target: "_blank", rel: "noopener noreferrer", textContent: "查看原文" })] : [];
      return make("div", { className: "source" }, ...(s.picture ? [make("a", { href: s.picture, target: "_blank" }, make("img", { src: s.picture, alt: "", loading: "lazy" }))] : []),
        make("label", {}, tick, make("b", { textContent: s.title })), make("small", { textContent: [s.id, s.origin].filter(Boolean).join(" · ") }), make("p", { textContent: s.finding }),
        make("div", { className: "source-foot" }, make("span", { className: `tag ${s.use}`, textContent: s.use === "film" ? "可用于成片" : "只供参考", title: s.license || "没有查到授权" }), ...link));
    })));
  }
  if (e.missing?.length) box.append(make("h4", { textContent: "没有找到" }), make("ul", {}, ...e.missing.map((m) => make("li", { textContent: m }))));
  if (open) {
    const send = (more) => async (ev) => {
      const use = [...ticks].filter(([, t]) => t.checked).map(([id]) => id), drop = [...ticks.keys()].filter((id) => !use.includes(id));
      if (more && !note.value.trim()) { note.focus(); note.placeholder = "先写下还想找什么"; return; }
      for (const b of [...ev.target.parentNode.querySelectorAll("button"), ...ticks.values(), note]) b.disabled = true;
      await answer({ use, drop, ...(more && { more: true }) }, note.value.trim());
    };
    box.append(note, make("div", { className: "row" }, make("button", { type: "button", className: "go", textContent: "用勾选的资料，继续", onclick: send(false) }), make("button", { type: "button", className: "quiet", textContent: "再找一找", onclick: send(true) })));
  }
  return box;
}

/** A question with its options. open: it can still be answered; answer(answers) sends the choices, problem(text) shows a hint. */
export function question(e, open, answer, problem) {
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
        for (const x of card.querySelectorAll(".opt")) if (x.dataset.q === q.question) x.setAttribute("aria-pressed", String(set.has(x.dataset.o)));
      };
      b.dataset.q = q.question; b.dataset.o = o.label;
      card.append(b);
    }
  }
  if (open) card.append(make("div", { className: "row" }, make("button", { className: "go", textContent: "确定", onclick: async (ev) => {
    const answers = Object.fromEntries(Object.entries(chosen).filter(([, s]) => s.size).map(([k, s]) => [k, [...s].join(", ")]));
    if (Object.keys(answers).length < e.questions.length) return void problem("请先选择，或在下面直接写您的意见");
    ev.target.disabled = true;
    await answer(answers);
  } }), make("span", { textContent: "也可以在下面直接写意见" })));
  return card;
}

/** Draws events into box. answer(answers) sends the choices of a question, model(event) returns the element for a version of a model, choose(choice, note) sends the choice among sources, board(event) shows a version of the film shot by shot, problem(text) shows a hint. */
export function createFeed({ box, answer, model, problem, choose = () => {}, board = () => {} }) {
  let group = null;
  function draw(e, open) {
    if (e.kind === "step") {
      if (!group) { group = make("details", { className: "ev steps" }, make("summary"), make("ol")); box.append(group); }
      const text = `${STEPS[e.tool] || (e.tool === "Bash" ? "执行" : e.tool)}：${e.text || ""}`;
      group.lastChild.append(make("li", { textContent: text }));
      group.firstChild.textContent = `${group.lastChild.children.length} 个步骤，最近：${text}`;
      return;
    }
    group = null;
    const item = make("div", { className: "ev" });
    if (e.kind === "user") item.append(make("div", { className: "me", textContent: e.text.replace(/\n\[视角 .*\]$/, "").replace(/\n\[选中的部位: (.+)\]$/, "（只改：$1）").replace(/\n\[(我看的是第 \d+ 版)\]/, "（$1）") }), ...(e.files?.length ? [make("div", { className: "pics" }, ...e.files.map(media))] : []), ...(e.links?.length ? [make("div", { className: "me", textContent: e.links.join("\n") })] : []));
    else if (e.kind === "answer") item.append(make("div", { className: "me", textContent: (e.auto ? "（自动）" : "") + (e.text || Object.values(e.answers || {}).join("；")) }));
    else if (e.kind === "say") item.append(make("div", { className: "said" }, ...rich(e.text)));
    else if (e.kind === "error") item.append(make("div", { className: "bad", textContent: e.text }));
    else if (e.kind === "show") item.append(make("figure", {}, make("div", { className: "pics" + (e.files.length === 1 ? " one" : "") }, ...e.files.map(media)), make("figcaption", { textContent: e.caption })));
    else if (e.kind === "ask") item.append(question(e, open, answer, problem));
    else if (e.kind === "board") { board(e); item.append(make("div", { className: "said" }, make("b", { textContent: `${e.stage === "draft" ? "小样" : "成片"}第 ${e.version} 版` }), ` ${e.note || ""}`)); }
    else if (e.kind === "sources") item.append(sources(e, open, choose));
    else if (e.kind === "model") item.append(model(e));
    else if (e.kind === "video") item.append(make("div", { className: "film-card" }, make("video", { src: e.video, poster: e.thumbnail, controls: true }), make("div", {}, make("b", { textContent: e.title }), make("p", {}, ...rich(e.summary)),
      make("a", { href: e.video, download: "", textContent: "下载" }), ...(e.sources ? [" · ", make("a", { href: e.sources, target: "_blank", textContent: "依据与来源" })] : []))));
    box.append(item);
  }
  return {
    clear: () => { group = null; box.replaceChildren(); },
    /** Events of one poll, in order. The last question is open while the project waits for an answer. */
    add: (events, status) => events.forEach((e, i) => draw(e, (e.kind === "ask" || e.kind === "sources") && !e.auto && status === "asking" && !events.slice(i + 1).some((x) => x.kind === "answer"))),
  };
}

/** Asks the API of the director. An answer that breaks off on the way is no answer: questions are asked again, orders are not, because they may have arrived. */
export async function request(url, body, token) {
  for (let tries = 0; ; tries++) {
    let r, data, broken;
    try {
      r = await fetch(url, { method: body ? "POST" : "GET", headers: { Authorization: `Bearer ${await token()}`, ...(body && { "Content-Type": "application/json" }) }, body: body && JSON.stringify(body), signal: AbortSignal.timeout(30000) });
      data = await r.json().catch((e) => { if (r.ok) throw e; return {}; });
    } catch { broken = true; }
    if (!broken && r.ok) return data;
    if (!body && tries < 2 && (broken || r.status >= 500)) { await new Promise((done) => setTimeout(done, 700 * (tries + 1))); continue; }
    if (broken) throw Object.assign(new Error(body ? "网络断了一下，没有收到回应。请先看看是否已经生效，没有再试一次" : "网络断了一下，正在重新连接"), { broken });
    throw Object.assign(new Error(data.error || "没有成功，请稍后重试"), { broken: r.status >= 500 });
  }
}
