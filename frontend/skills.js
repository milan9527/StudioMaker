// The shared skills (经验库): what earlier films taught, readable here and used by every new project of the director.
/** The part of Markdown these files use. Everything is escaped first. */
export function markdown(text, esc) {
  const inline = (s) => esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>");
  const out = []; let list = null;
  const close = () => { if (list) { out.push(`</${list}>`); list = null; } };
  const lines = text.split("\n");
  for (let i = 0; i < lines.length; i++) {
    const l = lines[i]; let m;
    if (/^\s*```/.test(l)) { close(); const code = []; while (++i < lines.length && !/^\s*```/.test(lines[i])) code.push(lines[i]); out.push(`<pre><code>${esc(code.join("\n"))}</code></pre>`); }
    else if ((m = l.match(/^(#{1,4}) (.*)/))) { close(); if (m[1].length > 1) out.push(`<h${m[1].length + 1}>${inline(m[2])}</h${m[1].length + 1}>`); }          // the first line repeats the title
    else if (/^\|/.test(l)) {
      close(); const rows = []; for (; i < lines.length && /^\|/.test(lines[i]); i++) if (!/^\|[\s|:-]+\|$/.test(lines[i])) rows.push(lines[i].replace(/^\||\|\s*$/g, "").split("|").map((c) => inline(c.trim())));
      i--; const [head, ...rest] = rows; out.push(`<div class="skill-table"><table><thead><tr>${head.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${rest.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`);
    }
    else if ((m = l.match(/^\s*(?:[-*]|(\d+)\.) (?:\[([ x])\] )?(.*)/))) { const kind = m[1] ? "ol" : "ul"; if (list !== kind) { close(); out.push(m[1] ? `<ol start="${m[1]}">` : "<ul>"); list = kind; } out.push(`<li${m[2] ? ' class="todo"' : ""}>${inline(m[3])}</li>`); }
    else if (l.trim()) { if (list && /^\s/.test(l)) out[out.length - 1] = out.at(-1).replace(/<\/li>$/, ` ${inline(l.trim())}</li>`); else { close(); out.push(`<p>${inline(l)}</p>`); } }
    else if (!/^\s*(?:[-*]|\d+\.) /.test(lines[i + 1] || "")) close();
  }
  close(); return out.join("");
}

export function createSkillLibrary({ esc }) {
  const $ = (id) => document.getElementById(id);
  const L = { data: null, group: "all" };
  const load = async () => { if (!L.data) { const r = await fetch("/skills.json", { cache: "no-cache" }); if (!r.ok) throw new Error(); L.data = await r.json(); } return L.data; };
  const card = (s) => `<a class="skill-card" href="#/skills/${esc(s.name)}">${s.cover ? `<img src="${esc(s.cover)}" alt="" loading="lazy">` : ""}<span class="skill-text"><b>${esc(s.title)}</b><small>${esc(s.group)}${s.from ? ` · 来自《${esc(s.from.replaceAll("、", "》《"))}》` : ""}</small><span>${esc(s.summary)}</span></span></a>`;
  function home() {
    const shown = L.data.skills.filter((s) => L.group === "all" || s.group === L.group);
    $("skillFilters").innerHTML = ["all", ...L.data.groups].map((g) => `<button type="button" data-group="${esc(g)}" aria-pressed="${g === L.group}">${g === "all" ? "全部" : esc(g)}</button>`).join("");
    const fresh = shown.filter((s) => s.from), basic = shown.filter((s) => !s.from);
    $("skillFresh").innerHTML = fresh.map(card).join(""); $("skillBasic").innerHTML = basic.map(card).join("");
    $("skillFreshHead").classList.toggle("hidden", !fresh.length); $("skillBasicHead").classList.toggle("hidden", !basic.length);
  }
  async function open(name) {
    $("skillHome").classList.toggle("hidden", !!name); $("skillDetail").classList.toggle("hidden", !name);
    try { await load(); } catch { $("skillFresh").innerHTML = '<p class="hint">暂时读不到经验库，请刷新重试。</p>'; $("skillHome").classList.remove("hidden"); $("skillDetail").classList.add("hidden"); return; }
    const s = name && L.data.skills.find((x) => x.name === name);
    if (!name) return home();
    if (!s) { location.hash = "#/skills"; return; }
    $("skillTitle").textContent = s.title; $("skillSummary").textContent = s.summary;
    $("skillUse").href = `/director.html?skill=${encodeURIComponent(s.name)}`;
    $("skillInfo").textContent = [s.group, s.from && `来自《${s.from.replaceAll("、", "》《")}》`, s.tools.length && `附带脚本 ${s.tools.join("、")}`].filter(Boolean).join(" · ");
    $("skillBody").innerHTML = (s.cover ? `<img class="skill-cover" src="${esc(s.cover)}" alt="">` : "") + markdown(s.body, esc);
    $("view-skills").scrollTop = 0;
  }
  function bind() { $("skillFilters").onclick = (ev) => { const b = ev.target.closest("[data-group]"); if (b) { L.group = b.dataset.group; home(); } }; }
  return { open, bind };
}
