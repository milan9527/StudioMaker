// The sheets of 自由创作: which flow, which material, which skills and tools; and the user's own toolbox, where all of these can be made, brought in and changed.
import { isAudio, isVideo, make } from "/conversation.js";

const TYPES = { flow: "流程", skill: "技能", template: "模版", tool: "工具" };
/** The studio's own tools that can be switched off (the same names in director/api/kit.py and director/agent/creator.py). */
export const SWITCHES = { search: ["联网搜索", "搜网页、图片、史料和资料库"], gpu: ["3D 和渲染", "Blender、图片生成、雕塑和写实人物，用 GPU 机器"], voice: ["配音", "旁白和角色的声音"], library: ["模型库", "用你存过的模型和人物，把新模型存进去"], board: ["镜头板", "逐个镜头预览和修改"] };
const EXAMPLE = { flow: "# 流程名称\n\n什么时候用：\n\n## 步骤\n1. 先……，做到……才算完成\n2. 再……\n\n## 注意\n- ", skill: "# 技能名称\n\n什么时候用：\n\n## 做法\n1. \n\n## 常见问题\n- ", template: "# 模版名称\n\n每次要给的内容：\n\n## 步骤\n1. " };

export function createKit({ api, dialog, esc, token, begin }) {
  let mine = null, built = null;
  const own = async () => mine ??= await api("kit"), builtIn = async () => built ??= await fetch("/skills.json", { cache: "no-cache" }).then((r) => r.json()).then((d) => d.skills);
  const forget = () => { mine = null; };
  /** Every flow that can be chosen: the built-in ones, then the user's flows and templates. */
  const ways = async () => [...(await builtIn()).filter((s) => s.flow).map((s) => ({ name: s.name, title: s.title.replace(/(制作)?(总)?流程$/, ""), summary: s.summary, roles: s.roles })), ...(await own()).filter((k) => ["flow", "template"].includes(k.type)).map((k) => ({ id: k.pk, name: k.name, title: k.title, summary: k.summary, roles: k.roles, type: k.type }))];

  /** Opens the sheet; fill(body, footer, done) builds it, done(value) closes it. Resolves with undefined when it is closed without a choice. */
  function sheet(title, about, fill) {
    return new Promise((resolve) => {
      let value; const done = (v) => { value = v; dialog.close(); }, body = make("div", { className: "fc-body" }), foot = make("footer");
      dialog.replaceChildren(make("header", {}, make("h2", { textContent: title }), make("p", { textContent: about }), make("button", { type: "button", textContent: "关闭", onclick: () => done() })), body, foot);
      dialog.onclose = () => resolve(value); dialog.onclick = (ev) => { if (ev.target === dialog) done(); };
      dialog.showModal(); Promise.resolve(fill(body, foot, done)).catch((e) => body.replaceChildren(make("p", { className: "problem", textContent: e.message })));
    });
  }
  const button = (text, onclick, className = "quiet") => make("button", { type: "button", className, textContent: text, onclick });

  // ---------------------------------------------------------------- flows
  const flows = (chosen, team) => sheet("选流程", "不选也可以，助手会按你的要求自己安排", async (body, foot, done) => {
    const all = await ways(); let flow = chosen && all.find((f) => (f.id || f.name) === (chosen.id || chosen.name)) || null, members = new Set(team || flow?.roles?.map((r) => r.name));
    const row = (f) => {
      const input = make("input", { type: "radio", name: "flow", checked: flow === f, onchange: () => { flow = f; members = new Set(f?.roles?.map((r) => r.name)); draw(); } }), item = make("label", { className: "fc-pick" }, input, make("b", { textContent: f ? f.title : "自由创作，不用流程" }), make("span", { textContent: f ? f.summary : "想到哪做到哪，适合试验、小片段和新点子" }));
      if (f && f === flow && f.roles?.length) item.append(make("div", { className: "roles" }, ...f.roles.map((r) => make("label", { title: r.description }, make("input", { type: "checkbox", checked: members.has(r.name), onchange: (ev) => { ev.target.checked ? members.add(r.name) : members.delete(r.name); } }), ` ${r.title}`))));
      return item;
    };
    const draw = () => body.replaceChildren(row(null), make("h3", { textContent: "现成的流程" }), ...all.filter((f) => !f.id).map(row), ...(all.some((f) => f.id) ? [make("h3", { textContent: "我的流程和模版" }), ...all.filter((f) => f.id).map(row)] : []));
    draw();
    foot.append(make("span", { className: "fc-grow", textContent: "角色可以只选一部分，没选的由助手自己做" }), button("用这个", () => done({ flow, team: flow?.roles?.length ? [...members] : null }), "go"));
  });

  // ---------------------------------------------------------------- material
  const material = (draft, here) => sheet("选素材", "模型和人物可以直接进场景，以前的作品可以当参考或接着改", async (body, foot, done) => {
    const models = [...draft.models], links = [...draft.links], grid = make("div", { className: "wall" }), sub = make("div", { className: "fc-sub" }), count = make("span", { className: "fc-grow" });
    const tally = () => { const n = models.length + links.length; count.textContent = n ? `选了 ${n} 个` : ""; };
    const tile = (picture, title, note, list, value, same) => { const b = make("button", { type: "button", onclick: () => { const i = list.findIndex(same); i < 0 ? list.push(value) : list.splice(i, 1); b.setAttribute("aria-pressed", String(i < 0)); tally(); } }, picture, make("span", { textContent: title }), ...(note ? [make("small", { textContent: note })] : [])); b.setAttribute("aria-pressed", String(list.some(same))); return b; };
    const image = (src) => src ? make("img", { src, alt: "", loading: "lazy" }) : make("div", { className: "blank" });
    async function library() {
      const [{ own: a, public: b }, people] = await Promise.all([api("models"), token().then((t) => fetch("/api/figures", { headers: { Authorization: `Bearer ${t}` } })).then((r) => r.ok ? r.json() : []).catch(() => [])]);
      const all = [...people.filter((f) => f.cover).map((f) => ({ pk: f.id, title: f.name, pictures: [f.cover], note: "人物" })), ...a, ...b.filter((m) => !a.some((o) => o.pk === m.pk))];
      grid.replaceChildren(...(all.length ? all.map((m) => tile(image(m.pictures?.[0]), m.title, m.note, models, { id: m.pk, title: m.title }, (x) => x.id === m.pk)) : [make("p", { className: "fc-hint", textContent: "模型库还是空的。在对话里让助手做一个，或去模型库的工作台做。" })]));
    }
    async function earlier() {
      const all = (await api("projects")).filter((p) => p.pk !== here && p.mode !== "model"), choose = make("select", { ariaLabel: "哪个作品" }, ...all.map((p) => make("option", { value: p.pk, textContent: p.title })));
      if (!all.length) return grid.replaceChildren(make("p", { className: "fc-hint", textContent: "还没有以前的作品" }));
      const show = async () => {
        grid.replaceChildren(); const list = await api(`projects/${choose.value}/material`);
        grid.replaceChildren(...(list.length ? list.map((m) => tile(isVideo(m.link) && !m.poster ? make("video", { src: `${m.link}#t=0.5`, preload: "metadata", muted: true }) : isAudio(m.link) ? make("div", { className: "blank" }) : image(m.poster || m.link), isVideo(m.link) ? "视频" : isAudio(m.link) ? "声音" : "图片", m.text, links, { link: m.link, text: m.text?.slice(0, 16) }, (x) => x.link === m.link)) : [make("p", { className: "fc-hint", textContent: "这个作品里没有可用的图片、视频或声音" })]));
      };
      choose.onchange = show; sub.append(choose); await show();
    }
    const views = [["模型和人物", library], ["以前的作品", earlier]].map(([name, load]) => button(name, () => { for (const v of views) v.setAttribute("aria-pressed", String(v === views[name === "以前的作品" ? 1 : 0])); sub.replaceChildren(...views); load().catch((e) => grid.replaceChildren(make("p", { className: "problem", textContent: e.message }))); }, ""));
    body.append(sub, grid); views[0].click(); tally();
    foot.append(count, button("用选中的", () => done({ models, links }), "go"));
  });

  // ---------------------------------------------------------------- skills and tools of one project
  /** now: { off: { skills, tools }, kit }. Resolves with the same, as the user has ticked it, and the names of the built-in skills. */
  const tools = (now, running) => sheet("技能和工具", running ? "勾上的才会用。改动从你的下一句话起生效" : "勾上的才会用。不改就全部可用，由助手按需要挑", async (body, foot, done) => {
    const off = { skills: new Set(now.off?.skills), tools: new Set(now.off?.tools) }, picked = new Map(now.kit.map((k) => [k.id, k])), count = make("span", { className: "fc-grow" });
    const skills = (await builtIn()).filter((s) => !s.flow && s.name !== "board"), mineToo = (await own()).filter((k) => ["skill", "tool"].includes(k.type));
    const tally = () => { const n = off.skills.size + off.tools.size; count.textContent = n ? `关掉了 ${n} 项` : "自带的全部可用"; };
    const row = (title, text, on, set) => { const box = make("input", { type: "checkbox", checked: on, onchange: () => { set(box.checked); tally(); } }); return make("label", { className: "fc-pick" }, box, make("b", { textContent: title }), make("span", { textContent: text })); };
    /** A group with its own switch for all of it. */
    const group = (title, rows) => {
      const every = (on) => { for (const b of list.querySelectorAll("input")) if (b.checked !== on) { b.checked = on; b.onchange(); } }, list = make("div", { className: "switches" }, ...rows);
      return [make("h3", {}, title, make("button", { type: "button", className: "edit", textContent: "全选", onclick: () => every(true) }), make("button", { type: "button", className: "edit", textContent: "全不选", onclick: () => every(false) })), list];
    };
    const flip = (set, name) => (on) => { on ? set.delete(name) : set.add(name); };
    body.append(...group("自带的工具", Object.entries(SWITCHES).map(([name, [title, text]]) => row(title, text, !off.tools.has(name), flip(off.tools, name)))),
      ...group("自带的技能", skills.map((s) => row(s.title, s.summary, !off.skills.has(s.name), flip(off.skills, s.name)))),
      ...(mineToo.length ? group("我的技能和工具", mineToo.map((k) => row(k.title, k.type === "tool" ? `外接工具，${new URL(k.url).hostname}` : k.summary, picked.has(k.pk), (on) => { on ? picked.set(k.pk, { id: k.pk, title: k.title, type: k.type, name: k.name }) : picked.delete(k.pk); }))) : [make("h3", { textContent: "我的技能和工具" }), make("p", { className: "fc-hint", textContent: "还没有。可以自己写、导入，或连接外部工具。" })]));
    tally();
    foot.append(button("新建或导入", () => { done(); setTimeout(manage); }), count, button("确定", () => done({ off: { skills: [...off.skills], tools: [...off.tools] }, kit: [...picked.values()], titles: Object.fromEntries(skills.map((s) => [s.name, s.title])) }), "go"));
  });

  // ---------------------------------------------------------------- the toolbox
  const manage = () => sheet("我的工具箱", "流程、技能、模版和工具，每个项目都能用", async (body, foot, done) => {
    const home = async () => {
      const all = await own();
      foot.replaceChildren(button("写一个", () => write()), button("从文件导入", () => bring()), button("连接工具", () => connect()), make("span", { className: "fc-grow" }), button("让助手帮我做一个", () => { done(); begin("帮我做一个可以重复使用的流程，存进工具箱。我想要的是："); }));
      body.replaceChildren(...(all.length ? Object.entries(TYPES).flatMap(([t, name]) => { const some = all.filter((k) => k.type === t); return some.length ? [make("h3", { textContent: name }), ...some.map((k) => make("div", { className: "fc-pick" }, make("i"), make("b", {}, k.title, make("button", { type: "button", className: "edit", textContent: "打开", onclick: () => detail(k.pk) })), make("span", { textContent: k.type === "tool" ? k.url : k.summary })))] : []; })
        : [make("p", { className: "fc-hint", textContent: "还是空的。做完一个满意的作品后，对助手说“把这次的做法存成流程”，它会整理好放进来。也可以自己写、导入别人的技能（SKILL.md 或 zip），或连接外部工具。" })]), make("h3", { textContent: "工作室自带" }), make("div", { className: "fc-pick" }, make("i"), make("b", {}, `${(await builtIn()).length} 个技能和流程`, make("button", { type: "button", className: "edit", textContent: "在经验库里看", onclick: () => window.open("/#/skills", "_blank", "noopener") })), make("span", { textContent: "每个项目可以选用哪些。也可以让助手复制一个，按你的习惯改" })));
    };
    const field = (label, input, hint) => [make("label", {}, label, input), ...(hint ? [make("p", { className: "fc-hint", textContent: hint })] : [])], say = make("span", { className: "fc-grow problem" });
    const ends = (text, save, ...more) => { say.textContent = ""; foot.replaceChildren(button("返回", home), ...more, say, button(text, async (ev) => { ev.target.disabled = true; try { await save(); forget(); await home(); } catch (e) { say.textContent = e.message; ev.target.disabled = false; } }, "go")); };
    const choice = (value = "flow") => make("select", {}, ...["flow", "skill", "template"].map((t) => make("option", { value: t, textContent: { flow: "流程：从想法到成片的整套做法", skill: "技能：怎样做好一件事", template: "模版：换内容就能再做一部" }[t], selected: t === value })));
    function write() {
      const type = choice(), title = make("input", { maxLength: 40 }), summary = make("input", { maxLength: 400, placeholder: "例如：做古诗词水墨短片时用，要给诗的原文" }), text = make("textarea", { value: EXAMPLE.flow }); type.onchange = () => { if (Object.values(EXAMPLE).includes(text.value)) text.value = EXAMPLE[type.value]; };
      body.replaceChildren(make("div", { className: "form" }, ...field("类型", type), ...field("名字", title), ...field("什么时候用", summary, "助手靠这句话判断该不该用它"), ...field("具体做法", text, "用平常的话写清步骤和标准就行，标题用 # 开头")));
      ends("存进工具箱", () => api("kit", { type: type.value, title: title.value, summary: summary.value, body: text.value })); title.focus();
    }
    function bring() {
      const file = make("input", { type: "file", accept: ".md,.zip" }), type = choice("skill"), title = make("input", { maxLength: 40, placeholder: "不填就用文件里的名字" });
      body.replaceChildren(make("div", { className: "form" }, ...field("文件", file, "Claude Code 的技能可以直接用：一个 SKILL.md，或包含 SKILL.md 和脚本的 zip，小于 4 MB。更大的或网上的，把网址发给助手，让它下载整理"), ...field("当作", type), ...field("名字", title), make("p", { className: "fc-hint", textContent: "技能里的脚本会在你的项目里运行。只导入你信得过的。" })));
      ends("导入", async () => { const f = file.files[0]; if (!f) throw new Error("先选文件"); const data = await new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",")[1]); r.onerror = no; r.readAsDataURL(f); }); await api("kit/import", { name: f.name, data, type: type.value, title: title.value }); });
    }
    function connect(k) {
      const title = make("input", { maxLength: 40, value: k?.title || "", placeholder: "例如：我的配乐库" }), url = make("input", { type: "url", value: k?.url || "", placeholder: "https://…/mcp" }), key = make("input", { type: "password", autocomplete: "off", placeholder: k?.has_key ? "已保存，不改就留空" : "没有就不填" }), header = make("input", { value: "Authorization" });
      body.replaceChildren(make("div", { className: "form" }, ...field("名字", title), ...field("地址", url, "支持 MCP 协议的在线服务，例如图库、音乐、语音、剪辑或你自己的系统"), ...field("密钥", key, "只交给这个地址，保存后不再显示"), ...field("放密钥的请求头", header, "多数服务用默认的就行")));
      const data = () => ({ type: "tool", title: title.value, url: url.value, ...(key.value ? { secret: key.value, header: header.value } : {}) });
      ends(k ? "保存" : "连接", () => k ? api(`kit/${k.pk}`, data()) : api("kit", data()), ...(k ? [remove(k)] : [])); title.focus();
    }
    const remove = (k) => make("button", { type: "button", className: "fc-danger", textContent: "删除", onclick: async () => { if (!confirm(`删除“${k.title}”？已经用过它的项目不受影响。`)) return; await api(`kit/${k.pk}/delete`, {}); forget(); home(); } });
    async function detail(id) {
      const k = await api(`kit/${id}`); if (k.type === "tool") return connect(k);
      const type = choice(k.type), title = make("input", { maxLength: 40, value: k.title }), summary = make("input", { maxLength: 400, value: k.summary || "" }), texts = k.files.filter((f) => f.text != null), changed = {}, which = make("select", {}, ...texts.map((f) => make("option", { value: f.path, textContent: f.path }))), text = make("textarea");
      which.value = "SKILL.md"; const load = () => { text.value = changed[which.value] ?? texts.find((f) => f.path === which.value)?.text ?? ""; }; which.onchange = load; load(); text.oninput = () => { changed[which.value] = text.value; };
      const rest = k.files.filter((f) => f.text == null).length;
      body.replaceChildren(make("div", { className: "form" }, ...field("类型", type), ...field("名字", title), ...field("什么时候用", summary), ...(texts.length ? field(texts.length > 1 ? "内容（可以切换文件）" : "内容", make("div", {}, ...(texts.length > 1 ? [which] : []), text), rest ? `另有 ${rest} 个不能在这里编辑的文件` : "") : [make("p", { className: "fc-hint", textContent: "文件较大，不能在这里编辑" })])));
      ends("保存", () => api(`kit/${id}`, { type: type.value, title: title.value, summary: summary.value, ...(Object.keys(changed).length ? { files: changed } : {}) }), remove(k));
    }
    await home();
  });
  return { flows, material, tools, manage, ways, forget };
}
