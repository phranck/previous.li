"""Generate both standalone installer pointers from reviewed source pins."""

from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PINS = {
    "install.sh": (
        "previously",
        "e5a0ce4875f5c41fc2da1308c9bc49db79bc95b8",
        "install.sh",
        "8fecca47144a6a582b22c0c0cf328186034ff72ac31d3ee30cea376214ac004e",
    ),
    "install-bm.sh": (
        "previously-bm",
        "82691c6ab521db0161f4eb23d6fff8f3779e2f83",
        "scripts/install/install.sh",
        "406d9876a90ca8b54b6f8b60c13c15a77a95a26c79db9dfbd6293f77bc70418c",
    ),
}


def render(name):
    repo, commit, path, digest = PINS[name]
    if not re.fullmatch("[0-9a-f]{40}", commit) or not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError(f"Invalid installer pin for {name}")
    url = f"https://raw.githubusercontent.com/phranck/{repo}/{commit}/{path}"
    template = (HERE / "pointer.sh.in").read_text(encoding="utf-8")
    return template.replace("@NAME@", name).replace("@URL@", url).replace("@SHA256@", digest)


if __name__ == "__main__":
    for name in PINS:
        (ROOT / name).write_text(render(name), encoding="utf-8")
