# Browser parity baseline

Run from the checkout root with Python 3, Node 26 and an external installation
of `playwright-core` 1.65.0 (Apache-2.0). Point `NODE_PATH` at the directory
containing that package. Chrome needs only a local Google Chrome executable.
The WebKit run also needs Playwright's matching WebKit build 2388 installed.
The site has no dependency on either tool. No site build, package installation
in the checkout, server, credentials or private archive files are required.

```sh
export NODE_PATH=/path/to/external/node_modules
node -p "require.resolve('playwright-core')"
node .github/parity/browser.cjs chrome
node .github/parity/browser.cjs webkit
```

Set `CHROME` to the browser executable outside the standard macOS location.
Both runs use headless browsers with fresh contexts and offline pages.
Chrome uses a DevTools pipe. The runner removes its unique fixture directory
on exit. Publish excludes the entire .github directory. Keep traces and
screenshots outside the checkout.

## Reference run

Base 7f6c190, macOS, 900 CSS px frame height. Both engines and both pages
passed with scripts enabled and sandboxed off. Each table records document
heights after fonts and layout settled. Compare within the same browser,
OS, font environment, zoom and device scale. The runner checks actual viewport
width and horizontal overflow. Heights are observations for review, not a
pixel comparison.

### Headless Chrome 158.0.8127.108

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

### Headless Playwright WebKit 27.2

| Width | Home without JS | Home with JS | Archives both modes |
| ---: | ---: | ---: | ---: |
| 348 | 19627 | 13429 | 2900 |
| 349 | 19595 | 13397 | 2900 |
| 350 | 19574 | 13376 | 2900 |
| 639 | 12282 | 8977 | 1862 |
| 640 | 12284 | 8979 | 1862 |
| 641 | 12022 | 8851 | 1862 |
| 719 | 11472 | 8455 | 1830 |
| 720 | 11474 | 8457 | 1830 |
| 721 | 13791 | 10554 | 2071 |
| 850 | 12600 | 9735 | 1996 |
| 851 | 12602 | 9736 | 1996 |
| 852 | 12604 | 9738 | 1996 |
| 1440 | 11948 | 9258 | 1963 |

The narrow home page differs most at 348 px with scripts blocked, where
WebKit reports 286 px more height than Chrome. Neither engine overflowed
horizontally. These measurements do not identify the cause of the difference.

### Shared results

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
