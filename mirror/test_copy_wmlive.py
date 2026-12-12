"""Offline regression tests for the Window Maker Live mirror."""

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import copy_wmlive as mirror


class MirrorTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.target = self.root / "mirror"
        self.target.mkdir()
        self.archive = Path(__file__).resolve().parents[1] / mirror.DEFAULT_TARGET
        self.suite = f"dists/{mirror.SUITE}/"
        self.index = mirror.INDEX_DIRECTORY + "Packages"
        self.package = "pool/main/p/previous/example.deb"

    def run_copy(self, fetch):
        with patch.object(mirror, "fetched", side_effect=fetch):
            return mirror.main(["copy_wmlive.py", str(self.target)])

    def local_file(self, url):
        return (self.archive / url.removeprefix(mirror.ARCHIVE_URL + "/")).read_bytes()

    def test_signed_copy_reuses_valid_packages(self):
        self.assertEqual(self.run_copy(self.local_file), 0)
        files = [p for p in self.target.rglob("*") if p.is_file()]
        packages = {p: p.stat().st_ino for p in files if p.suffix == ".deb"}
        self.assertTrue(packages)

        def metadata_only(url):
            self.assertNotIn("/pool/", url)
            return self.local_file(url)

        self.assertEqual(self.run_copy(metadata_only), 0)
        for path in files:
            self.assertEqual(path.read_bytes(), (self.archive / path.relative_to(self.target)).read_bytes())
        self.assertEqual(packages, {p: p.stat().st_ino for p in packages})

    def test_wrong_fingerprint(self):
        with patch.object(mirror, "SIGNING_FINGERPRINT", "0" * 40), self.assertRaises(SystemExit):
            self.run_copy(self.local_file)
        self.assertEqual(list(self.target.iterdir()), [])

    def assert_rejected(self, *, mixed=False, extra_index=None, filename=None):
        data = b"package"
        packages = (
            f"Package: previous\nFilename: {filename or self.package}\n"
            f"Size: {len(data)}\nSHA256: {mirror.digest_of(data)}\n"
        ).encode()
        entries = {self.index: packages}
        if extra_index:
            entries[extra_index] = b"extra"
        release = b"SHA256:\n" + b"".join(
            f" {mirror.digest_of(content)} {len(content)} {path}\n".encode()
            for path, content in entries.items()
        )
        files = {self.suite + path: content for path, content in entries.items()}
        files[self.suite + "InRelease"] = b"inline signature"
        files[self.suite + "Release"] = release
        files[self.suite + "Release.gpg"] = b"detached signature"
        files[filename or self.package] = data

        def verify(args, **kwargs):
            if args[0] == "gpg":
                return subprocess.CompletedProcess(args, 0)
            status = f"[GNUPG:] VALIDSIG {mirror.SIGNING_FINGERPRINT} 0\n"
            fd = int(args[args.index("--status-fd") + 1])
            if fd == 1:
                return subprocess.CompletedProcess(args, 0, stdout=status)
            os.write(fd, status.encode())
            payload = b"older release\n" if mixed else release
            return subprocess.CompletedProcess(args, 0, stdout=payload if "--output" in args else b"")

        before = set(self.root.rglob("*"))
        with patch.object(subprocess, "run", side_effect=verify), self.assertRaises(SystemExit):
            self.run_copy(lambda url: files[url.removeprefix(mirror.ARCHIVE_URL + "/")])
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_mixed_signed_snapshots(self):
        self.assert_rejected(mixed=True)

    def test_index_traversal(self):
        self.assert_rejected(extra_index=mirror.INDEX_DIRECTORY + "../outside")

    def test_invalid_package_paths(self):
        for name in ("pool/../outside", "../outside", str(self.root / "outside"), "dists/file"):
            with self.subTest(name=name):
                self.assert_rejected(filename=name)

    def test_pool_symlink(self):
        (self.target / "pool").symlink_to(self.root, target_is_directory=True)
        self.assert_rejected()

    def test_symlink_escape_before_package_write(self):
        (self.target / "dists").symlink_to(self.root, target_is_directory=True)
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
