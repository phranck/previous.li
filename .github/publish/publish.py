"""Stage the public files and emit an lftp plan for the staging directory."""

import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACKAGE = re.compile(r"apt/wmlive/pool/main/p/previous/previous_[\w.+~-]+_arm64\.deb")


def assemble(stage):
    tracked = set(
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT, text=True).split(
            "\0"
        )
    )
    files = set((HERE / "public.txt").read_text().splitlines())
    index = ROOT / "apt/wmlive/dists/wmlive-trixie/main/binary-arm64/Packages"
    packages = {
        "apt/wmlive/" + line.removeprefix("Filename: ")
        for line in index.read_text().splitlines()
        if line.startswith("Filename: pool/main/p/previous/previous_")
    }
    if not all(PACKAGE.fullmatch(name) for name in packages):
        raise ValueError("Invalid arm64 package path")
    if not packages:
        raise ValueError("Missing arm64 packages")
    files.update(packages)
    # A new asset or mirror path needs a deliberate publication decision.
    missing = {
        name
        for name in tracked - files
        if name.startswith(("site/", "apt/")) and not name.endswith(".py")
    }
    if missing:
        raise ValueError(f"Unclassified assets: {sorted(missing)}")
    stage.mkdir()
    for name in sorted(files):
        source = ROOT / name
        if (
            name not in tracked
            or source.resolve() != source
            or not source.is_file()
            or name.startswith((".github/", "promo/", "mirror/"))
            or name.endswith((".py", ".7z", ".sha256"))
        ):
            raise ValueError(f"Invalid public file: {name}")
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    return files


def retirement(files, manifest=HERE / "retired.txt"):
    # Only individually reviewed legacy sources, never a directory or a glob.
    retired = set(manifest.read_text().splitlines())
    for name in retired:
        if (
            name in files
            or ".." in name
            or name.startswith("promo/site/")
            or not re.fullmatch(
                r"README\.md|install(?:-bm)?\.sh|(?:promo|mirror)/[\w./-]+|(?:site|nextfiles)/[\w-]+\.py",
                name,
            )
            or name.endswith(("/", ".7z", ".sha256"))
        ):
            raise ValueError(f"Unsafe retirement: {name}")
    return retired


def commands(retired):
    # Publish immutable assets before HTML and retire old files only after both.
    mirror = "mirror --reverse --no-perms --parallel=4"
    yield f"{mirror} --exclude-glob '*.html' site/ website/;"
    yield f"{mirror} site/ website/;"
    if retired:
        yield "rm -f " + " ".join(f"website/{name}" for name in sorted(retired)) + ";"


if __name__ == "__main__":
    public = assemble(Path(sys.argv[1]))
    for command in commands(retirement(public)):
        print(command)
