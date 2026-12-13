"""Tests for nextfiles/build.py.

    python3 -m unittest discover -s nextfiles
"""

import hashlib
import json
import pathlib
import re
import tempfile
import unittest
from unittest.mock import patch

import build

#: Two archives with made-up content, by file name.
ARCHIVES = {"nextstep-3.3.7z": b"three point three", "openstep-4.2.7z": b"four point two"}

#: The systems each made-up release offers, out of the page's order, because
#: the page sorts them.
CARD_SYSTEMS = ("openstep-4.2", "nextstep-3.3", "nextstep-2.2")

#: The made-up release of each version, by repository.
RELEASES = {"phranck/previously": "v1.13.0", "phranck/previously-bm": "v0.3.0"}


def write_archive(folder, name, content, digest=None):
    """Writes an archive and its .sha256 file into folder, with the digest of
    content unless another digest is given."""
    (folder / name).write_bytes(content)
    digest = digest or hashlib.sha256(content).hexdigest()
    (folder / (name + build.CHECKSUM_SUFFIX)).write_text(f"{digest}  {name}\n")


def image_name(version, system):
    """@returns str - The file name a version gives the image of a system,
    such as `previously-bm-nextstep-3.3.img.xz`."""
    return f"{version['manifest'].removesuffix('.rpi-imager-manifest')}-{system}{build.CARD_SUFFIX}"


def image_digest(version, system):
    """@returns str - A made-up SHA-256 of one version's image of a system."""
    return hashlib.sha256(f"{version['folder']} {system}".encode()).hexdigest()


def manifest(version, release, systems=CARD_SYSTEMS):
    """@returns dict - A list for Raspberry Pi Imager as a release of version
    attaches it, naming each image once for the Pi 4 and once for the Pi 5."""
    return {"os_list": [
        {
            "url": f"{build.PAGE_ADDRESS}{build.card_path(version, release, image_name(version, system))}",
            "image_download_size": 1000 + index,
            "extract_sha256": image_digest(version, system),
            "devices": [device],
        }
        for device in ("pi4-64bit", "pi5-64bit")
        for index, system in enumerate(systems)
    ]}


def fetch_releases(version):
    """Answers for latest_release with the made-up release of a version."""
    release = RELEASES[version["repository"]]
    return release, manifest(version, release)


def card_records():
    """@returns list - What import_cards writes for the made-up releases."""
    return [
        {
            "repository": version["repository"],
            "release": RELEASES[version["repository"]],
            "images": [
                {"name": name, "size": size, "sha256": digest}
                for name, size, digest in build.images_in(version, *fetch_releases(version))
            ],
        }
        for version in build.CARD_VERSIONS
    ]


class BuildTest(unittest.TestCase):
    def setUp(self):
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = root / "systems"
        self.folder.mkdir()
        self.enterContext(patch.multiple(build, ROOT=root, METADATA=root / "archives.json",
                                         CARDS=root / "cards.json", PAGE=root / "index.html"))
        for name in build.ARCHIVE_NAMES:
            write_archive(self.folder, name, name.encode())
        build.CARDS.write_text(json.dumps(card_records()))

    def test_builds_and_checks_without_private_archives(self):
        build.main(["--import-archives", str(self.folder)])
        self.assertFalse(build.PAGE.exists())
        self.folder.rename(self.folder.with_name("offline"))
        build.main([])
        build.main(["--check"])
        page = build.PAGE.read_text()
        for name in build.ARCHIVE_NAMES:
            code_id = "sha256-" + name.removesuffix(".7z")
            self.assertIn(f'data-copy="{code_id}"', page)
            self.assertIn(f'id="{code_id}" title="{hashlib.sha256(name.encode()).hexdigest()}"', page)
        build.PAGE.write_text("stale")
        with self.assertRaisesRegex(SystemExit, "Stale"):
            build.main(["--check"])
        self.assertEqual(build.PAGE.read_text(), "stale")

    def test_failed_import_preserves_metadata(self):
        build.METADATA.write_text("original")
        last = self.folder / build.ARCHIVE_NAMES[-1]
        last.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "does not match"):
            build.import_archives(self.folder)
        last.unlink()
        with self.assertRaisesRegex(ValueError, "Expected"):
            build.import_archives(self.folder)
        self.assertEqual(build.METADATA.read_text(), "original")

    def test_rejects_invalid_metadata(self):
        build.import_archives(self.folder)
        records = json.loads(build.METADATA.read_text())
        for field, value in [("name", records[1]["name"]), ("size", True), ("size", 0),
                             ("sha256", "bad"), ("path", "private")]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                build.validated_archives([{**records[0], field: value}, *records[1:]])


class CardsTest(unittest.TestCase):
    """How the card images of the newest releases reach cards.json."""

    def setUp(self):
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(build, "CARDS", root / "cards.json"))
        self.version = build.CARD_VERSIONS[1]

    def test_imports_every_image_once_in_the_page_order(self):
        build.import_cards(fetch_releases)
        records = json.loads(build.CARDS.read_text())
        self.assertEqual(records, card_records())
        for version, record in zip(build.CARD_VERSIONS, records):
            self.assertEqual(record["release"], RELEASES[version["repository"]])
            self.assertEqual(
                [image["name"] for image in record["images"]],
                [image_name(version, system) for system in ("nextstep-2.2", "nextstep-3.3", "openstep-4.2")],
            )
            self.assertEqual(record["images"][0]["sha256"], image_digest(version, "nextstep-2.2"))

    def test_failed_import_preserves_cards(self):
        build.CARDS.write_text("original")

        def outside(version):
            release, listed = fetch_releases(version)
            listed["os_list"][0]["url"] = "https://example.com/" + image_name(version, "nextstep-3.3")
            return release, listed

        with self.assertRaisesRegex(ValueError, "lies outside"):
            build.import_cards(outside)
        self.assertEqual(build.CARDS.read_text(), "original")

    def test_refuses_an_image_of_another_release_or_version(self):
        for release, folder in [("v0.2.2", "bm"), ("v0.3.0", "linux")]:
            listed = manifest({**self.version, "folder": folder}, release)
            with self.subTest(release=release, folder=folder), self.assertRaisesRegex(ValueError, "lies outside"):
                build.images_in(self.version, "v0.3.0", listed)

    def test_refuses_one_image_with_two_digests(self):
        listed = manifest(self.version, "v0.3.0")
        listed["os_list"][0]["extract_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "two sizes or digests"):
            build.images_in(self.version, "v0.3.0", listed)

    def test_refuses_a_release_without_images_or_with_an_unknown_system(self):
        with self.assertRaisesRegex(ValueError, "lists no card image"):
            build.images_in(self.version, "v0.3.0", manifest(self.version, "v0.3.0", ()))
        with self.assertRaisesRegex(ValueError, "no system"):
            build.images_in(self.version, "v0.3.0", manifest(self.version, "v0.3.0", ("rhapsody-5.1",)))

    def test_rejects_invalid_cards(self):
        records = card_records()
        image = records[0]["images"][0]
        for change in [
            {"repository": "phranck/elsewhere"},
            {"release": "latest"},
            {"images": []},
            {"images": [image, image]},
            {"images": [{**image, "size": True}]},
            {"images": [{**image, "sha256": "bad"}]},
            {"images": [{**image, "name": "../" + image["name"]}]},
            {"extra": "private"},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                build.validated_cards([{**records[0], **change}, *records[1:]])
        with self.assertRaises(ValueError):
            build.validated_cards(records[:1])


class PageTest(unittest.TestCase):
    """The page written from a folder of archives and the real index.html."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = pathlib.Path(directory.name)
        for name, content in ARCHIVES.items():
            write_archive(self.folder, name, content)
        self.cards = build.validated_cards(card_records())
        self.page = build.page(
            build.SITE_PAGE.read_text(), build.SPRITE.read_text(), build.archives_in(self.folder),
            self.cards,
        )

    def test_shared_markup_survives_attribute_reordering(self):
        site = """
        <head>
          <meta content="dark" name="color-scheme">
          <meta content="en_US" property="og:locale">
          <link href="site/site.css?v=abc" rel="stylesheet">
        </head>
        <a href="#top" class="wordmark">Previously</a>
        <footer id="bottom" class="foot">
          <!-- Keep &amp; spelling -->
          <img src='site/icon.png' alt="A &amp; B" />
          <svg><use x="0" href="site/icons.svg?v=abc#github"></use></svg>
        </footer>
        <script defer src="site/copy.js?v=abc"></script>
        <script data-website-id="home" src="https://umami.example/script.js" defer></script>
        """
        sprite = build.SPRITE.read_text().replace('<symbol id="github"', '<symbol x="0" id="github"')
        result = build.page(site, sprite, build.archives_in(self.folder), self.cards)
        for fragment in [
            '<meta content="dark" name="color-scheme">',
            '<meta content="en_US" property="og:locale">',
            '<link href="/site/site.css?v=abc" rel="stylesheet">',
            '<a href="/" class="wordmark">Previously</a>',
            '<footer id="bottom" class="foot">',
            '<!-- Keep &amp; spelling -->',
            '<img src="/site/icon.png" alt="A &amp; B" />',
            '<use x="0" href="#github">',
            '<symbol x="0" id="github"',
            '<script defer src="/site/copy.js?v=abc"></script>',
            'src="https://umami.example/script.js"',
        ]:
            self.assertIn(fragment, result)
        self.assertNotIn('data-website-id="home"', result)

    def test_lists_every_archive_with_its_digest_and_download(self):
        for name, content in ARCHIVES.items():
            self.assertIn(hashlib.sha256(content).hexdigest(), self.page)
            self.assertIn(f'href="{build.ARCHIVE_FOLDER}{name}" download', self.page)
        self.assertIn("NEXTSTEP 3.3", self.page)
        self.assertIn("OPENSTEP 4.2", self.page)

    def test_lists_the_card_images_of_each_version_under_its_release(self):
        headings = [self.page.index(f"{version['name']} {RELEASES[version['repository']].removeprefix('v')}\n        </h3>")
                    for version in build.CARD_VERSIONS]
        self.assertLess(self.page.index("The cards Raspberry Pi Imager writes"), headings[0])
        self.assertLess(headings[0], headings[1])
        for version, start, end in zip(build.CARD_VERSIONS, headings, [*headings[1:], len(self.page)]):
            release = RELEASES[version["repository"]]
            section = self.page[start:end]
            for system in CARD_SYSTEMS:
                name = image_name(version, system)
                with self.subTest(name=name):
                    self.assertIn(f'href="cards/{version["folder"]}/{release}/{name}" download', section)
                    self.assertIn(f'title="{image_digest(version, system)}"', section)
                    self.assertIn(f'data-copy="sha256-{version["folder"]}-{system}"', section)
            self.assertIn(f'data-umami-event="Download NEXTSTEP 3.3 card of {version["name"]}"', section)
            self.assertLess(section.index("NeXTStep 2.2\n"), section.index("OPENSTEP 4.2\n"))

    def test_every_icon_is_in_the_page(self):
        defined = set(re.findall(r'<symbol id="([\w-]+)"', self.page))
        used = set(re.findall(r'<use href="#([\w-]+)"', self.page)) | set(build.SCRIPT_SYMBOLS)
        self.assertTrue(used)
        self.assertEqual(used - defined, set())

    def test_groups_the_systems_under_their_headings(self):
        nextstep = self.page.index("NeXTSTEP Versions\n        </h3>")
        openstep = self.page.index("OPENSTEP Versions\n        </h3>")
        self.assertLess(nextstep, self.page.index("NEXTSTEP 3.3\n            </h4>"))
        self.assertLess(self.page.index("NEXTSTEP 3.3\n            </h4>"), openstep)
        self.assertLess(openstep, self.page.index("OPENSTEP 4.2\n            </h4>"))
        self.assertIn("NeXTSTEP Versions\n        </h3>", self.page)
        self.assertIn("OPENSTEP Versions\n        </h3>", self.page)

    def test_describes_itself_to_search_engines_and_link_previews(self):
        self.assertIn(f'<meta property="og:url" content="{build.PAGE_ADDRESS}">', self.page)
        self.assertIn(f'<meta property="og:title" content="{build.PAGE_TITLE}">', self.page)
        self.assertIn('<meta property="og:image" content="https://previous.li/site/shots/og.png">', self.page)
        self.assertIn('<meta name="twitter:card"', self.page)
        data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', self.page, re.DOTALL).group(1))
        self.assertEqual(data["@type"], "Dataset")
        self.assertEqual(
            [download["contentUrl"] for download in data["distribution"]],
            [f"{build.PAGE_ADDRESS}{build.ARCHIVE_FOLDER}{name}" for name in sorted(ARCHIVES)]
            + [f"{build.PAGE_ADDRESS}{build.card_path(version, release, name)}"
               for version, release, images in self.cards for name, _, _ in images],
        )

    def test_counts_its_visits_under_its_own_host(self):
        self.assertIn('src="https://umami.layered.work/script.js"', self.page)
        self.assertIn('data-website-id="5219fdbc-8799-4348-acb6-a13b05c8f6d2"', self.page)
        self.assertIn('data-domains="previous.li"', self.page)
        self.assertIn('data-umami-event="Download NEXTSTEP 3.3"', self.page)

    def test_names_every_file_of_previous_li_from_the_root(self):
        self.assertNotIn('="site/', self.page)
        self.assertIn('href="/site/site.css?v=', self.page)
        self.assertIn('src="/site/copy.js?v=', self.page)
        self.assertIn('<a class="wordmark" href="/">', self.page)


class SystemNameTest(unittest.TestCase):
    """How each version's name is written."""

    def test_follows_the_spelling_of_each_version(self):
        names = {
            "nextstep-2.2": "NeXTStep 2.2",
            "nextstep-3.0": "NeXTStep 3.0",
            "nextstep-3.2": "NeXTSTEP 3.2",
            "nextstep-3.3": "NEXTSTEP 3.3",
            "openstep-4.0": "OPENSTEP 4.0",
            "openstep-4.2": "OPENSTEP 4.2",
        }
        for system, name in names.items():
            self.assertEqual(build.system_name(system), name)

    def test_reads_the_system_from_archives_and_card_images(self):
        self.assertEqual(build.archive_system("nextstep-3.3.7z"), "nextstep-3.3")
        self.assertEqual(build.card_system("previously-bm-openstep-4.2.img.xz"), "openstep-4.2")
        self.assertEqual(build.card_system("previously-nextstep-2.2.img.xz"), "nextstep-2.2")


class ArchivesTest(unittest.TestCase):
    """What archives_in refuses."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = pathlib.Path(directory.name)

    def test_refuses_an_archive_that_does_not_match_its_checksum(self):
        write_archive(self.folder, "nextstep-3.3.7z", b"content", digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "does not match"):
            build.archives_in(self.folder)

    def test_refuses_an_archive_without_checksum(self):
        (self.folder / "nextstep-3.3.7z").write_bytes(b"content")
        with self.assertRaisesRegex(ValueError, "has no"):
            build.archives_in(self.folder)

    def test_refuses_an_empty_folder(self):
        with self.assertRaisesRegex(ValueError, "holds no"):
            build.archives_in(self.folder)


if __name__ == "__main__":
    unittest.main()
