import {
  chinese,
  t,
  language,
  skillTitle,
  intent,
  stepIcon,
  stepTitle,
  fieldLabel,
  providerLabel,
  kindLabel,
} from "./language.js";

const $ = (selector) => document.querySelector(selector);
const byId = (id) => document.getElementById(id);
const modal = $("#modal");
const layout = $("#studio");
const token = location.hash.slice(1) || sessionStorage.getItem("sky.token") || "";
history.replaceState(null, "", "/");
if (token) sessionStorage.setItem("sky.token", token);

let catalogue,
  project,
  section = "recording",
  inspector = "steps",
  active = 0;
let movieURL,
  frames = [],
  selection = 0,
  catalogueRequest = 0,
  toastTimer,
  currentJob,
  modalAction,
  recordingTimer,
  savedTime = 0;
const speedOptions = [1, 1.5, 2, 0.5];
let speed = 1;
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char],
  );
const icon = (id, cls = "") =>
  `<svg class="i ${cls}" aria-hidden="true"><use href="/icons.svg#${id}"></use></svg>`;
const tool = (name, action, label, cls = "", more = "") =>
  `<button type="button" class="icon ${cls}" data-act="${action}" aria-label="${esc(label)}" title="${esc(label)}" ${more}>${icon(name)}</button>`;
const btn = (action, label, glyph, cls = "") =>
  `<button type="button" class="btn ${cls}" data-act="${action}">${glyph ? icon(glyph) : ""}${esc(label)}</button>`;
const humanTime = (n) => {
  const s = Math.floor(Math.max(0, n || 0) / 1000);
  return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(s % 60).padStart(2, "0");
};
const helper = (glyph, text, cls = "") =>
  `<div class="helper ${cls}">${icon(glyph)}<div>${text}</div></div>`;
const row = (glyph, text, desc = "", end = "") =>
  `<div class="detail-row">${icon(glyph)}<div class="grow"><strong>${esc(text)}</strong>${desc ? `<p>${esc(desc)}</p>` : ""}</div>${end}</div>`;
function notify(text, failed = false) {
  const el = $("#toast");
  el.textContent = text;
  el.className = failed ? "failed" : "";
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), failed ? 5800 : 2800);
}
function problem(e) {
  const message = e?.message || t("Could not finish the request.", "操作未完成。");
  if (modal.open && $("#modal-error")) {
    $("#modal-error").hidden = false;
    $("#modal-error").textContent = message;
  } else notify(message, true);
}
async function request(path, data, binary = false, method = "POST") {
  const init = { headers: { "X-SkySkill-Token": token }, cache: "no-store" };
  if (data !== undefined) {
    init.method = method;
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(data);
  }
  const res = await fetch("/api/" + path, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.error || t("Could not open this item.", "无法打开该项目。"));
  }
  return binary ? res.blob() : res.json();
}
const endpoint = (suffix) => `skills/${project.id}/${suffix}`;
const plan = () => project.workflow;
const practice = () => plan().source.url === "https://fieldnotes.skyskill.test/";
function sidebar(query) {
  const needle = query.trim().toLowerCase();
  // A localized title stays searchable when the display language changes.
  const items = catalogue.items.filter((s) =>
    [s.name, skillTitle(s.name, false), skillTitle(s.name, true), s.intent].some((text) =>
      text?.toLowerCase().includes(needle),
    ),
  );
  $("#items").innerHTML =
    `<div class="nav-title"><span>${t("My skills", "技能库")}</span><span>${items.length}</span></div>` +
    (items
      .map(
        (
          item,
        ) => `<button class="nav-item ${project?.id === item.id ? "selected" : ""}" data-act="open" data-id="${item.id}"
      title="${esc(item.name)}" ${project?.id === item.id ? 'aria-current="page"' : ""}>${icon(item.id === "practice" ? "map" : item.kind === "windows" ? "monitor" : "globe")}<span class="truncate">${esc(skillTitle(item.name))}</span></button>`,
      )
      .join("") || `<p class="blank">${t("No matching skills.", "未找到匹配的技能。")}</p>`);
}
function chrome() {
  const w = plan();
  document.documentElement.lang = chinese ? "zh-CN" : "en";
  document.title = skillTitle(w.name) + " · SkySkill Studio";
  $(".close-nav").innerHTML = icon("x");
  const query = $("#search")?.value ?? "";
  $("#library-tools").innerHTML =
    btn("new", t("New recording", "新建录制"), "plus", "primary") +
    `<div class="search"><label>${icon("search")}<input id="search" type="search" placeholder="${t("Search skills", "搜索技能")}" aria-label="${t("Search skills", "搜索技能")}"></label><kbd>/</kbd></div>`;
  const search = $("#search");
  search.value = query;
  search.addEventListener("input", () => sidebar(search.value));
  sidebar(query);
  $("#aside-actions").innerHTML =
    `<button data-act="guide">${icon("book-open")}${t("Quick guide", "使用指南")}</button>
    <button data-act="storage">${icon("hard-drive")}${t("Local storage", "本地存储")}</button>`;
  $("#toolbar").innerHTML = `<div class="topline">
    <div class="left">${tool("panel-left", "nav", t("Toggle library", "展开或收起技能库"))}
    ${t("Skills", "技能库")}${icon("chevron-right", "crumb")}<span class="current truncate">${esc(w.name)}</span></div>
    <div class="right"><span class="inline local">${icon("shield-check")}${t("Stored locally", "本地保存")}</span>
    <button class="language" data-act="lang" aria-label="${t("切换至中文", "Switch to English")}">${icon("languages")}${t("中文", "English")}</button></div></div>`;
}
function tab(value, current, title, action, glyph, count) {
  return `<button type="button" data-act="${action}" data-id="${value}" class="tab ${current === value ? "on" : ""}" aria-pressed="${current === value}">${glyph ? icon(glyph) : ""}${title}${count === undefined ? "" : `<span class="tab-count">${count}</span>`}</button>`;
}
function workspace() {
  chrome();
  const w = plan();
  $("#workspace").innerHTML = `<div class="heading">
      <div class="grow">
        <div class="name"><h1>${esc(skillTitle(w.name))}</h1>${project.id === "practice" ? `<span class="badge">${t("Example", "示例")}</span>` : ""}
          ${tool("pencil", "rename", t("Edit skill details", "编辑技能信息"))}</div>
        <p class="purpose">${esc(intent(w.intent))}</p>
      </div>
      <div class="actions">${btn("test", t("Test run", "试运行"), "play")}${btn("export", t("Export skill", "导出技能"), "download", "primary")}</div>
    </div>
    <div class="columns">
      <div class="left-column">
        <section class="surface stage" aria-label="${t("Recording and files", "录制与文件")}">
          <div class="tabs" id="stage-tabs"></div><div id="stage-main"></div>
        </section>
        <div class="source-note"><span class="inline">${icon(w.source.kind === "web" ? "globe" : "monitor")}${esc(practice() ? t("Fieldnotes · Offline demo", "Fieldnotes · 离线演示") : w.source.app || new URL(w.source.url).host)}</span>
          ${project.undo ? `<button class="quiet" data-act="undo">${icon("undo-2")}${t("Undo last change", "撤销上次修改")}</button>` : `<span>${project.media.events} ${t("captured events", "个操作事件")} · ${project.media.frames.length} ${t("keyframes", "张关键帧")}</span>`}
        </div>
      </div>
      <div>
        <section class="surface inspector" id="inspector"></section>
        <div class="analysis"><span class="inline">${icon(w.analysis === "rules" ? "sliders-horizontal" : "sparkles")}${esc(providerLabel(w.analysis))}</span>
        ${btn("analyze", t("Analyze", "重新分析"), "sparkles", "tonal compact")}</div>
      </div>
    </div>`;
  drawStage();
  steps();
}
function steps() {
  const w = plan(),
    isSteps = inspector === "steps";
  const blocked = w.steps.some((s) => s.op === "review");
  const approvals = Object.keys(project.approvals).length;
  const verified = w.steps.at(-1).op === "verify";
  let notice = verified
    ? t("Result check included", "已包含结果检查")
    : t("No final result check", "未设置最终结果检查");
  if (approvals) notice = t(`${approvals} steps need approval`, `${approvals} 步需要授权`);
  if (blocked) notice = t("Resolve manual steps before replay", "请先处理需要人工检查的步骤");
  const el = $("#inspector");
  const previous = $(".step-list")?.scrollTop || 0;
  let list = "";
  if (isSteps)
    list = w.steps
      .map((step, i) => {
        const desc =
          step.param ||
          (step.contains
            ? t("Contains ", "包含 ") + step.contains
            : {
                click: t("Click", "点击"),
                press: step.key,
                verify: t("Visible", "可见性检查"),
                review: t("Needs review", "需要审核"),
              }[step.op]);
        return `<div class="step ${active === i ? "active" : ""}" data-step="${i}">
      <button class="step-select" data-act="seek" data-id="${i}" aria-label="${esc(stepTitle(step))} ${humanTime(step.t)}">
        <span class="op ${step.op}">${icon(stepIcon[step.op])}</span>
        <span class="grow"><strong>${esc(stepTitle(step))}</strong><span class="step-desc truncate">${esc(desc)}</span></span>
        <span class="timecode">${humanTime(step.t)}</span>
      </button>
      ${tool("ellipsis", "edit-step", t("Edit step ", "编辑步骤 ") + (i + 1), "edit-step", `data-id="${i}"`)}
    </div>`;
      })
      .join("");
  else
    list =
      w.parameters
        .map(
          (p, i) => `<div class="step">
      <button class="step-select" data-act="parameter" data-id="${i}">
        <span class="op fill">${icon("variable")}</span><span class="grow"><strong>${esc(fieldLabel(p.label))}</strong><span class="step-desc truncate">${esc(p.name)}</span></span>
        <span class="timecode">${kindLabel(p.kind)}</span>${icon("pencil", "edit-step")}
      </button></div>`,
        )
        .join("") ||
      `<p class="blank">${t("This skill has no variable inputs.", "该技能不需要可变输入。")}</p>`;
  el.innerHTML = `<div class="tabs">
    ${tab("steps", inspector, t("Steps", "步骤"), "inspector", null, w.steps.length)}
    ${tab("params", inspector, t("Parameters", "参数"), "inspector", null, w.parameters.length)}
    </div>
    <div class="step-list">${list}</div>
    <div class="notice ${!verified || approvals ? "warn" : ""}">${icon(!verified || approvals ? "circle-alert" : "circle-check")}${notice}</div>`;
  $(".step-list").scrollTop = previous;
}
function activeStep(n) {
  if (n === active) return;
  active = n;
  document
    .querySelectorAll("[data-step]")
    .forEach((el) => el.classList.toggle("active", Number(el.dataset.step) === n));
}
function videoTime() {
  const video = $("#movie");
  if (!video) return;
  const time = video.currentTime * 1000;
  savedTime = video.currentTime;
  const total = video.duration * 1000 || project.media.duration;
  const progress = Math.min(1, time / total) || 0;
  $("#position").textContent = humanTime(time);
  $("#duration").textContent = humanTime(total);
  $("#scrubber").style.left = `calc(${progress * 100}% - ${progress * 2}px)`;
  $("#timeline").value = progress * 1000;
  $("#timeline").setAttribute("aria-valuetext", humanTime(time));
  const group = plan().steps;
  let index = 0;
  for (let i = 1; i < group.length; i++) if (group[i].t <= time + 50) index = i;
  activeStep(index);
}
function setPlay(playing) {
  const play = $("#toggle");
  if (!play) return;
  play.innerHTML = icon(playing ? "pause" : "play");
  play.setAttribute("aria-label", playing ? t("Pause", "暂停") : t("Play recording", "播放录制"));
}
function drawStage() {
  $("#stage-tabs").innerHTML =
    tab("recording", section, t("Recording", "录制"), "section", "video") +
    tab("skill", section, "SKILL.md", "section", "file-text") +
    tab("workflow", section, t("Workflow", "工作流"), "section", "braces");
  const stage = $("#stage-main");
  if (section !== "recording") {
    const text = section === "skill" ? project.markdown : JSON.stringify(plan(), null, 2);
    stage.innerHTML = `<div class="code-head">${section === "skill" ? "SKILL.md" : "workflow.json"}<button class="quiet" data-act="copy">${icon("copy")}${t("Copy", "复制")}</button></div><pre id="source"></pre>`;
    $("#source").textContent = text;
    return;
  }
  if (!project.media.video) {
    stage.innerHTML = `<div class="empty">${icon("list-checks")}<strong>${t("Events-only recording", "仅录制操作事件")}</strong><p>${t("No video was saved. Review the steps or open the workflow.", "本次未保存画面，可查看步骤或工作流。")}</p></div>`;
    return;
  }
  const n = Math.max(1, Math.min(project.media.frames.length, 10));
  stage.innerHTML = `<div class="stage-body">
    <div class="movie"><video id="movie" data-act="play" muted playsinline preload="auto" aria-label="${t("Recorded demonstration", "操作演示")}"></video></div>
    <div class="transport"><button type="button" id="toggle" class="play" data-act="play"></button>
      <span class="time"><span id="position">00:00</span><span class="dim">/ &nbsp;<span id="duration">${humanTime(project.media.duration)}</span></span></span>
      <span class="grow"></span><button class="speed" id="speed" data-act="speed" title="${t("Playback speed", "播放速度")}">${speed}×</button>
      ${tool("maximize", "fullscreen", t("Full screen", "全屏查看"))}
    </div>
    <div class="timeline">${Array.from({ length: n }, (_, i) => (frames[i] ? `<img src="${frames[i]}" alt="">` : '<span class="frame"></span>')).join("")}
      <span id="scrubber" class="scrubber"></span>
      <input id="timeline" type="range" min="0" max="1000" step="1" value="0" aria-label="${t("Seek recording", "拖动时间轴")}">
    </div></div>`;
  const video = $("#movie");
  setPlay(false);
  video.playbackRate = speed;
  video.onplay = () => setPlay(true);
  video.onpause = () => setPlay(false);
  video.onended = () => setPlay(false);
  video.ontimeupdate = videoTime;
  video.onloadedmetadata = () => {
    if (savedTime > 0) video.currentTime = savedTime;
    videoTime();
  };
  video.onfullscreenchange = () => (video.controls = Boolean(document.fullscreenElement));
  $("#timeline").oninput = (e) => {
    if (Number.isFinite(video.duration)) video.currentTime = (e.target.value * video.duration) / 1000;
    videoTime();
  };
  if (movieURL) video.src = movieURL;
}
async function openProject(id) {
  const generation = ++selection;
  const next = await request("skills/" + id);
  if (generation !== selection) return;
  active = 0;
  inspector = "steps";
  section = "recording";
  savedTime = 0;
  if (movieURL) URL.revokeObjectURL(movieURL);
  frames.forEach((url) => URL.revokeObjectURL(url));
  movieURL = null;
  frames = [];
  project = next;
  layout.classList.remove("nav-open");
  workspace();
  if (!project.media.video) return;
  const frameCount = project.media.frames.length;
  const indices = Array.from({ length: Math.min(frameCount, 10) }, (_, i) =>
    Math.round((i * (frameCount - 1)) / Math.max(1, Math.min(frameCount, 10) - 1)),
  );
  const video = request(endpoint("media/video"), undefined, true).then((data) => {
    if (generation !== selection) return;
    movieURL = URL.createObjectURL(data);
    if ($("#movie")) $("#movie").src = movieURL;
  });
  await Promise.all([
    video,
    ...indices.map(async (index, i) => {
      const blob = await request(endpoint("media/" + index), undefined, true);
      if (generation !== selection) return;
      frames[i] = URL.createObjectURL(blob);
      const item = $(".timeline")?.children[i];
      if (item) {
        const image = new Image();
        image.alt = "";
        image.src = frames[i];
        item.replaceWith(image);
      }
    }),
  ]);
}

function field(label, name, value = "", options = {}) {
  const control = options.long
    ? `<textarea rows="3" name="${name}" ${options.attrs || ""}>${esc(value)}</textarea>`
    : `<input type="${options.type || "text"}" name="${name}" value="${esc(value)}" ${options.attrs || ""} placeholder="${esc(options.placeholder)}">`;
  return `<label class="form-row"><span>${esc(label)}</span>${control}${options.hint ? `<small>${esc(options.hint)}</small>` : ""}</label>`;
}
function choice(label, name, choices, selected) {
  return `<label class="form-row"><span>${esc(label)}</span><select name="${name}">${choices.map(([value, text]) => `<option value="${esc(value)}" ${selected === value ? "selected" : ""}>${esc(text)}</option>`).join("")}</select></label>`;
}
function check(label, name, selected = false, detail = "", required = false) {
  return `<label class="check"><input name="${name}" type="checkbox" ${selected ? "checked" : ""} ${required ? "required" : ""}><span>${esc(label)}${detail ? `<small>${esc(detail)}</small>` : ""}</span></label>`;
}
function dialog(title, html, submit, action, options = {}) {
  $("#movie")?.pause();
  modalAction = action;
  modal.dataset.lock = options.lock ? "yes" : "no";
  modal.innerHTML = `<form id="task" autocomplete="off">
    <div class="dialog-heading"><h2 id="dialog-title">${esc(title)}</h2>
    ${options.lock ? "" : tool("x", "close", t("Close", "关闭"))}</div>
    <div class="dialog-body">${html}</div>
    <div id="modal-error" role="alert" class="error" hidden></div>
    <div class="dialog-footer">${options.extra || ""}
      ${options.lock || !action ? "" : btn("close", t("Cancel", "取消"))}
      <button type="submit" class="btn primary" id="submit">${options.glyph ? icon(options.glyph) : ""}${esc(submit || t("Done", "完成"))}</button>
    </div></form>`;
  if (!modal.open) modal.showModal();
  modal.scrollTop = 0;
}
modal.addEventListener("cancel", (e) => {
  if (modal.dataset.lock === "yes" || $("#submit")?.getAttribute("aria-busy") === "true")
    e.preventDefault();
});
modal.addEventListener("submit", async (e) => {
  e.preventDefault();
  const button = $("#submit");
  if (button.disabled) return;
  if (!modalAction) {
    modal.close();
    return;
  }
  const data = new FormData(e.target),
    original = button.innerHTML;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  button.innerHTML = icon("loader-circle", "spin") + t("Working…", "处理中…");
  $("#modal-error").hidden = true;
  try {
    await modalAction(data);
  } catch (e) {
    problem(e);
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.innerHTML = original;
  }
});
function closeModal() {
  if ($("#submit")?.getAttribute("aria-busy") !== "true" && modal.dataset.lock !== "yes") modal.close();
}
async function loadCatalogue() {
  const generation = ++catalogueRequest;
  const latest = await request("library");
  if (generation === catalogueRequest) catalogue = latest;
}
async function refresh(change, message) {
  const owner = project;
  const form = modal.open ? $("#task") : null;
  const stillEditing = () => project === owner && (!modal.open || $("#task") === form);
  let updated;
  try {
    updated = await change;
  } catch (error) {
    if (stillEditing()) throw error;
    return;
  }
  try {
    await loadCatalogue();
  } catch {
    // Keep the confirmed revision so the next edit does not retry a completed change.
    const entry = catalogue.items.find((item) => item.id === updated.id);
    if (entry && owner === project) {
      entry.name = updated.workflow.name;
      entry.intent = updated.workflow.intent;
      entry.steps = updated.workflow.steps.length;
    }
    message = t(
      "Draft saved. Reload Studio to refresh the skill list.",
      "草稿已保存。请重新加载工作台以刷新技能列表。",
    );
  }
  // Navigation or a newly opened form can happen during either request.
  if (!stillEditing()) {
    sidebar($("#search")?.value ?? "");
    return;
  }
  const mark = $("#movie")?.currentTime;
  project = updated;
  if (form) modal.close();
  active = Math.min(active, plan().steps.length - 1);
  workspace();
  if (mark && $("#movie")) $("#movie").currentTime = mark;
  if (message) notify(message);
}
async function edit(fields) {
  await refresh(
    request(endpoint("edit"), { revision: project.revision, ...fields }),
    t("Changes saved locally.", "修改已保存到本地。"),
  );
}
const slugHelp = () =>
  t("Lowercase letters, numbers and single hyphens.", "使用小写英文字母、数字和单个短横线。");
const slugAttrs = 'maxlength="64" pattern="[a-z0-9]+(\\-[a-z0-9]+)*"';
function rename() {
  dialog(
    t("Edit skill details", "编辑技能信息"),
    field(t("Skill name", "技能名称"), "name", plan().name, {
      attrs: slugAttrs + " required",
      hint: slugHelp(),
    }) +
      field(t("When to use it", "用途说明"), "intent", plan().intent, {
        long: true,
        attrs: 'maxlength="240" required',
      }),
    t("Save changes", "保存修改"),
    (data) => edit({ name: data.get("name").trim(), intent: data.get("intent").trim() }),
  );
}
function parameter(i) {
  const p = plan().parameters[i];
  dialog(
    t("Edit parameter", "编辑参数"),
    row("variable", fieldLabel(p.label), kindLabel(p.kind)) +
      field(t("Variable name", "变量名"), "name", p.name, {
        attrs: 'required maxlength="48" pattern="[a-z][a-z0-9_]*"',
        hint: t(
          "Use lowercase words and underscores. All references will update.",
          "使用小写字母、数字或下划线。关联步骤将同步更新。",
        ),
      }) +
      helper(
        "shield-check",
        t(
          "The original input value stays out of the bundle. Supply a new value each time.",
          "技能包中不保存原始输入值，每次运行时传入新的值。",
        ),
      ),
    t("Save changes", "保存修改"),
    (data) => edit({ rename: { [p.name]: data.get("name") } }),
  );
}
function editStep(i) {
  const step = plan().steps[i],
    target = step.target;
  const evidence = Object.entries(target)
    .filter(([, value]) => !!value)
    .map(([key, value]) => `<code>${esc(key)} · ${esc(value)}</code>`)
    .join(" ");
  let form = field(t("Action title", "步骤说明"), "title", step.title, {
    attrs: 'required maxlength="240"',
  });
  if (step.op === "verify") {
    const prior = plan().parameters.filter(
      (p) =>
        p.kind !== "boolean" &&
        plan()
          .steps.slice(0, i)
          .some((s) => s.param === p.name),
    );
    form += choice(
      t("Expected result", "预期结果"),
      "contains",
      [
        ["", t("The control is visible", "控件可见")],
        ...prior.map((p) => [p.name, t("Contains ", "结果包含 ") + p.name]),
      ],
      step.contains || "",
    );
  }
  const gate = project.approvals[step.id];
  form += `<div><p>${t("Observed control", "已记录的控件")} · ${humanTime(step.t)}</p><div class="fine">${evidence || "—"}</div></div>`;
  if (gate) form += helper("circle-alert", esc(gate), "warning");
  const extra =
    plan().steps.length > 1
      ? `<button type="button" class="quiet danger" data-act="remove" data-id="${i}">${icon("trash-2")}${t("Omit step", "移除步骤")}</button>`
      : "";
  dialog(
    t(`Step ${i + 1} of ${plan().steps.length}`, `第 ${i + 1} 步，共 ${plan().steps.length} 步`),
    form,
    t("Save changes", "保存修改"),
    (data) =>
      edit({
        titles: { [step.id]: data.get("title").trim() },
        ...(step.op === "verify" ? { verify: { [step.id]: data.get("contains") || null } } : {}),
      }),
    { extra },
  );
}
function removeStep(i) {
  const step = plan().steps[i];
  dialog(
    t("Omit this step?", "移除这一步？"),
    row(
      stepIcon[step.op],
      stepTitle(step),
      t("The recording is preserved. You can undo the last edit.", "原始录制会保留，可以撤销上次修改。"),
    ) +
      helper(
        "circle-alert",
        t(
          "Check dependencies before testing. Removing a verification can leave the outcome unconfirmed.",
          "测试前请检查依赖关系。移除结果检查会让执行结果无法验证。",
        ),
        "warning",
      ),
    t("Omit from workflow", "从工作流中移除"),
    () => edit({ drop: [step.id] }),
  );
}
function showExport() {
  const files = [
    ["file-text", "SKILL.md"],
    ["braces", "workflow.json"],
    ["braces", "parameters.schema.json"],
    ["terminal", "scripts/run.py"],
    ["shield-check", "manifest.json"],
  ];
  dialog(
    t("Export skill", "导出技能"),
    `<p>${t("Unzip this folder into an agent’s skill library. Install SkySkill to run the included script.", "将解压后的目录放入智能体的技能库。执行脚本需要安装 SkySkill。")}</p>
    <div class="file-list">${files.map(([glyph, name]) => row(glyph, name)).join("")}</div>` +
      helper(
        "shield-check",
        t(
          "No screenshots, video or raw event log. Review the URL, control labels and descriptions for private details before sharing.",
          "不包含截图、录屏和原始事件日志。分享前请检查网址、控件标签及描述中是否含有私人信息。",
        ),
      ),
    t("Download ZIP", "下载 ZIP"),
    async () => {
      const blob = await request(endpoint("export?revision=" + project.revision), undefined, true);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = plan().name + ".zip";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 30000);
      modal.close();
      notify(t("Skill archive prepared.", "技能压缩包已生成。"));
    },
    { glyph: "download" },
  );
}
function runForm() {
  const w = plan();
  if (w.steps.some((s) => s.op === "review")) {
    dialog(
      t("Review required", "需要先审核"),
      helper(
        "shield-alert",
        t(
          "This workflow contains private or unsupported actions. Review the marked steps or record a clearer demonstration.",
          "该工作流中存在私密或暂不支持的操作。请检查标记的步骤，或重新录制。",
        ),
        "warning",
      ),
    );
    return;
  }
  const demo = practice(),
    windows = w.source.kind === "windows";
  let html = demo
    ? helper(
        "shield-check",
        t(
          "Try new inputs in the offline Fieldnotes app. This run uses a fresh browser.",
          "使用新的参数测试离线 Fieldnotes 示例。本次运行会打开独立的浏览器会话。",
        ),
      )
    : helper(
        "circle-alert",
        esc(
          t("This will interact with ", "即将实际操作 ") +
            (w.source.app || w.source.url) +
            t(". Review every step before running.", "。请在执行前检查每个步骤。"),
        ),
        "warning",
      );
  if (windows)
    html += field(t("Exact window title", "准确的窗口标题"), "window", "", { attrs: "required" });
  w.parameters.forEach((p, i) => {
    const label = fieldLabel(p.label),
      name = "p" + i;
    if (p.kind === "boolean") html += check(label, name, false, p.name);
    else if (demo && p.kind === "option")
      html += choice(
        label,
        name,
        [
          ["Dolomites", "Dolomites"],
          ["Iceland", "Iceland"],
          ["Kyoto", "Kyoto"],
        ],
        "Kyoto",
      );
    else
      html += field(label, name, demo && p.kind === "text" ? t("Spring notebook", "春日手记") : "", {
        type: ["number", "email", "date"].includes(p.kind) ? p.kind : "text",
        long: p.kind === "multiline",
        attrs: 'required maxlength="8192" step="any"',
        hint:
          p.kind === "option" ? t("Use the exact option label.", "请填写界面中的完整选项名称。") : p.name,
      });
  });
  for (const [id, reason] of Object.entries(project.approvals)) {
    const step = w.steps.find((s) => s.id === id);
    html += check(
      t("I authorize ", "我授权执行 ") + stepTitle(step) + " (" + id + ")",
      "approve-" + id,
      false,
      reason,
      true,
    );
  }
  dialog(
    demo ? t("Test with new inputs", "使用新参数试运行") : t("Review and run", "检查并执行"),
    html,
    t("Run skill", "执行技能"),
    async (data) => {
      const inputs = Object.fromEntries(
        w.parameters.map((p, i) => {
          let val = data.get("p" + i);
          if (p.kind === "boolean") val = data.has("p" + i);
          if (p.kind === "number") val = Number(val);
          return [p.name, val];
        }),
      );
      const result = await request(endpoint("run"), {
        revision: project.revision,
        apply: true,
        inputs,
        approvals: Object.keys(project.approvals).filter((id) => data.has("approve-" + id)),
        window: data.get("window"),
      });
      report(result);
    },
    { glyph: "play" },
  );
}
function report(result) {
  const verified = result.status === "verified",
    failed = result.status === "failed";
  const status = failed
    ? t("Stopped on a step", "执行已中止")
    : verified
      ? t("Result verified", "结果检查通过")
      : t("Actions completed", "步骤已执行完毕");
  const message = failed
    ? result.error
    : result.output ||
      (verified
        ? t("The recorded final check passed.", "录制的结果检查已通过。")
        : t(
            "No final check was recorded. Verify the outcome separately.",
            "未录制最终结果检查，请另行核实结果。",
          ));
  const detail = result.steps
    .map((s) => {
      const observed = plan().steps.find((x) => x.id === s.id);
      return row(
        s.state === "done" ? "circle-check" : "circle-alert",
        stepTitle(observed),
        "",
        `<span class="count">${esc(s.locator || s.id)}</span>`,
      );
    })
    .join("");
  dialog(
    status,
    helper(
      failed ? "circle-alert" : "check-circle-2",
      esc(message),
      failed ? "danger" : verified ? "success" : "warning",
    ) + `<div>${detail}</div>`,
  );
}

function analysisForm() {
  const available = project.media.selection.length > 0;
  const providers = [["rules", t("Local rules · No model", "本地规则 · 无需模型")]];
  if (available)
    providers.push(["local", t("Local vision model", "本地视觉模型")], ["openai", "OpenAI Responses API"]);
  dialog(
    t("Analyze recording", "分析录制内容"),
    choice(t("Analysis method", "分析方式"), "provider", providers, available ? "local" : "rules") +
      (available
        ? `<div class="param-group" id="model-options">
      ${field(t("Model ID", "模型名称"), "model", catalogue.local?.model || "", { attrs: 'maxlength="128"', placeholder: t("Optional for a local model", "本地模型可留空") })}
      <div id="local-port">${field(t("Local server port", "本地服务端口"), "port", String(catalogue.local?.port || 8080), { type: "number", attrs: 'required min="1" max="65535"' + (catalogue.local ? " readonly" : ""), hint: "127.0.0.1 · /v1/chat/completions" })}</div>
      <div><p>${t("Selected keyframes", "已选关键帧")}</p><div class="frame-preview" id="analysis-preview"></div></div>
      <div id="cloud" hidden>
        ${catalogue.openai ? check(t("Send these frames and control labels to OpenAI", "将这些关键帧和控件标签发送给 OpenAI"), "share", false, t("The API may charge for this request. Review the screenshots first.", "API 调用可能产生费用，请先检查画面。"), true) : helper("lock", t("Set OPENAI_API_KEY before launching Studio to use this provider.", "请在启动 Studio 前设置 OPENAI_API_KEY。"), "warning")}
      </div></div>`
        : `<p>${t("Event-only recordings support local rules.", "仅录制事件时只能使用本地规则。")}</p>`) +
      helper(
        "info",
        t(
          "Rebuild a draft from the original recording. This replaces step edits. You can undo the change.",
          "将根据原始录制重建草稿，替换现有步骤修改。可撤销本次变化。",
        ),
      ),
    t("Analyze recording", "开始分析"),
    async (data) => {
      const provider = data.get("provider");
      const result = request(endpoint("analyze"), {
        provider,
        revision: project.revision,
        model: data.get("model") || null,
        port: Number(data.get("port") || 8080),
        share_frames: provider === "openai" && data.has("share"),
        frames: 3,
      });
      await refresh(result, t("Draft updated. Review the new steps.", "草稿已更新，请检查新步骤。"));
    },
    { glyph: "sparkles" },
  );
  if (!available) return;
  const select = $('[name="provider"]'),
    holder = $("#analysis-preview");
  let ready = false;
  function state() {
    const cloud = select.value === "openai",
      local = select.value === "local";
    $("#model-options").hidden = select.value === "rules";
    $("#local-port").hidden = !local;
    $("#cloud").hidden = !cloud;
    $('[name="port"]').disabled = !local;
    $('[name="model"]').required = cloud;
    if ($('[name="share"]')) $('[name="share"]').disabled = !cloud;
    $("#submit").disabled = cloud && (!catalogue.openai || !ready);
  }
  select.onchange = () => {
    $('[name="model"]').value = select.value === "local" ? catalogue.local?.model || "" : "";
    state();
  };
  state();
  Promise.all(
    project.media.selection.map(async (i) => {
      const image = new Image();
      image.alt = humanTime(project.media.frames[i]);
      const blob = await request(endpoint("media/" + i), undefined, true);
      const url = URL.createObjectURL(blob);
      image.src = url;
      try {
        await image.decode();
      } finally {
        URL.revokeObjectURL(url);
      }
      return image;
    }),
  )
    .then((images) => {
      if (!holder.isConnected) return;
      holder.replaceChildren(...images);
      ready = true;
      state();
    })
    .catch(problem);
}
function recordForm(surface = "practice") {
  const practice = surface === "practice",
    native = surface === "windows";
  let options = [
    ["practice", t("Practice", "练习页")],
    ["web", t("Website", "网页")],
  ];
  if (catalogue.windows) options.push(["windows", t("Window", "窗口")]);
  const controls = `<div class="segment">${options.map(([key, title]) => `<button type="button" data-act="surface" data-id="${key}" class="${surface === key ? "selected" : ""}">${title}</button>`).join("")}</div>`;
  let scope = practice
    ? `<p>${t("A fresh Fieldnotes window will open. Enter a trip title, choose a region, select the map option and preview the brief. Click Finish in the recording bar.", "即将打开独立的 Fieldnotes 窗口。填写标题、选择地区、勾选地图并预览简报，最后点击录制条上的 Finish。")}</p>`
    : native
      ? field(t("Exact open window title", "已打开的窗口标题"), "window", "", {
          attrs: 'required maxlength="512"',
          hint: t(
            "Use one visible UI Automation window. Keep it open throughout the demonstration.",
            "适用于支持 UI Automation 的单个可见窗口。演示时请保持窗口开启。",
          ),
        }) +
        field(t("Result AutomationId (optional)", "结果控件的 AutomationId（可选）"), "expect", "", {
          attrs: 'maxlength="120"',
        })
      : field(t("Start URL", "起始网址"), "url", "", {
          type: "url",
          attrs: "required",
          placeholder: "https://",
          hint: t(
            "Use a single HTTPS site or loopback URL with no query or fragment.",
            "限单个 HTTPS 站点或本机回环地址，不要携带查询参数或片段。",
          ),
        });
  dialog(
    t("New recording", "新建录制"),
    controls +
      scope +
      field(t("Skill name (optional)", "技能名称（可选）"), "name", "", {
        attrs: slugAttrs,
        placeholder: t("Name automatically", "自动命名"),
        hint: slugHelp(),
      }) +
      check(
        t("Save a local screen recording", "保存本地录屏"),
        "video",
        true,
        t(
          "Turn off to capture events only. Vision analysis needs frames.",
          "关闭后只记录操作事件。视觉模型分析需要画面。",
        ),
      ) +
      (catalogue.local
        ? check(
            t("Analyze automatically after recording", "录制完成后自动分析"),
            "auto",
            true,
            t("Send up to two keyframes and labels to ", "最多发送两张关键帧和控件标签至本机的 ") +
              catalogue.local.model +
              " · 127.0.0.1:" +
              catalogue.local.port,
          )
        : "") +
      helper(
        "shield-check",
        t(
          "Use sample data. The selected surface may contain sensitive information even with field masking. No audio or system-wide keystrokes.",
          "请使用示例数据。即使输入框已遮挡，其他画面仍可能包含敏感信息。不采集声音或全局按键。",
        ),
      ),
    t("Start recording", "开始录制"),
    async (data) => {
      const result = await request("record", {
        name: data.get("name") || null,
        url: data.get("url") || null,
        window: data.get("window") || null,
        expected_id: data.get("expect") || null,
        video: data.has("video"),
        auto_analyze: data.has("auto") && data.has("video"),
      });
      await watchRecording(result);
    },
    { glyph: "circle-dot" },
  );
  if (catalogue.local) {
    const video = $('[name="video"]'),
      auto = $('[name="auto"]');
    video.onchange = () => {
      auto.disabled = !video.checked;
      if (!video.checked) auto.checked = false;
    };
  }
}
async function watchRecording(status) {
  currentJob = status.id;
  clearTimeout(recordingTimer);
  dialog(
    t("Recording a skill", "正在录制技能"),
    `<div class="record-clock" id="clock">00:00</div><p class="center" id="event-count">${t("Opening the selected surface…", "正在打开录制窗口…")}</p>` +
      helper(
        "info",
        t(
          "Demonstrate the task once. Use the floating controls to pause or select a result, then finish to create your draft.",
          "请完整演示一次流程。可使用浮动工具条暂停录制或选取预期结果，完成后即可生成草稿。",
        ),
      ),
    t("Finish recording", "完成录制"),
    async () => {
      await request("record", { finish: currentJob });
    },
    { glyph: "square", lock: true },
  );
  async function poll() {
    try {
      const state = await request("record");
      if (state.id !== currentJob) throw new Error(t("Recording changed.", "当前录制已改变。"));
      if (state.state === "error") throw new Error(state.error);
      if (state.state === "ready") {
        modal.close();
        await loadCatalogue();
        await openProject(state.id);
        if (state.warning) {
          dialog(
            t("Draft saved without AI changes", "草稿已保留，未应用 AI 修改"),
            helper("circle-alert", esc(state.warning), "warning") +
              `<p>${t("You can edit the draft now or use Analyze to try again.", "可以直接编辑草稿，或点击重新分析再次尝试。")}</p>`,
          );
        } else notify(t("Skill generated. Review your steps.", "技能已生成，请核对步骤。"));
        return;
      }
      $("#clock").textContent = humanTime(state.elapsed);
      const info = {
        starting: t("Opening the selected surface…", "正在打开录制窗口…"),
        paused: t("Paused", "已暂停"),
        recording: t("Recording", "录制中"),
        saving: t("Saving your draft…", "正在保存草稿…"),
        analyzing: t("Analyzing locally. This can take a few minutes…", "正在本机分析，可能需要几分钟…"),
      }[state.state];
      $("#event-count").textContent = `${info} · ${state.count} ${t("events", "个事件")}`;
      $("#submit").disabled = ["saving", "analyzing"].includes(state.state);
      if (state.state === "analyzing") {
        $("#dialog-title").textContent = t("Learning from your recording", "正在学习演示流程");
        $("#submit").textContent = t("Analyzing…", "分析中…");
      }
      recordingTimer = setTimeout(poll, 550);
    } catch (e) {
      dialog(t("Recording stopped", "录制已停止"), helper("circle-alert", esc(e.message), "warning"));
    }
  }
  await poll();
}
function guide() {
  dialog(
    t("From a demonstration to a skill", "从演示到技能"),
    `<div>${row("video", t("Record once", "录制演示"), t("Open a fresh page or choose one Windows app. Use the toolbar to pause, pick a result in the browser, or finish.", "打开独立网页或选择一个 Windows 应用。工具条可以暂停、选取网页上的预期结果或结束录制。"))}
    ${row("list-checks", t("Review the evidence", "核对操作证据"), t("Select a step to jump to its video timestamp. Edit parameters and check the observed controls.", "选择步骤会跳到对应的画面。你可以修改参数，检查实际记录的控件。"))}
    ${row("sparkles", t("Add visual context", "补充视觉分析"), t("Use Analyze to send selected frames to a local model, or explicitly opt into OpenAI. Local rules need no model.", "点击重新分析，可使用本地视觉模型，也可明确授权后使用 OpenAI。默认本地规则无需模型。"))}
    ${row("play", t("Test and export", "试运行并导出"), t("Test new values, confirm the result, then export a skill ZIP for an agent. Review all actions before applying.", "用新参数测试，检查结果后将技能导出为 ZIP 交给智能体。执行前请先核对操作。"))}</div>
    <p>SkySkill ${esc(catalogue.version)} · <code>skyskill --help</code></p>`,
  );
}
function storage() {
  dialog(
    t("Local storage", "本地存储"),
    helper(
      "hard-drive",
      t(
        "Recordings, keyframes and working drafts stay in your Studio data folder.",
        "录屏、关键帧和草稿保存在 Studio 数据目录内。",
      ),
    ) +
      `<p>${t("The default folder is", "默认位置为")} <code>~/.skyskill/studio</code>. ${t("A custom folder can be selected with", "启动时可使用")} <code>--data</code>.</p>
    <p>${t("This project", "当前项目")} · <code>${project.id}</code></p>
    <p>${t("Export uses only the reviewed workflow. Before sharing, check the control names, URLs and descriptions. To remove local evidence, close Studio and remove only the selected project folder.", "导出只使用审核后的工作流。分享前请检查控件名称、网址和说明。要清理本地资料，请先关闭工作台，再自行移除对应的项目文件夹。")}</p>`,
  );
}
function jump(index) {
  if (section !== "recording") {
    section = "recording";
    drawStage();
  }
  activeStep(index);
  const v = $("#movie");
  if (!v) return;
  v.pause();
  const seek = () => {
    v.currentTime = Math.min(plan().steps[index].t / 1000 + 0.16, v.duration || Infinity);
  };
  if (v.readyState >= 1) seek();
  else v.addEventListener("loadedmetadata", seek, { once: true });
}
function togglePlay() {
  const v = $("#movie");
  if (v && v.src) return v.paused ? v.play() : v.pause();
}
const actions = {
  nav: () => layout.classList.toggle(matchMedia("(max-width: 1060px)").matches ? "nav-open" : "nav-off"),
  open: openProject,
  lang: () => {
    language();
    workspace();
  },
  guide,
  storage,
  rename,
  parameter: (i) => parameter(+i),
  "edit-step": (i) => editStep(+i),
  remove: (i) => removeStep(+i),
  close: closeModal,
  export: showExport,
  test: runForm,
  analyze: analysisForm,
  new: () => recordForm(),
  surface: recordForm,
  section: (id) => {
    if (id !== section) {
      section = id;
      drawStage();
    }
  },
  inspector: (id) => {
    inspector = id;
    steps();
  },
  play: togglePlay,
  seek: (id) => jump(+id),
  speed: () => {
    speed = speedOptions[(speedOptions.indexOf(speed) + 1) % speedOptions.length];
    $("#movie").playbackRate = speed;
    $("#speed").textContent = speed + "×";
  },
  fullscreen: async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await $("#movie").requestFullscreen();
  },
  copy: async () => {
    await navigator.clipboard.writeText($("#source").textContent);
    notify(t("Copied.", "已复制。"));
  },
  undo: async () =>
    refresh(
      request(endpoint("undo"), { revision: project.revision }),
      t("Previous draft restored.", "已恢复上一个草稿。"),
    ),
};
document.addEventListener("click", async (e) => {
  const button = e.target.closest("[data-act]");
  if (!button || button.disabled || !actions[button.dataset.act]) return;
  if (modal.open && $("#submit")?.disabled && modal.dataset.lock === "yes") return;
  try {
    await actions[button.dataset.act](button.dataset.id);
  } catch (e) {
    problem(e);
  }
});
document.addEventListener("keydown", (e) => {
  if (modal.open || e.target.closest("input,textarea,select,button") || !project) return;
  if (e.key === "/") {
    e.preventDefault();
    layout.classList.remove("nav-off");
    layout.classList.add("nav-open");
    $("#search").focus();
  }
  if (e.key === "Escape") layout.classList.remove("nav-open");
  if (e.code === "Space" && $("#movie")) {
    e.preventDefault();
    togglePlay()?.catch(problem);
  }
});
async function start() {
  await loadCatalogue();
  await openProject(catalogue.items[0].id);
  if (["recording", "starting", "paused", "saving", "analyzing"].includes(catalogue.recording.state))
    await watchRecording(catalogue.recording);
}
start().catch((e) => {
  $("#workspace").innerHTML =
    `<div class="empty">${icon("lock")}<strong>${t("Studio is unavailable", "暂时无法打开工作台")}</strong><p>${esc(e.message)}</p><code>skyskill studio</code></div>`;
});
