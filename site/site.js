const player = document.getElementById("player");
const film = player.querySelector(".film__video");
const powerButton = document.getElementById("player-power");

const POWER_ON_AFTER = { play: true, playing: true, pause: false, ended: false, emptied: false };

const PLAY_EVENT = "Play film";

function showPower(on) {
  powerButton.setAttribute("aria-pressed", String(on));
}

function pressPower() {
  if (film.paused) {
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

film.addEventListener("play", () => window.umami?.track(PLAY_EVENT), { once: true });

film.addEventListener("ended", () => film.load());

function releaseApi(repository) {
  return `https://api.github.com/repos/${repository}/releases/latest`;
}

const BYTES_PER_MEGABYTE = 1000 * 1000;

async function showRelease(version) {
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
  } finally {
    version.loadingRelease = false;
  }
}

function pageMotion() {
  const motion = getComputedStyle(document.documentElement);
  return {
    duration: parseFloat(motion.getPropertyValue("--duration")),
    easing: motion.getPropertyValue("--ease").trim(),
  };
}

const versionList = document.querySelector("[data-versions]");

const versionFolder = versionList.closest(".folder");

const versions = [...versionList.querySelectorAll(".folder__tab")].map((tab) => ({
  tab,
  block: document.getElementById(tab.hash.slice(1)),
  address: tab.hash,
  loadingRelease: false,
  refreshAt: 0,
}));

const TAB_MOVES = {
  ArrowLeft: (index, count) => (index - 1 + count) % count,
  ArrowRight: (index, count) => (index + 1) % count,
  Home: () => 0,
  End: (index, count) => count - 1,
};

const versionOnly = [...document.querySelectorAll("[data-for-version]")];

function versionHolding(element) {
  const part = element?.closest("[data-for-version]");
  return versions.find((version) => version.block.id === part?.dataset.forVersion);
}

const lessMotion = matchMedia("(prefers-reduced-motion: reduce)");

let shownVersion = null;

let switchFades = [];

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

function pickVersion(picked) {
  showVersion(picked, true);
  history.replaceState(null, "", picked.address);
}

function versionAt(address) {
  return versions.find((version) => version.address === address);
}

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

function keepTabsInView() {
  const above = shownVersion.block.getBoundingClientRect().top - versionFolder.getBoundingClientRect().top;
  for (const version of versions) {
    version.block.style.scrollMarginTop = `${above}px`;
  }
}

function placeAt(address) {
  let id;
  try {
    id = decodeURIComponent(address.slice(1));
  } catch {
    return { place: null, version: undefined };
  }
  const place = id ? document.getElementById(id) : null;
  return { place, version: versionAt(address) ?? versionHolding(place) };
}

window.addEventListener("hashchange", () => {
  const { place, version } = placeAt(location.hash);
  if (version) {
    showVersion(version, place === version.block);
    place.scrollIntoView();
  }
});

const opening = placeAt(location.hash);
for (const group of document.querySelectorAll(".version[data-for-version]")) {
  group.parentElement.toggleAttribute("data-follows-version", true);
}
showVersion(opening.version ?? versions[0], false);
new ResizeObserver(keepTabsInView).observe(versionList);
if (opening.version) {
  opening.place.scrollIntoView({ behavior: "instant" });
}

function fold(answer, body) {
  const closing = answer.open && !answer.hasAttribute("data-closing");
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
