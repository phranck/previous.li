#!/usr/bin/env python3
"""Brings the page's picture of each version's admin up to its newest release.

    python3 site/refresh_shots.py           looks, shoots and pushes
    python3 site/refresh_shots.py --local   the same without git, for a test
    python3 site/refresh_shots.py record bm|linux URL [--password-file FILE]
                                            [--board-from bm|linux]
                                            records a version's admin anew

The page shows one picture of the admin for each version of Previously, and
the install tab picked decides which. Each picture's <img> in index.html says
in data-release which release it shows. Each run asks GitHub for the newest
release of each version, and for a version whose picture shows an older one it
goes on in three steps:

  The interface  The release pins the admin's interface as its submodule
                 previously-admin. That commit is fetched, with the `web/`
                 folder a backend serves and the contract of what it answers.
  The shot       site/admin_replay.py serves that interface and answers it
                 from the version's recording in site/recordings/, and
                 site/shot.py takes the picture in WebKit without a window.
  The commit     The picture, and the page with its data-release and stamps,
                 are committed and pushed to main, which publishes the site.

No Raspberry Pi takes part. A recording that lacks a route the pinned
interface names, or that the interface asks for while the picture is taken,
stops the version, because the picture would show a desk with a gap in it.
A version whose GitHub does not answer is left for the next run. launchd
starts the job on the MacServer, as launchd/work.layered.previous-li-shots.plist
says, and README.md says how it is set up there.

`record` takes a version's recording from a running admin of that version: it
puts the pinned interface in front of the admin, takes a picture through it as
the job does, asks every route of the contract the picture did not ask, and
writes what the admin answered to the version's recording. `--board-from`
takes the board's readings from another version's recording, for an admin
recorded on a Mac, as `on_the_board` says.
"""

import contextlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass

from admin_replay import (CONTRACT, RECORDINGS, WEB, Recorder, Replay, contract_routes,
                          missing_routes, pinned_interface, read_recording, write_recording)

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
PAGE = ROOT / "index.html"
SHOTS = HERE / "shots"

#: The folder at which every version pins the admin's interface.
SUBMODULE = "previously-admin"

#: Where GitHub answers questions about repositories.
GITHUB_API = "https://api.github.com/"

#: The variable that may hold a GitHub token, which a workflow sets so its
#: questions do not share the limit of every runner that asks without one.
TOKEN_VARIABLE = "GH_TOKEN"

#: How long a question to GitHub or to an admin may take, in seconds.
ASK_SECONDS = 20

#: The digits a release starts with, such as 1.12.6 in 1.12.6+8.gfbec0b2,
#: which is how the admin of Previously for Raspberry Pi OS names a build.
RELEASE_DIGITS = re.compile(r"^v?(\d+(?:\.\d+)*)")

#: Where the admin takes a password and answers with a session cookie.
SESSION_ROUTE = "api/session"

#: The answers `on_the_board` takes whole from a Pi: Activity Monitor's
#: readings, and the notifications, which follow from the board's readings.
BOARD_ROUTES = ("GET /api/activity", "GET /api/activity/stream", "GET /api/notifications")

#: The readings of /api/pi that `on_the_board` takes from a Pi.
PI_READINGS = ("model", "board", "uptime_seconds", "temperature_c", "throttling",
               "emulator", "crashes", "disk", "memory")

#: The answers about the emulator that `on_the_board` changes, and the readings
#: of each that it takes from a Pi, where the emulator runs.
STATUS_ROUTES = ("GET /api/status",)
STATUS_READINGS = ("running", "console_active", "uptime_seconds", "boot")

#: What `ready` in /api/status is made of, all three for a Pi that is set up.
READY_PARTS = ("emulator", "system", "configuration")

#: The sound an admin that reads sound cards reports on a Pi with nothing
#: playing, as the tests of phranck/previously read it in admin/tests/test_pi.py.
QUIET_CARD = {"card": "vc4-hdmi-0", "playing": False}


@dataclass(frozen=True)
class Version:
    """One version of Previously.

    Attributes:
        key: What `record` and the recording's file name call it.
        repository: Its repository on GitHub, whose releases are its releases.
        product: What its admin names itself in /api/pi, which `record`
            checks, so a recording never comes from the other version.
        picture: The picture's file name in SHOTS, which index.html names.
        name: What the page calls the version, for the commit message.
    """

    key: str = ""
    repository: str = ""
    product: str = ""
    picture: str = ""
    name: str = ""

    @property
    def recording(self):
        """The file of the answers its picture is taken from."""
        return RECORDINGS / f"{self.key}.json"


#: Every version of Previously.
VERSIONS = (
    Version(key="linux", repository="phranck/previously", product="Previously",
            picture="workspace-linux.png", name="Previously for Raspberry Pi OS"),
    Version(key="bm", repository="phranck/previously-bm", product="Previously BM",
            picture="workspace-bm.png", name="Previously on bare metal"),
)


def release_of(text):
    """The release a version string names, as a tuple of numbers.

    Args:
        text: A tag such as v1.12.6, or what an admin reports, such as 0.2.2
            or 1.12.6+8.gfbec0b2.

    Returns:
        The numbers, such as (1, 12, 6), or None where the text names none.
    """
    match = RELEASE_DIGITS.match(text or "")
    return tuple(int(part) for part in match.group(1).split(".")) if match else None


def release_attribute(version):
    """A pattern for the data-release of a version's picture in index.html,
    split into what stands before the release, the release, and the quote."""
    return re.compile(rf'(<img src="site/shots/{re.escape(version.picture)}[^>]*?data-release=")'
                      r'([^"]*)(")')


def shown_release(page, version):
    """The release a version's picture shows, by its data-release in the page.

    Raises:
        SystemExit: where the page has no picture of that name with a
            data-release, because a run would then never find it current.
    """
    found = release_attribute(version).search(page)
    if found is None:
        raise SystemExit(f"index.html names no {version.picture} with a data-release")
    return release_of(found.group(2))


def with_release(page, version, release):
    """The page with a version's picture marked as showing that release."""
    return release_attribute(version).sub(
        lambda found: found.group(1) + spelled(release) + found.group(3), page)


def spelled(release):
    """A release as the page and the commits write it, such as 1.12.6."""
    return ".".join(str(part) for part in release)


def asked(url):
    """Asks for JSON over HTTP, and returns it, or None where nothing
    answered or the answer was not JSON."""
    headers = {"Accept": "application/json"}
    token = os.environ.get(TOKEN_VARIABLE)
    if token and url.startswith(GITHUB_API):
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=ASK_SECONDS) as answer:
            return json.load(answer)
    except (OSError, ValueError):
        return None


def newest_tag(version):
    """The tag of a version's newest published release, or None where GitHub
    does not say."""
    answer = asked(f"{GITHUB_API}repos/{version.repository}/releases/latest")
    return answer.get("tag_name") if answer else None


def pinned_commit(version, tag):
    """The commit of the interface a release pins as its submodule, or None
    where GitHub does not say."""
    answer = asked(f"{GITHUB_API}repos/{version.repository}/contents/"
                   f"{SUBMODULE}?ref={urllib.parse.quote(tag)}")
    return answer.get("sha") if isinstance(answer, dict) else None


def interface_of(version, tag, folder):
    """Fetches the interface a version's release pins into a folder.

    Returns:
        The folder, or None where GitHub does not name the pin.
    """
    commit = pinned_commit(version, tag)
    if commit is None:
        return None
    return pinned_interface(commit, folder)


def shot(version, release, interface):
    """Takes a version's picture from its recording and compresses it.

    Args:
        version: The version.
        release: The release the picture shows.
        interface: The folder of the interface the release pins.

    Returns:
        The path of the new picture in a temporary folder, or None where the
        recording lacks an answer the interface needs.
    """
    recording = read_recording(version.recording)
    lacking = missing_routes(recording, contract_routes((interface / CONTRACT).read_text()))
    if lacking:
        print(f"the recording of {version.name} answers none of {', '.join(lacking)}, "
              f"which the interface of {spelled(release)} names")
        return None
    replay = Replay(interface / WEB, recording, spelled(release)).start()
    destination = pathlib.Path(tempfile.mkdtemp()) / version.picture
    try:
        subprocess.run([sys.executable, str(HERE / "shot.py"), "shoot", replay.url,
                        str(destination)], check=True)
    finally:
        replay.shutdown()
    if replay.unanswered:
        print(f"the recording of {version.name} answers none of "
              f"{', '.join(sorted(replay.unanswered))}, which the interface asked")
        return None
    subprocess.run(["oxipng", "-o", "4", "--strip", "safe", str(destination)], check=True)
    return destination


def git(*arguments):
    """Runs git in the repository and stops the run where it fails."""
    subprocess.run(["git", "-C", str(ROOT), *arguments], check=True)


def refresh(local):
    """Refreshes every picture whose version has a newer release, and pushes
    each refresh as its own commit unless local is true."""
    if not local:
        git("pull", "--ff-only", "--quiet")

    for version in VERSIONS:
        tag = newest_tag(version)
        newest = release_of(tag)
        if newest is None:
            print(f"GitHub did not name the newest release of {version.repository}")
            continue
        if shown_release(PAGE.read_text(), version) == newest:
            continue
        with tempfile.TemporaryDirectory() as folder:
            interface = interface_of(version, tag, folder)
            if interface is None:
                print(f"GitHub did not name the interface {tag} of {version.repository} pins")
                continue
            picture = shot(version, newest, interface)
        if picture is None:
            continue

        (SHOTS / version.picture).write_bytes(picture.read_bytes())
        PAGE.write_text(with_release(PAGE.read_text(), version, newest))
        subprocess.run([sys.executable, str(HERE / "stamp.py")], check=True)
        print(f"{version.picture} shows {version.name} {spelled(newest)}")
        if local:
            continue
        git("add", str(SHOTS / version.picture), str(PAGE))
        git("commit", "--quiet", "-m",
            f"Feat: The admin picture shows {version.name} {spelled(newest)}")
        git("push", "--quiet")


def session_cookie(url, password):
    """Signs in to an admin and returns the cookie it answers with.

    Args:
        url: Where the admin answers, ending in a slash.
        password: Its password.

    Returns:
        The cookie as a Cookie header holds it, or None where the admin
        refused the password.
    """
    parts = urllib.parse.urlsplit(url)
    request = urllib.request.Request(url + SESSION_ROUTE, method="POST",
                                     data=json.dumps({"password": password}).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Origin": f"{parts.scheme}://{parts.netloc}"})
    try:
        with urllib.request.urlopen(request, timeout=ASK_SECONDS) as answer:
            cookies = answer.headers.get_all("Set-Cookie") or []
    except OSError:
        return None
    return "; ".join(cookie.split(";", 1)[0] for cookie in cookies) or None


def record(version, url, password=None):
    """Records a version's admin anew, from a running admin of its newest
    release.

    Args:
        version: The version.
        url: Where the admin answers, ending in a slash.
        password: The admin's password, for an admin that keeps its
            readings behind one, or None.

    Raises:
        SystemExit: where the admin is another version, refuses the
            password, or GitHub does not name the interface.
    """
    from shot import shoot_page

    reading = asked(url + "api/pi") or {}
    if reading.get("product") != version.product:
        raise SystemExit(f"{url} runs {reading.get('product')}, not {version.product}")
    cookie = session_cookie(url, password) if password else None
    if password and cookie is None:
        raise SystemExit(f"{url} refused the password")
    tag = newest_tag(version)
    with tempfile.TemporaryDirectory() as folder:
        interface = interface_of(version, tag, folder) if tag else None
        if interface is None:
            raise SystemExit(f"GitHub did not name the interface {version.repository} pins")
        recorder = Recorder(interface / WEB, url, cookie).start()
        try:
            shoot_page(recorder.url, pathlib.Path(folder) / version.picture)
            routes = contract_routes((interface / CONTRACT).read_text())
            for route in missing_routes(recorder.recording, routes):
                with contextlib.suppress(OSError):
                    urllib.request.urlopen(recorder.url + route.lstrip("/"), timeout=ASK_SECONDS)
        finally:
            recorder.shutdown()
    write_recording(version.recording, recorder.recording)
    print(f"{version.recording} holds {len(recorder.recording['answers'])} answers of {url}")


def on_the_board(recording, board):
    """A recording of an admin that ran on a Mac, with what a Raspberry Pi
    reads in place of what the Mac could not read.

    An admin that reads its board from Linux alone answers on a Mac with no
    board, no emulator and the Mac's own disk. Those readings are about the
    Pi and the emulator running on it, not about the version, so they are
    taken from the recording of a version that was recorded on a Pi.

    Args:
        recording: The recording made on the Mac.
        board: The recording made on a Pi.

    Returns:
        The recording, changed in place.
    """
    answers, measured = recording["answers"], board["answers"]
    for key in BOARD_ROUTES:
        answers[key] = measured[key]
    pi, board_pi = answers["GET /api/pi"]["json"], measured["GET /api/pi"]["json"]
    for name in PI_READINGS:
        pi[name] = board_pi[name]
    if pi.get("sound") is None:
        pi["sound"] = QUIET_CARD
    for key in STATUS_ROUTES:
        status, board_status = answers[key]["json"], measured[key]["json"]
        for name in STATUS_READINGS:
            status[name] = board_status[name]
        status["ready"] = {**status["ready"], "emulator": True}
        status["ready"]["set_up"] = all(status["ready"][name] for name in READY_PARTS)
    return recording


def main():
    """Runs `record` where it is asked for, and the refresh otherwise."""
    arguments = sys.argv[1:]
    if arguments[:1] != ["record"]:
        refresh("--local" in arguments)
        return
    if len(arguments) < 3:
        raise SystemExit(__doc__)
    version = next((each for each in VERSIONS if each.key == arguments[1]), None)
    if version is None:
        raise SystemExit(f"no version is called {arguments[1]}")
    password = None
    if "--password-file" in arguments:
        path = arguments[arguments.index("--password-file") + 1]
        password = pathlib.Path(path).read_text(encoding="utf-8").splitlines()[0]
    record(version, arguments[2].rstrip("/") + "/", password)
    if "--board-from" in arguments:
        board = next(each for each in VERSIONS
                     if each.key == arguments[arguments.index("--board-from") + 1])
        write_recording(version.recording, on_the_board(read_recording(version.recording),
                                                        read_recording(board.recording)))


if __name__ == "__main__":
    main()
