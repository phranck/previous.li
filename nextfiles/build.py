#!/usr/bin/env python3
"""Writes nextfiles/index.html, the page at https://previous.li/nextfiles/.

The folder systems/ beside that page holds the system archives Previously
installs, each `<name>.7z` with `<name>.7z.sha256` beside it in the format
`shasum -a 256 -c` reads. The page lists every archive with its size and
SHA-256 and downloads each one on its own.

    python3 nextfiles/build.py --import-archives <folder>
    python3 nextfiles/build.py
    python3 nextfiles/build.py --check

Only the import reads private archives. It updates archives.json after all
six files match their sidecars. Generation and checking use that metadata.

The page looks like previous.li because it is made of previous.li: its links
to the stylesheets, fonts and scripts, its wordmark and its foot are taken from
index.html, with every file of the site named from the root, since the page
lies one folder down. The icons it uses are copied out of site/icons.svg into
the page, so its own markup names them without the sprite's stamp.
"""

import argparse
import hashlib
import html
import json
import pathlib
import re

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parent
SITE_PAGE = ROOT / "index.html"
SPRITE = ROOT / "site" / "icons.svg"
PAGE = HERE / "index.html"
METADATA = HERE / "archives.json"
ARCHIVE_NAMES = (
    "nextstep-2.2.7z",
    "nextstep-3.0.7z",
    "nextstep-3.2.7z",
    "nextstep-3.3.7z",
    "openstep-4.0.7z",
    "openstep-4.2.7z",
)

#: Where previous.li is served, for what search engines read about the page.
SITE_ADDRESS = "https://previous.li/"

#: The root of previous.li as the page links to it: the page lies on the same
#: host, so it names the site's files and sections from there.
SITE_ROOT = "/"

#: Where the page itself is served.
PAGE_ADDRESS = f"{SITE_ADDRESS}nextfiles/"

#: The folder that holds the archives, relative to the page.
ARCHIVE_FOLDER = "systems/"

#: The page's title, which search results and link previews show as well.
PAGE_TITLE = "NeXTSTEP and OPENSTEP archives for Previously"

#: What the page offers, for search results and link previews.
PAGE_DESCRIPTION = (
    "The NeXTSTEP and OPENSTEP disks Previously installs, each packed with the "
    "NeXT ROMs that start it, to download one by one with its SHA-256."
)

#: The media type of a 7-Zip archive.
ARCHIVE_MEDIA_TYPE = "application/x-7z-compressed"

#: What an archive's file name ends in, and what its checksum file adds to that.
ARCHIVE_SUFFIX = ".7z"
CHECKSUM_SUFFIX = ".sha256"

#: The systems the page knows, by the word their archives' names start with,
#: in the order the page shows them. Each has the name its group is headed
#: with and how its name is written from a version
#: on, newest first: NeXTStep up to 3.0, NeXTSTEP from 3.1 and NEXTSTEP for
#: 3.3, as https://layered.work/nextstep-naming/ sets them out.
SYSTEMS = {
    "nextstep": {
        "group": "NeXTSTEP",
        "names": (((3, 3), "NEXTSTEP"), ((3, 1), "NeXTSTEP"), ((0, 0), "NeXTStep")),
    },
    "openstep": {
        "group": "OPENSTEP",
        "names": (((0, 0), "OPENSTEP"),),
    },
}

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

#: What the page takes over from the link previews of index.html: the site's
#: name, its image with its size and description, the locale, and the kind of
#: card. Title, description and address are the page's own.
PREVIEW_TAG = re.compile(
    r'<meta property="og:(?:site_name|image(?::[a-z]+)?|locale)"[^>]*>'
    r'|<meta name="twitter:(?:card|image)"[^>]*>'
)

#: The Umami website that counts this page, apart from previous.li's own.
UMAMI_WEBSITE_ID = "5219fdbc-8799-4348-acb6-a13b05c8f6d2"

#: Where index.html loads Umami's script from, which this page loads as well.
UMAMI_SCRIPT_ADDRESS = re.compile(r'<script defer src="(https://umami\.[^"]*)"')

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
    """@returns str - A piece of index.html as it reads one folder down: every
    icon names the page's own sprite, and every other file of previous.li is
    named from the root."""
    fragment = SPRITE_USE.sub('href="#', fragment)
    return SITE_FILE.sub(lambda match: match.group(1) + SITE_ROOT + match.group(2), fragment)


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


def system_of(archive):
    """@returns str - The word an archive's name starts with, such as nextstep.
    @raises ValueError where SYSTEMS does not know that word."""
    word = archive.partition("-")[0]
    if word not in SYSTEMS:
        raise ValueError(f"{archive} starts with no system build.py knows")
    return word


def system_name(archive):
    """@returns str - The system an archive holds, written as it was in that
    version: NEXTSTEP 3.3 for nextstep-3.3.7z, NeXTStep 2.2 for nextstep-2.2.7z.
    @raises ValueError where SYSTEMS does not know the system."""
    word = system_of(archive)
    version = archive.removesuffix(ARCHIVE_SUFFIX).partition("-")[2]
    number = tuple(int(part) for part in version.split("."))
    name = next(name for since, name in SYSTEMS[word]["names"] if number >= since)
    return f"{name} {version}"


def structured_data(archives):
    """@returns str - The JSON-LD that describes the archives to search
    engines: a dataset whose downloads are the archives.

    @param archives - What archives_in returns.
    """
    data = {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": PAGE_TITLE,
        "description": PAGE_DESCRIPTION,
        "url": PAGE_ADDRESS,
        "isAccessibleForFree": True,
        "creator": {"@type": "Person", "name": "phranck", "url": "https://github.com/phranck"},
        "isPartOf": {"@type": "WebSite", "name": "Previously", "url": SITE_ADDRESS},
        "distribution": [
            {
                "@type": "DataDownload",
                "name": system_name(archive),
                "contentUrl": f"{PAGE_ADDRESS}{ARCHIVE_FOLDER}{archive}",
                "encodingFormat": ARCHIVE_MEDIA_TYPE,
                "contentSize": f"{size} B",
            }
            for archive, size, _ in archives
        ],
    }
    return json.dumps(data, indent=2)


def card(archive, size, digest):
    """@returns str - The card of one archive, in parts: its system in the head,
    its file name, size and SHA-256 with a Copy button in the body, and its
    Download button in the foot."""
    code_id = "sha256-" + archive.removesuffix(ARCHIVE_SUFFIX)
    megabytes = size / BYTES_PER_MEGABYTE
    name = html.escape(archive)
    system = html.escape(system_name(archive))
    return f"""        <article class="card card--parts">
          <header class="card__head">
            <h4 class="card__title">
              <svg class="icon" aria-hidden="true"><use href="#monitor"></use></svg>
              {system}
            </h4>
          </header>
          <div class="card__body">
            <p class="card__text">{name}, {megabytes:.1f} MB</p>
            <div class="codebox">
              <code class="codebox__code codebox__code--truncated" id="{code_id}" title="{digest}">{digest}</code>
              <button class="codebox__copy" type="button" aria-label="Copy the SHA-256" data-copy="{code_id}" data-umami-event="Copy SHA-256 of {system}">
                <svg class="icon" aria-hidden="true"><use href="#copy"></use></svg>
              </button>
            </div>
          </div>
          <footer class="card__foot">
            <a class="button" href="{ARCHIVE_FOLDER}{name}" download data-umami-event="Download {system}">
              <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
              Download
            </a>
          </footer>
        </article>"""


def group(word, archives):
    """@returns str - One system's cards under a heading that names its
    versions.

    @param word - The system's key in SYSTEMS.
    @param archives - What archives_in returns, for this system only.
    """
    system = SYSTEMS[word]
    cards = "\n\n".join(card(*archive) for archive in archives)
    return f"""      <div class="card-group">
        <h3 class="card-group__head">
          {system["group"]} Versions
        </h3>
        <div class="cards cards--pairs">
{cards}
        </div>
      </div>"""


def page(site, sprite, archives):
    """The whole page.

    @param site - str, index.html of previous.li.
    @param sprite - str, site/icons.svg.
    @param archives - What archives_in returns.
    @returns str, nextfiles/index.html.
    """
    head_tags = "\n".join(from_the_site(tag) for tag in HEAD_TAG.findall(site))
    preview_tags = "\n".join(PREVIEW_TAG.findall(site))
    umami = UMAMI_SCRIPT_ADDRESS.search(site)
    if not umami:
        raise ValueError("index.html has no Umami script tag")
    host = SITE_ADDRESS.removeprefix("https://").rstrip("/")
    umami_script = (
        f'<script defer src="{umami.group(1)}" data-website-id="{UMAMI_WEBSITE_ID}" '
        f'data-domains="{host}"></script>'
    )
    wordmark = from_the_site(one(WORDMARK, site, "wordmark")).replace('href="#top"', f'href="{SITE_ROOT}"', 1)
    foot = from_the_site(one(FOOT, site, "foot"))
    copy_script = from_the_site(one(COPY_SCRIPT, site, "script tag for site/copy.js"))
    groups = "\n\n".join(
        group(word, [archive for archive in archives if system_of(archive[0]) == word])
        for word in SYSTEMS
        if any(system_of(archive[0]) == word for archive in archives)
    )

    body = f"""<header class="bar">
  <div class="measure bar__row">
    {wordmark}
    <nav class="bar__links" aria-label="previous.li">
      <a href="{SITE_ROOT}#what">
        <svg class="icon" aria-hidden="true"><use href="#info"></use></svg>
        What it is
      </a>
      <a href="{SITE_ROOT}#install">
        <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
        Install
      </a>
    </nav>
  </div>
</header>

<main id="top">

  <section class="section section--sunk">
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

{groups}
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

<title>{PAGE_TITLE}</title>
<meta name="description" content="{PAGE_DESCRIPTION}">
<link rel="canonical" href="{PAGE_ADDRESS}">

<meta property="og:type" content="website">
<meta property="og:url" content="{PAGE_ADDRESS}">
<meta property="og:title" content="{PAGE_TITLE}">
<meta property="og:description" content="{PAGE_DESCRIPTION}">
<meta name="twitter:title" content="{PAGE_TITLE}">
<meta name="twitter:description" content="{PAGE_DESCRIPTION}">
{preview_tags}

{head_tags}

<script type="application/ld+json">
{structured_data(archives)}
</script>
</head>
<body>

<svg xmlns="http://www.w3.org/2000/svg" style="display: none">
{symbols}
</svg>

{body}

{copy_script}

{umami_script}
</body>
</html>
"""


def validated_archives(records):
    """Return the complete download list in the page's established order."""
    if not isinstance(records, list) or len(records) != len(ARCHIVE_NAMES):
        raise ValueError(f"Expected {len(ARCHIVE_NAMES)} archives")
    archives = []
    for name, record in zip(ARCHIVE_NAMES, records):
        if not isinstance(record, dict) or record.keys() != {"name", "size", "sha256"}:
            raise ValueError(f"Invalid fields for {name}")
        if record["name"] != name:
            raise ValueError(f"Expected archive {name}")
        size, digest = record["size"], record["sha256"]
        if type(size) is not int or size <= 0:
            raise ValueError(f"Invalid byte count for {name}")
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
            raise ValueError(f"Invalid SHA-256 for {name}")
        archives.append((name, size, digest))
    return archives


def import_archives(folder):
    """Replace only the metadata after verifying the entire set."""
    records = [
        {"name": name, "size": size, "sha256": digest}
        for name, size, digest in archives_in(folder)
    ]
    validated_archives(records)
    METADATA.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the system archive page.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--import-archives", type=pathlib.Path, metavar="FOLDER",
                       help="verify the archives and update archives.json only")
    modes.add_argument("--check", action="store_true", help="fail if the page is stale")
    args = parser.parse_args(argv)
    if args.import_archives:
        import_archives(args.import_archives)
        return

    archives = validated_archives(json.loads(METADATA.read_text(encoding="utf-8")))
    output = page(SITE_PAGE.read_text(encoding="utf-8"), SPRITE.read_text(encoding="utf-8"), archives)
    if args.check:
        if not PAGE.is_file() or PAGE.read_bytes() != output.encode("utf-8"):
            raise SystemExit("Stale nextfiles/index.html. Run python3 nextfiles/build.py.")
        return
    PAGE.write_bytes(output.encode("utf-8"))
    print(f"{PAGE.relative_to(ROOT)}: {len(archives)} archives")


if __name__ == "__main__":
    main()
