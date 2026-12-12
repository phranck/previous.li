# Integrated verification, 12 December 2026

Compared [adb1b288 with 1d51e870](https://github.com/phranck/previous.li/compare/adb1b288...1d51e870).
The site serves checked-in files directly. The checks below distinguish
reproducing those files from measuring the public deployment.

## Regeneration

From a clean Git export of 1d51e870 on macOS 27.3, the following sequence
reproduced the tracked files byte for byte. Run it in a disposable export
because these tools overwrite their outputs. No sibling repository, archive
payloads or live admin session were needed.

```sh
python3 site/hero.py
python3 site/logo.py
python3 site/splash.py
python3 promo/parts.py
python3 promo/soundtrack.py
python3 site/stamp.py
python3 nextfiles/build.py
```

Used Python 3.14.7, NumPy 2.5.4, Pillow 12.3.0, SciPy 1.18.1,
librsvg 2.62.3, Oxipng 10.1.1 and FFmpeg 8.1.2. See the
[board pins](../../README.md#regenerating-the-board-artwork-offline)
and [Python requirements](../../promo/requirements.txt).

The [promo workflow](../../promo/README.md) uses HyperFrames 0.8.150,
GSAP 3.14.2 from jsDelivr and Chrome. A full composition render was outside
this server-free check. The command-order test used a stub. The site encode
needs the untracked render and jpegtran (libjpeg-turbo 3.2.1 here).
Admin captures remain checked-in inputs. The published MP4 is unchanged.

From the Git checkout, both check commands and all 34 tests passed with
Node 26.5.0, npm 11.17.0, GnuPG 2.5.21 and lftp 4.9.3.

```sh
python3 site/stamp.py --check
python3 nextfiles/build.py --check
python3 -m unittest discover -s nextfiles
python3 -m unittest discover -s mirror
python3 .github/installers/test_pointers.py
python3 .github/publish/test_publish.py
python3 promo/test_build.py
python3 site/test_board.py
```

The publication rehearsal used a private file destination. The mirror tests
verified the pinned signer, matching signed payloads, index hashes, package
reuse and rejection of mixed snapshots and unsafe paths. The pointer tests
used harmless fixtures for forwarding, closed stdin, failures and tampering.

## Public delivery

- Both public shell pointers matched Git. The two immutable upstream HTTPS
  responses matched the [reviewed SHA-256 pins](../installers/README.md).
  No installer was run.
- Both latest Imager links returned 302, 302, 200. The attachments were
  `previously.rpi-imager-manifest` (v1.12.6) and
  `previously-bm.rpi-imager-manifest` (v0.2.2). Both parsed as JSON with
  device and OS lists. No card images were installed.
- All nine public APT files, including all three arm64 packages, matched
  the verified checkout byte for byte. This checks the published snapshot,
  without asserting freshness against the upstream server.
- GET requests to `https://previous.li/nextfiles/systems/` plus each name in
  [archives.json](../../nextfiles/archives.json) returned six complete
  archives totaling 264,197,484 bytes. Each length and SHA-256 matched the
  metadata and each digest matched its public sidecar. The directory itself
  returned 302 to `https://previous.li/nextfiles/`. Nothing was extracted.
- All 50 paths under `site/` in [public.txt](../publish/public.txt) matched
  Git over HTTPS. Both HTML files also matched. Initially the cached root
  still served 67881f2 with the previous script stamp, while `/index.html`
  served 1d51e870. A later GET of `/` matched 1d51e870. Clients with the
  old immutable script cached can retain it until their HTML refreshes.

Preserve both shell URLs, the APT fallback, manual archive files and sidecars,
README and social images, logos and eight splash paths. The
[consumer inventory](../publish/README.md#consumer-inventory) distinguishes
website consumers from packaging and design tools reading raw GitHub files.
It cannot cover private clients. The archive importer needs all six original
files and sidecars only when updating metadata.

## Browser checks

The [offline runner](README.md) passed in headless Chrome 158.0.8127.108
and Playwright WebKit 27.2 (playwright-core 1.65.0, build 2388). Both matched
all heights in the reference tables, with no horizontal overflow. Both
rejected a substituted download URL. Coverage includes keyboard events,
tabs, fragments, FAQs, simulated clipboard and analytics, release expiry,
outages, playback rejection and recovery.

On the public index with third-party requests blocked, both engines started
with readyState 0 and no media request. Both played the 1440 × 1080 film,
stopped, restarted and reset the power control after seeking near the end
of its 32 seconds. Safari, physical devices, system clipboard writes and
analytics ingestion remain unverified.

### Comparison with adb1b288

For each revision, intercept browser requests at a synthetic HTTPS origin
and fulfill from the corresponding Git tree. Block tracking, replay the
runner's successful release fixture, decode all images including the lazy
workspace and wait for fonts. Use fresh contexts at the 13 reference widths,
900 CSS px high, DPR 1. Compare only within an engine.

Five states per width covered the OS tab with closed answers, bare metal
with visible answers expanded, the native home page, and the archive page
with and without scripts. With reduced motion and finite animations finished,
all 130 pairs matched exactly on viewport width, document height and the
ordered client rectangles of body descendants excluding scripts. Both
engines requested two release endpoints and the film on the scripted
baseline before playback. The integrated page requested one release endpoint
and no film. Native mode still requested film metadata in both revisions.

In a separate full-page PNG comparison at default motion, 121 of 130 pairs
were byte-identical after network idle, font readiness and a further 300 ms
(1 second for native home). The other pairs had equal dimensions.

- Chrome home differed at 639 and 850 px with bare-metal answers open and
  at 641 px without scripts. The largest channel difference was 36 out of
  255. Fresh captures with a 1.3 second settling interval matched exactly
  for all three.
- Five Chrome archive pairs differed at 5 to 9 pixels each by one channel
  level. Each also had an exact match in a separate capture with reduced
  motion or a longer settling interval.
- WebKit at 719 px with bare-metal answers open differed by one blue level
  at (376, 6999). A repeat reversed which revision had the higher value.
  Comparing two copies of 1d51e870 also reproduced this exact difference.

Capture timing matters. Earlier reduced-motion screenshots also varied
around the poster and native buffering control. The WebKit poster varied
even between copies of the same revision. The measurements establish
matching layout in the tested states. They do not prove pixel identity
for every capture, viewport or frame of an animation.

## Transfer and rendering

The hero, wordmark and poster went from 512,059 to 454,579 bytes combined
in Git. The 57,480 byte difference is before HTTP encoding. Deferring a
5,155,751 byte MP4 does not establish how many bytes a browser previously
read for metadata.

The following are observations on public HTTPS with headless Chrome,
analytics blocked and live GitHub responses. Home used `/index.html`
with script stamp 4f08c075. Archives used `/nextfiles/`. Five fresh
contexts per width and page each loaded once and reloaded once, at 900 px
height and DPR 1 without added throttling. Sample after network idle, an
LCP observation and another 500 ms. No scrolling or playback.

Sum CDP Network.loadingFinished encodedDataLength for completed HTTPS
requests. Counts show responses with positive bytes over all completed
HTTPS requests including cache hits. FCP and LCP are milliseconds. Shift
is the sum of layout shifts without recent input through that sample.
Values are medians with observed ranges where they varied, rounded for
shift.

| Page | Width | Cache | Bytes | Count | FCP | LCP | Shift |
|---|---:|---|---:|---:|---:|---:|---:|
| Home | 350 | Cold | 807781 (807780–807781) | 20/20 | 276 (272–576) | 276 (272–576) | 0 |
| Home | 350 | Warm | 13160 | 1/20 | 76 (72–532) | 76 (72–532) | 0 |
| Home | 1440 | Cold | 786296 (786296–786297) | 19/19 | 272 (272–372) | 372 (340–496) | 0.00067 (0.00067–0.00921) |
| Home | 1440 | Warm | 13160 | 1/19 | 88 (76–96) | 88 (76–96) | 0 |
| Archives | 350 | Cold | 395980 | 13/13 | 484 (276–2556) | 484 (276–2556) | 0.00032 (0.00032–0.00055) |
| Archives | 350 | Warm | 8055 | 1/13 | 60 (60–440) | 60 (60–440) | 0 |
| Archives | 1440 | Cold | 395980 | 13/13 | 284 (272–288) | 284 (272–288) | 0.00020 (0.00020–0.00023) |
| Archives | 1440 | Warm | 8055 | 1/13 | 68 (56–596) | 68 (56–596) | 0 |

Only the integrated revision was available for these public measurements.
Network conditions, concurrent work and live responses varied. No paired
production speedup, WebKit timing comparison, interaction trace or field
Core Web Vitals result can be inferred.
