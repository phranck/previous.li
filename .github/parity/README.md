# Browser parity baseline

Run from the checkout root with Python 3, Node 26, local Google Chrome and
`puppeteer-core` 25.14.0 available to Node. Set `NODE_PATH` to an external
node_modules directory if needed. No site build, package installation in the
checkout, server, credentials or private archive files are required.

```sh
node .github/parity/chrome.cjs
```

Set `CHROME` to the browser executable outside the standard macOS location.
The runner uses headless Chrome over a DevTools pipe, an offline page and a
fresh profile. It removes its unique fixture directory on exit. Publish
excludes the entire .github directory. Keep traces and screenshots outside
the checkout.

## Reference run

Base 7f6c190, macOS, HeadlessChrome 158, 900 CSS px frame height. Both pages
passed with scripts enabled and sandboxed off. The table records document
heights after fonts and layout settled. Compare within the same browser,
OS, font environment, zoom and device scale. The runner checks actual viewport
width and horizontal overflow. Heights are observations for review, not a
pixel comparison.

| Width | Home without JS | Home with JS | Archives both modes |
| ---: | ---: | ---: | ---: |
| 348 | 19341 | 13277 | 2900 |
| 349 | 19343 | 13279 | 2900 |
| 350 | 19349 | 13285 | 2900 |
| 639 | 12230 | 8925 | 1862 |
| 640 | 12232 | 8927 | 1862 |
| 641 | 11969 | 8799 | 1862 |
| 719 | 11422 | 8405 | 1830 |
| 720 | 11424 | 8407 | 1830 |
| 721 | 13764 | 10527 | 2073 |
| 850 | 12600 | 9735 | 1997 |
| 851 | 12602 | 9737 | 1997 |
| 852 | 12604 | 9738 | 1997 |
| 1440 | 11948 | 9259 | 1963 |

The desktop interaction checks passed for the two installation anchors,
initial deep links, tab focus and synthetic key events, 11 OS, 9 bare metal
and one shared FAQ, all nine copy controls with simulated clipboard success
and denial, and the film power cycle with simulated media events. Check
native controls without JS. Analytics coverage includes both website IDs,
event labels and a single film start per page view. The tracker is removed.
GitHub fixtures cover success, offline with tracking blocked, HTTP 503,
malformed JSON and missing image. Both Imager links remain stable. Six
archive links, download attributes and displayed digests match the metadata.
The negative control passed by rejecting a substituted archive URL.

These checks do not transfer archives, write the system clipboard, decode
the film through playback or send analytics. For an authorized delivery
check, compare both manifest redirects and filenames, then verify archive
byte counts and SHA-256 against nextfiles/archives.json in isolated storage.
Never run installers or extract archives as part of this check.

## Pending Safari and visual checks

Safari 27.3 remains unverified. The installed safaridriver exposes no headless
mode. Obtain approval before any visible session. Use Safari Remote Automation
only. Set a large desktop window first and verify innerWidth is at least 1440.
Load the HTML emitted by prepare.py from an isolated local file, wait for
PASS, and record the same width matrix and interaction results. Report any
file access limitations separately. For visual acceptance compare same-engine
screenshots at each width with fonts ready, identical motion preferences,
both tabs, open and closed answers, film poster and archive rows. Also check
real keyboard navigation, playback, hash scrolling and focus visibility.

## Performance protocol

Use the unmodified pages on an approved isolated deployment. The offline
fixture embeds CSS and fonts, removes preloads and substitutes network
responses, so its timings cannot establish site performance. Pin browser
version, hardware, viewport, DPR, CPU and network settings. Block analytics
and replay identical release responses. Alternate base and candidate over
five cold loads with fresh caches and five warm reloads per page and width.
Record transferred bytes, request count, FCP, LCP and CLS where supported.
Trace the same tab switch and FAQ open/close after load for layout, paint
and interaction latency. Report medians and ranges separately by engine,
page, cache state and width, with raw traces and revisions. No performance
claim is made here.
