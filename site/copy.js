/* Copying what a code box holds. previous.li and its archive list under
   nextfiles/ both load this file, so a code box works the same on either
   page. */

/** How long a button shows the check mark after the command has been taken. */
const CONFIRMATION_MILLISECONDS = 1600;

/**
 * Shows another symbol of the sprite in a glyph.
 *
 * Only the part after the # changes. The page names the sprite with the stamp
 * site/stamp.py gives it, and an address written here without that stamp
 * would fetch the sprite a second time, as it was before it last changed.
 *
 * @param {SVGUseElement} glyph The use element to change.
 * @param {string} symbol The symbol id in site/icons.svg.
 */
function showGlyph(glyph, symbol) {
  glyph.setAttribute("href", glyph.getAttribute("href").replace(/#.*$/, `#${symbol}`));
}

/**
 * Puts a command on the clipboard, or selects it where the clipboard is refused.
 *
 * Every browser refuses the clipboard outside a secure context, and this page
 * is also opened from a checkout over file://. Selecting the command leaves the
 * reader one keystroke away from the same result.
 *
 * @param {Element} element The element whose text is the command.
 * @returns {Promise<"copied" | "selected">} Which of the two happened.
 */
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

/* A code box carries its button inside itself, at the right, with no label:
   the glyph alone says that the command has been taken. data-copy names the
   element that holds the command, which leaves a prompt beside it out. */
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
