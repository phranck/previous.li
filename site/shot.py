#!/usr/bin/env python3
"""Takes the pictures of the admin tool that this page and its film show.

    python3 shot.py shoot url out.png
    python3 shot.py open [url]
    python3 shot.py size
    python3 shot.py window name [out.png]
    python3 shot.py desk [out.png]

`shoot` takes the page's own picture, such as shots/workspace-bm.png, in
WebKit, the engine of Safari, through Playwright and without a window. It
lays the desk out the way ARRANGEMENT says and writes the picture at 2240 by
1664: 1120 by 832 points, which is what a NeXT MegaPixel Display held, at two
device pixels to the point, which is what a Mac's display draws. The page
shows the picture at 1120, so such a display draws it one for one. Where the
admin keeps its readings behind the password, as the one of Previously on
bare metal does, PASSWORD_VARIABLE holds it, and the picture is taken signed
in. shots/refresh.py runs `shoot` for each version after each release.

`open` starts a Chrome of its own for the film, on its own profile and
without a window, and pins the page at 1120 by 832. `window` then takes one
window by its name in the admin, such as files or info, with nothing of the
desk around it and four device pixels to each of NeXTSTEP's own. `desk` takes
the desk with every window hidden. The film is made of both. They run in
Chrome because its DevTools protocol sets the device pixels to the point.

`shoot` needs Playwright and its WebKit, and the Chrome commands need
websocket-client:

    python3 -m venv .venv && .venv/bin/pip install playwright websocket-client
    .venv/bin/python -m playwright install webkit
    .venv/bin/python site/shot.py open
"""

import asyncio
import base64
import contextlib
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).parent

#: A Chrome of its own, so nothing here reaches the one somebody is using.
PORT = 9333
PROFILE = "/tmp/chrome-shot-profile"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

#: The environment variable that holds the admin's password, where the admin
#: keeps its readings behind it, under the name the test tools of
#: phranck/previously-bm read it from as well. Unset, the picture is taken without signing
#: in, which the admin of Previously for Raspberry Pi OS allows.
PASSWORD_VARIABLE = "PRVSLY_ADMIN_PASSWORD"

#: The loopback address the relay to the admin listens on.
LOOPBACK = "127.0.0.1"

#: Where the admin takes the password and answers with a session cookie, the
#: admin's own route in admin/interface/app/panels.js of phranck/previously.
SESSION_ROUTE = "api/session"

#: How long the panes the arrangement has just shown take to load their
#: pictures, such as the mark beside a system that is here, in seconds.
PICTURES_SECONDS = 1

#: The NeXT MegaPixel Display, and two device pixels to the point.
WIDTH, HEIGHT, SCALE = 1120, 832, 2

#: Where the admin answers for the film's commands, which is what the page's
#: own address bar shows.
ADMIN = "http://next.local:8810/"

#: Where each window of the page's picture stands, in the desk's own points,
#: from the back to the front, so the last one is the key window. The names
#: are the admin's own: `info` is About for the emulated machine, and `pi` is
#: the window titled Info, which is about the Raspberry Pi. phranck's own desk
#: of 27 October 2026 is the model, pushed together to fit the MegaPixel
#: Display: the Config Editor and Activity Monitor down the right under the
#: dock, Activity Monitor over the Config Editor, About and Info along the
#: top, Preferences on the left, and the File Viewer in front of them as the
#: key window.
ARRANGEMENT = {
    "pi": {"x": 569, "y": 5},
    "info": {"x": 162, "y": 5},
    "preferences": {"x": 5, "y": 235},
    "editor": {"x": 643, "y": 141},
    # On the floor of the display, 359 points tall.
    "activity": {"x": 643, "y": 473},
    # 442 points is the narrowest that holds the machines three to a row, as
    # phranck's desk shows them, and four more keep the third row in.
    "files": {"x": 187, "y": 268, "w": 446, "h": 557},
}

#: JavaScript that raises the windows in the order ARRANGEMENT gives them, so
#: the last is in front and is the key window.
RAISED_IN_ORDER = (f"for (const name of {json.dumps(list(ARRANGEMENT))}) "
                   "document.querySelector(`nx-window[name=\"${name}\"]`)?.raise();")

#: The Preferences module the picture shows, by its `value` in the admin.
MODULE = "notifications"

#: The folder the File Viewer shows, by its path in the admin's tree, and the
#: machine the Config Editor is opened on, by its name in that folder.
PLACE = "/Machines/System"
EDITED = "NeXTcube"

#: Where the admin keeps the desk, how large it draws it, and which folder the
#: File Viewer stands in, in the browser's localStorage. All three are the
#: admin's own keys, in design/kit/desk.js, admin/interface/app/size.js and
#: admin/interface/app/viewer.js of phranck/previously. The folder is written
#: there rather than reached by double clicks, because opening one waits on an
#: animation that a browser window behind others never finishes. `shoot_page`
#: checks that the windows stand where it put them, so a key the admin has
#: renamed stops it with a message rather than taking a picture of some other
#: desk.
DESK_KEY = "nextstep-workspace:v4"
SIZE_KEY = "previously:size"
PLACE_KEY = "previously:place"

#: How long the admin takes after loading to fill its windows with what the
#: Pi answers, in seconds.
READINGS_SECONDS = 3

#: How long Activity Monitor runs before the picture is taken, in seconds: as
#: long as its load chart takes to fill, a column every five seconds for its
#: 36 columns, so neither chart stands half empty.
ACTIVITY_SECONDS = 180

#: Device pixels a side for each of NeXTSTEP's own pixels in a single window.
#: The film zooms into a window until its pixels show, and a whole number
#: keeps every one of them the same square.
DEVICE_PIXELS_PER_NEXT_PIXEL = 4


#: How long to wait for Chrome to answer with a tab, as tries half a second
#: apart.
WAIT_TRIES = 60


def chrome_page():
    """The tab this drives, which is the only one in that Chrome.

    Returns:
        The tab, or None while the Chrome on the port answers without one,
        which it does for a moment after it starts.

    Raises:
        OSError: while nothing answers on the port.
    """
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json") as answer:
        for target in json.load(answer):
            if target["type"] == "page":
                return target
    return None


def page_target():
    """The tab this drives, for a command that cannot go on without it."""
    target = chrome_page()
    if target is None:
        raise SystemExit("no page in the Chrome on that port")
    return target


def answering():
    """Whether a Chrome answers on the port at all, with a tab or without."""
    try:
        chrome_page()
    except OSError:
        return False
    return True


def waited_for_page():
    """Waits until the Chrome on the port answers with a tab.

    Returns:
        Whether it did within WAIT_TRIES tries. A Chrome that is not listening
        yet and one that listens before its first tab exists are both waited
        for, because both are a Chrome still starting.
    """
    for _ in range(WAIT_TRIES):
        with contextlib.suppress(OSError):
            if chrome_page() is not None:
                return True
        time.sleep(0.5)
    return False


def talk(commands):
    """Sends commands to the page and returns each result, in order."""
    # Imported here, because only the Chrome commands need it and `shoot`
    # runs without it.
    import websocket

    socket = websocket.create_connection(page_target()["webSocketDebuggerUrl"],
                                         suppress_origin=True, timeout=30)
    results = []
    try:
        for number, (method, params) in enumerate(commands, start=1):
            socket.send(json.dumps({"id": number, "method": method, "params": params}))
            while True:
                answer = json.loads(socket.recv())
                if answer.get("id") == number:
                    results.append(answer.get("result", answer.get("error")))
                    break
    finally:
        socket.close()
    return results


def pin(scale=SCALE):
    """The command that holds the page at the display's size.

    Sent before every other one, because a reload or a new tab drops it and a
    picture taken without it is whatever the window happened to be.

    Args:
        scale: Device pixels to the point. The page's own picture is taken at
            SCALE, a single window at whatever gives it whole NeXTSTEP pixels.
    """
    return ("Emulation.setDeviceMetricsOverride",
            {"width": WIDTH, "height": HEIGHT, "deviceScaleFactor": scale, "mobile": False})


def evaluate(expression, scale=SCALE):
    """Runs JavaScript in the page and returns what it comes to.

    Args:
        expression: An expression, or a promise, whose value is plain data.
        scale: Device pixels to the point while it runs, as for pin.
    """
    result = talk([pin(scale), ("Runtime.evaluate",
                                {"expression": expression, "returnByValue": True,
                                 "awaitPromise": True})])[1]
    if "exceptionDetails" in result:
        raise SystemExit(result["exceptionDetails"].get("text", "the page refused it"))
    return result["result"].get("value")


def picture(destination, scale=SCALE, clip=None):
    """Takes the page, or one rectangle of it, out of the page as a PNG.

    Args:
        destination: Where the PNG goes.
        scale: Device pixels to the point, as for pin.
        clip: A rectangle in the page's points, or None for all of it. It has
            to lie inside the display, since nothing outside it is drawn.
    """
    params = {"format": "png", "captureBeyondViewport": False}
    if clip:
        params["clip"] = {**clip, "scale": 1}
    result = talk([pin(scale), ("Page.captureScreenshot", params)])
    written(destination, base64.b64decode(result[1]["data"]))


def written(destination, png):
    """Writes a picture and says what to run over it before it is committed."""
    destination.write_bytes(png)
    print(f"{destination} written. Run `oxipng -o 4 --strip safe` over it, "
          f"which takes about a fifth off and changes no pixel.")


#: Hides the desk around a window for as long as the window is being taken:
#: the menus, the dock, the floor, and a panel asking for the password.
HIDE_THE_DESK = "nx-menu, nx-dock, nx-floor, nx-ask { visibility: hidden !important; }"

#: Hides every window, which leaves the desk itself.
HIDE_THE_WINDOWS = "nx-window, nx-ask { visibility: hidden !important; }"


def styled(rule):
    """JavaScript that adds a style rule to the page for one picture.

    Removed again by `UNSTYLED`. A rule rather than a style on each element,
    so taking it away leaves every element exactly as it was.
    """
    return (f"(() => {{ const style = document.createElement('style'); style.id = 'shot-style';"
            f" style.textContent = {json.dumps(rule)}; document.head.append(style); }})()")


UNSTYLED = "(() => { document.getElementById('shot-style')?.remove(); })()"


def shoot_window(name, destination):
    """Takes one of the admin's windows by itself, with nothing of the desk.

    The window is opened, raised and moved to the top left corner, with the
    desk around it hidden, and then put back where it was, and closed again
    if it was closed. The admin remembers where its windows are, and opening
    one writes that down before it moves, so the arrangement `arrange` made
    survives.

    The admin draws its desk larger with CSS zoom, and keeps its lines one
    CSS pixel wide so they stay sharp on a screen. At any zoom but 1 such a
    line is not a whole NeXTSTEP pixel, so the zoom is set to 1 while the
    window is taken, and every NeXTSTEP pixel comes out as exactly
    DEVICE_PIXELS_PER_NEXT_PIXEL device pixels a side.

    Args:
        name: The window's name in the admin, such as "files" or "info".
        destination: Where the PNG goes.
    """
    scale = DEVICE_PIXELS_PER_NEXT_PIXEL
    evaluate(styled(HIDE_THE_DESK), scale)
    try:
        box = evaluate(f"""(() => {{
          const target = document.querySelector('nx-window[name="{name}"]');
          if (!target) return null;
          target.dataset.shotClosed = target.hidden;
          target.open();
          target.raise();
          document.body.dataset.shotZoom = document.body.style.zoom;
          document.body.style.zoom = "1";
          target.dataset.shotPlace = JSON.stringify([target.style.left, target.style.top]);
          target.style.left = "0px";
          target.style.top = "0px";
          const {{ x, y, width, height }} = target.getBoundingClientRect();
          return {{ x, y, width, height }};
        }})()""", scale)
        if box is None:
            raise SystemExit(f"the admin has no window named {name}")
        if box["x"] + box["width"] > WIDTH or box["y"] + box["height"] > HEIGHT:
            raise SystemExit(f"{name} is larger than the display, at {box['width']} by {box['height']}")
        picture(destination, scale, box)
    finally:
        evaluate(f"""(() => {{
          const target = document.querySelector('nx-window[name="{name}"]');
          if (target?.dataset.shotPlace) {{
            [target.style.left, target.style.top] = JSON.parse(target.dataset.shotPlace);
            delete target.dataset.shotPlace;
          }}
          if (target?.dataset.shotClosed === "true") target.close();
          delete target?.dataset.shotClosed;
          if (document.body.dataset.shotZoom !== undefined) {{
            document.body.style.zoom = document.body.dataset.shotZoom;
            delete document.body.dataset.shotZoom;
          }}
        }})()""")
        evaluate(UNSTYLED)


def shoot_desk(destination):
    """Takes the desk with every window hidden: the workspace, the menu, the
    dock and the floor, at the size of the page's own picture."""
    evaluate(styled(HIDE_THE_WINDOWS))
    try:
        picture(destination)
    finally:
        evaluate(UNSTYLED)


def thing_named(name):
    """JavaScript for the File Viewer's icon of that name, or null.

    The last one of the name, because the shelf and the path at the top of
    the viewer show things as well, and the machine to edit is the one in the
    browser under them.
    """
    return (f"[...document.querySelectorAll('#file-viewer nx-thing')]"
            f".filter((thing) => thing.textContent.trim() === {json.dumps(name)}).at(-1) ?? null")


#: How many bytes the relay moves at a time between the browser and the admin.
RELAY_CHUNK_BYTES = 65536

#: The program that opens each of the relay's connections to the admin:
#: macOS's own netcat, which reaches the local network from the shot job's
#: launchd daemon, where this Python does not, as long as this Python is
#: macOS's own /usr/bin/python3 (README.md says more).
NETCAT = "/usr/bin/nc"


async def piped(reader, writer):
    """Copies one direction of a connection until it ends, then closes it."""
    try:
        while data := await reader.read(RELAY_CHUNK_BYTES):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def relay(host, port, ready):
    """Serves a port on the loopback address that leads to host and port.

    Each connection to it is carried to the admin by a NETCAT of its own,
    which ends when either side closes.

    Args:
        host: The admin's host.
        port: The admin's port.
        ready: A list the loopback port is appended to once it listens.
    """
    async def connected(browser_reader, browser_writer):
        try:
            netcat = await asyncio.create_subprocess_exec(
                NETCAT, host, str(port), stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        except OSError:
            browser_writer.close()
            return
        sending = asyncio.ensure_future(piped(browser_reader, netcat.stdin))
        receiving = asyncio.ensure_future(piped(netcat.stdout, browser_writer))
        await asyncio.wait({sending, receiving}, return_when=asyncio.FIRST_COMPLETED)
        if netcat.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                netcat.kill()
        await asyncio.gather(sending, receiving, netcat.wait())

    server = await asyncio.start_server(connected, LOOPBACK, 0)
    ready.append(server.sockets[0].getsockname()[1])
    await server.serve_forever()


def relayed(url):
    """The address on the loopback interface that leads to the admin at url.

    WebKit loads its pages in a networking process of its own, which macOS
    keeps off the network where the Pis are on the MacServer, and the shot
    job's launchd daemon keeps this Python off it as well. A relay in a
    thread of this process carries the page's connections, HTTP and the
    admin's streams alike, each through a NETCAT, which reaches the Pis from
    there. The browser only ever reaches the loopback address, which local
    network privacy leaves alone.

    Args:
        url: Where the admin answers, such as http://next4.fritz.box:8810/.

    Returns:
        The same admin on the loopback address, ending in a slash.
    """
    parts = urllib.parse.urlsplit(url)
    ready = []
    threading.Thread(target=asyncio.run, args=(relay(parts.hostname, parts.port, ready),),
                     daemon=True).start()
    for _ in range(WAIT_TRIES):
        if ready:
            return f"http://{LOOPBACK}:{ready[0]}/"
        time.sleep(0.05)
    raise SystemExit("the relay to the admin did not start")


def signed_in(context, url):
    """Signs the browser in where PASSWORD_VARIABLE holds the password.

    The request shares its cookies with the page, so the session the admin
    answers with is the page's as well. It names the admin's own page as its
    Origin, which the admin asks of every POST.

    Args:
        context: The Playwright browser context the page will load in.
        url: Where the admin answers, ending in a slash.
    """
    password = os.environ.get(PASSWORD_VARIABLE)
    if not password:
        return
    answer = context.request.post(url + SESSION_ROUTE, data={"password": password},
                                  headers={"Origin": url.rstrip("/")})
    if not answer.ok:
        raise SystemExit(f"the admin refused the sign-in with {answer.status}: {answer.text()}")


def shoot_page(url, destination):
    """Lays the desk out the way the page's picture has it, and takes it.

    The admin draws its desk from what the browser remembers, so the
    arrangement is written there and the page loaded again: every window in
    ARRANGEMENT open where it says, the desk at 100%, which is NeXTSTEP's own
    size, the File Viewer in PLACE, and the last window in front. Preferences
    shows MODULE, and the Config Editor is opened on EDITED, which is what the
    admin does with a machine carried into it. Activity Monitor then runs for
    ACTIVITY_SECONDS, and its rows of lamps are shown at their reading before
    the picture, so the picture does not depend on how far an animation got.

    The browser reaches the admin through `relayed`, which says why.

    Args:
        url: Where the admin answers, ending in a slash.
        destination: Where the PNG goes.
    """
    # Imported here, because only `shoot` needs it and the film's commands
    # run without it.
    from playwright.sync_api import sync_playwright

    desk = {name: {"open": True, **place} for name, place in ARRANGEMENT.items()}
    desk["desk"] = {"front": list(ARRANGEMENT)[-1]}
    url = relayed(url)
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        try:
            context = browser.new_context(viewport={"width": WIDTH, "height": HEIGHT},
                                          device_scale_factor=SCALE)
            signed_in(context, url)
            page = context.new_page()
            page.goto(url)
            page.evaluate(f"""(() => {{
              localStorage.setItem({json.dumps(SIZE_KEY)}, "1");
              localStorage.setItem({json.dumps(DESK_KEY)}, {json.dumps(json.dumps(desk))});
              localStorage.setItem({json.dumps(PLACE_KEY)}, {json.dumps(json.dumps(PLACE))});
            }})()""")
            page.reload()
            waited_for(page, f"Boolean({thing_named(EDITED)})",
                       f"the File Viewer shows no machine named {EDITED} in {PLACE}")
            time.sleep(READINGS_SECONDS)

            page.evaluate(f"""document.querySelector(
              'nx-window[name="preferences"] .module[value={json.dumps(MODULE)}]')?.click()""")
            page.evaluate(f"""document.querySelector('nx-window[name="editor"]').dispatchEvent(
              new CustomEvent("nx-choose", {{
                bubbles: true, detail: {{ value: {thing_named(EDITED)}.getAttribute("value") }} }}))""")
            waited_for(page, "!document.querySelector('nx-window[name=\"editor\"]').hidden",
                       f"the Config Editor did not open on {EDITED}")
            # The editor comes to the front as it opens, over Activity Monitor
            # and the File Viewer, so the order is set again at once rather
            # than only before the picture.
            time.sleep(PICTURES_SECONDS)
            page.evaluate(f"(() => {{ {RAISED_IN_ORDER} }})()")
            time.sleep(ACTIVITY_SECONDS)

            astray = page.evaluate(f"""(() => {{
              for (const row of document.querySelectorAll('nx-window[name="activity"] nx-leds')) {{
                row.shown = row.held() ?? 0;
                row.draw();
              }}
              const places = {json.dumps(ARRANGEMENT)};
              {RAISED_IN_ORDER}
              return Object.entries(places).filter(([name, place]) => {{
                const target = document.querySelector(`nx-window[name="${{name}}"]`);
                return !target || target.hidden
                  || target.offsetLeft !== place.x || target.offsetTop !== place.y
                  || (place.w && target.offsetWidth !== place.w)
                  || (place.h && target.offsetHeight !== place.h);
              }}).map(([name]) => name);
            }})()""")
            if astray:
                raise SystemExit(f"not where ARRANGEMENT puts them: {', '.join(astray)}")
            time.sleep(PICTURES_SECONDS)
            written(destination, page.screenshot())
        finally:
            browser.close()


def waited_for(page, expression, failure):
    """Waits until an expression in the page comes to true.

    Args:
        page: The Playwright page.
        expression: JavaScript whose value is true once the page is ready.
        failure: What to stop with where it never is, within WAIT_TRIES tries.
    """
    for _ in range(WAIT_TRIES):
        if page.evaluate(expression) is True:
            return
        time.sleep(0.5)
    raise SystemExit(failure)


def open_browser(url):
    # A second Chrome on a port one is already listening on starts without a
    # window and exits, which looks from here like the first one having died.
    # Headless, because everything it is asked for comes through the port and
    # a window would only take the screen of whoever runs it.
    already = answering()
    if not already:
        subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}",
                          f"--user-data-dir={PROFILE}", "--no-first-run",
                          "--no-default-browser-check", "--window-size=1400,1100",
                          "--window-position=40,40", url],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not waited_for_page():
        raise SystemExit("Chrome did not answer on its debugging port with a page")
    if already:
        talk([pin()])
        print(f"already open at {WIDTH}x{HEIGHT}, {SCALE} device pixels to the point")
        return
    time.sleep(2)
    talk([pin()])
    print(f"{url} at {WIDTH}x{HEIGHT}, {SCALE} device pixels to the point")


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "shoot"

    if what == "open":
        open_browser(sys.argv[2] if len(sys.argv) > 2 else ADMIN)

    elif what == "size":
        print(evaluate("[innerWidth, innerHeight, devicePixelRatio]"))

    elif what == "shoot" and len(sys.argv) > 3:
        shoot_page(sys.argv[2], pathlib.Path(sys.argv[3]))

    elif what == "window" and len(sys.argv) > 2:
        name = sys.argv[2]
        shoot_window(name, pathlib.Path(sys.argv[3]) if len(sys.argv) > 3 else pathlib.Path(f"{name}.png"))

    elif what == "desk":
        shoot_desk(pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("desk.png"))

    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
