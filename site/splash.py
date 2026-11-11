#!/usr/bin/env python3
"""Draws the pictures a Pi running Previously shows while it starts and while
it shuts down: the circuit board racing in from the left, on black, with the
wordmark under it in the one and "Shutting down..." in the other.

    .venv/bin/python site/splash.py

It draws both for every board in BOARDS, as site/splash-<board>.png and
site/splash-shutdown-<board>.png, so a Pi shows its own board. Previously's
design/mark.py fetches them from main, and its package build turns them into
the pictures it draws onto the screen (phranck/previously#625, #636, #641 and
#646).

The board and its trail are the hero's, out of board.py and hero.py, so the
pictures and the page show one drawing of each board.

Previously draws a picture as it is: it never scales it, centres it where it is
smaller than the screen and clips it evenly on both sides where it is larger
(admin/previously/splash.py). So the board is drawn at a whole multiple of its
48 rows, and the picture carries as much black on the right as the trail is
long on the left, which puts the board itself in the middle of every screen.
Each picture carries as much black above the board as it takes below for
what stands under the board, and both pictures take the same room for it, so
the board stands at the same place while the Pi starts and while it shuts
down.

The wordmark is wordmark.svg, which wordmark.py fetches beside this. It stands
under the board as the bare metal kernel's boot screen shows it.

It needs what hero.py needs: numpy, Pillow, rsvg-convert and the network.
"""

import pathlib
import re

import hero
from board import render
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).parent

#: The boards Previously's admin has a drawing of, by the names its
#: hardware.BOARDS gives them in phranck/previously, and where each board's two
#: pictures go. Previously's tests hold its package to a pair for every board
#: it knows, because this list cannot be read from there.
BOARDS = ("pi4", "cm4", "pi5", "cm5")
DESTINATION = "splash-{}.png"
SHUTDOWN_DESTINATION = "splash-shutdown-{}.png"

#: Screen pixels to each pixel of the board's drawing, which is 72 by 48. At 3
#: the board is 216 by 144, and the picture fits whole on any screen from 800
#: by 480 up.
UNIT = 3
BOARD_ROWS = 48

#: The most colours the board and its trail are drawn in: the board's own
#: exactly and the trail's gradient dithered into the rest, which is the look
#: phranck/previously#625 settled on.
COLOURS = 223

#: How often a colour has to occur in the board to count as one of its own
#: rather than as an edge of the logo smoothed between two of them.
BOARD_COLOUR_PIXELS = 20

BLACK = (0, 0, 0)

#: What the shutdown picture says under the board. In the site's face and in
#: its softer ink, `--ink-soft` in site.css, at the size the page sets a large
#: line in, `--text-lg`.
SHUTDOWN_TEXT = "Shutting down..."
FACE = HERE / "fonts" / "inter-variable-latin.woff2"
INK_SOFT = (0xA6, 0xA6, 0xB4)
TEXT_SIZE = 21

#: How far below the board the line stands.
TEXT_GAP = 24

#: What the boot picture shows under the board: the wordmark, at three screen
#: pixels to a dot, and as far below the board as its top stands, both as the
#: bare metal kernel draws it under the same board at the same size
#: (BOOT_WORDMARK_SCALE in scripts/build/kit_pictures.py and WORDMARK_GAP in
#: docs/f12-mockup/boot.html of phranck/previously-bm).
WORDMARK = HERE / "wordmark.svg"
WORDMARK_DOT = 3
WORDMARK_GAP = 28


def laid_out(name):
    """A board and its trail on black, before the colours are counted.

    Args:
        name: The name the admin gives the board, such as "pi4".

    Returns:
        The RGB picture, and the board alone at the size it stands in it.
    """
    height = UNIT * BOARD_ROWS
    sharp = hero.pi_picture(name)
    trail, reach = hero.smear(sharp, "left")
    scale = height / sharp.height
    board = sharp.resize((round(sharp.width * scale), height), Image.NEAREST)
    trail = trail.resize((round(trail.width * hero.STREAK_SHRINK * scale), height), Image.LANCZOS)
    offset = round(reach * scale)

    picture = Image.new("RGBA", (2 * offset + board.width, height), BLACK + (255,))
    picture.alpha_composite(trail)
    picture.alpha_composite(board, (offset, 0))
    return picture.convert("RGB"), board


def reduced(picture, board):
    """The picture in COLOURS colours or fewer.

    The board's own colours go into the palette exactly, so the board stays as
    sharp as its drawing, and the trail's gradient takes the rest of the
    palette, dithered.

    Args:
        picture: The RGB picture laid_out made.
        board: The board alone, whose colours are kept.

    Returns:
        The RGB picture.
    """
    own = [colour for count, colour in board.convert("RGB").getcolors(1 << 20)
           if count >= BOARD_COLOUR_PIXELS]
    left = COLOURS - len(own)
    rest = picture.quantize(colors=left, method=Image.Quantize.MEDIANCUT).getpalette()[:left * 3]
    palette = [value for colour in own for value in colour] + rest
    holder = Image.new("P", (1, 1))
    holder.putpalette(palette + [0] * (768 - len(palette)))
    return picture.quantize(palette=holder, dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")


def wordmark():
    """The wordmark at WORDMARK_DOT screen pixels to a dot, on nothing.

    Returns:
        The RGBA picture, as many dots tall as the drawing states it is.
    """
    document = WORDMARK.read_text()
    root = re.search(r"<svg\b[^>]*>", document).group(0)
    dots_tall = int(re.search(r'\bheight="(\d+)"', root).group(1))
    return render(document, dots_tall * WORDMARK_DOT)


def with_room(logo, band):
    """The board with as much black above it and below it as `band`.

    Args:
        logo: The board and its trail, whose middle is the board's middle.
        band: The room below the board for what stands under it, in pixels.

    Returns:
        The RGB picture, as wide as the logo and taller by the band twice.
    """
    picture = Image.new("RGB", (logo.width, logo.height + 2 * band), BLACK)
    picture.paste(logo, (0, band))
    return picture


def with_a_line(logo, band, face, text):
    """The board with one line centred under it, set on its baseline.

    Args:
        logo: The board and its trail.
        band: The room under the board, as `with_room` takes it.
        face: The face the line is set in, at its size.
        text: What the line says.

    Returns:
        The RGB picture.
    """
    picture = with_room(logo, band)
    ascent, _ = face.getmetrics()
    ImageDraw.Draw(picture).text(
        (logo.width / 2, band + logo.height + TEXT_GAP + ascent), text,
        font=face, fill=INK_SOFT, anchor="ms")
    return picture


def with_the_wordmark(logo, band, mark):
    """The board with the wordmark centred under it.

    Args:
        logo: The board and its trail.
        band: The room under the board, as `with_room` takes it.
        mark: The wordmark, as `wordmark` draws it.

    Returns:
        The RGB picture.
    """
    picture = with_room(logo, band).convert("RGBA")
    picture.alpha_composite(mark, ((logo.width - mark.width) // 2, band + logo.height + WORDMARK_GAP))
    return picture.convert("RGB")


def main():
    face = ImageFont.truetype(str(FACE), TEXT_SIZE)
    mark = wordmark()
    ascent, descent = face.getmetrics()
    # The line takes the face's whole line, its ascent and its descent, rather
    # than what one text reaches. Both pictures take the room the larger of the
    # two needs, so the board stands at the same place in both.
    band = max(TEXT_GAP + ascent + descent, WORDMARK_GAP + mark.height)
    for name in BOARDS:
        picture, board = laid_out(name)
        logo = reduced(picture, board)
        colours = len(logo.getcolors(1 << 24))
        if colours > COLOURS:
            raise SystemExit(f"{name}: {colours} colours, and the board and its trail take {COLOURS}.")
        for destination, drawn, under in (
            (DESTINATION, with_the_wordmark(logo, band, mark), "the wordmark"),
            (SHUTDOWN_DESTINATION, with_a_line(logo, band, face, SHUTDOWN_TEXT), repr(SHUTDOWN_TEXT)),
        ):
            path = HERE / destination.format(name)
            drawn.save(path, optimize=True)
            print(f"{path.name}: {drawn.width} by {drawn.height}, with {under} "
                  f"under the board {board.width} by {board.height} in the middle.")


if __name__ == "__main__":
    main()
