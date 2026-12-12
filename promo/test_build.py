"""Check the npm workflow without launching Chrome or encoding video."""

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FILM = "render --crf 4 --output tv/film.mp4"
TV = "render tv --crf 12 --video-frame-format png --output renders/previously.mp4"


class BuildTests(unittest.TestCase):
    def test_render_sequence(self):
        for command, expected in {
            "build": ["check", FILM, "check tv", TV],
            "check": ["check", FILM, "check tv"],
            "render": [FILM, TV],
            "film": [FILM],
        }.items():
            with self.subTest(command=command), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                shutil.copy(Path(__file__).with_name("package.json"), root)
                cli = root / "node_modules/.bin/hyperframes"
                cli.parent.mkdir(parents=True)
                cli.write_text('#!/bin/sh\necho "$@" >> calls\n')
                cli.chmod(0o755)
                subprocess.run(["npm", "run", "--silent", command], cwd=root, check=True)
                self.assertEqual((root / "calls").read_text().splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
