const CONFIRMATION_MILLISECONDS = 1600;

function showGlyph(glyph, symbol) {
  glyph.setAttribute("href", glyph.getAttribute("href").replace(/#.*$/, `#${symbol}`));
}

async function take(element) {
  const command = element.textContent.trim();
  try {
    await navigator.clipboard.writeText(command);
    return "copied";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(element);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    return "selected";
  }
}

for (const button of document.querySelectorAll("[data-copy]")) {
  const code = document.getElementById(button.dataset.copy);
  const glyph = button.querySelector("use");
  let timer = 0;

  function reset() {
    showGlyph(glyph, "copy");
    button.classList.remove("codebox__copy--copied");
  }

  button.addEventListener("click", async () => {
    const result = await take(code);
    clearTimeout(timer);
    if (result === "selected") {
      reset();
      return;
    }
    showGlyph(glyph, "check");
    button.classList.add("codebox__copy--copied");
    timer = setTimeout(reset, CONFIRMATION_MILLISECONDS);
  });
}
