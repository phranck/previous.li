"""Generate an offline browser test from this checkout, outside the publish tree."""

import base64
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SITE = ROOT / "site"


def font(match):
    data = (SITE / match[1]).read_bytes()
    return "data:font/woff2;base64," + base64.b64encode(data).decode()


def fixture(page, website):
    html = (ROOT / page).read_text()
    tracker = (
        '<script defer src="https://umami.layered.work/script.js" '
        f'data-website-id="{website}" data-domains="previous.li"></script>'
    )
    if html.count(tracker) != 1:
        raise ValueError(f"Check analytics configuration in {page}")
    html = html.replace(tracker, "")
    html = re.sub(r'<link rel="(?:preload|manifest)"[^>]*>', "", html)
    # file: origins cannot reliably share fonts. Preserve the actual font bytes.
    for name in ("site", "motion"):
        css = (SITE / f"{name}.css").read_text()
        css = re.sub(r'(fonts/[^"?]+)\?v=\w+', font, css)
        html, count = re.subn(
            rf'<link rel="stylesheet" href="/?site/{name}\.css\?v=\w+">',
            lambda _, css=css: f"<style>{css}</style>",
            html,
        )
        if count != 1:
            raise ValueError(f"Missing {name} stylesheet in {page}")
    return re.sub(r'((?:href|src|poster)=")/?site/', rf"\g<1>{SITE.as_uri()}/", html)


pages = {
    "home": fixture("index.html", "490691ab-30ee-4131-87d3-ca58d8da2d5a"),
    "archives": fixture("nextfiles/index.html", "5219fdbc-8799-4348-acb6-a13b05c8f6d2"),
    "files": json.loads((ROOT / "nextfiles/archives.json").read_text()),
}
print(
    '<!doctype html><meta charset="utf-8"><title>Parity</title><pre>Running</pre>'
    '<iframe height="900" title="Fixture"></iframe><script>const fixtures = '
    + json.dumps(pages).replace("<", "\\u003c")
    + f'</script><script src="{(HERE / "run.js").as_uri()}"></script>'
)
