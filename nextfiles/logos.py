#!/usr/bin/env python3
"""Writes the two logos the archive page shows above its groups of systems.

    python3 nextfiles/logos.py

NeXTSTEP's logo is the stack of cubes over the word NEXTSTEP that Wikipedia
shows for NeXTSTEP. It draws its lines and its word in black, which the page's
dark ground hides, so this script turns every black and gray of it white and
keeps its colors: the word is a path that gets a white fill, and the cubes are
a picture inside the file whose colorless pixels become white with the same
opacity. OPENSTEP has no logo of its own on Wikipedia, which shows the NeXT
cube for it, so the page does the same and takes that file as it is.

Needs Pillow. The page itself is written by build.py, which needs nothing
beyond Python.
"""

import base64
import io
import pathlib
import re
import urllib.request

from PIL import Image

HERE = pathlib.Path(__file__).parent

#: Where Wikipedia keeps NeXTSTEP's logo, and the file the page names it by.
NEXTSTEP_SOURCE = "https://upload.wikimedia.org/wikipedia/en/d/de/NeXTSTEP_logo.svg"
NEXTSTEP_LOGO = HERE / "nextstep-logo.svg"

#: Where Wikimedia Commons keeps the NeXT cube, and the file the page names it by.
NEXT_SOURCE = "https://upload.wikimedia.org/wikipedia/commons/3/30/NeXT_logo.svg"
NEXT_LOGO = HERE / "next-logo.svg"

#: How this script names itself to Wikimedia, which asks every client to.
USER_AGENT = "previous.li-logos/1.0 (https://github.com/phranck/previous.li)"

#: The largest spread between a pixel's strongest and weakest channel that
#: still counts as black or gray rather than as a color of the cubes.
GRAY_SPREAD = 40

#: White, as a channel value.
WHITE = 255

#: The picture inside the NeXTSTEP file, split around its PNG data.
EMBEDDED_PNG = re.compile(r"(data:image/png;base64,)([A-Za-z0-9+/=\s]+)")

#: The path that draws the word NEXTSTEP, which carries no fill and so is black.
WORD_PATH = re.compile(r"<path (?!fill)")


def fetched(address):
    """@returns str - The text of the file at address."""
    request = urllib.request.Request(address, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request) as answer:
        return answer.read().decode()


def whitened_png(data):
    """@returns bytes - The PNG with every black or gray pixel white at the same
    opacity, and every colored pixel as it was.

    @param data - bytes of a PNG.
    """
    picture = Image.open(io.BytesIO(data)).convert("RGBA")
    pixels = picture.load()
    for y in range(picture.height):
        for x in range(picture.width):
            red, green, blue, alpha = pixels[x, y]
            if alpha and max(red, green, blue) - min(red, green, blue) < GRAY_SPREAD:
                pixels[x, y] = (WHITE, WHITE, WHITE, alpha)
    output = io.BytesIO()
    picture.save(output, format="PNG", optimize=True)
    return output.getvalue()


def whitened_logo(svg):
    """@returns str - NeXTSTEP's logo with its word and its lines white.
    @raises ValueError where the file no longer holds the picture or the word
      this script expects, so a changed source is noticed rather than copied."""
    picture = EMBEDDED_PNG.search(svg)
    if not picture or not WORD_PATH.search(svg):
        raise ValueError("NeXTSTEP's logo no longer has the shape logos.py expects")
    png = whitened_png(base64.b64decode(picture.group(2)))
    svg = svg[: picture.start(2)] + base64.b64encode(png).decode() + svg[picture.end(2):]
    return WORD_PATH.sub('<path fill="#fff" ', svg, count=1)


def main():
    """Fetches both logos and writes them beside this script."""
    NEXTSTEP_LOGO.write_text(whitened_logo(fetched(NEXTSTEP_SOURCE)))
    NEXT_LOGO.write_text(fetched(NEXT_SOURCE))
    for path in (NEXTSTEP_LOGO, NEXT_LOGO):
        print(f"{path.relative_to(HERE.parent)}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
