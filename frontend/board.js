// The board: the film shot by shot. The user plays a shot, changes length, light, camera, words, order, and sends all changes at once.
import { make } from "/conversation.js";

const LOOKS = { morning: "清晨", noon: "正午", late: "傍晚", back: "逆光", rake: "侧光", dawn: "黎明", dusk: "黄昏" };
const MOVES = [["closer", "推近"], ["farther", "拉远"], ["left", "左移"], ["right", "右移"], ["higher", "升高"], ["lower", "降低"], ["around", "环绕"], ["still", "固定"], ["slower", "放慢"], ["faster", "加快"]];
const AGAINST = { closer: "farther", farther: "closer", left: "right", right: "left", higher: "lower", lower: "higher", slower: "faster", faster: "slower" };
const STATES = { final: "成片", draft: "小样", still: "静帧", none: "待渲染" };
const LENSES = [[18, "超广角"], [24, "广角"], [35, "标准"], [50, "中焦"], [85, "特写"]];

/** apply(changes) sends the changes and resolves to true when they were accepted. */
export function createBoard({ box, apply, problem }) {
  const B = { event: null, versions: [], at: null, edits: {}, drop: new Set(), order: [], playing: false, busy: false, viewer: null };
  const el = (id) => box.querySelector(`[data-b=${id}]`);
  const shot = (id = B.at) => B.event.shots.find((s) => s.id === id);
  const edit = (id = B.at) => B.edits[id] ??= {};
  const changed = (id) => Object.keys(B.edits[id] || {}).length > 0;
  const moved = () => B.order.join() !== B.event.shots.map((s) => s.id).join();
  const count = () => Object.keys(B.edits).filter(changed).length + B.drop.size + (moved() ? 1 : 0);
  const chip = (text, on, act, title = "") => { const b = make("button", { type: "button", className: "chip", textContent: text, title, onclick: act }); b.setAttribute("aria-pressed", String(!!on)); return b; };
  function set(key, value, same) { const e = edit(); if (same || value === undefined) delete e[key]; else e[key] = value; if (!Object.keys(e).length) delete B.edits[B.at]; strip(); foot(); }

  function build() {
    box.replaceChildren(
      make("div", { className: "b-screen" }, tag("video", "video", { controls: true, playsInline: true, preload: "metadata" }), tag("div", "stage", { className: "b-stage hidden" })),
      tag("div", "camera", { className: "b-camera hidden" }),
      make("div", { className: "b-bar" }, tag("button", "all", { type: "button", className: "quiet", textContent: "连播全片", onclick: () => playAll() }), tag("span", "info", { className: "note" }), make("span", { className: "grow" }), tag("select", "version", { ariaLabel: "版本", onchange: (e) => open(B.versions[e.target.value]) })),
      tag("div", "strip", { className: "b-strip" }), tag("div", "panel", { className: "b-panel" }),
      make("div", { className: "b-foot" }, tag("span", "count"), make("span", { className: "grow" }), tag("button", "reset", { type: "button", className: "quiet", textContent: "放弃修改", onclick: () => { reset(); draw(); } }), tag("button", "apply", { type: "button", className: "go", textContent: "应用修改", onclick: () => send() }), tag("button", "final", { type: "button", className: "go", textContent: "渲染正片", onclick: () => send("final") })));
    el("video").onended = () => { if (!B.playing) return; const list = playable(), next = list[list.indexOf(B.at) + 1]; if (next) select(next, true); else B.playing = false; };
  }
  const tag = (name, id, props = {}) => { const e = make(name, props); e.dataset.b = id; return e; };
  const playable = () => B.order.filter((id) => !B.drop.has(id));
  function reset() { B.edits = {}; B.drop.clear(); B.order = B.event.shots.map((s) => s.id); }
  function playAll() { B.playing = true; const list = playable(); if (list.length) select(list[0], true); }

  function strip() {
    el("strip").replaceChildren(...B.order.map((id, n) => {
      const s = shot(id), b = make("button", { type: "button", className: `b-shot ${B.drop.has(id) ? "dropped" : ""} ${changed(id) ? "changed" : ""}`, onclick: () => { B.playing = false; select(id, true); } },
        make("img", { src: s.poster, alt: "", loading: "lazy" }), make("b", { textContent: `${n + 1}. ${s.about || s.id}` }), make("small", { textContent: `${B.edits[id]?.seconds || s.seconds} 秒 · ${STATES[s.state] || ""}` }));
      b.setAttribute("aria-current", String(id === B.at)); return b;
    }));
  }
  function foot() {
    const n = count();
    el("count").textContent = B.busy ? "导演正在处理，做好后这里会更新" : n ? `有 ${n} 处修改还没应用` : B.event.stage === "draft" ? "这是低清小样。满意后渲染正片" : "点一个镜头就能改，只重做改过的";
    for (const id of ["reset", "apply"]) el(id).classList.toggle("hidden", !n);
    el("final").classList.toggle("hidden", B.event.stage !== "draft" && !n);
    el("final").textContent = n ? "改完直接渲染正片" : "渲染正片"; el("final").className = n ? "quiet" : "go"; if (B.event.stage !== "draft" && !n) el("final").classList.add("hidden");
    for (const b of box.querySelectorAll(".b-foot button")) b.disabled = B.busy;
  }
  function panel() {
    const s = shot(), e = B.edits[B.at] || {}, n = B.order.indexOf(B.at), row = (name, ...x) => make("div", { className: "b-row" }, make("span", { textContent: name }), make("div", {}, ...x)), out = [];
    out.push(make("div", { className: "b-title" }, make("b", { textContent: `${n + 1}. ${s.about || s.id}` }), make("span", { className: "note", textContent: s.label || "" }), make("span", { className: "grow" }),
      chip("前移", false, () => move(-1)), chip("后移", false, () => move(1)), chip(B.drop.has(s.id) ? "恢复镜头" : "删除镜头", B.drop.has(s.id), () => { B.drop.has(s.id) ? B.drop.delete(s.id) : B.drop.add(s.id); strip(); panel(); foot(); })));
    const seconds = make("input", { type: "number", min: .5, max: 60, step: .5, value: e.seconds || s.seconds, ariaLabel: "时长（秒）" });
    seconds.oninput = () => set("seconds", Number(seconds.value) || undefined, Number(seconds.value) === s.seconds);
    const step = (d) => chip(d > 0 ? "长一点" : "短一点", false, () => { seconds.value = Math.max(.5, Number(seconds.value) + d); seconds.oninput(); });
    out.push(row("时长", seconds, make("span", { className: "note", textContent: "秒" }), step(-1), step(1)));
    if (s.kind === "clip") {
      if (s.look) out.push(row("光线", ...Object.entries(LOOKS).map(([k, name]) => chip(name, (e.look || s.look) === k, () => { set("look", k, k === s.look); panel(); }))));
      const moves = e.moves || [];
      out.push(row("镜头", ...MOVES.map(([k, name]) => chip(name, moves.includes(k), () => { const now = moves.includes(k) ? moves.filter((m) => m !== k) : [...moves.filter((m) => m !== AGAINST[k] && m !== "still" && k !== "still"), k]; set("moves", now.length ? now : undefined); panel(); })),
        ...(s.stage && s.camera ? [chip(e.camera ? "机位已选好，再看看" : "在 3D 里选机位", !!e.camera, () => choose())] : [])));
    }
    for (const l of s.lines || []) {
      const t = make("textarea", { rows: 1, maxLength: 300, value: e.lines?.[l.id] ?? l.text, ariaLabel: "台词或旁白" });
      t.oninput = () => { const lines = { ...B.edits[B.at]?.lines }; if (t.value.trim() === l.text) delete lines[l.id]; else lines[l.id] = t.value.trim(); set("lines", Object.keys(lines).length ? lines : undefined); };
      out.push(row(s.kind === "clip" && /^t\d/.test(l.id) ? "字幕" : "台词", t));
    }
    const note = make("textarea", { rows: 2, maxLength: 1000, value: e.note || "", placeholder: "还想怎么改？例如：让风铃动起来，人走慢一点" });
    note.oninput = () => set("note", note.value.trim() || undefined);
    out.push(row("说明", note));
    el("panel").replaceChildren(...out);
  }
  function move(by) { const i = B.order.indexOf(B.at), j = i + by; if (j < 0 || j >= B.order.length) return; [B.order[i], B.order[j]] = [B.order[j], B.order[i]]; strip(); panel(); foot(); }
  function select(id, play) {
    close(); B.at = id; const v = el("video"), s = shot(); v.poster = s.poster; if (v.getAttribute("src") !== s.video) v.src = s.video;
    if (play) { v.currentTime = 0; v.play().catch(() => {}); }
    strip(); panel(); el("strip").querySelector("[aria-current=true]")?.scrollIntoView({ block: "nearest", inline: "center" });
  }

  // ---------------------------------------------------------------- the camera of a shot, chosen in the set
  async function choose() {
    const s = shot(), first = s.camera[0], last = s.camera.at(-1), wide = B.event.size[0] / B.event.size[1], mine = {}, now = B.edits[B.at]?.camera || {};
    el("video").pause(); el("video").classList.add("hidden"); el("stage").classList.remove("hidden"); el("camera").classList.remove("hidden"); el("camera").replaceChildren(make("span", { textContent: "正在载入场景…" }));
    el("stage").style.aspectRatio = String(wide); Object.assign(mine, { from: now.from || { p: first.p, q: first.q, lens: first.lens }, to: now.to || { p: last.p, q: last.q, lens: last.lens } });
    const { createViewer } = await import("/viewer.js");
    if (el("stage").classList.contains("hidden")) return;
    try { B.viewer = createViewer(el("stage")); await B.viewer.load(s.stage); } catch { B.viewer?.close(); B.viewer = null; el("camera").replaceChildren(make("span", { textContent: "场景没有载入，请用上面的按钮调整镜头" }), chip("返回", false, close)); return; }
    B.viewer.light(["dawn", "rake"].includes(s.look) ? "morning" : s.look); let end = "from", lens = mine.from.lens || 35, touched = { ...now };
    const show = () => { lens = mine[end].lens || 35; B.viewer.through(mine[end], wide); bar(); };
    const take = () => { mine[end] = { ...B.viewer.camera(), lens }; touched[end] = mine[end]; set("camera", { ...touched }); bar(); };
    const bar = () => el("camera").replaceChildren(make("span", { textContent: "拖动旋转，右键平移，滚轮前后" }), chip("看起点", end === "from", () => { end = "from"; show(); }), chip("看终点", end === "to", () => { end = "to"; show(); }),
      make("select", { ariaLabel: "焦距", onchange: (ev) => { lens = Number(ev.target.value); B.viewer.through({ ...B.viewer.camera(), lens }, wide); } }, ...[...new Map([...LENSES, ...(LENSES.some(([l]) => l === lens) ? [] : [[lens, "原焦距"]])]).entries()].map(([l, name]) => make("option", { value: l, textContent: `${name} ${l}`, selected: l === lens }))),
      chip(end === "from" ? "设为起点" : "设为终点", !!touched[end], take), make("span", { className: "grow" }), chip("用回原来的机位", false, () => { set("camera", undefined); close(); panel(); }), chip("完成", false, () => { close(); panel(); }));
    show();
  }
  function close() { B.viewer?.close(); B.viewer = null; el("stage").classList.add("hidden"); el("camera").classList.add("hidden"); el("video").classList.remove("hidden"); }

  async function send(render) {
    const n = count();
    if (render === "final" && !confirm(n ? "先改这些镜头，再渲染正片。正片渲染较久，确定吗？" : "确定渲染正片吗？之后仍然可以逐个镜头修改。")) return;
    B.busy = true; foot();
    const ok = await apply({ board: B.event.version, shots: B.edits, drop: [...B.drop], names: Object.fromEntries(B.event.shots.map((s, i) => [s.id, `第 ${i + 1} 镜`])), ...(moved() && { order: playable() }), render: render || (B.event.stage === "draft" ? "draft" : undefined) });
    if (ok) reset(); else { B.busy = false; problem("修改没有送到，请重试"); }
    draw();
  }
  function draw() { strip(); panel(); foot(); }
  function open(event) {
    B.event = event; reset(); const keep = event.shots.some((s) => s.id === B.at) ? B.at : event.shots[0].id;
    el("info").textContent = `${event.stage === "draft" ? "小样" : "成片"} · ${event.shots.length} 个镜头 · ${Math.round(event.seconds)} 秒`;
    el("version").replaceChildren(...B.versions.map((v, i) => make("option", { value: i, textContent: `第 ${v.version} 版${v.stage === "draft" ? "（小样）" : ""}`, selected: v === event })));
    select(keep, false); foot();
  }
  return {
    clear: () => { if (B.event) close(); Object.assign(B, { event: null, versions: [], at: null, edits: {}, playing: false, busy: false }); B.drop.clear(); box.replaceChildren(); },
    /** A new version. Changes that were not sent yet are kept if their shot still exists. */
    show: (event) => { const first = !B.event, edits = B.edits; B.versions.push(event); if (first) build(); open(event); B.edits = Object.fromEntries(Object.entries(edits).filter(([id]) => event.shots.some((s) => s.id === id))); draw(); },
    busy: (yes) => { if (B.event && B.busy !== yes) { B.busy = yes; foot(); } },
  };
}
