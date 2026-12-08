#!/usr/bin/env python3
"""Writes nextfiles/index.html, the page at https://nextfiles.previous.li/.

That host holds the system archives Previously installs in its folder systems/,
each `<name>.7z` with `<name>.7z.sha256` beside it in the format `shasum -a 256 -c` reads. The page
lists every archive with its size and SHA-256 and downloads each one on its own.

    python3 nextfiles/build.py <folder>

<folder> is the folder that is uploaded to systems/ on the host. Every archive in it is
checked against its .sha256 file first, and nothing is written unless all of
them match.

The page looks like previous.li because it is made of previous.li: its links
to the stylesheets, fonts and icons, its wordmark and its foot are taken from
index.html, with every address of this site made absolute, and the icons it
uses are copied out of site/icons.svg into the page, because a browser draws
no symbol that another host's sprite holds.
"""

import hashlib
import html
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
SITE_PAGE = ROOT / "index.html"
SPRITE = ROOT / "site" / "icons.svg"
PAGE = HERE / "index.html"

#: Where previous.li is served, which every address of its files is made relative to.
SITE_ADDRESS = "https://previous.li/"

#: Where the page itself is served.
PAGE_ADDRESS = "https://nextfiles.previous.li/"

#: The folder of the host that holds the archives, relative to the page.
ARCHIVE_FOLDER = "systems/"

#: What an archive's file name ends in, and what its checksum file adds to that.
ARCHIVE_SUFFIX = ".7z"
CHECKSUM_SUFFIX = ".sha256"

#: How a system's name is written, by the word its archive's name starts with.
SYSTEM_NAMES = {"nextstep": "NeXTSTEP", "openstep": "OPENSTEP"}

#: Bytes in the megabyte a download is measured in, as browsers and site/site.js count it.
BYTES_PER_MEGABYTE = 1000 * 1000

#: How many bytes of an archive are hashed at a time.
READ_CHUNK_BYTES = 1 << 20

#: The symbols copy.js shows after the page has loaded, which the page's own
#: markup does not name.
SCRIPT_SYMBOLS = ("check",)

#: What the page takes over from the head of index.html: the color scheme and
#: theme color, the icons, and the fonts and stylesheets.
HEAD_TAG = re.compile(
    r'<meta name="(?:color-scheme|theme-color)"[^>]*>'
    r'|<link rel="(?:icon|apple-touch-icon|preload|stylesheet)"[^>]*>'
)

#: The wordmark in the bar of index.html.
WORDMARK = re.compile(r'<a class="wordmark".*?</a>', re.DOTALL)

#: The foot of index.html.
FOOT = re.compile(r'<footer class="foot">.*?</footer>', re.DOTALL)

#: The script tag that loads site/copy.js in index.html.
COPY_SCRIPT = re.compile(r'<script src="site/copy\.js[^"]*"></script>')

#: An icon as index.html names it, in the sprite site/icons.svg.
SPRITE_USE = re.compile(r'href="site/icons\.svg(?:\?v=[0-9a-f]*)?#')

#: An address of a file of previous.li, as index.html writes it.
SITE_FILE = re.compile(r'((?:href|src)=")(site/)')

#: Every symbol a use element on the page names.
USED_SYMBOL = re.compile(r'<use href="#([\w-]+)"')


def symbol_in(sprite, name):
    """@returns str - The symbol element named name, as site/icons.svg writes it.
    @raises ValueError where the sprite has no symbol of that name."""
    match = re.search(rf'<symbol id="{re.escape(name)}".*?</symbol>', sprite, re.DOTALL)
    if not match:
        raise ValueError(f"site/icons.svg has no symbol {name!r}")
    return match.group(0)


def from_the_site(fragment):
    """@returns str - A piece of index.html as it reads on another host: every
    icon names the page's own sprite, and every other file of previous.li is
    named by its full address."""
    fragment = SPRITE_USE.sub('href="#', fragment)
    return SITE_FILE.sub(lambda match: match.group(1) + SITE_ADDRESS + match.group(2), fragment)


def one(pattern, text, what):
    """@returns str - The only place pattern finds in text.
    @raises ValueError where it finds none, naming what was looked for."""
    match = pattern.search(text)
    if not match:
        raise ValueError(f"index.html has no {what}")
    return match.group(0)


def digest_of(path):
    """@returns str - The SHA-256 of the file at path, in lowercase hex."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(READ_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def archives_in(folder):
    """The archives in the folder that is uploaded, each checked against its
    .sha256 file.

    @param folder - pathlib.Path of that folder.
    @returns list of (name, size in bytes, SHA-256) in the order of the names.
    @raises ValueError where an archive has no .sha256 file, the file names
      another archive, or the archive does not match it.
    """
    archives = []
    for path in sorted(folder.glob(f"*{ARCHIVE_SUFFIX}")):
        checksum_path = path.with_name(path.name + CHECKSUM_SUFFIX)
        if not checksum_path.is_file():
            raise ValueError(f"{path.name} has no {checksum_path.name} beside it")
        expected, _, named = checksum_path.read_text().strip().partition("  ")
        if named != path.name:
            raise ValueError(f"{checksum_path.name} names {named!r}, not {path.name}")
        actual = digest_of(path)
        if actual != expected:
            raise ValueError(f"{path.name} does not match {checksum_path.name}")
        archives.append((path.name, path.stat().st_size, actual))
    if not archives:
        raise ValueError(f"{folder} holds no {ARCHIVE_SUFFIX} archive")
    return archives


def system_name(archive):
    """@returns str - The system an archive holds, as it is written: NeXTSTEP 3.3
    for nextstep-3.3.7z.
    @raises ValueError where its name starts with no word SYSTEM_NAMES knows."""
    word, _, version = archive.removesuffix(ARCHIVE_SUFFIX).partition("-")
    if word not in SYSTEM_NAMES:
        raise ValueError(f"{archive} starts with no system build.py knows")
    return f"{SYSTEM_NAMES[word]} {version}"


def card(archive, size, digest):
    """@returns str - The card of one archive: its system, file name and size,
    its SHA-256 in a code box with a Copy button, and its Download button."""
    code_id = "sha256-" + archive.removesuffix(ARCHIVE_SUFFIX)
    megabytes = size / BYTES_PER_MEGABYTE
    name = html.escape(archive)
    return f"""        <article class="card">
          <h3 class="card__title">
            <svg class="icon" aria-hidden="true"><use href="#monitor"></use></svg>
            {html.escape(system_name(archive))}
          </h3>
          <p class="card__text">{name}, {megabytes:.1f} MB</p>
          <div class="codebox">
            <code class="codebox__code codebox__code--wraps" id="{code_id}">{digest}</code>
            <button class="codebox__copy" type="button" aria-label="Copy the SHA-256" data-copy="{code_id}">
              <svg class="icon" aria-hidden="true"><use href="#copy"></use></svg>
            </button>
          </div>
          <div class="download">
            <a class="button" href="{ARCHIVE_FOLDER}{name}" download>
              <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
              Download
            </a>
          </div>
        </article>"""


def page(site, sprite, archives):
    """The whole page.

    @param site - str, index.html of previous.li.
    @param sprite - str, site/icons.svg.
    @param archives - What archives_in returns.
    @returns str, nextfiles/index.html.
    """
    head_tags = "\n".join(from_the_site(tag) for tag in HEAD_TAG.findall(site))
    wordmark = from_the_site(one(WORDMARK, site, "wordmark")).replace('href="#top"', f'href="{SITE_ADDRESS}"', 1)
    foot = from_the_site(one(FOOT, site, "foot"))
    copy_script = from_the_site(one(COPY_SCRIPT, site, "script tag for site/copy.js"))
    cards = "\n\n".join(card(*archive) for archive in archives)

    body = f"""<header class="bar">
  <div class="measure bar__row">
    {wordmark}
    <nav class="bar__links" aria-label="previous.li">
      <a href="{SITE_ADDRESS}#what">
        <svg class="icon" aria-hidden="true"><use href="#info"></use></svg>
        What it is
      </a>
      <a href="{SITE_ADDRESS}#install">
        <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
        Install
      </a>
    </nav>
  </div>
</header>

<main id="top">

  <section class="section">
    <div class="measure">
      <div class="section__head">
        <p class="section__kicker">
          <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
          System archives
        </p>
        <h2>The NeXT systems Previously installs</h2>
        <p class="section__lead">Each archive holds the disk of one system and the three
          NeXT ROMs that start it, packed with 7-Zip. Its SHA-256 lies beside it in a file
          of the same name ending in .sha256, which
          <code><span class="syntax__command">shasum</span> <span class="syntax__flag">-a</span> 256 <span class="syntax__flag">-c</span></code>
          checks the archive against.</p>
      </div>

      <div class="cards cards--rows">
{cards}
      </div>
    </div>
  </section>

</main>

{foot}"""

    names = sorted(set(USED_SYMBOL.findall(body)) | set(SCRIPT_SYMBOLS))
    symbols = "\n".join(symbol_in(sprite, name) for name in names)

    return f"""<!DOCTYPE html>
<!-- Written by nextfiles/build.py. Do not edit: change build.py or index.html and run it. -->
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">

<title>System archives for Previously</title>
<meta name="description"
      content="The NeXTSTEP and OPENSTEP archives Previously installs, each with its SHA-256.">
<link rel="canonical" href="{PAGE_ADDRESS}">

{head_tags}
</head>
<body>

<svg xmlns="http://www.w3.org/2000/svg" style="display: none">
{symbols}
</svg>

{body}

{copy_script}
</body>
</html>
"""


def main():
    """Writes the page from the folder named on the command line."""
    if len(sys.argv) != 2:
        sys.exit("usage: python3 nextfiles/build.py <folder of archives>")
    archives = archives_in(pathlib.Path(sys.argv[1]))
    PAGE.write_text(page(SITE_PAGE.read_text(), SPRITE.read_text(), archives))
    print(f"{PAGE.relative_to(ROOT)}: {len(archives)} archives")


if __name__ == "__main__":
    main()
