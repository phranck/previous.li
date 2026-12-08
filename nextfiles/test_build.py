"""Tests for nextfiles/build.py.

    python3 -m unittest discover -s nextfiles
"""

import hashlib
import json
import pathlib
import re
import tempfile
import unittest

import build

#: Two archives with made-up content, by file name.
ARCHIVES = {"nextstep-3.3.7z": b"three point three", "openstep-4.2.7z": b"four point two"}


def write_archive(folder, name, content, digest=None):
    """Writes an archive and its .sha256 file into folder, with the digest of
    content unless another digest is given."""
    (folder / name).write_bytes(content)
    digest = digest or hashlib.sha256(content).hexdigest()
    (folder / (name + build.CHECKSUM_SUFFIX)).write_text(f"{digest}  {name}\n")


class PageTest(unittest.TestCase):
    """The page written from a folder of archives and the real index.html."""

    def setUp(self):
        self.folder = pathlib.Path(tempfile.mkdtemp())
        for name, content in ARCHIVES.items():
            write_archive(self.folder, name, content)
        self.page = build.page(
            build.SITE_PAGE.read_text(), build.SPRITE.read_text(), build.archives_in(self.folder)
        )

    def test_lists_every_archive_with_its_digest_and_download(self):
        for name, content in ARCHIVES.items():
            self.assertIn(hashlib.sha256(content).hexdigest(), self.page)
            self.assertIn(f'href="{build.ARCHIVE_FOLDER}{name}" download', self.page)
        self.assertIn("NEXTSTEP 3.3", self.page)
        self.assertIn("OPENSTEP 4.2", self.page)

    def test_every_icon_is_in_the_page(self):
        defined = set(re.findall(r'<symbol id="([\w-]+)"', self.page))
        used = set(build.USED_SYMBOL.findall(self.page)) | set(build.SCRIPT_SYMBOLS)
        self.assertTrue(used)
        self.assertEqual(used - defined, set())

    def test_groups_the_systems_under_their_logos(self):
        nextstep = self.page.index('<img class="card-group__logo" src="nextstep-logo.png"')
        openstep = self.page.index('<img class="card-group__logo" src="openstep-logo.png"')
        self.assertLess(nextstep, self.page.index("NEXTSTEP 3.3\n          </h4>"))
        self.assertLess(self.page.index("NEXTSTEP 3.3\n          </h4>"), openstep)
        self.assertLess(openstep, self.page.index("OPENSTEP 4.2\n          </h4>"))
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
        self.assertIn('data-domains="nextfiles.previous.li"', self.page)
        self.assertIn('data-umami-event="Download NEXTSTEP 3.3"', self.page)

    def test_names_no_file_of_previous_li_relatively(self):
        self.assertNotIn('="site/', self.page)
        self.assertIn(f'href="{build.SITE_ADDRESS}site/site.css?v=', self.page)
        self.assertIn(f'src="{build.SITE_ADDRESS}site/copy.js?v=', self.page)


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
        self.folder = pathlib.Path(tempfile.mkdtemp())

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
