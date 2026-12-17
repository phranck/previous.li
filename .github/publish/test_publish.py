"""Exercise the actual release plan against a private local lftp destination."""

import base64
import filecmp
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

from publish import ROOT, assemble, commands, retirement

# Match quoted literals before comment delimiters so URLs and string
# contents stay intact. This check covers the site's script conventions.
JS_TOKENS = re.compile(
    r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`|(/[/\*])""", re.DOTALL
)


def script_has_comment(script):
    return any(match[1] for match in JS_TOKENS.finditer(script))


class PublishTests(unittest.TestCase):
    def test_script_comment_markers(self):
        self.assertFalse(
            script_has_comment("""fetch(`https://host/${id}`); x = '//'; y = "/*" """)
        )
        self.assertTrue(script_has_comment("case 1:// source note"))
        self.assertTrue(script_has_comment("run(); /* source note */"))

    def test_public_sources_have_no_comments(self):
        manifest = ROOT / ".github/publish/public.txt"
        for name in manifest.read_text().splitlines():
            if not name.endswith((".html", ".js", ".css", ".svg", ".xml")):
                continue
            with self.subTest(asset=name):
                source = (ROOT / name).read_text()
                self.assertEqual(source.count("<!--"), 0)
                if name.endswith(".css"):
                    self.assertEqual(source.count("/*"), 0)
                for style in re.findall(
                    r"<style\b[^>]*>(.*?)</style>", source, re.IGNORECASE | re.DOTALL
                ):
                    self.assertEqual(style.count("/*"), 0)
                for data in re.findall(
                    r"data:image/svg\+xml;base64,([\w+/=]+)", source
                ):
                    self.assertEqual(
                        base64.b64decode(data, validate=True).count(b"<!--"), 0
                    )
                scripts = (
                    [source]
                    if name.endswith(".js")
                    else re.findall(
                        r"<script\b[^>]*>(.*?)</script>",
                        source,
                        re.IGNORECASE | re.DOTALL,
                    )
                )
                for script in scripts:
                    self.assertFalse(script_has_comment(script))
        self.assertNotIn("#", (ROOT / "robots.txt").read_text())

    def test_reject_unsafe_removals(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            manifest = Path(temp) / "retired.txt"
            for name in (
                "nextfiles/systems/test.7z",
                "nextfiles/systems/test.7z.sha256",
                "site/splash-pi4.png",
                "promo/site/logo.svg",
                "promo/../index.html",
                "other.sh",
                "install-test.sh",
                "promo/*",
                "promo/unsafe;quit",
                "README.md",
            ):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    manifest.write_text(name)
                    retirement({"README.md"}, manifest)

    def test_release(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp:
            base = Path(temp).resolve()
            stage = base / "site"
            remote = base / "website"
            remote.mkdir()
            planned = assemble(stage)
            files = {str(p.relative_to(stage)) for p in stage.rglob("*") if p.is_file()}
            self.assertEqual(files, planned)
            required = {
                ".htaccess",
                "LICENSE",
                "site/NOTICE.txt",
                "index.html",
                "hardware/index.html",
                "site/hardware.css",
                "robots.txt",
                "sitemap.xml",
                "nextfiles/archives.json",
                "nextfiles/index.html",
                "nextfiles/systems/index.php",
                "site/shots/readme-hero.png",
                "site/shots/og.png",
                "site/hero.svg",
                "site/logo.svg",
                "site/film/previously.mp4",
                "site/icon-192.png",
                "site/icon-512.png",
            }
            for board in ("cm4", "cm5", "pi4", "pi5"):
                required.update(
                    {f"site/splash-{board}.png", f"site/splash-shutdown-{board}.png"}
                )
            self.assertFalse(required - files)
            self.assertTrue(any(name.endswith(".deb") for name in files))
            self.assertFalse(
                any(
                    name.startswith(("promo/", "mirror/", ".github/"))
                    or name.endswith((".py", ".7z", ".sha256"))
                    for name in files
                )
            )
            keep = {
                "nextfiles/systems/test.7z",
                "nextfiles/systems/test.7z.sha256",
                "promo/unknown.txt",
                "unmanaged",
            }
            retired = retirement(files)
            installers = {"install.sh", "install-bm.sh"}
            self.assertTrue(installers.isdisjoint(files))
            self.assertTrue(installers <= retired)
            for name in keep | retired:
                path = remote / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
            plan = list(commands(retired))
            self.assertEqual(len(plan), 3)
            for step, command in enumerate(plan):
                subprocess.run(
                    [
                        "lftp",
                        "-c",
                        f"set cmd:fail-exit yes; open {base.as_uri()}; {command}",
                    ],
                    cwd=base,
                    check=True,
                )
                actual = {
                    str(p.relative_to(remote)) for p in remote.rglob("*") if p.is_file()
                }
                expected = (
                    files if step else {n for n in files if not n.endswith(".html")}
                )
                self.assertEqual(
                    actual, expected | keep | (retired if step < 2 else set())
                )
            for name in keep:
                self.assertEqual((remote / name).read_bytes(), b"fixture")
            for name in files:
                self.assertTrue(
                    filecmp.cmp(ROOT / name, remote / name, shallow=False), name
                )


if __name__ == "__main__":
    unittest.main()
