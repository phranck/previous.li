"""Test the public pointers offline with an isolated PATH and harmless Bash fixtures."""

import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from generate import PINS, ROOT, render

SCRIPT = b"""#!/usr/bin/env bash
echo ran > ran
if read -r line; then exit 90; fi
printf '<%s>\\n' "$@"
exit 23
"""


class PointerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.scratch = self.root / "private tmp"
        self.scratch.mkdir()
        for tool in ("bash", "mktemp", "rm"):
            (self.root / tool).symlink_to(shutil.which(tool))
        self.stub("curl", """[[ "$7" == "$EXPECTED" ]] || exit 91
/bin/cat fixture > "$6"
exit "$DOWNLOAD_STATUS"
""")

    def stub(self, name, body):
        path = self.root / name
        path.write_text("#!/bin/bash\nset -eu\n" + body)
        path.chmod(0o700)

    def check_channels(self, data, status, *, download=0, production=False):
        (self.root / "fixture").write_bytes(data)
        for name, (repo, commit, path, digest) in PINS.items():
            with self.subTest(name=name):
                marker = self.root / "ran"
                marker.unlink(missing_ok=True)
                pointer = (ROOT / name).read_text()
                if not production:
                    pointer = pointer.replace(digest, hashlib.sha256(SCRIPT).hexdigest())
                result = subprocess.run(
                    ["bash", "-s", "--", "--update-admin", "a b", ""],
                    input=pointer + "exit 99\n",
                    cwd=self.root, text=True, capture_output=True,
                    env={"PATH": str(self.root), "TMPDIR": str(self.scratch),
                         "EXPECTED": f"https://raw.githubusercontent.com/phranck/{repo}/{commit}/{path}",
                         "DOWNLOAD_STATUS": str(download)},
                )
                self.assertEqual(result.returncode, status, result.stderr)
                self.assertEqual(marker.exists(), status == 23)
                if status == 23:
                    self.assertEqual(result.stdout, "<--update-admin>\n<a b>\n<>\n")
                self.assertEqual(list(self.scratch.iterdir()), [])

    def use_hash(self):
        tool = "sha256sum" if shutil.which("sha256sum") else "shasum"
        (self.root / tool).symlink_to(shutil.which(tool))

    def test_generated_files(self):
        self.assertEqual(set(PINS), {"install.sh", "install-bm.sh"})
        for name in PINS:
            self.assertEqual((ROOT / name).read_bytes(), render(name).encode())

    def test_arguments_stdin_and_exit_code(self):
        self.use_hash()
        self.check_channels(SCRIPT, 23)

    @unittest.skipUnless(shutil.which("shasum"), "shasum unavailable")
    def test_shasum(self):
        (self.root / "shasum").symlink_to(shutil.which("shasum"))
        self.check_channels(SCRIPT, 23)

    def test_production_pins_reject_substitution(self):
        self.use_hash()
        self.check_channels(SCRIPT, 1, production=True)

    def test_modified_truncated_and_empty(self):
        self.use_hash()
        for data in (SCRIPT + b"# changed\n", SCRIPT[:-8], b""):
            self.check_channels(data, 1)

    def test_failed_download_with_complete_bytes(self):
        self.use_hash()
        self.check_channels(SCRIPT, 22, download=22)

    def test_missing_hash_tool(self):
        self.check_channels(SCRIPT, 1)

    def test_hash_failure_even_with_matching_output(self):
        self.stub("sha256sum", f"echo {hashlib.sha256(SCRIPT).hexdigest()}\nexit 42\n")
        self.check_channels(SCRIPT, 42)


if __name__ == "__main__":
    unittest.main()
