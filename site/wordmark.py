#!/usr/bin/env python3
"""Fetches the wordmark, the name as every place shows it as a mark, into wordmark.svg.

    python3 site/wordmark.py

The wordmark is "PREVIOUSLY" in Bitcount Grid Single, each letter at a weight
of its own. The bare metal edition draws it once, in design/wordmark.py, as
admin/web/parts/wordmark.svg, and this takes that drawing as it stands on its
main. Everything here that shows the name as a mark takes it from the copy
this writes beside itself: the bar in index.html, the link preview through
og-image.py, the boot picture through splash.py, and the film through the
promo's link to this folder. So a change to the drawing reaches all of them
once this runs again, and nothing needs the face.

The drawing is one unit to a dot. Its ten letters are five dots wide and six
tall, with one dot's room between two letters, so it is 59 by 6, and it looks
right wherever every dot covers a whole number of pixels.

The bare metal edition's repository is private, so the drawing is fetched
through Gitea's API with the token the Keychain keeps for it, under the service
`macserver-gitea`. It needs that entry and the network.
"""

import functools
import pathlib
import subprocess
import urllib.request

HERE = pathlib.Path(__file__).parent

#: The copy every place on this site takes, beside this file.
DESTINATION = HERE / "wordmark.svg"

#: Where the bare metal edition keeps the drawing: its file on the main branch
#: of phranck/previously-bm, as Gitea's API hands out a file's bytes.
SOURCE = ("https://git.layered.work/api/v1/repos/phranck/previously-bm/raw/"
          "admin/web/parts/wordmark.svg?ref=main")

#: The Keychain entry that holds the Gitea token, by its service and its
#: account, as the Gitea tools of this machine keep it.
KEYCHAIN_SERVICE = "macserver-gitea"
KEYCHAIN_ACCOUNT = "phranck"

#: How long a fetch may take before it is given up, in seconds.
TIMEOUT_SECONDS = 30


def token():
    """The Gitea token out of the Keychain.

    Returns:
        The token, without the line break `security` ends it with.

    Raises:
        subprocess.CalledProcessError: The Keychain has no such entry.
    """
    return subprocess.run(
        ["security", "find-generic-password", "-a", KEYCHAIN_ACCOUNT, "-s", KEYCHAIN_SERVICE, "-w"],
        capture_output=True, check=True, text=True).stdout.strip()


@functools.cache
def drawing():
    """The wordmark's SVG document, as the bare metal edition's main holds it.

    Returns:
        The document as text.

    Raises:
        urllib.error.HTTPError: Gitea refused the request or has no such file.
        SystemExit: What came back is not an SVG document.
    """
    request = urllib.request.Request(SOURCE, headers={"Authorization": f"token {token()}"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as answer:
        document = answer.read().decode("utf-8")
    if not document.lstrip().startswith("<svg"):
        raise SystemExit(f"{SOURCE} answered with something other than an SVG document.")
    return document


def main():
    """Writes the drawing to DESTINATION and says whether it changed."""
    document = drawing()
    before = DESTINATION.read_text() if DESTINATION.exists() else None
    DESTINATION.write_text(document)
    state = "unchanged" if before == document else "written"
    print(f"{DESTINATION.name}: {state}, {len(document)} characters.")


if __name__ == "__main__":
    main()
