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


def write_archive(folder, name, content, digest=None):
    """Writes an archive and its .sha256 file into folder, with the digest of
    content unless another digest is given."""
    (folder / name).write_bytes(content)
    digest = digest or hashlib.sha256(content).hexdigest()
    (folder / (name + build.CHECKSUM_SUFFIX)).write_text(f"{digest}  {name}\n")


class BuildTest(unittest.TestCase):
    def setUp(self):
        root = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = root / "systems"
        self.folder.mkdir()
        self.enterContext(patch.multiple(build, ROOT=root, METADATA=root / "archives.json",
                                         PAGE=root / "index.html"))
        for name in build.ARCHIVE_NAMES:
            write_archive(self.folder, name, name.encode())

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


class PageTest(unittest.TestCase):
    """The page written from a folder of archives and the real index.html."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = pathlib.Path(directory.name)
        for name, content in ARCHIVES.items():
            write_archive(self.folder, name, content)
        self.page = build.page(
            build.SITE_PAGE.read_text(), build.SPRITE.read_text(), build.archives_in(self.folder)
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
        result = build.page(site, sprite, build.archives_in(self.folder))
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
            [f"{build.PAGE_ADDRESS}{build.ARCHIVE_FOLDER}{name}" for name in sorted(ARCHIVES)],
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
            "nextstep-2.2.7z": "NeXTStep 2.2",
            "nextstep-3.0.7z": "NeXTStep 3.0",
            "nextstep-3.2.7z": "NeXTSTEP 3.2",
            "nextstep-3.3.7z": "NEXTSTEP 3.3",
            "openstep-4.0.7z": "OPENSTEP 4.0",
            "openstep-4.2.7z": "OPENSTEP 4.2",
        }
        for archive, name in names.items():
            self.assertEqual(build.system_name(archive), name)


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
