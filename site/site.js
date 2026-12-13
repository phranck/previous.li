/* Four of the things on this page that do anything: the film's power
   button, saying which release each download fetches, showing the install
   steps, the cards and the answers of the version picked, and folding the
   answers under their questions. Copying a command is site/copy.js, which
   this page loads first. Everything else the page does is layout and a
   link. */

/* --- the film's power button ----------------------------------------------

   The film plays on a monitor drawn in the film itself, and the monitor's
   power button, which lies over the picture, is the film's one control. It
   latches: a press starts the film and the button stays in and lit, and once
   the film ends or a second press stops it, the button springs back out and
   goes dark. Without the script the button stays hidden and the browser's
   own controls stay on the film. */

const player = document.getElementById("player");
const film = player.querySelector(".film__video");
/** The power button in the bezel of the monitor the film plays on, which starts and stops the film. */
const powerButton = document.getElementById("player-power");

/**
 * Whether each of the film's events leaves the monitor switched on, which the
 * button shows by staying in and lit. The state is read from the film rather
 * than from a press, so the button follows whatever starts or stops it, and
 * loading the film again at its end or on a stop switches it off.
 */
const POWER_ON_AFTER = { play: true, playing: true, pause: false, ended: false, emptied: false };

/** What Umami counts the film's first start in a page view as. */
const PLAY_EVENT = "Play film";

/**
 * Shows the monitor switched on or off: the button in and lit, or out and dark.
 *
 * @param {boolean} on Whether the monitor is on.
 */
function showPower(on) {
  powerButton.setAttribute("aria-pressed", String(on));
}

/**
 * Starts a film that stands still, and stops a playing one. Stopping loads
 * the film again, which shows the poster at the start, as a monitor that is
 * switched off and on again would.
 */
function pressPower() {
  if (film.paused) {
    // A previous start can reject after a stop and a new start.
    film.play().catch(() => showPower(!film.paused));
  } else {
    film.load();
  }
}

film.controls = false;
powerButton.hidden = false;
powerButton.addEventListener("click", pressPower);
for (const [change, on] of Object.entries(POWER_ON_AFTER)) {
  film.addEventListener(change, () => showPower(on));
}

/* Umami counts how many visitors start the film, so only the first start of a
   page view is sent: a stop and a second start are the same visitor. The
   Copy buttons and the downloads are counted by their data-umami-event
   attribute, which Umami's script reads on every click. Its script loads
   deferred and a blocker may keep it away, so a missing umami sends
   nothing. */
film.addEventListener("play", () => window.umami?.track(PLAY_EVENT), { once: true });

/* At its end the film would stand on its last frame, the television switched
   off. Loading it again shows the poster, paused at the start, which is how a
   reload finds it. */
film.addEventListener("ended", () => film.load());

/* --- the newest releases --------------------------------------------------

   Each download points at the newest release of its version by an address
   that never changes, so it works without any of this. What the script adds
   beside it is which release that is, how large its image is where that is
   the whole download, and when it came out, read from the endpoint the admin
   of Previously for Raspberry Pi OS asks about releases as well.

   Each line names its repository in data-release-repository and the version
   in data-release-name. data-release-image names the image the size is read
   from. Previously on bare metal has none, because it offers six card images,
   one for each system, and they lie on previous.li's mirror rather than in
   the release. */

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
 * @param {object} version The selected install tab and its release state.
 * @returns {Promise<void>}
 */
async function showRelease(version) {
  // Share an in-flight lookup across rapid tab changes. Keep the rendered
  // result for one minute, matching GitHub's max-age for releases/latest.
  if (version.loadingRelease || Date.now() < version.refreshAt) {
    return;
  }
  version.loadingRelease = true;
  const line = version.block.querySelector(".download__release");
  line.hidden = true;
  const { releaseRepository, releaseName, releaseImage } = line.dataset;
  try {
    const answer = await fetch(releaseApi(releaseRepository), {
      headers: { Accept: "application/vnd.github+json" },
    });
    if (!answer.ok) {
      return;
    }
    const release = await answer.json();
    const published = new Date(release.published_at);
    if (typeof release.published_at !== "string" || !Number.isFinite(published.getTime())
        || typeof release.tag_name !== "string" || !release.tag_name.trim()) {
      return;
    }
    const parts = [`${releaseName} ${release.tag_name.replace(/^v/, "")}`];
    if (releaseImage) {
      const image = release.assets.find((asset) => asset.name === releaseImage);
      if (!Number.isSafeInteger(image?.size) || image.size <= 0) {
        return;
      }
      parts.push(`${Math.round(image.size / BYTES_PER_MEGABYTE)} MB`);
    }
    parts.push(published.toLocaleDateString("en-GB", {
      day: "numeric", month: "short", year: "numeric",
    }));
    line.textContent = parts.join(" · ");
    line.hidden = false;
    version.refreshAt = Date.now() + 60_000;
  } catch {
    // No network or no GitHub: the line stays away and the link stays.
  } finally {
    version.loadingRelease = false;
  }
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
   that is not picked, so the page shows one way of installing at a time. What
   holds for one version only further down follows the tabs: the admin's
   picture, the words of its caption that name the version, the cards about
   what it does to the Pi, and the answers. That of the version picked shows,
   with what holds for both, and that of the other version is hidden. Without
   the script the page shows the first version's picture, and every card and
   answer under a heading that names its version.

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
  loadingRelease: false,
  refreshAt: 0,
}));

/** Keys that move along a row of tabs, and where each one moves from the current tab. */
const TAB_MOVES = {
  ArrowLeft: (index, count) => (index - 1 + count) % count,
  ArrowRight: (index, count) => (index + 1) % count,
  Home: () => 0,
  End: (index, count) => count - 1,
};

/**
 * What holds for one version only, each naming its version's install block:
 * the admin's picture and the words of its caption that name the version, and
 * the groups of cards and of answers.
 */
const versionOnly = [...document.querySelectorAll("[data-for-version]")];

/**
 * The version a part of the page belongs to, for an element inside one.
 *
 * @param {Element | null} element Any element of the page, or none.
 * @returns {object | undefined} The version, or none where the element holds for both or lies elsewhere.
 */
function versionHolding(element) {
  const part = element?.closest("[data-for-version]");
  return versions.find((version) => version.block.id === part?.dataset.forVersion);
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
  showRelease(picked);
  for (const version of versions) {
    const isPicked = version === picked;
    version.tab.setAttribute("aria-selected", String(isPicked));
    version.tab.tabIndex = isPicked ? 0 : -1;
  }
  for (const part of versionOnly) {
    part.hidden = part.dataset.forVersion !== picked.block.id;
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
  let id;
  try {
    id = decodeURIComponent(address.slice(1));
  } catch {
    // A malformed escape names no place, just like an unknown fragment.
    return { place: null, version: undefined };
  }
  const place = id ? document.getElementById(id) : null;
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
   first, and the cards and the answers follow the version from then on. Their
   groups are the parts that are a .version, and each block that holds such
   groups is what site.css reads as following the version. */
const opening = placeAt(location.hash);
for (const group of document.querySelectorAll(".version[data-for-version]")) {
  group.parentElement.toggleAttribute("data-follows-version", true);
}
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
