const frame = document.querySelector("iframe");
const output = document.querySelector("pre");
const widths = [348, 349, 350, 639, 640, 641, 719, 720, 721, 850, 851, 852, 1440];

function check(condition, message) {
  if (!condition) throw new Error(message);
}

// Runs inside each scripted fixture before application code.
function mocks(mode, hash) {
  window.eventsSeen = [];
  window.requests = [];
  window.errors = [];
  addEventListener("error", event => errors.push(event.message));
  addEventListener("unhandledrejection", event => errors.push(String(event.reason)));
  if (mode !== "offline") window.umami = { track: event => eventsSeen.push(event) };
  Object.defineProperty(navigator, "clipboard", {
    value: { async writeText(text) {
      if (window.deny) throw new Error("Denied");
      window.copied = text;
    } },
  });
  if (mode === "refused") {
    HTMLMediaElement.prototype.play = async () => { throw new Error("Playback refused"); };
  }
  if (hash) history.replaceState(null, "", hash);
  window.fetch = async url => {
    requests.push(url);
    if (mode === "offline") throw new Error("Offline");
    if (mode === "http" || window.unavailable) return new Response("", { status: 503 });
    if (mode === "json") return new Response("{");
    return Response.json({
      tag_name: window.tag ?? "v1.2.3",
      published_at: mode === "date" ? null : "2026-03-10T12:00:00Z",
      assets: mode === "missing" ? [] : [{ name: "previously-raspberry-pi.img.xz", size: 12500000 }],
    });
  };
}

async function openPage(page, mode, hash = "") {
  frame.width = 1440;
  frame.sandbox = mode === "native" ? "allow-same-origin" : "allow-scripts allow-same-origin";
  const loaded = new Promise(resolve => frame.onload = resolve);
  const init = '<base href="about:srcdoc"><meta http-equiv="Content-Security-Policy" ' +
    'content="default-src \'none\'; script-src file: \'unsafe-inline\'; style-src \'unsafe-inline\'; ' +
    'font-src data:; img-src file: data:; media-src file:">' +
    '<script>(' + mocks + ')("' + mode + '","' + hash + '")</script>';
  frame.srcdoc = fixtures[page].replace("<head>", () => "<head>" + init);
  await loaded;
  const w = frame.contentWindow;
  const d = w.document;
  await d.fonts.ready;
  check(mode === "native" ? !w.requests : !!w.requests, "script isolation");
  const all = selector => [...d.querySelectorAll(selector)];
  const one = selector => d.querySelector(selector);
  return { w, d, all, one };
}

async function layout({ w, d, all }, page, mode) {
  const heights = [];
  for (const width of widths) {
    frame.width = width;
    frame.getBoundingClientRect();
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    await d.fonts.ready;
    check(w.innerWidth === width, "viewport " + width);
    check(d.documentElement.scrollWidth <= width, page + " overflow " + width);
    heights.push(d.documentElement.scrollHeight);
  }
  check([...d.fonts].some(font => font.status === "loaded"), "fonts");
  check(all("img").every(img => img.loading === "lazy" || img.naturalWidth), "images");
  output.textContent += "\n" + page + " " + mode + " heights " + heights.join(" ");
}

async function settle(d) {
  d.body.getBoundingClientRect();
  await Promise.all(d.getAnimations().filter(a => a.effect.getTiming().iterations !== Infinity)
    .map(a => a.finished.catch(() => {})));
  await new Promise(resolve => requestAnimationFrame(resolve));
}

async function copies({ w, d, all }, count) {
  const labels = {
    command: "Copy install line",
    "command-bm": "Copy bare metal install line",
    "reset-command": "Copy reset command",
  };
  const buttons = all("[data-copy]");
  check(buttons.length === count, "copy count");
  for (const button of buttons) {
    const id = button.dataset.copy;
    const target = d.getElementById(id);
    const tab = target.closest("[data-answers-for], [role=tabpanel]");
    if (tab) d.getElementById((tab.id || tab.dataset.answersFor) + "-tab").click();
    const answer = target.closest("details");
    if (answer) answer.open = true;
    await settle(d);
    const event = labels[id] ?? "Copy SHA-256 of " + archiveLabel(id.slice(7));
    check(button.getClientRects().length && button.dataset.umamiEvent === event, id);
    for (const denied of [false, true, false]) {
      w.deny = denied;
      w.copied = null;
      w.getSelection().removeAllRanges();
      button.click();
      await new Promise(resolve => setTimeout(resolve, 0));
      const actual = denied ? w.getSelection().toString() : w.copied;
      check(actual && actual.trim() === target.textContent.trim(), "copy " + id);
      const glyph = button.querySelector("use").getAttribute("href");
      check(glyph.endsWith(denied ? "#copy" : "#check"), "glyph " + id);
      check(button.classList.contains("codebox__copy--copied") === !denied, "confirmation " + id);
    }
  }
  await new Promise(resolve => setTimeout(resolve, 1700));
  check(buttons.every(b => b.querySelector("use").getAttribute("href").endsWith("#copy")), "reset");
}

function archiveLabel(stem) {
  const [system, version] = stem.split("-");
  if (system === "openstep") return "OPENSTEP " + version;
  if (version === "3.3") return "NEXTSTEP 3.3";
  if (version === "3.2") return "NeXTSTEP 3.2";
  return "NeXTStep " + version;
}

function downloads({ all, d }, page) {
  const home = page === "home";
  const links = all("a.button[data-umami-event]");
  const expected = home ? ["previously", "previously-bm"].map(repo =>
    "https://github.com/phranck/" + repo + "/releases/latest/download/" + repo + ".rpi-imager-manifest")
    : fixtures.files.map(file => "systems/" + file.name);
  check(links.length === (home ? 2 : 6), "download count");
  links.forEach((link, index) => {
    const event = home ? ["Download for Imager", "Download bare metal for Imager"][index]
      : "Download " + archiveLabel(fixtures.files[index].name.slice(0, -3));
    check(link.getAttribute("href") === expected[index] &&
      link.dataset.umamiEvent === event, "download " + index);
    if (!home) {
      const file = fixtures.files[index];
      const code = d.getElementById("sha256-" + file.name.slice(0, -3));
      check(link.hasAttribute("download") && code.textContent === file.sha256, file.name);
    }
  });
}

function homeMetadata({ all }) {
  const apps = all('script[type="application/ld+json"]').map(script => JSON.parse(script.textContent));
  for (const app of apps) {
    // Reproduce Safari's top-level lookup (WebKit bug 255764).
    check(app["@context"].toLowerCase() === "https://schema.org", "JSON-LD context");
    check(app["@type"] === "SoftwareApplication", "JSON-LD type");
  }
  check(apps.length === 2 && apps[0].url === "https://previous.li/#install-os" &&
    apps[1].url === "https://previous.li/#install-bm", "JSON-LD applications");
}

async function installation({ w, d, all, one }, native) {
  const tabs = all(".folder__tab");
  check(tabs.length === 2 && all("details.answer").length === 21, "tabs and answers");
  const video = one("video");
  const power = one("#player-power");
  check(video.controls === native && power.hidden === native, "film controls");
  check(video.poster && video.preload === (native ? "metadata" : "none"), "film preload");
  if (!native) check(video.readyState === 0, "film before play");
  check(one('img[src*="shots/workspace.png"]').loading === "lazy", "lazy workspace");
  const shared = all("details.answer").filter(a => !a.closest("[data-answers-for]"));
  check(shared.length === 1, "shared FAQ");
  for (const [index, id] of ["install-os", "install-bm"].entries()) {
    const tab = tabs[index];
    if (native) {
      check(tab.getAttribute("href") === "#" + id, "native anchor");
    } else {
      tab.click();
      await settle(d);
      check(d.getElementById(tabs[1 - index].getAttribute("aria-controls")).hidden, "inactive panel");
      check(all("[data-answers-for]:not([hidden])").length === 1, "inactive FAQs");
      check(w.location.hash === "#" + id && tab.ariaSelected === "true", id);
    }
    check(d.getElementById(id).getClientRects().length, "visible " + id);
    const answers = all('[data-answers-for="' + id + '"] details');
    if (index === 1) answers.push(...shared);
    check(answers.length === 11 - index, "FAQ count " + id);
    for (const open of [true, false]) {
      for (const answer of answers) {
        check(answer.getClientRects().length, "hidden answer");
        answer.querySelector("summary").click();
      }
      await settle(d);
      check(answers.every(a => a.open === open && !a.hasAttribute("data-closing")), "FAQ " + id);
    }
  }
  if (native) return;
  for (const [key, index] of Object.entries({
    ArrowRight: 0, ArrowLeft: 1, Home: 0, End: 1, Enter: 1, " ": 1,
  })) {
    const active = one('[aria-selected="true"]');
    active.focus();
    active.dispatchEvent(new w.KeyboardEvent("keydown", { key, bubbles: true }));
    await settle(d);
    check(d.activeElement === tabs[index] && tabs[index].ariaSelected === "true" &&
      tabs[index].tabIndex === 0 && tabs[1 - index].tabIndex === -1, key);
  }
  // Exercise the real power handler without requiring autoplay permission.
  let paused = true;
  Object.defineProperty(video, "paused", { get: () => paused });
  video.play = async () => { paused = false; video.dispatchEvent(new w.Event("play")); };
  video.load = () => { paused = true; video.dispatchEvent(new w.Event("emptied")); };
  for (const action of ["start", "stop", "start", "ended"]) {
    if (action === "ended") video.dispatchEvent(new w.Event("ended"));
    else power.click();
    check(power.ariaPressed === String(action === "start"), action);
  }
  check(w.eventsSeen.join() === "Play film", "film tracking");
}

async function errorPaths() {
  const { w, d, one } = await openPage("home", "refused", "#%E0%A4%A");
  check(one("#install-os-tab").ariaSelected === "true" && one("#install-bm").hidden,
    "malformed opening hash");

  const power = one("#player-power");
  power.click();
  await settle(d);
  check(power.ariaPressed === "false" && !w.eventsSeen.length, "refused playback");
  const film = one("video");
  film.play = async () => film.dispatchEvent(new w.Event("play"));
  power.click();
  check(power.ariaPressed === "true" && w.eventsSeen.join() === "Play film", "retry playback");

  for (const hash of ["#install-bm", "#%", "#install-os"]) {
    const changed = new Promise(resolve => w.addEventListener("hashchange", resolve, { once: true }));
    w.location.hash = hash;
    await changed;
    await settle(d);
    const expected = hash === "#%" ? "#install-bm" : hash;
    check(one(expected + "-tab").ariaSelected === "true", "navigation " + hash);
  }
  check(!w.errors.length, w.errors.join());
}

async function releases() {
  const urls = ["previously", "previously-bm"].map(repo =>
    "https://api.github.com/repos/phranck/" + repo + "/releases/latest");
  const date = new Date("2026-03-10T12:00:00Z").toLocaleDateString("en-GB", {
    day: "numeric", month: "short", year: "numeric",
  });
  const expected = ["Previously 1.2.3 · 13 MB · " + date, "Previously on bare metal 1.2.3 · " + date];
  for (const mode of ["ok", "offline", "http", "json", "missing", "date"]) {
    const first = mode === "ok" ? 0 : 1;
    const hash = first ? "#install-bm" : "#install-os";
    const context = await openPage("home", mode, hash);
    const { w, d, one, all } = context;
    const tabs = all(".folder__tab");
    const lines = all(".download__release");
    check(one(hash + "-tab").ariaSelected === "true" && !one(hash).hidden, hash);
    check(w.requests.join() === urls[first], hash + " requested " + w.requests.join());
    check(lines[1 - first].hidden, "unselected release");
    tabs[1 - first].click();
    tabs[1 - first].click(); // Same lookup still in flight.
    await settle(d);
    check(w.requests.join() === [urls[first], urls[1 - first]].join(), "second channel");
    lines.forEach((line, index) => {
      const shown = mode === "ok" || (mode === "missing" && index === 1);
      check(shown ? !line.hidden && line.textContent === expected[index] : line.hidden, mode + index);
    });
    if (mode === "ok") {
      tabs[0].click();
      check(w.requests.length === 2, "cached release");
      const later = w.Date.now() + 61000;
      w.Date.now = () => later;
      w.tag = "v2.0.0";
      for (const index of [1, 0]) {
        tabs[index].click();
        await settle(d);
        check(lines[index].textContent === expected[index].replace("1.2.3", "2.0.0"), "refresh " + index);
      }
      check(w.requests.join() === [...urls, urls[1], urls[0]].join(), "refresh both channels");
      w.Date.now = () => later + 61000;
      w.unavailable = true;
      tabs[1].click();
      await settle(d);
      check(lines[1].hidden, "expired release during outage");
      w.unavailable = false;
      tabs[1].click();
      await settle(d);
      check(!lines[1].hidden, "release after recovery");
    }
    downloads(context, "home");
    if (mode === "offline") one("video").dispatchEvent(new w.Event("play"));
    check(!w.errors.length, w.errors.join());
  }
}

async function run() {
  output.textContent = navigator.userAgent + "\nWidths " + widths.join(" ");
  for (const page of ["home", "archives"]) {
    for (const mode of ["native", "ok"]) {
      const context = await openPage(page, mode);
      await layout(context, page, mode);
      downloads(context, page);
      if (page === "home") {
        homeMetadata(context);
        await installation(context, mode === "native");
      }
      if (mode === "ok") {
        await copies(context, page === "home" ? 3 : 6);
        check(!context.w.errors.length, context.w.errors.join());
      }
    }
  }
  await releases();
  await errorPaths();
  output.textContent += "\nPASS";
}

run().catch(error => { output.textContent += "\nFAIL " + error + "\n" + error.stack; });
