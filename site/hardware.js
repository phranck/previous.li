const delay = 300;
let timer;
let active;
let tip;

function close() {
  clearTimeout(timer);
  tip?.hidePopover();
  active = tip = null;
}

function position() {
  if (!tip) return;
  const rect = active.getBoundingClientRect();
  const margin = 8;
  const width = document.documentElement.clientWidth;
  const height = window.innerHeight;
  if (rect.bottom <= 0 || rect.top >= height) return close();

  const box = tip.getBoundingClientRect();
  const left = rect.left + (rect.width - box.width) / 2;
  const above = rect.top - margin - box.height;
  const bottom = height - box.height - margin;
  const top = above >= margin ? above : rect.bottom + margin;
  tip.classList.toggle("tip--below", above < margin);
  tip.style.left = Math.max(margin, Math.min(left, width - box.width - margin)) + "px";
  tip.style.top = Math.max(margin, Math.min(top, bottom)) + "px";
}

function openTip() {
  tip = active.nextElementSibling;
  tip.showPopover();
  position();
}

function show(button, immediate = false) {
  if (button === active && (tip || !immediate)) return;
  close();
  active = button;
  if (immediate) openTip();
  else timer = setTimeout(openTip, delay);
}

const table = document.getElementById("test-matrix");
const body = table.tBodies[0];
const filter = document.getElementById("board-filter");
const boards = new Set(Array.from(body.rows, row => row.cells[0].textContent));
filter.offer([
  { value: "", label: "All boards" },
  ...Array.from(boards, value => ({ value, label: value })),
], "");
filter.addEventListener("nx-pick", ({ detail: { value } }) => {
  close();
  for (const row of body.rows) {
    row.hidden = value !== "" && row.cells[0].textContent !== value;
  }
});
table.closest("nx-table").addEventListener("nx-sort", close);

for (const button of table.querySelectorAll(".status")) {
  button.addEventListener("pointerenter", event => {
    if (event.pointerType === "mouse") show(button);
  });
  button.addEventListener("pointerleave", event => {
    if (event.pointerType === "mouse" && active === button && !tip) close();
  });
  button.addEventListener("focus", () => {
    if (button.matches(":focus-visible")) show(button);
  });
  button.addEventListener("blur", () => {
    if (active === button) close();
  });
  button.addEventListener("click", event => {
    if (event.pointerType === "touch" && active === button && tip) close();
    else show(button, true);
  });
  button.parentElement.addEventListener("pointerleave", event => {
    if (event.pointerType === "mouse" && active === button) close();
  });
}

document.addEventListener("pointerdown", event => {
  if (active && !active.parentElement.contains(event.target)) close();
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape") close();
});
window.addEventListener("resize", position);
window.addEventListener("scroll", position, { passive: true });
