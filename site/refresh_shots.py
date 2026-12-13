#!/usr/bin/env python3
"""Brings the page's picture of each version's admin up to its newest release.

    python3 site/refresh_shots.py           looks, updates, shoots and pushes
    python3 site/refresh_shots.py --local   the same without git, for a test

The page shows one picture of the admin for each version of Previously, and
the install tab picked decides which. Each run asks GitHub for the newest release of each version, and for a
version whose picture shows an older one it goes on in three steps. Each
picture's <img> in index.html says in data-release which release it shows:

  The Pi      The version's test Pi has to run that release. One that runs an
              older one is asked to update through the admin's own route, and
              the next run looks again, because an update restarts the Pi.
  The shot    site/shot.py takes the picture in WebKit without a window, at
              the size the page shows it.
  The commit  The picture, and the page with its data-release and stamps, are
              committed and pushed to main, which publishes the site.

A version whose Pi does not answer is left for the next run, and so is one
whose GitHub does not. Nothing here asks anybody anything, so launchd starts
it on the MacServer, which shares the network with the test Pis, as
launchd/work.layered.previous-li-shots.plist says. README.md says how it is
set up there.

The test Pis share one admin password. It is read the way the test tools of
phranck/previously-bm read it: from PASSWORD_VARIABLE, or the first line of
the file PASSWORD_FILE_VARIABLE names, or the first line of
DEFAULT_PASSWORD_FILE. It is handed to site/shot.py in its environment only.
"""

import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from dataclasses import dataclass

from shot import NETCAT, relayed

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
PAGE = ROOT / "index.html"
SHOTS = HERE / "shots"

#: The variable that holds the test Pis' admin password, which site/shot.py
#: reads as well.
PASSWORD_VARIABLE = "PRVSLY_ADMIN_PASSWORD"

#: The variable that names a file whose first line is the password.
PASSWORD_FILE_VARIABLE = "PRVSLY_ADMIN_PASSWORD_FILE"

#: The file whose first line is the password where neither variable is set.
DEFAULT_PASSWORD_FILE = pathlib.Path.home() / ".local/share/previously/test-admin-password"

#: The port every admin of Previously answers on.
ADMIN_PORT = 8810

#: How long a question to GitHub or to a Pi may take, in seconds.
ASK_SECONDS = 20

#: How long a connection to one of a Pi's addresses may take to open before
#: the next address is tried, in seconds. A router names a Pi with IPv6
#: addresses it no longer has as well, and each takes seven seconds to fail on
#: the MacServer, so every connection by name would wait for them first.
CONNECT_SECONDS = 3

#: The digits a release starts with, such as 1.12.6 in 1.12.6+8.gfbec0b2,
#: which is how the admin of Previously for Raspberry Pi OS names a build.
RELEASE_DIGITS = re.compile(r"^v?(\d+(?:\.\d+)*)")


@dataclass(frozen=True)
class Version:
    """One version of Previously, with the Pi its picture is taken from.

    Attributes:
        repository: Its repository on GitHub, whose releases are its releases.
        product: What its admin names itself in /api/pi, which tells a Pi
            that runs this version from one that runs the other.
        host_variable: The environment variable that names the test Pi that
            runs its newest release, because a Pi's host name is whatever its
            owner gave it.
        default_host: The test Pi where that variable is not set, or empty
            where no Pi runs the version unless the variable names one.
        picture: The picture's file name in SHOTS, which index.html names.
        name: What the page calls the version, for the commit message.
    """

    repository: str = ""
    product: str = ""
    host_variable: str = ""
    default_host: str = ""
    picture: str = ""
    name: str = ""

    @property
    def host(self):
        """The test Pi the picture is taken from."""
        return os.environ.get(self.host_variable) or self.default_host


#: Every version of Previously.
VERSIONS = (
    Version(repository="phranck/previously", product="Previously",
            host_variable="PRVSLY_SHOT_HOST_LINUX", default_host="",
            picture="workspace-linux.png", name="Previously for Raspberry Pi OS"),
    Version(repository="phranck/previously-bm", product="Previously BM",
            host_variable="PRVSLY_SHOT_HOST_BM", default_host="next4.fritz.box",
            picture="workspace-bm.png", name="Previously on bare metal"),
)


def release_of(text):
    """The release a version string names, as a tuple of numbers.

    Args:
        text: A tag such as v1.12.6, or what a Pi reports, such as 0.2.2 or
            1.12.6+8.gfbec0b2.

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


def origin_of(url):
    """The Origin a request to url names: its scheme, host and port. The
    admin refuses a POST that does not come from its own page."""
    parts = urllib.parse.urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}"


def asked(url, method="GET", cookie=None):
    """Asks for JSON over HTTP.

    Args:
        url: What to ask.
        method: GET, or POST for a route that does something.
        cookie: The admin's session cookie, or None.

    Returns:
        The answer, or None where nothing answered or the answer was not JSON.
    """
    headers = {"Accept": "application/json"}
    if method == "POST":
        headers["Origin"] = origin_of(url)
    if cookie:
        headers["Cookie"] = cookie
    request = urllib.request.Request(url, method=method, headers=headers,
                                     data=b"" if method == "POST" else None)
    try:
        with urllib.request.urlopen(request, timeout=ASK_SECONDS) as answer:
            return json.load(answer)
    except (OSError, ValueError):
        return None


def newest_release(version):
    """The newest published release of a version, or None where GitHub does not say."""
    answer = asked(f"https://api.github.com/repos/{version.repository}/releases/latest")
    return release_of(answer.get("tag_name")) if answer else None


def answering_address(candidates, seconds=CONNECT_SECONDS):
    """The first of a Pi's addresses that takes a connection.

    Each is tried with NETCAT, which reaches the local network from the
    job's launchd daemon, where this Python does not (shot.NETCAT says when).

    Args:
        candidates: What socket.getaddrinfo answers for the Pi and its port.
        seconds: How long each address may take to take the connection.

    Returns:
        The address and an empty list, or None and why each address failed.
    """
    reasons = []
    for *_, place in candidates:
        address, port = place[0], place[1]
        tried = subprocess.run([NETCAT, "-z", "-G", str(seconds), address, str(port)],
                               capture_output=True, text=True, check=False)
        if tried.returncode == 0:
            return address, []
        reasons.append(f"{address}: {tried.stderr.strip() or 'no connection'}")
    return None, reasons


def admin(version):
    """Where a version's test Pi answers, by the address of it that takes a
    connection, so neither a question nor the browser's relay waits for an
    address the router names but the Pi no longer has.

    Returns:
        The admin's address ending in a slash, and an empty list; or None and
        why the Pi could not be reached.
    """
    try:
        candidates = socket.getaddrinfo(version.host, ADMIN_PORT, type=socket.SOCK_STREAM)
    except OSError as error:
        return None, [f"{version.host}: {error}"]
    address, reasons = answering_address(candidates)
    if address is None:
        return None, reasons
    host = f"[{address}]" if ":" in address else address
    return f"http://{host}:{ADMIN_PORT}/", []


def admin_password():
    """The test Pis' admin password, or None where nothing gives one, which
    leaves an admin that keeps its readings behind a password unpictured."""
    password = os.environ.get(PASSWORD_VARIABLE)
    if password:
        return password
    path = os.environ.get(PASSWORD_FILE_VARIABLE) or DEFAULT_PASSWORD_FILE
    try:
        with open(path, encoding="utf-8") as password_file:
            return password_file.readline().rstrip("\r\n") or None
    except OSError:
        return None


def session_cookie(url, password):
    """Signs in to a Pi's admin and returns the cookie it answers with.

    Args:
        url: Where the Pi's admin answers, as admin() gives it.
        password: The test Pis' admin password, or None.

    Returns:
        The cookie as a Cookie header holds it, or None where the admin keeps
        no password or refused this one.
    """
    if not password:
        return None
    url = url + "api/session"
    request = urllib.request.Request(url, method="POST",
                                     data=json.dumps({"password": password}).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Origin": origin_of(url)})
    try:
        with urllib.request.urlopen(request, timeout=ASK_SECONDS) as answer:
            cookies = answer.headers.get_all("Set-Cookie") or []
    except OSError:
        return None
    return "; ".join(cookie.split(";", 1)[0] for cookie in cookies) or None


def pi_ready(version, url, newest, password):
    """Whether a version's test Pi runs its newest release, after asking it
    to update where it runs an older one.

    Args:
        version: The version.
        url: Where its test Pi's admin answers, through shot.py's relay on the
            loopback address, which reaches the Pi where this Python does not.
        newest: Its newest release.
        password: The test Pis' admin password, or None.

    Returns:
        True where the Pi runs the newest release. False where it does not
        answer, runs the other version or another release, or was just asked
        to update, which the next run looks at again.
    """
    reading = asked(url + "api/pi")
    if reading is None:
        print(f"{version.host} does not answer, so {version.name} waits for the next run")
        return False
    if reading.get("product") != version.product:
        print(f"{version.host} runs {reading.get('product')}, not {version.product}, "
              f"so {version.name} is left as it is")
        return False
    running = release_of(reading.get("version"))
    if running == newest:
        return True
    if running and running < newest:
        answer = asked(url + "api/update", method="POST",
                       cookie=session_cookie(url, password))
        print(f"{version.host} runs {spelled(running)} and was asked to update to "
              f"{spelled(newest)}: {answer}")
        return False
    print(f"{version.host} runs {reading.get('version')}, not the release {spelled(newest)}, "
          f"so {version.name} is left as it is")
    return False


def shot(version, url, password):
    """Takes a version's picture with site/shot.py and compresses it.

    Args:
        version: The version.
        url: Where its test Pi's admin answers, as admin() gives it.
        password: The test Pis' admin password, or None.

    Returns:
        The path of the new picture in a temporary folder.
    """
    destination = pathlib.Path(tempfile.mkdtemp()) / version.picture
    environment = dict(os.environ)
    if password:
        environment[PASSWORD_VARIABLE] = password
    subprocess.run([sys.executable, str(HERE / "shot.py"), "shoot", url,
                    str(destination)], env=environment, check=True)
    subprocess.run(["oxipng", "-o", "4", "--strip", "safe", str(destination)], check=True)
    return destination


def git(*arguments):
    """Runs git in the repository and stops the run where it fails."""
    subprocess.run(["git", "-C", str(ROOT), *arguments], check=True)


def main():
    """Refreshes every picture whose version has a newer release, and pushes
    each refresh as its own commit unless --local is given."""
    local = "--local" in sys.argv[1:]
    if not local:
        git("pull", "--ff-only", "--quiet")

    for version in VERSIONS:
        newest = newest_release(version)
        if newest is None:
            print(f"GitHub did not name the newest release of {version.repository}")
            continue
        if shown_release(PAGE.read_text(), version) == newest:
            continue
        if not version.host:
            print(f"{version.host_variable} names no Pi, so {version.name} is left as it is")
            continue
        url, reasons = admin(version)
        if url is None:
            print(f"{version.host} does not answer ({'; '.join(reasons)}), "
                  f"so {version.name} waits for the next run")
            continue
        password = admin_password()
        if not pi_ready(version, relayed(url), newest, password):
            continue

        (SHOTS / version.picture).write_bytes(shot(version, url, password).read_bytes())
        PAGE.write_text(with_release(PAGE.read_text(), version, newest))
        subprocess.run([sys.executable, str(HERE / "stamp.py")], check=True)
        print(f"{version.picture} shows {version.name} {spelled(newest)}")
        if local:
            continue
        git("add", str(SHOTS / version.picture), str(PAGE))
        git("commit", "--quiet", "-m",
            f"Feat: The admin picture shows {version.name} {spelled(newest)}")
        git("push", "--quiet")


if __name__ == "__main__":
    main()
