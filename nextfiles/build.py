#!/usr/bin/env python3
"""Writes nextfiles/index.html, the page at https://previous.li/nextfiles/.

The folder systems/ beside that page holds the system archives Previously
installs, each `<name>.7z` with `<name>.7z.sha256` beside it in the format
`shasum -a 256 -c` reads. The page lists every archive with its size and
SHA-256 and downloads each one on its own.

The folder cards/ beside it holds the card images of each version of
Previously, one per system, which Raspberry Pi Imager writes. The page lists
those of the newest release of each version, taken from the list for Raspberry
Pi Imager that the release attaches on GitHub.

    python3 nextfiles/build.py --import-archives <folder>
    python3 nextfiles/build.py --import-cards
    python3 nextfiles/build.py
    python3 nextfiles/build.py --check

Only the import reads private archives. It updates archives.json after all
six files match their sidecars. The card import asks GitHub for the newest
releases and updates cards.json. Generation and checking use that metadata and
need neither the network nor the files.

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
import os
import pathlib
import re
import urllib.request
from html.parser import HTMLParser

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

#: Where cards.json lies, the card images of the newest releases as
#: `--import-cards` writes them.
CARDS = HERE / "cards.json"

#: The folder that holds the card images, relative to the page. Each version
#: has a folder in it, and each release a folder `v<version>` in that.
CARD_FOLDER = "cards/"

#: What a card image's file name ends in: a whole card, packed with xz.
CARD_SUFFIX = ".img.xz"

#: The media type of a card image.
CARD_MEDIA_TYPE = "application/x-xz"

#: The versions of Previously whose card images the page lists, in the order
#: the install section of previous.li shows them. Each has
#: `repository`, the GitHub repository whose releases are its releases;
#: `name`, how previous.li names the version, which heads its group;
#: `folder`, its folder in CARD_FOLDER, which every image of its list must lie in;
#: `manifest`, the file name of the list for Raspberry Pi Imager each release
#: attaches.
CARD_VERSIONS = (
    {
        "repository": "phranck/previously",
        "name": "Previously for Raspberry Pi OS",
        "folder": "linux",
        "manifest": "previously.rpi-imager-manifest",
    },
    {
        "repository": "phranck/previously-bm",
        "name": "Previously on bare metal",
        "folder": "bm",
        "manifest": "previously-bm.rpi-imager-manifest",
    },
)

#: Where GitHub's API answers about a repository, followed by `owner/name`.
GITHUB_REPOSITORIES = "https://api.github.com/repos/"

#: The environment variable that may hold a GitHub token. Without one the card
#: import asks GitHub anonymously, which works within GitHub's lower limit.
GITHUB_TOKEN_VARIABLE = "GITHUB_TOKEN"

#: How long the card import waits for GitHub, in seconds.
GITHUB_TIMEOUT_SECONDS = 30

#: The system a card image holds, as the end of its file name says it, such as
#: `nextstep-3.3` in `previously-bm-nextstep-3.3.img.xz`.
CARD_SYSTEM = re.compile(r"-(?P<system>[a-z]+-\d+(?:\.\d+)*)" + re.escape(CARD_SUFFIX) + "$")

#: The page's title, which search results and link previews show as well.
PAGE_TITLE = "NeXTSTEP and OPENSTEP archives for Previously"

#: What the page offers, for search results and link previews.
PAGE_DESCRIPTION = (
    "The NeXTSTEP and OPENSTEP disks Previously installs, each packed with the "
    "NeXT ROMs that start it, and the card images of Previously for Raspberry Pi "
    "Imager, to download one by one with its SHA-256."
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

#: The Umami website that counts this page, apart from previous.li's own.
UMAMI_WEBSITE_ID = "5219fdbc-8799-4348-acb6-a13b05c8f6d2"


class SourceParser(HTMLParser):
    """Locate fragments in the original text to preserve their exact markup."""

    def parse(self, source):
        self.source = source
        self.offsets = [0]
        for line in source.split("\n"):
            self.offsets.append(self.offsets[-1] + len(line) + 1)
        self.feed(source)
        self.close()

    def position(self):
        line, column = self.getpos()
        return self.offsets[line - 1] + column

    def after_endtag(self):
        return self.source.index(">", self.position()) + 1


def site_tag(raw, tag, attrs):
    """Rewrite only tags that point to the home page or its assets."""
    updated = attrs.copy()
    for key in ("href", "src"):
        value = attrs.get(key) or ""
        if key == "href" and value == "#top" and "wordmark" in (attrs.get("class") or "").split():
            updated[key] = SITE_ROOT
        elif tag == "use" and value.partition("#")[0].partition("?")[0] == "site/icons.svg" and "#" in value:
            updated[key] = "#" + value.partition("#")[2]
        elif value.startswith("site/"):
            updated[key] = SITE_ROOT + value
    if updated == attrs:
        return raw
    fields = "".join(
        f" {key}" if value is None else f' {key}="{html.escape(value)}"'
        for key, value in updated.items()
    )
    ending = " />" if raw.endswith("/>") else ">"
    return f"<{tag}{fields}{ending}"


class SiteFragments(SourceParser):
    """Select shared elements by their attributes, retaining text between tags."""

    def __init__(self, source):
        super().__init__()
        self.head = []
        self.preview = []
        self.parts = {}
        self.capture = None
        self.parse(source)

    def required(self, name):
        if name not in self.parts:
            raise ValueError(f"index.html has no {name}")
        return self.parts[name]

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = (attrs.get("class") or "").split()
        src = attrs.get("src") or ""
        raw = self.get_starttag_text()
        if not self.capture:
            if tag == "a" and "wordmark" in classes:
                self.capture = (tag, "wordmark")
            elif tag == "footer" and "foot" in classes:
                self.capture = (tag, "foot")
            elif tag == "script" and src.partition("?")[0] == "site/copy.js":
                self.capture = (tag, "script tag for site/copy.js")
            if self.capture:
                self.buffer = []
                self.cursor = self.position()

        if self.capture:
            if "href" in attrs or "src" in attrs:
                self.buffer.append(self.source[self.cursor:self.position()])
                self.buffer.append(site_tag(raw, tag, attrs))
                self.cursor = self.position() + len(raw)
            return

        if tag == "meta":
            name = attrs.get("name")
            prop = attrs.get("property") or ""
            if name in ("color-scheme", "theme-color"):
                self.head.append(raw)
            elif (name in ("twitter:card", "twitter:image")
                  or prop in ("og:site_name", "og:locale", "og:image") or prop.startswith("og:image:")):
                self.preview.append(raw)
        elif tag == "link" and attrs.get("rel") in ("icon", "apple-touch-icon", "preload", "stylesheet"):
            self.head.append(site_tag(raw, tag, attrs))
        elif tag == "script" and src.startswith("https://umami."):
            self.parts["Umami script tag"] = html.escape(src)

    def handle_endtag(self, tag):
        if self.capture and tag == self.capture[0]:
            self.buffer.append(self.source[self.cursor:self.after_endtag()])
            self.parts[self.capture[1]] = "".join(self.buffer)
            self.capture = None


class Icons(SourceParser):
    """Collect local references or original SVG symbols without reserializing paths."""

    def __init__(self, source):
        super().__init__()
        self.used = set()
        self.symbols = {}
        self.current = None
        self.parse(source)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == "use":
            href = attrs.get("href") or ""
            if href.startswith("#"):
                self.used.add(href[1:])
        elif tag == "symbol":
            self.current = attrs.get("id")
            self.start = self.position()

    def handle_endtag(self, tag):
        if tag == "symbol" and self.current:
            self.symbols[self.current] = self.source[self.start:self.after_endtag()]
            self.current = None

    def symbol(self, name):
        if name not in self.symbols:
            raise ValueError(f"site/icons.svg has no symbol {name!r}")
        return self.symbols[name]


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


def system_of(system):
    """@returns str - The word a system or an archive's name starts with, such
    as `nextstep` for `nextstep-3.3` or `nextstep-3.3.7z`.
    @raises ValueError where SYSTEMS does not know that word."""
    word = system.partition("-")[0]
    if word not in SYSTEMS:
        raise ValueError(f"{system} starts with no system build.py knows")
    return word


def system_version(system):
    """@returns tuple of int - The version of a system such as `nextstep-3.3`,
    as numbers that compare in order: (3, 3)."""
    return tuple(int(part) for part in system.partition("-")[2].split("."))


def system_order(system):
    """@returns tuple - What sorts systems the way the page shows them: by
    their order in SYSTEMS, then by version.
    @raises ValueError where SYSTEMS does not know the system."""
    return (list(SYSTEMS).index(system_of(system)), system_version(system))


def system_name(system):
    """@returns str - A system such as `nextstep-3.3`, written as it was in
    that version: NEXTSTEP 3.3 for `nextstep-3.3`, NeXTStep 2.2 for
    `nextstep-2.2`.
    @raises ValueError where SYSTEMS does not know the system."""
    word = system_of(system)
    number = system_version(system)
    name = next(name for since, name in SYSTEMS[word]["names"] if number >= since)
    return f"{name} {system.partition('-')[2]}"


def archive_system(archive):
    """@returns str - The system an archive such as `nextstep-3.3.7z` holds,
    `nextstep-3.3`."""
    return archive.removesuffix(ARCHIVE_SUFFIX)


def card_system(image):
    """@returns str - The system a card image holds, `nextstep-3.3` for
    `previously-bm-nextstep-3.3.img.xz`.
    @raises ValueError where the name ends in no system SYSTEMS knows."""
    match = CARD_SYSTEM.search(image)
    if not match:
        raise ValueError(f"{image} names no system")
    system = match.group("system")
    system_of(system)
    return system


def card_path(version, release, image):
    """@returns str - Where a card image lies, relative to the page, such as
    `cards/bm/v0.3.0/previously-bm-nextstep-3.3.img.xz`.

    @param version - One of CARD_VERSIONS.
    @param release - The tag of the release, such as `v0.3.0`.
    @param image - The image's file name.
    """
    return f"{CARD_FOLDER}{version['folder']}/{release}/{image}"


def release_number(release):
    """@returns str - A release's tag without its `v`: `0.3.0` for `v0.3.0`."""
    return release.removeprefix("v")


def structured_data(archives, cards):
    """@returns str - The JSON-LD that describes the downloads to search
    engines: a dataset whose downloads are the archives and the card images.

    @param archives - What archives_in returns.
    @param cards - What validated_cards returns.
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
                "name": system_name(archive_system(archive)),
                "contentUrl": f"{PAGE_ADDRESS}{ARCHIVE_FOLDER}{archive}",
                "encodingFormat": ARCHIVE_MEDIA_TYPE,
                "contentSize": f"{size} B",
            }
            for archive, size, _ in archives
        ] + [
            {
                "@type": "DataDownload",
                "name": f"{version['name']} {release_number(release)} with "
                        f"{system_name(card_system(image))}",
                "contentUrl": f"{PAGE_ADDRESS}{card_path(version, release, image)}",
                "encodingFormat": CARD_MEDIA_TYPE,
                "contentSize": f"{size} B",
            }
            for version, release, images in cards
            for image, size, _ in images
        ],
    }
    return json.dumps(data, indent=2)


def download_card(title, name, href, size, digest, code_id, subject):
    """@returns str - The card of one download, in parts: its system in the
    head, its file name, size and SHA-256 with a Copy button in the body, and
    its Download button in the foot.

    @param title - What heads the card, the system the file holds, as
      system_name writes it.
    @param name - The file's name.
    @param href - Where the file lies, relative to the page.
    @param size - Its size in bytes, which the card shows in megabytes.
    @param digest - The SHA-256 the card shows and copies.
    @param code_id - The id of the element that holds the SHA-256, unique on
      the page, which the Copy button names.
    @param subject - What Umami's events name the download after.
    """
    megabytes = size / BYTES_PER_MEGABYTE
    name = html.escape(name)
    title = html.escape(title)
    subject = html.escape(subject)
    return f"""        <article class="card card--parts">
          <header class="card__head">
            <h4 class="card__title">
              <svg class="icon" aria-hidden="true"><use href="#monitor"></use></svg>
              {title}
            </h4>
          </header>
          <div class="card__body">
            <p class="card__text">{name}, {megabytes:.1f} MB</p>
            <div class="codebox">
              <code class="codebox__code codebox__code--truncated" id="{code_id}" title="{digest}">{digest}</code>
              <button class="codebox__copy" type="button" aria-label="Copy the SHA-256" data-copy="{code_id}" data-umami-event="Copy SHA-256 of {subject}">
                <svg class="icon" aria-hidden="true"><use href="#copy"></use></svg>
              </button>
            </div>
          </div>
          <footer class="card__foot">
            <a class="button" href="{html.escape(href)}" download data-umami-event="Download {subject}">
              <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
              Download
            </a>
          </footer>
        </article>"""


def archive_card(archive, size, digest):
    """@returns str - The card of one system archive, which Umami's events
    name after its system.

    @param archive, size, digest - One entry of what archives_in returns.
    """
    system = archive_system(archive)
    title = system_name(system)
    return download_card(title, archive, f"{ARCHIVE_FOLDER}{archive}", size, digest,
                         f"sha256-{system}", title)


def image_card(version, release, image, size, digest):
    """@returns str - The card of one card image, which Umami's events name
    after its system and its version of Previously.

    @param version - One of CARD_VERSIONS.
    @param release - The tag of the release the image belongs to.
    @param image, size, digest - One image of what validated_cards returns.
    """
    system = card_system(image)
    title = system_name(system)
    return download_card(title, image, card_path(version, release, image), size, digest,
                         f"sha256-{version['folder']}-{system}", f"{title} card of {version['name']}")


def group(heading, cards):
    """@returns str - Cards under a heading.

    @param heading - What heads the group, as plain text.
    @param cards - The cards' markup, in the order the page shows them.
    """
    joined = "\n\n".join(cards)
    return f"""      <div class="card-group">
        <h3 class="card-group__head">
          {html.escape(heading)}
        </h3>
        <div class="cards cards--pairs">
{joined}
        </div>
      </div>"""


def page(site, sprite, archives, cards):
    """The whole page.

    @param site - str, index.html of previous.li.
    @param sprite - str, site/icons.svg.
    @param archives - What archives_in returns.
    @param cards - What validated_cards returns.
    @returns str, nextfiles/index.html.
    """
    shared = SiteFragments(site)
    head_tags = "\n".join(shared.head)
    preview_tags = "\n".join(shared.preview)
    umami = shared.required("Umami script tag")
    host = SITE_ADDRESS.removeprefix("https://").rstrip("/")
    umami_script = (
        f'<script defer src="{umami}" data-website-id="{UMAMI_WEBSITE_ID}" '
        f'data-domains="{host}"></script>'
    )
    wordmark = shared.required("wordmark")
    foot = shared.required("foot")
    copy_script = shared.required("script tag for site/copy.js")
    groups = "\n\n".join(
        group(f"{SYSTEMS[word]['group']} Versions",
              [archive_card(*archive) for archive in archives if system_of(archive[0]) == word])
        for word in SYSTEMS
        if any(system_of(archive[0]) == word for archive in archives)
    )
    card_groups = "\n\n".join(
        group(f"{version['name']} {release_number(release)}",
              [image_card(version, release, *image) for image in images])
        for version, release, images in cards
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

  <section class="section">
    <div class="measure">
      <div class="section__head">
        <p class="section__kicker">
          <svg class="icon" aria-hidden="true"><use href="#download-simple"></use></svg>
          Card images
        </p>
        <h2>The cards Raspberry Pi Imager writes</h2>
        <p class="section__lead">Each image is a whole card with Previously and one system,
          which starts as a NeXTcube Turbo, packed with xz. Raspberry Pi Imager writes these
          images from the list each release brings and checks them by itself. The SHA-256
          belongs to the unpacked image, which
          <code><span class="syntax__command">xz</span> <span class="syntax__flag">-dc</span> &lt;image&gt; | <span class="syntax__command">shasum</span> <span class="syntax__flag">-a</span> 256</code>
          prints.</p>
      </div>

{card_groups}
    </div>
  </section>

</main>

{foot}"""

    names = sorted(Icons(body).used | set(SCRIPT_SYMBOLS))
    icons = Icons(sprite)
    symbols = "\n".join(icons.symbol(name) for name in names)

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
{structured_data(archives, cards)}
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


def valid_image(name, size, digest):
    """@returns tuple - (name, size, digest) of one card image.
    @raises ValueError where the name holds no system SYSTEMS knows, the size
      is no positive whole number, or the digest no SHA-256 in lowercase hex."""
    if not isinstance(name, str) or "/" in name or not name.endswith(CARD_SUFFIX):
        raise ValueError(f"Invalid card image name {name!r}")
    card_system(name)
    if type(size) is not int or size <= 0:
        raise ValueError(f"Invalid byte count for {name}")
    if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError(f"Invalid SHA-256 for {name}")
    return (name, size, digest)


def validated_cards(records):
    """The card images of each version, checked, in the page's order.

    @param records - cards.json as read: one entry per version of
      CARD_VERSIONS in that order, each with `repository`, `release` and
      `images`, where each image has `name`, `size` and `sha256`.
    @returns list of (version, release, images), where version is one of
      CARD_VERSIONS and images a list of (name, size in bytes, SHA-256) sorted
      by system_order.
    @raises ValueError where an entry is missing, misnamed, malformed or holds
      a system twice.
    """
    if not isinstance(records, list) or len(records) != len(CARD_VERSIONS):
        raise ValueError(f"Expected {len(CARD_VERSIONS)} versions of card images")
    cards = []
    for version, record in zip(CARD_VERSIONS, records):
        repository = version["repository"]
        if not isinstance(record, dict) or record.keys() != {"repository", "release", "images"}:
            raise ValueError(f"Invalid fields for {repository}")
        if record["repository"] != repository:
            raise ValueError(f"Expected the card images of {repository}")
        release = record["release"]
        if not isinstance(release, str) or not re.fullmatch(r"v\d+(?:\.\d+)*", release):
            raise ValueError(f"Invalid release {release!r} of {repository}")
        images = record["images"]
        if not isinstance(images, list) or not images:
            raise ValueError(f"{repository} {release} lists no card image")
        checked = []
        for image in images:
            if not isinstance(image, dict) or image.keys() != {"name", "size", "sha256"}:
                raise ValueError(f"Invalid card image fields in {repository} {release}")
            checked.append(valid_image(image["name"], image["size"], image["sha256"]))
        systems = [card_system(name) for name, _, _ in checked]
        if len(set(systems)) != len(systems):
            raise ValueError(f"{repository} {release} lists a system twice")
        cards.append((version, release, sorted(checked, key=lambda image: system_order(card_system(image[0])))))
    return cards


def images_in(version, release, manifest):
    """The card images a release's list for Raspberry Pi Imager offers.

    The list names each image once per board it starts on, so an image that
    appears twice is listed once.

    @param version - One of CARD_VERSIONS.
    @param release - The tag of the release, such as `v0.3.0`.
    @param manifest - The list as parsed JSON, whose `os_list` entries have
      `url`, `image_download_size` and `extract_sha256`.
    @returns list of (name, size of the packed image in bytes, SHA-256 of the
      unpacked image), sorted by system_order.
    @raises ValueError where an image lies outside the release's folder on
      this host, or one image is listed with two sizes or digests.
    """
    folder = PAGE_ADDRESS + card_path(version, release, "")
    images = {}
    for entry in manifest["os_list"]:
        url = entry["url"]
        if not url.startswith(folder):
            raise ValueError(f"{url} lies outside {folder}")
        image = valid_image(url.removeprefix(folder), entry["image_download_size"], entry["extract_sha256"])
        if images.setdefault(image[0], image) != image:
            raise ValueError(f"{url} is listed with two sizes or digests")
    if not images:
        raise ValueError(f"{version['repository']} {release} lists no card image")
    return sorted(images.values(), key=lambda image: system_order(card_system(image[0])))


def fetched_json(url):
    """@returns The JSON GitHub answers at url, parsed. Sends the token in
    GITHUB_TOKEN_VARIABLE only to GitHub's API, never to a download it
    redirects to.
    @raises urllib.error.URLError where GitHub does not answer."""
    request = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json"})
    token = os.environ.get(GITHUB_TOKEN_VARIABLE)
    if token and url.startswith(GITHUB_REPOSITORIES):
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=GITHUB_TIMEOUT_SECONDS) as answer:
        return json.load(answer)


def latest_release(version):
    """Asks GitHub for the newest published release of a version and the list
    for Raspberry Pi Imager it attaches.

    @param version - One of CARD_VERSIONS.
    @returns tuple of (tag, list as parsed JSON).
    @raises ValueError where the release attaches no list.
    """
    release = fetched_json(f"{GITHUB_REPOSITORIES}{version['repository']}/releases/latest")
    tag = release["tag_name"]
    for asset in release["assets"]:
        if asset["name"] == version["manifest"]:
            return tag, fetched_json(asset["browser_download_url"])
    raise ValueError(f"{version['repository']} {tag} attaches no {version['manifest']}")


def import_cards(fetch=latest_release):
    """Writes cards.json from the newest release of each version, and leaves
    it as it is where any version fails.

    @param fetch - What asks for a version's newest release and its list, as
      latest_release does, which tests replace.
    """
    records = []
    for version in CARD_VERSIONS:
        release, manifest = fetch(version)
        records.append({
            "repository": version["repository"],
            "release": release,
            "images": [
                {"name": name, "size": size, "sha256": digest}
                for name, size, digest in images_in(version, release, manifest)
            ],
        })
    validated_cards(records)
    CARDS.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the system archive page.")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--import-archives", type=pathlib.Path, metavar="FOLDER",
                       help="verify the archives and update archives.json only")
    modes.add_argument("--import-cards", action="store_true",
                       help="read the newest releases' card images into cards.json only")
    modes.add_argument("--check", action="store_true", help="fail if the page is stale")
    args = parser.parse_args(argv)
    if args.import_archives:
        import_archives(args.import_archives)
        return
    if args.import_cards:
        import_cards()
        return

    archives = validated_archives(json.loads(METADATA.read_text(encoding="utf-8")))
    cards = validated_cards(json.loads(CARDS.read_text(encoding="utf-8")))
    output = page(SITE_PAGE.read_text(encoding="utf-8"), SPRITE.read_text(encoding="utf-8"),
                  archives, cards)
    if args.check:
        if not PAGE.is_file() or PAGE.read_bytes() != output.encode("utf-8"):
            raise SystemExit("Stale nextfiles/index.html. Run python3 nextfiles/build.py.")
        return
    PAGE.write_bytes(output.encode("utf-8"))
    images = sum(len(version_images) for _, _, version_images in cards)
    print(f"{PAGE.relative_to(ROOT)}: {len(archives)} archives, {images} card images")


if __name__ == "__main__":
    main()
