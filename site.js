"use strict";
const byId = (id) => document.getElementById(id);
const notice = document.querySelector(".message");
let feedback;

for (const group of document.querySelectorAll("[role=tablist]")) {
  const tabs = [...group.querySelectorAll("[role=tab]")];
  function select(current) {
    for (const tab of tabs) {
      const active = tab === current;
      tab.setAttribute("aria-selected", String(active));
      tab.tabIndex = active ? 0 : -1;
      byId(tab.getAttribute("aria-controls")).hidden = !active;
    }
  }
  for (const tab of tabs) {
    tab.addEventListener("click", () => select(tab));
    tab.addEventListener("keydown", (event) => {
      const index = tabs.indexOf(tab);
      const vertical = group.getAttribute("aria-orientation") === "vertical";
      let next;
      if (event.key === (vertical ? "ArrowDown" : "ArrowRight"))
        next = index + 1;
      else if (event.key === (vertical ? "ArrowUp" : "ArrowLeft"))
        next = index - 1;
      else if (event.key === "Home") next = 0;
      else if (event.key === "End") next = tabs.length - 1;
      else return;
      event.preventDefault();
      const target = tabs[(next + tabs.length) % tabs.length];
      select(target);
      target.focus();
    });
  }
}

for (const link of document.querySelectorAll("[data-show]")) {
  link.addEventListener("click", () => byId(link.dataset.show).click());
}

for (const trigger of document.querySelectorAll("[data-copy]")) {
  trigger.addEventListener("click", async (event) => {
    event.preventDefault();
    const code = byId(trigger.dataset.copy);
    const agent = code.id === "prompt";
    clearTimeout(feedback);
    try {
      await navigator.clipboard.writeText(code.textContent);
      notice.textContent = agent
        ? notice.dataset.copied + " · " + notice.dataset.pasted
        : notice.dataset.copied;
    } catch {
      byId(agent ? "agent" : "unix").click();
      code.focus({ preventScroll: true });
      code.scrollIntoView({ block: "center", behavior: "instant" });
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
      notice.textContent = notice.dataset.manual;
    }
    feedback = setTimeout(() => {
      notice.textContent = "";
    }, 4200);
  });
}

const dialog = byId("theater");
const movie = byId("movie");
function showDemo() {
  if (dialog.open || !dialog.showModal) return;
  dialog.showModal();
  if (!movie.hasAttribute("src")) {
    const track = movie.querySelector("track");
    track.src = track.dataset.src;
    movie.src = movie.dataset.src;
  }
  movie.muted = true;
  movie.play().catch(() => {
    movie.controls = true;
  });
}
byId("play").addEventListener("click", (event) => {
  if (!dialog.showModal) return;
  event.preventDefault();
  showDemo();
});
dialog.querySelector(".close").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", (event) => {
  if (event.target === dialog) dialog.close();
});
dialog.addEventListener("close", () => {
  movie.pause();
  if (location.hash === "#demo")
    history.replaceState(null, "", location.pathname + location.search);
  byId("play").focus({ preventScroll: true });
});
if (location.hash === "#demo") showDemo();
window.addEventListener("hashchange", () => {
  if (location.hash === "#demo") showDemo();
  else if (dialog.open) dialog.close();
});
