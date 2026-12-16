(() => {
  "use strict";
  const options = __SKYSKILL_SETTINGS__;
  if (window !== window.top || location.origin !== options.origin) return;
  const send = (message) => window.__skySkillEvent(message).catch(() => {});
  let toolbar, state, pauseBtn, pickBtn;
  let picking = false,
    paused = false,
    stopped = false,
    lastEnter = -1000;
  const clean = (text) => (typeof text === "string" ? text.trim().replace(/\s+/g, " ").slice(0, 121) : "");
  const attr = (e, name) => clean(e.getAttribute(name));
  const editing = (e) =>
    e.matches(
      "input:not([type=button]):not([type=submit]):not([type=checkbox]):not([type=radio]),textarea,select,[role=textbox]",
    ) || e.isContentEditable;
  const privateField = (e) =>
    !!e.closest(
      '[data-private],[data-skyskill-private],input[type="password"],input[type="file"],[autocomplete^="cc-"],[autocomplete="one-time-code"],[autocomplete*="password"]',
    ) ||
    /password|pass[_ -]?code|secret|access[_ -]?token|api[_ -]?key|credit[_ -]?card|验证码|密码/i.test(
      e.getAttribute("name") || "",
    );
  const closest = (e) =>
    e.closest(
      "button,a[href],select,input,textarea,[role],[contenteditable]:not([contenteditable=false]),label,summary,[data-testid],h1,h2,h3",
    ) || e;
  function locator(e, result = false) {
    let role =
      attr(e, "role") ||
      {
        BUTTON: "button",
        A: "link",
        SELECT: "combobox",
        TEXTAREA: "textbox",
        H1: "heading",
        H2: "heading",
        H3: "heading",
        OUTPUT: "status",
      }[e.tagName] ||
      "";
    if (e.tagName === "INPUT" && !role)
      role =
        {
          checkbox: "checkbox",
          radio: "radio",
          search: "searchbox",
          submit: "button",
          button: "button",
          number: "spinbutton",
          range: "slider",
        }[e.type] || "textbox";
    // A result often repeats what was typed. Its contents are never a reusable locator.
    if (result) return { role, test_id: attr(e, "data-testid"), element_id: attr(e, "id") };
    const related = attr(e, "aria-labelledby")
      .split(" ")
      .filter(Boolean)
      .map((id) => document.getElementById(id)?.innerText || "")
      .join(" ");
    const label = attr(e, "aria-label") || clean(related) || clean(e.labels?.[0]?.innerText);
    let name = label;
    if (
      !editing(e) &&
      !name &&
      !["status", "alert"].includes(role) &&
      !e.querySelector("input,textarea,[contenteditable],[data-private],[data-skyskill-private]")
    ) {
      name = clean(e.innerText);
    }
    return {
      role,
      name,
      label,
      test_id: attr(e, "data-testid"),
      element_id: attr(e, "id"),
      placeholder: attr(e, "placeholder"),
      submit: !!(e.form && e.type === "submit"),
    };
  }
  function emit(op, element, extra = {}) {
    if (paused || stopped || !element) return;
    if (privateField(element)) {
      send({ op: "review", reason: "Private control omitted" });
      return;
    }
    send({ op, target: locator(element, op === "verify"), ...extra });
  }
  function hit(event) {
    if (stopped || paused || !event.isTrusted || event.composedPath().includes(toolbar)) return null;
    const node = event.composedPath()[0];
    return node instanceof Element ? node : null;
  }
  document.addEventListener(
    "click",
    (event) => {
      const node = hit(event);
      if (!node) return;
      const e = closest(node);
      const pos = { x: Math.max(0, Math.round(event.clientX)), y: Math.max(0, Math.round(event.clientY)) };
      if (picking) {
        event.preventDefault();
        event.stopImmediatePropagation();
        picking = false;
        render();
        const result = node.closest("[role=status],[role=alert],output,[data-testid],[id]") || node;
        if (privateField(node)) emit("review", node);
        else emit("verify", result, pos);
        return;
      }
      if (e.matches("label") && e.control) return;
      if (e.matches("input[type=checkbox]") || editing(e)) {
        if (privateField(e)) emit("review", e);
        else emit("focus", e, pos);
        return;
      }
      if (event.detail === 0 && performance.now() - lastEnter < 500) return;
      if (e.matches("body,html")) return;
      emit("click", e, pos);
    },
    true,
  );
  document.addEventListener(
    "input",
    (event) => {
      const node = hit(event);
      if (!node || event.isComposing) return;
      const e = closest(node);
      if (privateField(e)) {
        emit("review", e);
        return;
      }
      if (e.matches("select")) emit("select", e, { field: "option" });
      else if (e.matches("input[type=checkbox]")) emit("toggle", e, { field: "boolean" });
      else if (e.matches("input[type=radio]")) return;
      else if (editing(e)) {
        let field = ["email", "number", "date"].includes(e.type) ? e.type : "text";
        if (e.matches("textarea") || e.isContentEditable) field = "multiline";
        emit("fill", e, { field });
      }
    },
    true,
  );
  document.addEventListener(
    "compositionend",
    (event) => {
      const node = hit(event);
      if (node && editing(node)) emit("fill", node, { field: "text" });
    },
    true,
  );
  document.addEventListener(
    "keydown",
    (event) => {
      const node = hit(event);
      if (!node || event.repeat || event.isComposing || event.ctrlKey || event.metaKey || event.altKey)
        return;
      if (event.key === "Escape" && picking) {
        picking = false;
        render();
        return;
      }
      if (!["Enter", "Escape", "ArrowDown", "ArrowUp"].includes(event.key)) return;
      const e = closest(node);
      if (
        privateField(e) ||
        e.matches("select,textarea,button,a,input[type=radio],input[type=checkbox]") ||
        e.isContentEditable
      )
        return;
      if (!editing(e)) return;
      if (event.key === "Enter") lastEnter = performance.now();
      emit("press", e, { key: event.key });
    },
    true,
  );
  function render() {
    if (!toolbar) return;
    state.textContent = paused ? "Paused" : picking ? "Click the expected result" : "Recording";
    pauseBtn.textContent = paused ? "Resume" : "Pause";
    pickBtn.textContent = picking ? "Cancel pick" : "Pick result";
    pickBtn.disabled = paused;
    toolbar.dataset.paused = paused ? "yes" : "no";
  }
  function setup() {
    if (!options.toolbar || toolbar || !document.body) return;
    toolbar = document.createElement("div");
    toolbar.id = "skyskill-recording-bar";
    const shadow = toolbar.attachShadow({ mode: "closed" });
    shadow.innerHTML =
      '<style>:host{all:initial!important;position:fixed!important;z-index:2147483647!important;bottom:18px!important;right:18px!important}div{font:14px/1.2 system-ui,sans-serif;background:#141e36;color:white;border:1px solid #ffffff44;display:flex;align-items:center;padding:7px;border-radius:14px;gap:6px;box-shadow:0 4px 22px #0003}strong{padding:0 9px}strong:before{content:"";display:inline-block;width:9px;height:9px;background:#ff6a63;margin-right:8px;border-radius:50%}:host([data-paused=yes]) strong:before{background:#eab654}button{font:inherit;color:inherit;background:#ffffff1a;padding:9px 12px;border:none;border-radius:8px;cursor:pointer}button:last-child{color:#16213a;background:white}button:disabled{opacity:.5}</style><div><strong></strong><button>Pick result</button><button>Pause</button><button>Finish</button></div>';
    state = shadow.querySelector("strong");
    const buttons = shadow.querySelectorAll("button");
    [pickBtn, pauseBtn] = buttons;
    pickBtn.onclick = () => {
      picking = !picking;
      render();
    };
    pauseBtn.onclick = () => {
      paused = !paused;
      picking = false;
      send({ control: paused ? "pause" : "resume" });
      render();
    };
    buttons[2].onclick = () => {
      stopped = true;
      send({ control: "finish" });
    };
    document.body.appendChild(toolbar);
    send({ control: "state" }).then((value) => {
      paused = !!value;
      render();
    });
    render();
  }
  document.addEventListener("DOMContentLoaded", setup, { once: true });
})();
