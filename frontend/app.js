// StudioMaker frontend: Cognito sign-in, brief composer, storyboard editor, render tracking, library.
import { templateIcon } from "/icons.js";
import { createDramaStudio } from "/drama.js";
import { createFigureStudio } from "/figures.js";
import { createModelStudio } from "/models.js";
import { createSkillLibrary } from "/skills.js";
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---------------------------------------------------------------- Sign-in (Cognito managed login, OAuth2 code + PKCE)
let AUTH = null; // { authDomain, clientId, redirectUri } written at deploy time
const TOKENS_KEY = "studiomaker_tokens";
const b64url = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const randomString = (n = 48) => b64url(crypto.getRandomValues(new Uint8Array(n)));
const jwtClaims = (jwt) => JSON.parse(decodeURIComponent(escape(atob(jwt.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")))));
const loadTokens = () => JSON.parse(localStorage.getItem(TOKENS_KEY) || "null");

function saveTokens(t, previous) {
  const tokens = { access_token: t.access_token, id_token: t.id_token,
    refresh_token: t.refresh_token || previous?.refresh_token, expires_at: Date.now() + t.expires_in * 1000 };
  localStorage.setItem(TOKENS_KEY, JSON.stringify(tokens));
  return tokens;
}

async function tokenRequest(params) {
  const res = await fetch(`${AUTH.authDomain}/oauth2/token`, { method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: AUTH.clientId, ...params }) });
  if (!res.ok) throw new Error(`登录失败（${res.status}），请重新登录`);
  return res.json();
}

async function login() {
  const verifier = randomString(), state = randomString(16);
  const challenge = b64url(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier)));
  sessionStorage.setItem("pkce", JSON.stringify({ verifier, state }));
  location.assign(`${AUTH.authDomain}/oauth2/authorize?` + new URLSearchParams({
    response_type: "code", client_id: AUTH.clientId, redirect_uri: AUTH.redirectUri,
    scope: "openid email profile", state, code_challenge: challenge, code_challenge_method: "S256",
    lang: navigator.language.startsWith("zh") ? "zh-CN" : "en" }));
}

function logout() {
  localStorage.removeItem(TOKENS_KEY);
  location.assign(`${AUTH.authDomain}/logout?` + new URLSearchParams({ client_id: AUTH.clientId, logout_uri: AUTH.redirectUri }));
}

async function handleRedirect() {
  const params = new URLSearchParams(location.search);
  if (!params.has("code") && !params.has("error")) return;
  history.replaceState(null, "", location.pathname + location.hash);
  if (params.has("error")) throw new Error(params.get("error_description") || params.get("error"));
  const pkce = JSON.parse(sessionStorage.getItem("pkce") || "null");
  sessionStorage.removeItem("pkce");
  if (!pkce || pkce.state !== params.get("state")) throw new Error("登录状态校验失败，请重新登录");
  saveTokens(await tokenRequest({ grant_type: "authorization_code", code: params.get("code"),
                                  redirect_uri: AUTH.redirectUri, code_verifier: pkce.verifier }));
}

let refreshing = null;
async function accessToken() {
  const tokens = loadTokens();
  if (!tokens) return null;
  if (Date.now() < tokens.expires_at - 60000) return tokens.access_token;
  if (!tokens.refresh_token) return null;
  refreshing ??= tokenRequest({ grant_type: "refresh_token", refresh_token: tokens.refresh_token })
    .then((t) => saveTokens(t, tokens).access_token)
    .catch(() => { localStorage.removeItem(TOKENS_KEY); return null; })
    .finally(() => { refreshing = null; });
  return refreshing;
}

// API is served from the same CloudFront domain under /api/*
async function api(path, { method, body } = {}) {
  const token = await accessToken();
  if (!token) { await login(); throw new Error("请先登录"); }
  const headers = { Authorization: `Bearer ${token}` };
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { method: method || (body ? "POST" : "GET"), headers, body: body && JSON.stringify(body) });
  if (res.status === 401) { localStorage.removeItem(TOKENS_KEY); await login(); throw new Error("登录已过期"); }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "请求失败，请稍后重试");
  return data;
}

// ---------------------------------------------------------------- State
const DRAFT_KEY = "studiomaker_draft";
const TEMPLATE_DRAFT_KEY = "studiomaker_template_draft";
const S = {
  templates: [], styles: [], voices: [], models: [], music: [], ambience: [], emotions: [],
  brief: { template_id: null, style_id: null, aspect_ratio: "", shots: "", target_seconds: "", pacing: "",
           audience: "", tone: "", language: "", narration: true,
           brand: { name: "", slogan: "", call_to_action: "", colors: [] } },
  settings: { resolution: "1080p", fps: 30, quality: "fine", look: "auto", narration: true, voice: "auto", kind: "auto", music: "auto", sounds: true,
              speech_rate: 100, subtitles: true, subtitle_size: "m" },
  idea: "", storyboard: null, job: null, filter: "全部", templateSearch: "",
  fromTemplate: null,   // id of the template the current storyboard was loaded from
  creationMode: "automatic", submitting: false,
};
const DEFAULT_BRIEF = structuredClone(S.brief), DEFAULT_SETTINGS = { ...S.settings };
let pollTimer = null, pollGeneration = 0;

function saveDraft() {
  const key = S.creationMode === "manual" ? TEMPLATE_DRAFT_KEY : DRAFT_KEY;
  localStorage.setItem(key, JSON.stringify({ brief: S.brief, settings: S.settings, idea: $("idea").value,
    storyboard: S.storyboard, jobId: S.job?.id || null, fromTemplate: S.fromTemplate, creationMode: S.creationMode }));
  $("ideaCount").textContent = `${$("idea").value.length} / 4000`;
}
function restoreDraft(d) {
  Object.assign(S.brief, d.brief); Object.assign(S.settings, { model: S.models[0]?.id }, d.settings);
  S.storyboard = d.storyboard; S.fromTemplate = d.fromTemplate || null; $("idea").value = d.idea || "";
}
function archiveLegacyTemplate() {
  try {
    const d = JSON.parse(localStorage.getItem(DRAFT_KEY) || "null");
    if (!d) return null;
    // Retain template edits for explicit recovery only. No draft is loaded at startup.
    if (d.creationMode === "manual" || d.fromTemplate || (!d.creationMode && d.storyboard)) {
      localStorage.setItem(TEMPLATE_DRAFT_KEY, JSON.stringify({ ...d, creationMode: "manual" }));
      localStorage.removeItem(DRAFT_KEY);
      return null;
    }
  } catch { return null; }
}

const isRealistic = (sb) => styleById(sb?.style_id)?.renderer === "blender";   // path-traced, takes far longer
const isDrama = (sb) => sb?.kind === "drama";
const styleById = (id) => S.styles.find((s) => s.id === id);
const templateById = (id) => S.templates.find((t) => t.id === id);
const STATUS_TEXT = { pending: "等待中", voice: "配音", "writing animation": "编写动画", modeling: "3D 建模", "building set": "搭建布景", "designing characters": "设计角色", "test render": "试渲染", rendering: "渲染",
  reviewing: "审片", "re-rendering": "按审片修改", editing: "剪辑", done: "完成", failed: "失败",
  queued: "排队中，正在准备制作", planning: "编排故事线、分镜与声音", composing: "合成成片" };
const STATUS_PROGRESS = { pending: 0, voice: .08, "writing animation": .3, "building set": .04, "designing characters": .1, modeling: .12, "test render": .25, rendering: .55, reviewing: .7,
  "re-rendering": .82, editing: .92, done: 1, failed: 1 };
const renderPercent = (s) => Number(s.match(/^rendering (\d+)%$/)?.[1] ?? NaN);   // long 3D renders report progress
const stateLabel = (s) => STATUS_TEXT[s] || (s.startsWith("fixing") ? "修复渲染错误" : s.replace(/^rendering /, "渲染 "));
const stateProgress = (s) => STATUS_PROGRESS[s] ?? (renderPercent(s) >= 0 ? .4 + renderPercent(s) * .005 : undefined) ?? (s.startsWith("fixing") ? .5 : .2);

function toast(message, kind = "") {
  const el = document.createElement("div");
  el.className = `toast ${kind}`; el.textContent = message;
  $("toasts").appendChild(el);
  setTimeout(() => el.remove(), kind === "err" ? 7000 : 4000);
}

// ---------------------------------------------------------------- Durations & timecode
const CJK = /[぀-ヿ㐀-鿿가-힯]/g;
function speechSeconds(text) {
  const cjk = (text.match(CJK) || []).length;
  return cjk ? cjk / 4 : text.trim().split(/\s+/).length / 2.5;
}
const dialogueSeconds = (shot) => (shot.lines || []).filter((l) => l.text.trim())
  .reduce((sum, l) => sum + l.pause + speechSeconds(l.text) * (100 / S.settings.speech_rate), 0);
function shotSeconds(shot, drama = isDrama(S.storyboard)) {
  if (drama) { const talk = dialogueSeconds(shot); return Math.max(2, Number(shot.seconds) || 3, talk ? talk + .75 : 0); }
  if (S.settings.narration && shot.narration?.trim()) {
    return Math.max(3, speechSeconds(shot.narration) * (100 / S.settings.speech_rate) + 1);
  }
  return Math.max(3, Number(shot.seconds) || 5);
}
const tc = (sec) => `${String(Math.floor(sec / 60)).padStart(2, "0")}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;

// ---------------------------------------------------------------- Style posters (drawn from each style's swatch)
function poster(style, aspect = "16:9", height = 112) {
  const [bg, a, b, c, ink] = style?.swatch || ["#E6E9EE", "#9AA3B2", "#C5CBD4", "#7B8594", "#485263"];
  const [w, h] = aspect === "9:16" ? [height * 9 / 16, height] : aspect === "1:1" ? [height, height] : [height * 16 / 9, height];
  const seed = [...(style?.id || "x")].reduce((n, ch) => n + ch.charCodeAt(0), 0);
  const r = (k) => ((seed * (k + 3) * 9301 + 49297) % 233280) / 233280;
  const shapes = [
    `left:${10 + r(1) * 40}%;top:${12 + r(2) * 30}%;width:${w * .34}px;height:${w * .34}px;border-radius:50%;background:${a}`,
    `left:${45 + r(3) * 25}%;top:${50 + r(4) * 20}%;width:${w * .38}px;height:${h * .14}px;border-radius:3px;background:${b}`,
    `left:${8 + r(5) * 20}%;top:${62 + r(6) * 15}%;width:${w * .14}px;height:${w * .14}px;background:${c};transform:rotate(${r(7) * 45}deg)`,
    `left:8%;top:10%;width:${w * .3}px;height:${Math.max(4, h * .05)}px;border-radius:2px;background:${ink}`,
    `left:8%;top:22%;width:${w * .2}px;height:${Math.max(3, h * .035)}px;border-radius:2px;background:${ink};opacity:.55`,
  ];
  return `<div class="frame" style="width:${w}px;height:${h}px;background:${bg}">${shapes.map((st) => `<i style="${st}"></i>`).join("")}</div>`;
}

// ---------------------------------------------------------------- Controls
function initSegmented() {
  document.querySelectorAll(".segmented").forEach((el) => {
    const opts = el.dataset.options.split(","), labels = el.dataset.labels.split(",");
    el.innerHTML = opts.map((v, i) => `<button type="button" data-value="${v}">${labels[i]}</button>`).join("");
    el.addEventListener("click", (e) => {
      const btn = e.target.closest("button"); if (!btn) return;
      const key = el.dataset.key, v = btn.dataset.value;
      if (key in S.settings) S.settings[key] = key === "fps" ? Number(v) : v; else S.brief[key] = v;
      syncControls(); saveDraft(); if (S.storyboard) renderRibbon();
    });
  });
}

function modelName(id) {
  return S.models.find((m) => m.id === id)?.name || "模型";
}

const LOOK_HINTS = { auto: "写下你想讲的故事，其余交给 StudioMaker。", animation: "制作成图形动画，通常 10–20 分钟完成。",
  realistic: "用三维建模和光线追踪做出接近实拍的画面，约需 30–60 分钟；不适合人物和动物。" };
const DRAMA_HINT = "写下人物和冲突，自动写剧本、设计角色，由角色自己开口说话，通常 20–40 分钟完成。";
function renderAutomaticHint() { $("automaticHint").textContent = S.settings.kind === "drama" ? DRAMA_HINT : LOOK_HINTS[S.settings.look] || LOOK_HINTS.auto; }

function syncControls() {
  if (!S.models.some((m) => m.id === S.settings.model)) S.settings.model = S.models[0]?.id;
  $("optModel").value = S.settings.model;
  const automatic = S.creationMode === "automatic", drama = S.settings.kind === "drama";
  if (!automatic && S.settings.kind === "auto") S.settings.kind = "narrated";
  $("kindField").classList.toggle("hidden", !automatic || !S.voices.some((v) => v.role)); $("optKind").value = S.settings.kind;
  // One-sentence videos only: templates carry their own style, chosen under 视觉风格. Dramas are always drawn.
  $("lookField").classList.toggle("hidden", !automatic || drama || !S.styles.some((s) => s.renderer === "blender"));
  $("optLook").value = S.settings.look; renderAutomaticHint();
  renderCreationMode();
  $("ideaCount").textContent = `${$("idea").value.length} / 4000`;
  $("outputSummary").textContent = `${S.settings.resolution} · ${{ standard: "标准", fine: "精细", ultra: "极致" }[S.settings.quality]}`;
  document.querySelectorAll(".segmented").forEach((el) => {
    const key = el.dataset.key, cur = String(key in S.settings ? S.settings[key] : S.brief[key] ?? "");
    el.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.value === cur)));
  });
  $("optShots").value = S.brief.shots; $("optSeconds").value = S.brief.target_seconds;
  $("optAudience").value = S.brief.audience; $("optTone").value = S.brief.tone;
  $("optLanguage").value = S.brief.language;
  document.querySelector(".voice-trigger").classList.toggle("hidden", drama);      // characters have their own voices
  $("narrationSwitch").classList.toggle("hidden", drama); $("narratorField").classList.toggle("hidden", drama);
  $("optNarration").checked = S.settings.narration;
  $("narrationOpts").classList.toggle("hidden", !drama && !S.settings.narration);
  $("noNarrationHint").classList.toggle("hidden", drama || S.settings.narration);
  $("optSounds").checked = S.settings.sounds;
  $("optMusic").value = S.settings.music; $("btnMusic").classList.toggle("hidden", !S.music.some((m) => m.id === S.settings.music));
  document.querySelector(`.panel[data-panel="${automatic ? "output" : "sound"}"]`).append($("mixGroup"));
  renderVoices();
  $("optRate").value = S.settings.speech_rate; $("optRateOut").textContent = `${S.settings.speech_rate}%`;
  $("optSubtitles").checked = S.settings.subtitles;
  $("subtitleSizeField").classList.toggle("hidden", !S.settings.subtitles);
  document.querySelectorAll("#quality button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.value === S.settings.quality)));
  $("brandName").value = S.brief.brand.name; $("brandSlogan").value = S.brief.brand.slogan; $("brandCta").value = S.brief.brand.call_to_action;
  renderBrandColors(); renderStyles(); renderChips();
}

function renderCreationMode() {
  const automatic = S.creationMode === "automatic";
  $("view-create").classList.toggle("auto-create", automatic);
  $("creationTitle").textContent = automatic ? "一句话成片" : (templateById(S.brief.template_id)?.name || "分镜编辑");
  $("modeAutomatic").classList.toggle("hidden", automatic);
  $("btnChooseTemplate").textContent = automatic ? "选择模板" : "更换模板";
  $("automaticHint").classList.toggle("hidden", !automatic);
  $("btnAutomatic").classList.toggle("hidden", !automatic);
  $("btnStoryboard").classList.toggle("hidden", automatic);
  if (automatic) document.querySelector('.tabs [data-tab="output"]').click();
}

function setCreationMode(mode, persist = true) {
  S.creationMode = mode;
  renderCreationMode();
  $("briefHint").textContent = mode === "automatic"
    ? "准备好，就开始创作"
    : "先生成并编辑分镜，再开始渲染；也可以直接使用模板";
  if (mode === "manual") document.querySelector('.tabs [data-tab="visual"]').click();
  if (persist) saveDraft();
}

function newCreation() {
  if (S.submitting) return;
  if (S.creationMode === "manual") saveDraft();
  stopPolling();
  S.brief = structuredClone(DEFAULT_BRIEF); S.settings = { ...DEFAULT_SETTINGS };
  S.storyboard = null; S.job = null; S.fromTemplate = null; $("idea").value = "";
  S.creationMode = "automatic";
  $("player").pause(); $("player").removeAttribute("src");
  $("shots").replaceChildren();
  setSettingsOpen(false);
  syncControls(); setCreationMode("automatic", false); renderBoard();
}

function showEditor() {
  if (location.hash !== "#/create") history.pushState(null, "", "#/create");
  route({ keepEditor: true });
}

function setSettingsOpen(open) {
  $("view-create").classList.toggle("settings-open", open);
  $("btnOutput").setAttribute("aria-expanded", String(open));
}

function resumeTemplateDraft() {
  const draft = JSON.parse(localStorage.getItem(TEMPLATE_DRAFT_KEY) || "null");
  if (!draft || S.submitting) return;
  saveDraft();
  stopPolling(); S.job = null;
  restoreDraft(draft);
  setCreationMode("manual", false); syncControls(); renderBoard();
  showEditor();
  if (draft.jobId) startPolling(draft.jobId); else saveDraft();
}

const LANGUAGE_NAMES = { "zh-CN": "普通话", "yue-CN": "粤语", "en-US": "英语（美式）", "en-GB": "英语（英式）", "ja-JP": "日语",
  "ko-KR": "韩语", "fr-FR": "法语", "de-DE": "德语", "es-ES": "西班牙语", "pt-BR": "葡萄牙语" };
const voiceById = (id) => S.voices.find((v) => v.id === id);
function renderVoices() {
  const lang = S.creationMode === "automatic" ? "" : S.brief.language, chosen = voiceById(S.settings.voice);
  if (S.settings.voice !== "auto" && (!chosen || (lang && chosen.language !== lang))) S.settings.voice = "auto";
  const name = voiceById(S.settings.voice)?.name || (S.creationMode === "automatic" ? "自动配音" : "自动匹配语言");
  document.querySelectorAll("[data-voice-name]").forEach((el) => el.textContent = el.closest(".voice-trigger") ? name.replace(/（.*/, "") : name);
}

// ---------------------------------------------------------------- Voice picker
const preview = new Audio();
let previewing = null;     // id of the voice or music being played
let casting = null;        // the character whose voice is being chosen; null for the narrator
const chosenVoice = () => casting ? casting.voice : S.settings.voice;
const sampleOf = (id) => (voiceById(id) || S.music.find((m) => m.id === id)).sample;
function playPreview(id) {
  previewing = id && id !== previewing ? id : null;
  preview.pause();
  if (previewing) {
    preview.src = sampleOf(id);
    preview.play().catch(() => { previewing = null; renderPreview(); toast("试听加载失败，请稍后再试", "err"); });
  }
  renderPreview();
}
function renderPreview() {
  if ($("voiceDialog").open) renderVoiceList();
  const playing = !!previewing && previewing === S.settings.music;
  $("btnMusic").setAttribute("aria-pressed", String(playing)); $("btnMusic").textContent = playing ? "■ 停止" : "▶ 试听";
}
preview.onended = () => { previewing = null; renderPreview(); };
function renderVoiceList() {
  const lang = $("voiceLanguage").value;
  const row = (id, name, note, sample) => `<div class="voice-row"><label><input type="radio" name="voice" value="${esc(id)}" ${chosenVoice() === id ? "checked" : ""}>
      <span><b>${esc(name)}</b>${note ? `<small>${esc(note)}</small>` : ""}</span></label>
    ${sample ? `<button type="button" class="btn secondary small" data-preview="${esc(id)}" aria-pressed="${previewing === id}" aria-label="${previewing === id ? "停止" : "试听"}${esc(name)}">${previewing === id ? "■ 停止" : "▶ 试听"}</button>` : ""}</div>`;
  const voices = S.voices.filter((v) => v.language === lang);
  if (casting) voices.sort((a, b) => !!b.role - !!a.role);      // voices made for characters first
  $("voiceList").innerHTML = (casting ? "" : row("auto", "自动", "根据内容和语言挑选合适的声音")) + voices.map((v, i, list) =>
    (v.group !== list[i - 1]?.group ? `<h4>${esc(v.group || "标准语音（Amazon Polly）")}</h4>` : "") + row(v.id, v.name, v.description || "", v.sample)).join("");
}
function openVoicePicker(character = null) {
  casting = character;
  $("voiceDialogTitle").textContent = character ? `${character.name || "角色"}的声音` : "选择配音";
  const fixed = character ? S.storyboard.language : S.creationMode === "automatic" ? "" : S.brief.language;
  const languages = [...new Set(S.voices.map((v) => v.language))].filter((l) => !fixed || l === fixed);
  $("voiceLanguage").innerHTML = languages.map((l) => `<option value="${l}">${LANGUAGE_NAMES[l] || l}</option>`).join("");
  $("voiceLanguage").value = voiceById(chosenVoice())?.language || languages[0];
  $("voiceDialog").showModal(); renderVoiceList();
}

function renderBrandColors() {
  const box = $("brandColors");
  box.querySelectorAll(".color").forEach((n) => n.remove());
  S.brief.brand.colors.forEach((c, i) => {
    const wrap = document.createElement("span"); wrap.className = "color";
    wrap.innerHTML = `<input type="color" value="${c}" aria-label="品牌色 ${i + 1}" title="右键删除">`;
    const input = wrap.firstChild;
    input.oninput = () => { S.brief.brand.colors[i] = input.value; saveDraft(); };
    input.oncontextmenu = (e) => { e.preventDefault(); S.brief.brand.colors.splice(i, 1); renderBrandColors(); saveDraft(); };
    box.insertBefore(wrap, $("btnAddColor"));
  });
  $("btnAddColor").classList.toggle("hidden", S.brief.brand.colors.length >= 5);
}

function renderStyles() {
  const tile = (s) => `<button type="button" class="style-tile" data-style="${s ? s.id : ""}" aria-pressed="${String((S.brief.style_id || "") === (s ? s.id : ""))}">
      <div class="sw">${(s ? s.swatch.slice(0, 4) : ["#F6F7F9", "#DCE0E6", "#C5CBD4", "#9AA3B2"]).map((c) => `<i style="background:${c}"></i>`).join("")}</div>
      <span>${s ? esc(s.name) : "自动"}</span></button>`;
  $("styles").innerHTML = tile(null) + S.styles.filter((s) => S.settings.kind !== "drama" || s.renderer !== "blender").map(tile).join("");
}

function renderChips() {
  const t = templateById(S.brief.template_id), s = styleById(S.brief.style_id);
  $("briefChips").innerHTML =
    (t ? `<span class="chip" data-chip="template">${templateIcon(t.id, 16)}${esc(t.name)}<span class="x" data-clear="template" title="移除模板">✕</span></span>`
       : `<span class="chip" data-chip="template">选择模板</span>`) +
    (s ? `<span class="chip" data-chip="style"><span class="dots">${s.swatch.slice(1, 4).map((c) => `<i style="background:${c}"></i>`).join("")}</span>${esc(s.name)}<span class="x" data-clear="style" title="移除风格">✕</span></span>`
       : `<span class="chip" data-chip="style">风格：自动</span>`);
}

// Loads the whole template: brief, options, sample brand and a complete storyboard ready to edit.
function applyTemplate(t) {
  if (S.storyboard && S.fromTemplate !== t.id && !confirm(`载入「${t.name}」会替换当前的创意和分镜，继续？`)) return;
  if (S.submitting) return;
  saveDraft();
  Object.assign(S.brief, { template_id: t.id, style_id: t.style_id, aspect_ratio: t.aspect_ratio, shots: String(t.shots),
                           pacing: t.pacing, tone: t.tone, audience: t.audience || "", target_seconds: "",
                           brand: { ...t.brand, colors: [...(t.brand.colors || [])] } });
  S.settings.narration = true; S.brief.narration = true; S.settings.kind = t.kind || "narrated";
  $("idea").value = t.example;
  stopPolling(); S.job = null;
  S.storyboard = t.storyboard ? structuredClone(t.storyboard) : null;
  S.fromTemplate = t.storyboard ? t.id : null;
  S.creationMode = "manual";
  setCreationMode("manual");
  syncControls(); renderBoard(); saveDraft();
  showEditor();
  toast(t.storyboard ? `已载入「${t.name}」：替换文字、数据和品牌后即可渲染` : `已应用模板「${t.name}」，修改创意后生成分镜`);
}

// ---------------------------------------------------------------- Storyboard
function briefPayload() {
  const b = S.brief, voice = S.voices.find((v) => v.id === S.settings.voice);
  return {
    idea: $("idea").value.trim(), template_id: b.template_id, style_id: b.style_id,
    aspect_ratio: b.aspect_ratio || null, shots: Number(b.shots) || null, target_seconds: Number(b.target_seconds) || null,
    language: b.language || voice?.language || null, audience: b.audience, tone: b.tone, pacing: b.pacing || null,
    model: S.settings.model, narration: S.settings.narration, brand: b.brand, kind: S.settings.kind === "drama" ? "drama" : "narrated",
  };
}

async function generateStoryboard() {
  if (S.submitting || running()) return;
  const payload = briefPayload();
  if (payload.idea.length < 2) { $("idea").focus(); return toast("先写下你的创意", "err"); }
  S.submitting = true; renderJobState();
  $("briefHint").innerHTML = `<span class="spinner"></span>　${esc(modelName(S.settings.model))} 正在写分镜和设计规范，通常需要 15–40 秒`;
  try {
    S.storyboard = await api("/api/storyboard", { body: payload });
    stopPolling(); S.job = null; S.fromTemplate = null;
    renderBoard(); saveDraft();
    $("briefHint").textContent = "分镜已生成。修改任意镜头后即可开始渲染";
  } catch (e) {
    $("briefHint").textContent = "右侧可设置风格、旁白、品牌和输出规格";
    toast(e.message, "err");
  }
  S.submitting = false; renderJobState();
}

function musicName(sb) {
  const id = S.settings.music === "auto" ? sb.music : S.settings.music;
  return S.music.some((m) => m.id === id) ? `配乐：${S.music.find((m) => m.id === id).name}` : "";
}

function renderBoard() {
  const sb = S.storyboard;
  const hasShots = !!sb?.shots.length;
  $("createIntro").classList.toggle("hidden", hasShots || !!S.job || S.creationMode !== "automatic");
  $("board").classList.toggle("hidden", !hasShots);
  $("boardEmpty").classList.toggle("hidden", hasShots || S.job?.mode === "automatic");
  renderJobState();
  if (!hasShots) return;
  $("boardTitle").textContent = sb.title;
  $("storylineBox").classList.toggle("hidden", !sb.storyline);
  $("storyline").textContent = sb.storyline || "";
  const voice = S.voices.find((v) => v.id === S.settings.voice);
  $("creativeChoices").textContent = [
    styleById(sb.style_id)?.name, sb.aspect_ratio,
    isDrama(sb) ? `短剧 · ${sb.characters.length} 个角色` : S.settings.narration ? `${voice?.name || "自动配音"} · 语速 ${S.settings.speech_rate}%` : "无旁白，画面文字叙述",
    S.settings.subtitles && (S.settings.narration || isDrama(sb)) ? "配有字幕" : "",
    musicName(sb),
  ].filter(Boolean).join(" · ");
  const t = templateById(S.fromTemplate);
  $("templateNotice").classList.toggle("hidden", !t);
  if (t) $("templateNoticeText").innerHTML = `${templateIcon(t.id, 18)}<span>这是「${esc(t.name)}」模板的完整示例。示例品牌、业务数据和活动信息仅作演示，请替换成你的实际信息；也可以只改上方创意，让模型按模板结构重写全部镜头。</span>`;
  $("design").value = sb.design;
  renderCast(); renderShots(); renderRibbon(); renderJobState();
}

const shotText = (s) => s.narration || (s.lines || []).map((l) => l.text).join(" ") || s.scene;
function renderRibbon() {
  const sb = S.storyboard; if (!sb?.shots.length) return;
  const durs = sb.shots.map(shotSeconds), total = durs.reduce((a, b) => a + b, 0);
  const step = [2, 5, 10, 15, 30, 60].find((s) => total / s <= 8) || 60;
  const ticks = []; for (let t = 0; t <= total; t += step) ticks.push(t);
  $("ruler").innerHTML = ticks.map((t) => `<span style="left:${(t / total) * 100}%">${tc(t)}</span>`).join("");
  const shotStates = S.job?.shots || [];
  $("track").innerHTML = sb.shots.map((s, i) => {
    const st = shotStates[i]?.status;
    return `<button type="button" class="clip" style="flex:${durs[i]}" data-i="${i}" ${st ? `data-state="${esc(st)}"` : ""}
      title="${esc(shotText(s))}"><span class="fill" style="${st && st !== "done" && st !== "failed" ? `transform:scaleX(${stateProgress(st)})` : ""}"></span>
      <b>${i + 1}</b><span class="t">${esc(shotText(s))}</span>${st ? `<span class="state">${esc(stateLabel(st))}</span>` : ""}</button>`;
  }).join("");
  $("boardMeta").textContent = `${sb.shots.length} 个镜头，约 ${Math.round(total)} 秒，${sb.aspect_ratio}`;
  const q = { standard: "标准", fine: "精细", ultra: "极致" }[S.settings.quality];
  $("summary").textContent = `${S.settings.resolution}，${S.settings.fps} fps，${q}精度${S.settings.narration || isDrama(sb) ? "" : "，无旁白"}${isRealistic(S.storyboard) ? "，真实 3D 渲染约需 30–60 分钟" : ""}`;
  let start = 0;
  document.querySelectorAll(".shot").forEach((el, i) => {
    el.querySelector(".tc").textContent = `${tc(start)} 起，${durs[i].toFixed(1)} 秒`;
    start += durs[i];
  });
}

const options = (list, value) => list.map(([id, name]) => `<option value="${esc(id)}" ${id === value ? "selected" : ""}>${esc(name)}</option>`).join("");

// The people of a short drama: name, looks and voice
function renderCast() {
  const sb = S.storyboard, drama = isDrama(sb);
  $("castBox").classList.toggle("hidden", !drama);
  if (!drama) return;
  $("castList").innerHTML = sb.characters.map((c, i) => `
    <article class="character" data-c="${i}">
      <div class="character-head">
        <input class="input" data-ck="name" value="${esc(c.name)}" maxlength="20" aria-label="角色 ${i + 1} 的名字">
        <button class="input voice-choice" type="button" data-cast-voice="${i}" aria-haspopup="dialog"><span>${esc(voiceById(c.voice)?.name || "自动选择")}</span><span>试听与更换</span></button>
        <button class="del" type="button" data-cast-del="${i}" title="删除角色" aria-label="删除角色 ${esc(c.name)}">✕</button>
      </div>
      <textarea class="input" data-ck="look" rows="3" placeholder="年龄、体型、脸型、发型、服装和颜色" aria-label="${esc(c.name)}的外形">${esc(c.look)}</textarea>
    </article>`).join("");
  $("btnAddCharacter").classList.toggle("hidden", sb.characters.length >= 5);
}

function lineRow(line, k, characters) {
  return `<div class="line" data-l="${k}">
    <select class="input" data-lk="speaker" aria-label="说话的角色">${options(characters.map((c) => [c.id, c.name]), line.speaker)}</select>
    <select class="input" data-lk="emotion" aria-label="情绪">${options(S.emotions.map((e) => [e.id, e.name]), line.emotion)}</select>
    <input class="input" data-lk="text" value="${esc(line.text)}" maxlength="120" aria-label="台词" placeholder="台词">
    <button class="del" type="button" data-line-del="${k}" title="删除台词" aria-label="删除台词">✕</button></div>`;
}

function renderShots() {
  const sb = S.storyboard, drama = isDrama(sb);
  const seconds = (s, i, min) => `<div class="field"><label for="sec${i}">镜头时长（秒）</label><input class="input num" type="number" min="${min}" max="15" step="0.5" id="sec${i}" data-k="seconds" value="${s.seconds ?? 5}"></div>`;
  const ambience = (s, i) => `<div class="field"><label for="amb${i}">环境声</label><select class="input" id="amb${i}" data-k="ambience">${options([["", "无"], ...S.ambience.map((a) => [a.id, a.name])], s.ambience || "")}</select></div>`;
  $("shots").innerHTML = sb.shots.map((s, i) => `
    <article class="shot" data-i="${i}">
      <div class="slate"><span class="no">${String(i + 1).padStart(2, "0")}</span><span class="tc num"></span></div>
      <div class="field"><label for="scene${i}">画面与动效</label>
        <textarea class="input" id="scene${i}" data-k="scene">${esc(s.scene)}</textarea></div>
      ${drama
        ? `<div class="field"><span class="label">台词</span><div class="lines">${(s.lines || []).map((l, k) => lineRow(l, k, sb.characters)).join("")}</div>
            <button class="btn secondary small" type="button" data-line-add="${i}">添加台词</button></div>`
        : S.settings.narration
        ? `<div class="field"><label for="narr${i}">旁白与字幕</label><textarea class="input" id="narr${i}" data-k="narration">${esc(s.narration)}</textarea></div>`
        : seconds(s, i, 3)}
      <button class="del" type="button" data-del="${i}" title="删除镜头" aria-label="删除镜头 ${i + 1}">✕</button>
      <div class="shot-foot">${drama ? seconds(s, i, 2) : ""}${ambience(s, i)}</div>
    </article>`).join("");
  renderJobState();
}

function focusShot(i) {
  document.querySelectorAll(".shot, .clip").forEach((n) => n.classList.toggle("active", Number(n.dataset.i) === i));
  document.querySelector(`.shot[data-i="${i}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
}

// ---------------------------------------------------------------- Rendering
const running = () => S.job && !["done", "failed"].includes(S.job.status);

async function startAutomatic() {
  if (S.submitting || running()) return;
  const idea = $("idea").value.trim();
  if (idea.length < 2) { $("idea").focus(); return toast("先写下你的视频要求", "err"); }
  S.submitting = true; renderJobState();
  try {
    const { model, kind, look, voice, music, sounds, resolution, fps, quality } = S.settings;
    const job = await api("/api/jobs/automatic", { body: { idea, output: { model, kind, look, voice, music, sounds, resolution, fps, quality, actors: figures.picked("create") } } });
    figures.clear("create"); castChanged();
    stopPolling(); S.job = job; S.storyboard = null; S.fromTemplate = null;
    saveDraft(); renderBoard(); startPolling(job.id);
    toast("已提交自动制作，完成后可在「作品」中播放");
  } catch (e) { toast(e.message, "err"); }
  finally { S.submitting = false; renderJobState(); }
}

async function startRender() {
  if (S.submitting || running() || !S.storyboard?.shots.length) return;
  const sb = S.storyboard;
  sb.design = $("design").value;
  if (isDrama(sb)) {
    if (sb.shots.some((s) => !s.scene.trim())) return toast("每个镜头都需要画面描述", "err");
    if (!sb.shots.some((s) => s.lines.some((l) => l.text.trim()))) return toast("短剧至少需要一句台词", "err");
    if (sb.characters.some((c) => !c.name.trim() || !c.look.trim())) return toast("每个角色都需要名字和外形", "err");
  } else if (sb.shots.some((s) => !s.scene.trim() || (S.settings.narration && !s.narration.trim())))
    return toast(S.settings.narration ? "每个镜头都需要画面描述和旁白" : "每个镜头都需要画面描述", "err");
  S.submitting = true; renderJobState();
  try {
    S.job = await api("/api/jobs", { body: { storyboard: sb, settings: S.settings } });
    saveDraft(); renderJobState(); startPolling(S.job.id);
    toast("已开始渲染。可以离开此页，完成后在「作品」中查看");
  } catch (e) { toast(e.message, "err"); }
  S.submitting = false; renderJobState();
}

function stopPolling() { clearInterval(pollTimer); pollTimer = null; pollGeneration++; }
function startPolling(id) {
  stopPolling();
  const generation = pollGeneration;
  let fetching = false;
  const tick = async () => {
    if (fetching) return;
    fetching = true;
    try {
      const job = await api(`/api/jobs/${id}`);
      if (generation !== pollGeneration) return;
      const was = S.job?.status, previousId = S.job?.id; S.job = job;
      if (job.mode === "automatic" && !S.storyboard?.shots.length && job.storyboard.shots.length) {
        S.storyboard = job.storyboard; S.settings = { ...job.settings };
        syncControls(); renderBoard();
      } else if (previousId !== id) { renderBoard(); }
      else { renderRibbon(); renderJobState(); }
      saveDraft();
      if (!running()) {
        stopPolling();
        if (was && was !== job.status) toast(job.status === "done" ? `「${job.storyboard.title}」制作完成` : "制作失败，可以重试", job.status === "done" ? "" : "err");
      }
    } catch (e) {
      if (generation === pollGeneration && (e.message.includes("not found") || e.message.includes("Job"))) stopPolling();
    } finally { fetching = false; }
  };
  tick(); pollTimer = setInterval(tick, 5000);
}

function jobFailure(job) {
  const reasons = new Map();
  job.shots.forEach((shot, i) => {
    if (shot.status !== "failed" || !shot.error) return;
    const reason = shot.error.includes("Runtime initialization time exceeded")
      ? "AgentCore 等待模型首次响应超时，请重试" : shot.error;
    if (!reasons.has(reason)) reasons.set(reason, []);
    reasons.get(reason).push(i + 1);
  });
  if (!reasons.size) return job.error || "请重试";
  return Array.from(reasons, ([reason, shots]) => `镜头 ${shots.join("、")}：${reason}`).join("；");
}

function renderJobState() {
  const job = S.job, line = $("statusLine");
  $("btnRender").disabled = S.submitting;
  for (const id of ["btnAutomatic", "btnStoryboard", "btnRewrite", "optModel", "optLook", "optKind"]) $(id).disabled = S.submitting || !!running();
  document.querySelector(".voice-trigger").disabled = S.submitting || !!running();
  $("btnAddShot").disabled = !!running() || (S.storyboard?.shots.length || 0) >= 12;
  document.querySelectorAll("#shots input, #shots select, #shots textarea, #shots button, #castBox input, #castBox textarea, #castBox button, #design").forEach((el) => el.disabled = !!running());
  $("automaticProgress").classList.toggle("hidden", job?.mode !== "automatic");
  if (job?.mode === "automatic") {
    const planned = !!job.storyboard.shots.length;
    const stage = job.status === "done" ? 4 : job.status === "composing" ? 3
      : !planned ? 0 : job.shots.some((s) => !["pending", "voice", "designing characters"].includes(s.status)) ? 2 : 1;
    $("automaticTitle").textContent = job.storyboard.title;
    $("automaticStatus").textContent = stateLabel(job.status);
    $("productionSteps").innerHTML = (isDrama(job.storyboard) || job.settings.kind === "drama"
      ? ["故事 · 剧本 · 风格", "角色设计 · 配音", "表演动画 · 审片", "配乐 · 音效 · 合成"]
      : ["故事线 · 分镜 · 风格", job.settings.narration ? "旁白配音" : "画面文案", "动画制作 · 审片", "配乐 · 合成成片"]).map((text, i) =>
      `<li class="${i < stage ? "complete" : i === stage ? "current" : ""}">${i + 1}. ${text}</li>`).join("");
    $("automaticDetail").textContent = job.status === "failed" ? `制作失败：${jobFailure(job)}`
      : job.status === "done" ? "视频已完成，可播放或下载，也可以在作品库中找到。"
      : planned ? `${job.shots.filter((s) => s.status === "done").length}/${job.shots.length} 个镜头完成。方案已保存，正在后台制作。${isRealistic(job.storyboard) ? "真实 3D 逐帧渲染，约需 30–60 分钟。" : ""}`
      : "正在后台安排内容、分镜、风格和配音。可以离开页面，稍后在作品中查看。";
    $("btnPlanRetry").classList.toggle("hidden", job.status !== "failed" || planned);
  }
  $("btnRender").classList.toggle("hidden", !!running());
  $("btnRender").textContent = job?.status === "done" ? "重新渲染" : "开始渲染";
  $("btnRetry").classList.toggle("hidden", job?.status !== "failed");
  if (job?.status === "failed") {
    const original = modelName(job.settings.model);
    $("btnPlanRetry").textContent = `用 ${original} 重试制作`;
    $("btnRetry").textContent = `用 ${original} 重试失败镜头`;
  }
  line.classList.toggle("hidden", !job);
  $("result").classList.toggle("hidden", job?.status !== "done");
  if (!job) return;
  line.className = `status-line ${job.status === "failed" ? "err" : job.status === "done" ? "ok" : ""}`;
  const doneCount = job.shots.filter((s) => s.status === "done").length;
  line.innerHTML = running()
    ? `<span class="spinner"></span>${esc(stateLabel(job.status))}，${doneCount}/${job.shots.length} 个镜头完成`
    : job.status === "done" ? "渲染完成" : esc(`失败：${jobFailure(job)}`);
  if (job.status === "done" && $("player").getAttribute("src") !== job.video_url) {
    $("player").src = job.video_url; $("download").href = job.video_url;
    $("download").setAttribute("download", `${job.storyboard.title}.mp4`);
    const st = job.settings || {};
    $("resultMeta").textContent = `${job.duration} 秒，${job.storyboard.aspect_ratio}，${st.resolution || "720p"}，${st.fps || 24} fps，${modelName(st.model)}`;
  }
}

// ---------------------------------------------------------------- Templates gallery
function renderGallery() {
  $("btnResumeTemplate").classList.toggle("hidden", !localStorage.getItem(TEMPLATE_DRAFT_KEY));
  const cats = ["全部", ...new Set(S.templates.map((t) => t.category))];
  $("filters").innerHTML = cats.map((c) => `<button type="button" aria-pressed="${String(c === S.filter)}" data-cat="${c}">${c}</button>`).join("");
  const query = S.templateSearch.trim().toLocaleLowerCase();
  const list = S.templates.filter((t) => (S.filter === "全部" || t.category === S.filter) &&
    `${t.name} ${t.category} ${t.description} ${t.example}`.toLocaleLowerCase().includes(query));
  $("gallery").innerHTML = list.length ? list.map((t) => templateCard(t)).join("")
    : '<p class="hint">没有找到匹配的模板，试试其他关键词，或直接在创作页描述要求。</p>';
  $("viewSub").textContent = `${S.templates.length} 个场景模板`;
}
function templateSeconds(t) {
  const shots = t.storyboard?.shots || [];
  return Math.round(shots.reduce((sum, sh) => sum + (isDrama(t.storyboard) ? shotSeconds(sh, true) : Math.max(3, speechSeconds(sh.narration) + 1)), 0));
}
function templateCard(t, posterHeight = 112) {
  const s = styleById(t.style_id), secs = templateSeconds(t);
  const palettes = [["#E6EEE7", "#365846"], ["#ECEAF1", "#57506D"], ["#F2E9DF", "#7A5840"], ["#E4EDF1", "#345C70"]];
  const palette = palettes[S.templates.indexOf(t) % palettes.length];
  return `<button type="button" class="tpl" data-tpl="${t.id}">
    <div class="poster${t.cover ? " photo" : ""}" style="${t.cover ? `background-image:url(${esc(t.cover)});` : ""}--cover-bg:${palette[0]};--cover-ink:${palette[1]}">
      <span class="cover-category">${esc(t.category)}</span><span class="cover-icon">${templateIcon(t.id, 64)}</span>
      <strong>${esc(t.name)}</strong><span class="cover-format">${t.aspect_ratio} <span>↗</span></span></div>
    <div class="body"><div class="tpl-title"><span class="ticon" style="color:${s?.swatch[1] || "var(--ink)"}">${templateIcon(t.id)}</span><b>${esc(t.name)}</b></div>
      <p>${esc(t.description)}</p>
      <span class="meta">${esc(s?.name || "")}，${t.aspect_ratio}，${t.shots} 个镜头${secs ? `，约 ${secs} 秒` : ""}</span></div></button>`;
}
// ---------------------------------------------------------------- Library
async function renderLibrary() {
  $("works").innerHTML = `<p class="hint">正在加载作品…</p>`;
  try {
    const jobs = await api("/api/jobs");
    if (!jobs.length) {
      $("works").innerHTML = `<div class="empty" style="grid-column:1/-1"><h2>还没有作品</h2><p>在「创作」中描述要求，自动制作视频，或先编辑分镜再渲染。</p>
        <a class="btn" href="#/create">去创作</a></div>`;
      return;
    }
    S.library = jobs;
    $("works").innerHTML = jobs.map((j) => {
      const pill = j.status === "done" ? `<span class="pill ok">${j.duration} 秒</span>`
        : j.status === "failed" ? `<span class="pill err">失败</span>` : `<span class="pill run">${esc(stateLabel(j.status))}</span>`;
      return `<button type="button" class="work" data-job="${j.id}">
        <div class="thumb">${j.thumbnail_url ? `<img src="${j.thumbnail_url}" alt="" loading="lazy">` : esc(stateLabel(j.status))}</div>
        <div class="body"><b>${esc(j.storyboard.title)}</b>
          <span class="meta"><span class="num">${new Date(j.created_at * 1000).toLocaleString("zh-CN", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit" })}</span>${pill}</span></div></button>`;
    }).join("");
  } catch (e) { $("works").innerHTML = ""; toast(e.message, "err"); }
}

function openWork(job) {
  const d = $("workDialog");
  $("dlgTitle").textContent = job.storyboard.title;
  const done = job.status === "done";
  $("dlgPlayer").classList.toggle("hidden", !done);
  $("dlgDownload").classList.toggle("hidden", !done);
  $("dlgStatus").classList.toggle("hidden", done);
  $("dlgDelete").classList.toggle("hidden", !["done", "failed"].includes(job.status));
  if (done) {
    $("dlgPlayer").src = job.video_url; $("dlgDownload").href = job.video_url;
    $("dlgDownload").setAttribute("download", `${job.storyboard.title}.mp4`);
  } else {
    $("dlgPlayer").removeAttribute("src");
    $("dlgStatus").textContent = job.status === "failed" ? `制作失败：${jobFailure(job)}` : `${stateLabel(job.status)}，完成后可在这里播放。`;
  }
  const st = job.settings || {};
  $("dlgMeta").textContent = `${job.storyboard.shots.length} 个镜头，${job.storyboard.aspect_ratio}，${st.resolution || "720p"}，${modelName(st.model)}`;
  $("dlgOpen").onclick = () => {
    d.close();
    stopPolling();
    S.storyboard = structuredClone(job.storyboard); S.job = job;
    S.fromTemplate = null; S.creationMode = job.mode === "automatic" ? "automatic" : "manual";
    if (job.requirements) $("idea").value = job.requirements;
    if (job.settings) Object.assign(S.settings, job.settings);
    syncControls(); renderBoard(); saveDraft();
    showEditor();
    if (running()) startPolling(job.id);
  };
  $("dlgDelete").onclick = async () => {
    if (!confirm(`删除「${job.storyboard.title}」？视频文件会一并删除，无法恢复。`)) return;
    try {
      await api(`/api/jobs/${job.id}`, { method: "DELETE" });
      // the per-user index is eventually consistent, so drop the card locally instead of re-querying
      d.close(); toast("作品已删除");
      S.library = S.library.filter((j) => j.id !== job.id);
      document.querySelector(`.work[data-job="${job.id}"]`)?.remove();
      if (!S.library.length) renderLibrary();
      if (S.job?.id === job.id) { S.job = null; renderJobState(); saveDraft(); }
    } catch (e) { toast(e.message, "err"); }
  };
  d.showModal();
}

// ---------------------------------------------------------------- Routing
const figures = createFigureStudio({ api, esc, toast, voices: () => S.voices });
const models = createModelStudio({ esc, toast, token: accessToken });
const skills = createSkillLibrary({ esc });
const drama = createDramaStudio({ api, esc, toast, voices: () => S.voices, figures });
const VIEWS = { create: ["创作", "工作空间 / 新建视频"], templates: ["模板", "探索灵感"], library: ["作品", "你的创作收藏"], drama: ["短剧", "短剧工作台"], figures: ["模型库", "建一次，到处用"], models: ["模型库", "建一次，到处用"], skills: ["经验库", "做过的，都记下来"] };
let currentView = null;
function route({ keepEditor = false } = {}) {
  const view = (location.hash.match(/^#\/(\w+)/) || [])[1] || "create";
  const name = VIEWS[view] ? view : "create";
  if (name === "create" && !keepEditor && currentView !== "create") newCreation();
  currentView = name;
  Object.keys(VIEWS).forEach((v) => $(`view-${v}`).classList.toggle("hidden", v !== name));
  document.querySelectorAll(".rail a").forEach((a) => {
    if (a.dataset.view === (name === "figures" ? "models" : name)) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  $("viewTitle").textContent = VIEWS[name][0]; $("viewSub").textContent = VIEWS[name][1];
  if (name === "drama") drama.open((location.hash.match(/^#\/drama\/([\w-]+)/) || [])[1]); else drama.close();
  if (name === "figures") figures.open((location.hash.match(/^#\/figures\/([\w-]+)/) || [])[1]); else figures.close();
  if (name === "models") models.open((location.hash.match(/^#\/models\/([\w-]+)/) || [])[1]); else models.close();
  if (name === "skills") skills.open((location.hash.match(/^#\/skills\/([\w-]+)/) || [])[1]);
  document.querySelectorAll("[data-tab-view]").forEach((a) => a.setAttribute("aria-selected", String(a.dataset.tabView === name)));
  if (name === "create") figures.show("create", castChanged);
  if (name === "library") renderLibrary();
  if (name === "templates") renderGallery();
}

// ---------------------------------------------------------------- Events
// The style of 3D characters decides how a video is made, so the choice between 2D and 3D disappears
function castChanged() {
  $("lookField").classList.toggle("cast", figures.picked("create").length > 0);
}
function bindEvents() {
  figures.bind(); figures.attach("create", castChanged); models.bind(); skills.bind();
  drama.bind();
  $("btnLogin").onclick = login;
  $("btnLogout").onclick = logout;
  $("avatar").onclick = () => { if (confirm("退出登录？")) logout(); };
  $("btnStoryboard").onclick = generateStoryboard;
  $("btnAutomatic").onclick = startAutomatic;
  $("modeAutomatic").onclick = newCreation;
  document.querySelector('.rail [data-view="create"]').onclick = (event) => {
    event.preventDefault();
    newCreation(); showEditor();
    document.querySelector(".workspace").scrollTop = 0;
  };
  $("btnOutput").onclick = () => setSettingsOpen($("btnOutput").getAttribute("aria-expanded") !== "true");
  $("btnCloseSettings").onclick = () => { setSettingsOpen(false); $("btnOutput").focus(); };
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && $("view-create").classList.contains("settings-open")) {
      setSettingsOpen(false); $("btnOutput").focus();
    }
  });
  $("btnResumeTemplate").onclick = resumeTemplateDraft;
  $("idea").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
      e.preventDefault(); S.creationMode === "automatic" ? startAutomatic() : generateStoryboard();
    }
  });
  $("idea").addEventListener("input", saveDraft);
  $("btnRender").onclick = startRender;
  $("btnRetry").onclick = $("btnPlanRetry").onclick = async () => {
    try {
      S.job = await api(`/api/jobs/${S.job.id}/retry`, { body: {} });
      S.settings.model = S.job.settings.model;
      syncControls(); renderJobState(); startPolling(S.job.id);
    }
    catch (e) { toast(e.message, "err"); }
  };

  document.querySelectorAll(".tabs button").forEach((tab) => tab.onclick = () => {
    document.querySelectorAll(".tabs button").forEach((t) => t.setAttribute("aria-selected", String(t === tab)));
    document.querySelectorAll(".panel").forEach((p) => p.classList.toggle("hidden", p.dataset.panel !== tab.dataset.tab));
  });
  const bindValue = (id, set) => $(id).addEventListener("input", (e) => { set(e.target.value); saveDraft(); });
  bindValue("optShots", (v) => S.brief.shots = v);
  bindValue("optSeconds", (v) => S.brief.target_seconds = v);
  bindValue("optAudience", (v) => S.brief.audience = v);
  bindValue("optTone", (v) => S.brief.tone = v);
  bindValue("brandName", (v) => S.brief.brand.name = v);
  bindValue("brandSlogan", (v) => S.brief.brand.slogan = v);
  bindValue("brandCta", (v) => S.brief.brand.call_to_action = v);
  $("optLanguage").onchange = (e) => { S.brief.language = e.target.value; renderVoices(); saveDraft(); };
  $("optKind").onchange = (e) => { S.settings.kind = e.target.value; syncControls(); saveDraft(); };
  $("optMusic").onchange = (e) => { S.settings.music = e.target.value; playPreview(null); syncControls(); saveDraft(); };
  $("btnMusic").onclick = () => playPreview(S.settings.music);
  $("optSounds").onchange = (e) => { S.settings.sounds = e.target.checked; saveDraft(); };
  $("optLook").onchange = (e) => { S.settings.look = e.target.value; renderAutomaticHint(); saveDraft(); };
  $("optModel").onchange = (e) => { S.settings.model = e.target.value; saveDraft(); };
  document.querySelectorAll("[data-voice-open]").forEach((b) => b.onclick = () => openVoicePicker());
  $("voiceLanguage").onchange = renderVoiceList;
  $("voiceList").onclick = (e) => { const b = e.target.closest("[data-preview]"); if (b) playPreview(b.dataset.preview); };
  $("voiceList").onchange = (e) => {
    if (casting) { casting.voice = e.target.value; casting.voice_fixed = true; casting.gender = voiceById(casting.voice).gender; renderCast(); return saveDraft(); }
    S.settings.voice = e.target.value; renderVoices(); saveDraft();
  };
  $("voiceClose").onclick = () => $("voiceDialog").close();
  $("voiceDialog").onclose = () => playPreview(null);
  $("optRate").oninput = (e) => { S.settings.speech_rate = Number(e.target.value); $("optRateOut").textContent = `${e.target.value}%`; renderRibbon(); saveDraft(); };
  $("optNarration").onchange = (e) => {
    S.settings.narration = e.target.checked; S.brief.narration = e.target.checked;
    syncControls(); if (S.storyboard) { renderShots(); renderRibbon(); } saveDraft();
  };
  $("optSubtitles").onchange = (e) => { S.settings.subtitles = e.target.checked; syncControls(); saveDraft(); };
  $("quality").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; S.settings.quality = b.dataset.value; syncControls(); renderRibbon(); saveDraft(); };
  $("btnAddColor").onclick = () => { S.brief.brand.colors.push("#D6336C"); renderBrandColors(); saveDraft(); };
  $("styles").onclick = (e) => { const b = e.target.closest(".style-tile"); if (!b) return; S.brief.style_id = b.dataset.style || null; syncControls(); saveDraft(); };
  $("briefChips").onclick = (e) => {
    const clear = e.target.dataset.clear;
    if (clear === "template") { S.brief.template_id = null; syncControls(); saveDraft(); return; }
    if (clear === "style") { S.brief.style_id = null; syncControls(); saveDraft(); return; }
    const chip = e.target.closest(".chip")?.dataset.chip;
    if (chip === "template") location.hash = "#/templates";
    if (chip === "style") document.querySelector('.tabs [data-tab="visual"]').click();
  };
  const pickTemplate = (e) => { const b = e.target.closest("[data-tpl]"); if (b) applyTemplate(templateById(b.dataset.tpl)); };
  $("gallery").onclick = pickTemplate;
  $("filters").onclick = (e) => { const b = e.target.closest("button"); if (!b) return; S.filter = b.dataset.cat; renderGallery(); };
  $("templateSearch").oninput = (e) => { S.templateSearch = e.target.value; renderGallery(); };
  $("works").onclick = (e) => { const b = e.target.closest("[data-job]"); if (b) openWork(S.library.find((j) => j.id === b.dataset.job)); };
  $("dlgClose").onclick = () => $("workDialog").close();
  $("btnApp").onclick = () => $("appDialog").showModal();
  $("appClose").onclick = () => $("appDialog").close();
  $("workDialog").addEventListener("close", () => $("dlgPlayer").pause());

  // Storyboard edits
  $("shots").addEventListener("input", (e) => {
    const i = Number(e.target.closest(".shot").dataset.i), { k, lk } = e.target.dataset;
    if (lk) { S.storyboard.shots[i].lines[Number(e.target.closest(".line").dataset.l)][lk] = e.target.value; renderRibbon(); return saveDraft(); }
    if (!k) return;
    S.storyboard.shots[i][k] = k === "seconds" ? Number(e.target.value) : e.target.value;
    renderRibbon(); saveDraft();
  });
  $("shots").addEventListener("focusin", (e) => { const s = e.target.closest(".shot"); if (s) document.querySelectorAll(".clip").forEach((c) => c.classList.toggle("active", c.dataset.i === s.dataset.i)); });
  $("shots").addEventListener("click", (e) => {
    const { del: i, lineAdd, lineDel } = e.target.dataset;
    if (lineAdd !== undefined || lineDel !== undefined) {
      const shot = S.storyboard.shots[Number(e.target.closest(".shot").dataset.i)], last = shot.lines[shot.lines.length - 1];
      if (lineDel !== undefined) shot.lines.splice(Number(lineDel), 1);
      else if (shot.lines.length >= 6) return toast("每个镜头最多 6 句台词", "err");
      else shot.lines.push({ speaker: S.storyboard.characters.find((c) => c.id !== last?.speaker)?.id || S.storyboard.characters[0].id, text: "", emotion: "calm", pause: .3 });
      renderShots(); renderRibbon(); return saveDraft();
    }
    if (i === undefined) return;
    if (S.storyboard.shots.length === 1) return toast("至少保留一个镜头", "err");
    S.storyboard.shots.splice(Number(i), 1); renderShots(); renderRibbon(); saveDraft();
  });
  $("track").addEventListener("click", (e) => { const c = e.target.closest(".clip"); if (c) focusShot(Number(c.dataset.i)); });
  $("btnRewrite").onclick = generateStoryboard;
  $("btnAddShot").onclick = () => {
    if (running() || S.storyboard.shots.length >= 12) return;
    S.storyboard.shots.push({ scene: "", narration: "", seconds: isDrama(S.storyboard) ? 3 : 5, lines: [], ambience: "", music: "" });
    renderShots(); renderRibbon(); focusShot(S.storyboard.shots.length - 1); saveDraft();
  };
  $("castList").addEventListener("input", (e) => {
    const key = e.target.dataset.ck; if (!key) return;
    S.storyboard.characters[Number(e.target.closest(".character").dataset.c)][key] = e.target.value; saveDraft();
  });
  $("castList").addEventListener("change", (e) => { if (e.target.dataset.ck === "name") renderShots(), renderRibbon(); });
  $("castList").addEventListener("click", (e) => {
    const voice = e.target.closest("[data-cast-voice]"), del = e.target.dataset.castDel, people = S.storyboard.characters;
    if (voice) return openVoicePicker(people[Number(voice.dataset.castVoice)]);
    if (del === undefined) return;
    if (people.length === 1) return toast("至少保留一个角色", "err");
    const lines = S.storyboard.shots.flatMap((s) => s.lines).filter((l) => l.speaker === people[del].id).length;
    if (lines && !confirm(`删除「${people[del].name}」以及这个角色的 ${lines} 句台词？`)) return;
    const [gone] = people.splice(Number(del), 1);
    S.storyboard.shots.forEach((s) => { s.lines = s.lines.filter((l) => l.speaker !== gone.id); });
    renderCast(); renderShots(); renderRibbon(); saveDraft();
  });
  $("btnAddCharacter").onclick = () => {
    const people = S.storyboard.characters; let n = people.length + 1;
    while (people.some((c) => c.id === `role${n}`)) n++;
    people.push({ id: `role${n}`, name: `角色${n}`, gender: "female", voice: "", look: "" });
    renderCast(); renderShots(); renderRibbon(); saveDraft();
  };
  $("design").addEventListener("input", (e) => { S.storyboard.design = e.target.value; saveDraft(); });
  window.addEventListener("hashchange", route);
  window.addEventListener("popstate", () => route());
  window.addEventListener("pageshow", (event) => {
    if (event.persisted && currentView === "create") newCreation();
  });
}

// ---------------------------------------------------------------- Boot
// Version of the published Android APK (written by the CodeBuild job); shown next to the QR code
async function loadAppVersion() {
  try {
    const res = await fetch("/media/app/latest.json", { cache: "no-store" });
    if (!res.ok) return;
    const { version } = await res.json();
    document.querySelectorAll(".app-version").forEach((el) => { el.textContent = `，当前版本 ${version}`; });
  } catch { /* the QR code and link still work without the version */ }
}

async function boot() {
  AUTH = await (await fetch("/config.json", { cache: "no-store" })).json();
  if (AUTH.androidEnabled === false) {
    document.querySelector(".app-card").classList.add("hidden");
    $("btnApp").classList.add("hidden");
  } else loadAppVersion();
  // Sites without the tour's media under /media/jobs/kizil-reborn-* hide its links.
  if (AUTH.kizilEnabled === false) document.querySelectorAll('a[href="/kizil.html"]').forEach((a) => a.classList.add("hidden"));
  bindEvents();
  try { await handleRedirect(); } catch (e) { $("authError").textContent = e.message; }
  if (!(await accessToken())) { $("gate").classList.remove("hidden"); return; }

  const claims = jwtClaims(loadTokens().id_token);
  const email = claims.email || claims["cognito:username"];
  $("userEmail").textContent = email; $("avatar").textContent = email.slice(0, 1).toUpperCase();
  $("shell").classList.remove("hidden");

  try {
    const cat = await api("/api/catalog");
    Object.assign(S, { templates: cat.templates, styles: cat.styles, voices: cat.voices, models: cat.models || [], music: cat.music || [], ambience: cat.ambience || [], emotions: cat.emotions || [] });
    $("optMusic").innerHTML = options([["auto", "自动搭配"], ["off", "关闭"], ...S.music.map((m) => [m.id, m.name])], "auto");
    for (const model of S.models) $("optModel").add(new Option(model.name, model.id));
  } catch (e) { toast(e.message, "err"); }
  for (let n = 1; n <= 12; n++) $("optShots").insertAdjacentHTML("beforeend", `<option>${n}</option>`);
  $("navDrama").classList.toggle("hidden", !S.voices.some((v) => v.role));      // needs voices for characters
  // each half of the model library needs its own service: people the GPU renderer, everything else the director
  Promise.all([figures.load().then(() => figures.available()).catch(() => false), models.available()]).then(([people, things]) => {
    $("navModels").classList.toggle("hidden", !people && !things); $("navModels").href = things ? "#/models" : "#/figures"; $("navDirector").classList.toggle("hidden", !things);
    document.querySelectorAll(".library-tabs").forEach((t) => t.classList.toggle("hidden", !people || !things));
  });
  initSegmented();
  archiveLegacyTemplate();
  syncControls(); setCreationMode("automatic", false); renderBoard(); route();
}
boot();
