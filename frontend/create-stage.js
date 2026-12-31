// The dark room of 自由创作: a screen, below it everything that has been made as a strip, the plan, and the files of the project.
import { isAudio, isVideo, make } from "/conversation.js";
import { markdown } from "/skills.js";

const kindOf = (f) => /\.(jpe?g|png|webp|gif)$/i.test(f) ? "picture" : isVideo(f) ? "film" : isAudio(f) ? "sound" : /\.glb$/i.test(f) ? "model" : "text";
const plain = (f) => decodeURIComponent(f.split("/").pop()).replace(/^\d{10,13}-/, "");
const size = (n) => n > 1e6 ? `${(n / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1e3))} KB`;

/** ask(message) goes to the session, mark(path, small) puts a file into the next message. */
export function createStage({ root, ask, mark, stopTask, esc }) {
  const $ = (id) => document.getElementById(id), screen = $("screen"), strip = $("strip");
  let items, current, follow, viewer = null, asked = 0;          // items: newest first
  const tabs = [...root.querySelectorAll("[data-tab]")];
  function tab(name, appear) { const t = tabs.find((x) => x.dataset.tab === name); if (appear) t.classList.remove("hidden"); for (const x of tabs) x.setAttribute("aria-selected", String(x === t)); for (const p of root.querySelectorAll("[data-pane]")) p.classList.toggle("hidden", p.dataset.pane !== name); if (name === "files") ask({ op: "files" }); }
  for (const t of tabs) t.onclick = () => tab(t.dataset.tab);

  const clear = () => { items = []; current = null; follow = true; asked = 0; viewer?.close(); viewer = null; strip.replaceChildren(); $("screenBar").replaceChildren(); $("files").replaceChildren(); $("plan").replaceChildren(); tabs.find((t) => t.dataset.tab === "board").classList.add("hidden"); tab0(); empty(); };
  const tab0 = () => { for (const x of tabs) x.setAttribute("aria-selected", String(x.dataset.tab === "view")); for (const p of root.querySelectorAll("[data-pane]")) p.classList.toggle("hidden", p.dataset.pane !== "view"); };
  const empty = (text) => screen.replaceChildren(make("p", { className: "fc-empty", textContent: text || "图片、视频、声音和模型一做出来，就会出现在这里" }));
  const hint = (text) => { if (text && !current) empty(text); else if (text) { screen.querySelector(".fc-empty")?.remove(); screen.append(make("p", { className: "fc-empty", textContent: text })); } else screen.querySelector(".fc-empty:not(:only-child)")?.remove(); };

  /** One thing in the strip. The same file made again takes the place of its older state. */
  function put(it, quiet) {
    for (const k of ["small", "text", "poster"]) if (it[k] == null) delete it[k];          // what is not known now does not wipe out what was
    const old = items.find((x) => (it.path && x.path === it.path) || (it.link && x.link === it.link) || (x.kind === it.kind && !(x.path && it.path) && !(x.link && it.link) && plain(x.link || x.path) === plain(it.link || it.path)));
    if (old) {
      if (it.at && old.at && it.at <= old.at && it.kind !== "frames") { old.link ||= it.link; old.path ||= it.path; old.small ||= it.small; return old; }
      if (it.path && it.at !== old.at && old.path) delete old.link;          // made again: the copy the page has is of the older state
      Object.assign(old, it); items.splice(items.indexOf(old), 1); items.unshift(old); it = old;
    } else items.unshift(it);
    if (items.length > 160) items.length = 160;
    if (!quiet) paint(it);
    return it;
  }
  function paint(fresh) {
    strip.replaceChildren(...items.map((it) => {
      const b = make("button", { type: "button", title: it.text || it.name, className: `${it.kind === "film" ? "play" : ""} ${it === fresh ? "fresh" : ""}`, onclick: () => { follow = it === items[0]; look(it); } });
      const src = it.small || (it.kind === "picture" ? it.link : it.poster);
      b.append(src ? make("img", { src, alt: it.text || it.name, loading: "lazy" }) : it.kind === "film" && it.link ? make("video", { src: `${it.link}#t=0.5`, preload: "metadata", muted: true }) : make("span", { className: "fc-label", textContent: `${{ sound: "声音", model: "模型", film: "视频", text: "文字" }[it.kind] || ""} ${it.name}` }));
      if (it.kind === "frames") b.append(make("span", { className: "count num", textContent: `${it.count} 帧` }));
      b.setAttribute("aria-current", String(it === current)); return b;
    }));
    if (fresh && follow && (fresh.kind !== "text" || !current || current.kind === "text")) look(fresh);
  }
  function look(it) {
    current = it; viewer?.close(); viewer = null;
    for (const [i, b] of [...strip.children].entries()) b.setAttribute("aria-current", String(items[i] === it));
    if (it.kind === "text") {
      if (it.body == null) { screen.replaceChildren(make("p", { className: "fc-empty", textContent: "正在打开" })); if (it.link) fetch(it.link).then((r) => r.text()).then((t) => { it.body = t; if (current === it) look(it); }).catch(() => empty("这个文件打不开")); else ask({ op: "open", path: it.path, id: ++asked }); }
      else if (/\.md$/i.test(it.name)) { const page = make("div", { className: "paper said" }); page.innerHTML = markdown(it.body.replace(/^---\n[\s\S]*?\n---\n/, ""), esc); screen.replaceChildren(page); }
      else screen.replaceChildren(make("pre", { textContent: it.body }));
    }
    else if (it.kind === "frames") screen.replaceChildren(make("img", { src: it.small, alt: "最新一帧" }));
    else if (!it.link) { screen.replaceChildren(...(it.small ? [make("img", { src: it.small, alt: "", className: "soft" })] : [make("p", { className: "fc-empty", textContent: "正在打开" })])); ask({ op: "open", path: it.path, id: ++asked }); it.asked = asked; }
    else if (it.kind === "picture") { const i = make("img", { alt: it.text || it.name }); if (it.small) { screen.replaceChildren(make("img", { src: it.small, alt: "", className: "soft" })); i.onload = () => { if (current === it) screen.replaceChildren(i); }; } else screen.replaceChildren(i); i.src = it.link; }
    else if (it.kind === "film") screen.replaceChildren(make("video", { src: it.link, controls: true, playsInline: true, loop: true, poster: it.small || it.poster || "" }));
    else if (it.kind === "sound") screen.replaceChildren(make("audio", { src: it.link, controls: true }));
    else if (it.kind === "model") { const v = make("div", { className: "viewer" }); screen.replaceChildren(v); import("/viewer.js").then(({ createViewer }) => { if (current !== it) return; viewer = createViewer(v); viewer.load(it.link); }).catch(() => empty("这个模型打不开")); }
    const bar = [make("span", { className: "name", textContent: it.kind === "frames" ? `${it.name}：已经渲染 ${it.count} 帧` : it.text ? `${it.text}` : it.path || it.name, title: it.path || it.name })];
    if (it.kind !== "frames") bar.push(make("button", { type: "button", textContent: "针对这个说", onclick: () => { mark(it.path || plain(it.link || it.name), it.small || (it.kind === "picture" ? it.link : it.poster)); root.classList.remove("show-stage"); } }));
    if (it.link) bar.push(make("a", { href: it.link, download: "", target: "_blank", textContent: "下载" }));
    if (it !== items.find((x) => x.kind !== "text")) bar.push(make("button", { type: "button", textContent: "看最新的", onclick: () => { follow = true; look(items.find((x) => x.kind !== "text")); } }));
    $("screenBar").replaceChildren(...bar);
  }
  const add = (link, text, at, poster, quiet) => put({ link, text, at, poster, kind: kindOf(link), name: plain(link) }, quiet);
  return {
    clear, hint, tab,
    /** What an event of the conversation shows. */
    event(e) {
      const at = e.at;
      if (e.kind === "show") e.files.forEach((f) => add(f, e.caption, at));
      else if (e.kind === "user") (e.files || []).forEach((f) => add(f, "我上传的", at));
      else if (e.kind === "video") add(e.video, e.title, at, e.thumbnail);
      else if (e.kind === "model") add(e.web, e.title, at, e.pictures[0]);
    },
    heard(m) {
      if (m.t === "file") put({ path: m.path, kind: m.kind, small: m.small, at: m.at, size: m.size, name: plain(m.path), text: undefined });
      else if (m.t === "frames") put({ path: m.shot, kind: "frames", small: m.small, count: m.count, at: Date.now() / 1000, name: `镜头 ${m.shot.split("/")[1]}` });
      else if (m.t === "opened") { const it = items.find((x) => x.path === m.path) || put({ path: m.path, kind: m.kind, name: plain(m.path) }, true); Object.assign(it, m.link ? { link: m.link } : { body: m.text }); if (current === it || current?.asked === m.id) look(it); paint(); }
      else if (m.t === "files") files(m);
      else if (m.t === "problem") hint(m.text);
    },
    show(link, text) { follow = false; tab("view"); look(items.find((x) => x.link === link) || add(link, text, 0)); paint(); root.classList.add("show-stage"); },
    open(path) { follow = false; tab("view"); look(items.find((x) => x.path === path) || (!path.includes("/") && items.find((x) => plain(x.path || x.link) === path)) || put({ path, kind: kindOf(path), name: plain(path) }, true)); paint(); root.classList.add("show-stage"); },
    text(name, body) { follow = false; tab("view"); look(put({ path: name, kind: "text", name, body, at: 0 }, true)); paint(); root.classList.add("show-stage"); },
    /** The plan: tasks, what runs, who works. */
    plan(meta, all) {
      const todo = meta.todo || [], tasks = meta.tasks || [], roles = all.filter((e) => e.kind === "role"), li = (text, state, ...more) => make("li", { className: state }, text, ...more), out = [];
      if (todo.length) out.push(make("h3", { textContent: `计划，完成 ${todo.filter((t) => t.status === "completed").length} / ${todo.length}` }), make("ul", { className: "plan-list" }, ...todo.map((t) => li(t.text, t.status))));
      if (tasks.length) out.push(make("h3", { textContent: "后台正在做" }), make("ul", { className: "plan-list" }, ...tasks.map((t) => li(t.text, "in_progress"))), make("button", { type: "button", className: "dim", textContent: "全部停掉", onclick: stopTask }));
      if (roles.length) out.push(make("h3", { textContent: "团队" }), make("ul", { className: "plan-list" }, ...roles.slice(-30).map((r) => li(`${r.title}：${r.text}`, r.seconds == null ? (meta.status === "working" ? "in_progress" : "") : "completed"))));
      const used = [...(meta.kit || []).map((k) => k.title), ...(meta.models || []).map((m) => m.title)];
      if (used.length) out.push(make("h3", { textContent: "用到的素材和工具" }), make("p", { className: "dim", textContent: used.join("、") }));
      const off = (meta.off?.skills?.length || 0) + (meta.off?.tools?.length || 0);
      if (off) out.push(make("p", { className: "dim", textContent: `关掉了 ${off} 项自带的技能和工具，在“技能和工具”里可以打开` }));
      $("plan").replaceChildren(...(out.length ? out : [make("p", { className: "dim", textContent: "事情多的时候，计划会列在这里" })]));
    },
  };
  function files(m) {
    const all = m.first ? (files.all = m.files) : (files.all = [...files.all, ...m.files]), groups = new Map();
    for (const f of all) { const g = f.path.includes("/") ? f.path.split("/")[0] : "."; if (!groups.has(g)) groups.set(g, []); groups.get(g).push(f); }
    const NAMES = { ".": "项目", pv: "预览 pv", out: "成品 out", snd: "声音 snd", ref: "参考 ref", pic: "图片 pic", film: "镜头和剪辑 film", scenes: "场景 scenes", models: "模型 models", real: "人物 real", team: "团队文件 team", work: "过程文件 work", glb: "雕塑 glb" };
    const order = ["out", "pv", "pic", "snd", "ref", "models", "team", "."];
    $("files").replaceChildren(...[...groups].sort(([a], [b]) => (order.indexOf(a) + 1 || 99) - (order.indexOf(b) + 1 || 99)).flatMap(([g, list]) => [make("h3", { textContent: `${NAMES[g] || g}，${list.length} 个` }), make("div", { className: "file-list" }, ...list.slice(0, 60).map((f) => make("button", { type: "button", onclick: () => this_open(f.path) }, make("span", { textContent: g === "." ? f.path : f.path.slice(g.length + 1) }), make("small", { className: "num", textContent: size(f.size) }))), ...(list.length > 60 ? [make("p", { className: "dim", textContent: `还有 ${list.length - 60} 个` })] : []))]));
  }
  function this_open(path) { follow = false; tab("view"); look(items.find((x) => x.path === path) || put({ path, kind: kindOf(path), name: plain(path) }, true)); paint(); }
}
