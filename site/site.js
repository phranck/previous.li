/* Three of the things on this page that do anything: the film's player,
   saying which release each download fetches, and folding the answers under
   their questions. Copying a command is site/copy.js, which this page loads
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

/* --- the answers ----------------------------------------------------------

   Each question is a details element, which opens and closes without any of
   this. What the script adds is the movement: the answer's height travels
   rather than jumping, which a stylesheet cannot do in WebKit, because WebKit
   does not interpolate a height to auto. The movement runs on the browser's
   own timeline and takes the page's own duration and easing, which
   motion.css states and shortens for somebody who asked for less motion. */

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

  const motion = getComputedStyle(document.documentElement);
  body.style.overflow = "clip";
  const movement = body.animate([{ height: `${from}px` }, { height: `${to}px` }], {
    duration: parseFloat(motion.getPropertyValue("--duration")),
    easing: motion.getPropertyValue("--ease").trim(),
  });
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
