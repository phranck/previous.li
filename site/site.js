/* Four of the things on this page that do anything: the film's player,
   saying which release each download fetches, showing the install steps and
   the answers of the version picked, and folding the answers under their
   questions. Copying a command is site/copy.js, which this page loads
   first, and showGlyph comes from there. Everything else the page does is
   layout and a link. */

/* --- the film's player ----------------------------------------------------

   The film carries the page's own controls, because the browser's cannot be
   kept off the poster everywhere: Safari shows its own whatever a stylesheet
   says. They are swapped in here, so without the script the browser's stay. */

const player = document.getElementById("player");
const film = player.querySelector(".film__video");
const playerBar = player.querySelector(".player__bar");
const playButton = document.getElementById("player-play");
const timeline = document.getElementById("player-timeline");
const timeText = document.getElementById("player-time");
const soundButton = document.getElementById("player-sound");
const screenButton = document.getElementById("player-screen");

/** How long the pointer may rest on a playing film before the controls leave it. */
const IDLE_MILLISECONDS = 2500;

/** What Umami counts the film's first start in a page view as. */
const PLAY_EVENT = "Play film";

let idleTimer = 0;

/**
 * A number of seconds as the player shows it.
 *
 * @param {number} seconds Any number; one that is not finite reads as none.
 * @returns {string} Minutes and two digits of seconds, such as "0:32".
 */
function clockOf(seconds) {
  const whole = Number.isFinite(seconds) ? Math.floor(seconds) : 0;
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/**
 * Shows another glyph on a button and says what the button now does.
 *
 * @param {HTMLButtonElement} button The button to change.
 * @param {string} glyph The symbol id in site/icons.svg.
 * @param {string} label What pressing it does, for whoever cannot see the glyph.
 */
function setButton(button, glyph, label) {
  showGlyph(button.querySelector("use"), glyph);
  button.setAttribute("aria-label", label);
}

/** The play button offers what the film is not doing. */
function showPlaying() {
  setButton(playButton, film.paused ? "play" : "pause", film.paused ? "Play" : "Pause");
}

/** The timeline and the clock follow the film, and learn its length from it. */
function showPosition() {
  const now = clockOf(film.currentTime);
  const length = clockOf(film.duration);
  timeline.max = Number.isFinite(film.duration) ? film.duration : 0;
  timeline.value = film.currentTime;
  timeline.setAttribute("aria-valuetext", `${now} of ${length}`);
  timeText.textContent = `${now} / ${length}`;
}

/** The sound button offers the opposite of what is on. */
function showSound() {
  setButton(soundButton, film.muted ? "speaker-slash" : "speaker-high",
            film.muted ? "Sound on" : "Sound off");
}

/** @returns {Element | null} What has the whole screen, in either engine's word for it. */
function wholeScreenElement() {
  return document.fullscreenElement ?? document.webkitFullscreenElement ?? null;
}

/** The screen button offers the way back once the player has the whole screen. */
function showScreen() {
  const whole = wholeScreenElement() === player;
  setButton(screenButton, whole ? "corners-in" : "corners-out",
            whole ? "Leave full screen" : "Full screen");
}

/** Starts a paused film and stops a playing one. */
function togglePlaying() {
  if (film.paused) {
    film.play();
  } else {
    film.pause();
  }
}

/**
 * Gives the player the whole screen, or takes it back.
 *
 * The player rather than the film, so the page's controls come along. An
 * iPhone gives the whole screen to a video alone, and with its own controls.
 */
function toggleScreen() {
  if (wholeScreenElement()) {
    (document.exitFullscreen ?? document.webkitExitFullscreen).call(document);
    return;
  }
  const request = player.requestFullscreen ?? player.webkitRequestFullscreen;
  if (request) {
    request.call(player);
  } else {
    film.webkitEnterFullscreen();
  }
}

/** Keeps the controls on a playing film whilst the pointer moves, and takes them off once it rests. */
function wake() {
  player.classList.remove("player--idle");
  clearTimeout(idleTimer);
  if (!film.paused) {
    idleTimer = setTimeout(() => player.classList.add("player--idle"), IDLE_MILLISECONDS);
  }
}

film.controls = false;
playerBar.hidden = false;

playButton.addEventListener("click", togglePlaying);
film.addEventListener("click", togglePlaying);
soundButton.addEventListener("click", () => {
  film.muted = !film.muted;
});
screenButton.addEventListener("click", toggleScreen);
timeline.addEventListener("input", () => {
  film.currentTime = Number(timeline.value);
});

for (const change of ["play", "pause"]) {
  film.addEventListener(change, () => {
    showPlaying();
    wake();
  });
}
for (const change of ["loadedmetadata", "durationchange", "timeupdate", "emptied"]) {
  film.addEventListener(change, showPosition);
}
film.addEventListener("volumechange", showSound);

/* Umami counts how many visitors start the film, so only the first start of a
   page view is sent: a pause and a second start are the same visitor. The
   Copy buttons and the downloads are counted by their data-umami-event
   attribute, which Umami's script reads on every click. Its script loads
   deferred and a blocker may keep it away, so a missing umami sends
   nothing. */
film.addEventListener("play", () => window.umami?.track(PLAY_EVENT), { once: true });
document.addEventListener("fullscreenchange", showScreen);
document.addEventListener("webkitfullscreenchange", showScreen);
player.addEventListener("pointermove", wake);

/* At its end the film would stand on its last frame, the television switched
   off. Loading it again shows the poster, paused at the start, which is how a
   reload finds it. */
film.addEventListener("ended", () => film.load());

showPlaying();
showPosition();
showSound();
showScreen();

/* --- the newest releases --------------------------------------------------

   Each download points at the newest release of its version by an address
   that never changes, so it works without any of this. What the script adds
   beside it is which release that is, how large its image is where that is
   the whole download, and when it came out, read from the endpoint the admin
   of Previously for Raspberry Pi OS asks about releases as well.

   Each line names its repository in data-release-repository and the version
   in data-release-name. data-release-image names the image the size is read
   from. Previously on bare metal has none, because its Imager writes a small
   card image and the first start fetches the system, so a size would say
   less than it seems to. */

/**
 * The newest release of a repository, as GitHub's API describes it.
 *
 * @param {string} repository The owner and the name, such as "phranck/previously".
 * @returns {string} The address of that release in GitHub's API.
 */
function releaseApi(repository) {
  return `https://api.github.com/repos/${repository}/releases/latest`;
}

/** Bytes in the megabyte a download is measured in, as browsers count it. */
const BYTES_PER_MEGABYTE = 1000 * 1000;

/**
 * Says which release a download fetches, beside the button that fetches it.
 *
 * Left hidden where GitHub does not answer, answers with something else, or
 * the release lacks the image the line names, because the download works
 * either way.
 *
 * @param {HTMLElement} line The release line, with its data-release attributes.
 * @returns {Promise<void>}
 */
async function showRelease(line) {
  const { releaseRepository, releaseName, releaseImage } = line.dataset;
  try {
    const answer = await fetch(releaseApi(releaseRepository), {
      headers: { Accept: "application/vnd.github+json" },
    });
    if (!answer.ok) {
      return;
    }
    const release = await answer.json();
    const parts = [`${releaseName} ${release.tag_name.replace(/^v/, "")}`];
    if (releaseImage) {
      const image = release.assets.find((asset) => asset.name === releaseImage);
      if (!image) {
        return;
      }
      parts.push(`${Math.round(image.size / BYTES_PER_MEGABYTE)} MB`);
    }
    parts.push(new Date(release.published_at).toLocaleDateString("en-GB", {
      day: "numeric", month: "short", year: "numeric",
    }));
    line.textContent = parts.join(" · ");
    line.hidden = false;
  } catch {
    // No network or no GitHub: the line stays away and the link stays.
  }
}

for (const line of document.querySelectorAll(".download__release")) {
  showRelease(line);
}

/**
 * The duration and easing every movement on this page takes, which motion.css
 * states and shortens for somebody who asked for less motion.
 *
 * @returns {{duration: number, easing: string}} Timing for element.animate.
 */
function pageMotion() {
  const motion = getComputedStyle(document.documentElement);
  return {
    duration: parseFloat(motion.getPropertyValue("--duration")),
    easing: motion.getPropertyValue("--ease").trim(),
  };
}

/* --- the version to install -----------------------------------------------

   The versions are the tabs of a folder whose panel holds their install
   blocks. Without the script each tab links to its block, and the panel holds
   both, one under the other. The script makes them tabs and hides the block
   that is not picked, so the page shows one way of installing at a time. The
   answers further down follow the tabs: those for the version picked show,
   with those for both, and those for the other version are hidden.

   Each block's id is also the address that picks it, such as #install-bm, so
   a link elsewhere on the page or from another site opens the folder with
   that version shown. Picking a tab writes its address into the location
   without moving the page. */

/** The row of tabs. */
const versionList = document.querySelector("[data-versions]");

/** The folder the tabs head, whose top a link to a version brings into view. */
const versionFolder = versionList.closest(".folder");

/** Each version's tab, with the install block it shows, in the page's order. */
const versions = [...versionList.querySelectorAll(".folder__tab")].map((tab) => ({
  tab,
  block: document.getElementById(tab.hash.slice(1)),
  address: tab.hash,
}));

/** Keys that move along a row of tabs, and where each one moves from the current tab. */
const TAB_MOVES = {
  ArrowLeft: (index, count) => (index - 1 + count) % count,
  ArrowRight: (index, count) => (index + 1) % count,
  Home: () => 0,
  End: (index, count) => count - 1,
};

/** The groups of answers that hold for one version only, each naming its version's install block. */
const versionAnswers = [...document.querySelectorAll("[data-answers-for]")];

/**
 * The version a group of answers belongs to, for an element inside one.
 *
 * @param {Element | null} element Any element of the page, or none.
 * @returns {object | undefined} The version, or none where the element holds for both or lies elsewhere.
 */
function versionHolding(element) {
  const group = element?.closest("[data-answers-for]");
  return versions.find((version) => version.block.id === group?.dataset.answersFor);
}

/** Whether somebody asked for less motion, which makes a switch instant. */
const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");

/** The version whose block the panel shows, or is fading in. */
let shownVersion = null;

/** The fades of a switch still running, which the next switch ends. */
let switchFades = [];

/**
 * Ends any switch still running and hides every block but the ones given.
 *
 * @param {...{block: HTMLElement}} kept The versions whose blocks stay shown.
 */
function endSwitch(...kept) {
  for (const fade of switchFades) {
    fade.cancel();
  }
  switchFades = [];
  for (const version of versions) {
    version.block.style.willChange = "";
    version.block.hidden = !kept.includes(version);
  }
}

/**
 * Shows one version's install block and marks its tab as picked.
 *
 * When somebody switches, both blocks lie in the same place, one fading out
 * and the other in. Only their opacity moves, which the compositor draws on
 * its own, so nothing is laid out or painted again whilst they fade. The panel
 * stays as tall as the taller of the two until the fade ends, and then takes
 * the new block's height in one step, when the block that left is hidden.
 * Nothing here scrolls the page.
 *
 * @param {{tab: HTMLAnchorElement, block: HTMLElement}} picked The version to show.
 * @param {boolean} crossFade Whether the switch fades, which it does whenever
 *   somebody picks a version rather than the page opening with it.
 */
function showVersion(picked, crossFade) {
  const leaving = shownVersion;
  shownVersion = picked;
  for (const version of versions) {
    const isPicked = version === picked;
    version.tab.setAttribute("aria-selected", String(isPicked));
    version.tab.tabIndex = isPicked ? 0 : -1;
  }
  for (const group of versionAnswers) {
    group.hidden = group.dataset.answersFor !== picked.block.id;
  }
  if (!crossFade || !leaving || leaving === picked || lessMotion.matches) {
    endSwitch(picked);
    return;
  }

  endSwitch(leaving, picked);
  leaving.block.style.willChange = "opacity";
  picked.block.style.willChange = "opacity";
  const timing = pageMotion();
  const fadeIn = picked.block.animate([{ opacity: 0 }, { opacity: 1 }], timing);
  switchFades = [
    leaving.block.animate([{ opacity: 1 }, { opacity: 0 }], { ...timing, fill: "forwards" }),
    fadeIn,
  ];
  fadeIn.addEventListener("finish", () => endSwitch(picked));
}

/**
 * Picks a version from its tab and keeps its address, without scrolling.
 *
 * @param {{tab: HTMLAnchorElement, block: HTMLElement, address: string}} picked The version picked.
 */
function pickVersion(picked) {
  showVersion(picked, true);
  history.replaceState(null, "", picked.address);
}

/**
 * The version an address names.
 *
 * @param {string} address A location's hash, such as "#install-bm".
 * @returns {object | undefined} The version, or none where the address names another place.
 */
function versionAt(address) {
  return versions.find((version) => version.address === address);
}

/* The links become tabs. Each names its version in full through its
   aria-label, which the page gives it, because the label it shows is short.
   The link loses its address, because the tab now picks rather than goes. */
versionList.setAttribute("role", "tablist");
versionList.setAttribute("aria-labelledby", "versions-title");
for (const version of versions) {
  const { tab, block } = version;
  tab.setAttribute("role", "tab");
  tab.id = `${block.id}-tab`;
  tab.setAttribute("aria-controls", block.id);
  tab.removeAttribute("href");
  block.setAttribute("role", "tabpanel");
  block.setAttribute("aria-labelledby", tab.id);
  tab.addEventListener("click", () => pickVersion(version));
}

versionList.addEventListener("keydown", (event) => {
  const index = versions.findIndex((version) => version.tab === document.activeElement);
  if (index < 0) {
    return;
  }
  if (event.key === " " || event.key === "Enter") {
    event.preventDefault();
    pickVersion(versions[index]);
    return;
  }
  const move = TAB_MOVES[event.key];
  if (!move) {
    return;
  }
  event.preventDefault();
  const next = versions[move(index, versions.length)];
  pickVersion(next);
  next.tab.focus({ preventScroll: true });
});

/**
 * Gives every block a scroll margin as tall as what stands above it in the
 * folder, so that arriving at a block shows the tabs above it as well. The
 * browser scrolls to a block an address names by itself, on opening and again
 * whenever the layout settles, and this is the one way to have it stop at the
 * folder. The tabs change their height with the window and the fonts, so the
 * margin follows them.
 */
function keepTabsInView() {
  const above = shownVersion.block.getBoundingClientRect().top - versionFolder.getBoundingClientRect().top;
  for (const version of versions) {
    version.block.style.scrollMarginTop = `${above}px`;
  }
}

/**
 * The place an address names, and the version it belongs to: a version's
 * install block, or anything inside the answers of one version.
 *
 * @param {string} address A location's hash, such as "#install-bm".
 * @returns {{place: Element | null, version: object | undefined}} The place, and its version or none.
 */
function placeAt(address) {
  const place = address.length > 1 ? document.getElementById(decodeURIComponent(address.slice(1))) : null;
  return { place, version: versionAt(address) ?? versionHolding(place) };
}

/* A link to a version's address, or to anything among the answers of one
   version, shows that version first and then brings the place into view. The
   browser has already tried to scroll to it by then, and failed where it was
   hidden. A place below the folder is shown without the fade, because the
   panel takes its new height when a fade ends and would move that place
   whilst the page scrolls to it. Picking a tab writes its address without this
   event, so a tab never scrolls the page. */
window.addEventListener("hashchange", () => {
  const { place, version } = placeAt(location.hash);
  if (version) {
    showVersion(version, place === version.block);
    place.scrollIntoView();
  }
});

/* The page opens with the version its address names, and otherwise with the
   first, and the answers follow the version from then on. */
const opening = placeAt(location.hash);
document.querySelector("[data-answers-for]").parentElement.toggleAttribute("data-follows-version", true);
showVersion(opening.version ?? versions[0], false);
new ResizeObserver(keepTabsInView).observe(versionList);
if (opening.version) {
  opening.place.scrollIntoView({ behavior: "instant" });
}

/* --- the answers ----------------------------------------------------------

   Each question is a details element, which opens and closes without any of
   this. What the script adds is the movement: the answer's height travels
   rather than jumping, which a stylesheet cannot do in WebKit, because WebKit
   does not interpolate a height to auto. The movement runs on the browser's
   own timeline and takes the page's own duration and easing. */

/**
 * Opens or closes one answer by moving its height from where it stands to
 * where it is going.
 *
 * The movement starts from the height the answer has at that moment, so a
 * click in the middle of a movement turns it round from wherever it has got
 * to. A
 * closing answer stays open until it has folded away, and data-closing says
 * in the meantime that it is on its way, which turns the caret back at once.
 *
 * @param {HTMLDetailsElement} answer The question and its answer.
 * @param {HTMLElement} body The part under the question that folds away.
 */
function fold(answer, body) {
  const closing = answer.open && !answer.hasAttribute("data-closing");
  // WebKit lays out the body of a closed details element at its full height,
  // so a closed answer starts from nothing rather than from what it reports.
  const from = answer.open ? body.getBoundingClientRect().height : 0;
  for (const running of body.getAnimations()) {
    running.cancel();
  }
  answer.open = true;
  answer.toggleAttribute("data-closing", closing);
  const to = closing ? 0 : body.getBoundingClientRect().height;

  body.style.overflow = "clip";
  const movement = body.animate([{ height: `${from}px` }, { height: `${to}px` }], pageMotion());
  movement.addEventListener("finish", () => {
    body.style.overflow = "";
    if (closing) {
      answer.open = false;
      answer.removeAttribute("data-closing");
    }
  });
}

for (const answer of document.querySelectorAll(".answer")) {
  const body = answer.querySelector(".answer__body");
  answer.querySelector(".answer__question").addEventListener("click", (event) => {
    event.preventDefault();
    fold(answer, body);
  });
}
