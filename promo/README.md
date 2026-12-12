# The film

A 32 second promo film for Previously, with sound. It is a [HyperFrames](https://github.com/heygen-com/hyperframes) project: the film is written as HTML, and HyperFrames renders it to MP4 in headless Chrome.

## Making it

Use Node 22.12 or later with npm, Python 3.14 and Chrome. Put `ffmpeg` (with libx264, AAC, MP3 and FLAC support), `ffprobe` and `rsvg-convert` on PATH. On macOS, Homebrew provides the native tools through `brew install ffmpeg librsvg`. The artwork and sound were reproduced with librsvg 2.62.3 and FFmpeg 8.1.2. Rendering needs access to jsDelivr for GSAP 3.14.2.

From a clean checkout, run these commands at the repository root. Keep npm development dependencies enabled for the local HyperFrames CLI.

```bash
python3.14 -m venv .venv
.venv/bin/python -m pip install -r promo/requirements.txt
npm --prefix promo ci --include=dev
.venv/bin/python promo/parts.py
.venv/bin/python promo/soundtrack.py
npm --prefix promo run build
```

`build` checks the film, renders it once into `promo/tv/film.mp4`, checks the television with that file and plays the same file on the CRT to produce `promo/renders/previously.mp4`. A failed check stops the build.

For individual steps, use `npm --prefix promo run` with one of these commands.

- `film` renders only the film.
- `check` checks both compositions and renders a fresh film between checks.
- `render` renders both stages from scratch without checks.
- `render:tv` uses the existing film without refreshing it. Use this after a successful `check` if the film inputs have not changed.

Run `.venv/bin/python promo/test_build.py` to verify the command order and encoding arguments without rendering.

The first stage encodes at CRF 4, close to lossless, and the second reads its frames as PNG, because whatever either of them loses is lost again in the final encode. The final encode is CRF 12. It keeps the grain and the scanlines, and gives a platform that encodes the video again a better original to start from.

The page plays its own copy of the film. After a render, `python3 site/film.py` writes it to `site/film/previously.mp4` at CRF 22, about 5 MB, with its index at the front so a browser starts playing at once, and takes the poster the page shows before playing into `site/film/poster.jpg`.

`npm --prefix promo run dev` opens the film in the HyperFrames Studio, where it plays and every part of it can be edited. `npm --prefix promo run dev:tv` opens the television, which shows whatever the last render put into `promo/tv/film.mp4`.

## Taking the admin's windows

The admin's faces of the cube are made of windows taken out of a running admin, one at a time, and of its desk with no window on it. `site/shot.py` opens its own Chrome on the admin and takes them. It needs websocket-client:

```bash
.venv/bin/pip install websocket-client==1.9.2
.venv/bin/python site/shot.py open http://next.local:8810/
```

In that Chrome, open the File Viewer's Apps folder. Then take the three windows and the desk:

```bash
for name in files info pi; do .venv/bin/python site/shot.py window "$name" "promo/assets/admin/$name.png"; done
.venv/bin/python site/shot.py desk promo/assets/admin/desk.png
oxipng -o 4 --strip safe promo/assets/admin/*.png
```

A window comes out with four image pixels to each of NeXTSTEP's, which is what lets the film go close enough to show them. The film places each window by its size in NeXTSTEP pixels, and the check reports a picture whose size no longer matches.

## How it is put together

- `index.html` is the film. It holds the cue sheet, the NeXTSTEP workspace the film stands on, the screen switching on and off, and the two sound tracks.
- `tv/` is a second HyperFrames project, the television. It plays the rendered film with the HyperFrames CRT treatment on it: curvature, scanlines, a slight channel separation, bloom, vignette and grain, set in `data-color-grading` on its video. Over that it draws what the treatment has no control for, which is the phosphor stripes, the light on the glass, the hum bar rolling through the picture, and the set's bezel, whose opening gives the glass its round corners. The film's sound plays from the video, so it is defined only in the film.
- Both are 4:3, at 1440 by 1080, as a television of the time was. Every scene keeps its content inside the part of the glass the curve does not bend, about 150 pixels in from the sides and 120 from the top and the bottom.
- The film is staged on one cube, the cube of the mark, which turns from face to face on the music's beat. `compositions/cube.html` is the cube, and `compositions/copy.html` the words around it and the mark's own picture, which takes the cube's place wherever the mark holds still. The cube casts a soft shadow on the workspace from a black copy of itself, and the mark's picture casts the same one, both as `SHADOW` in `assets/film.js` sets it. The four faces with the most on them are scenes of their own in `compositions/faces/`: the headline, the Terminal, the workspace and the browser.
- The cue sheet in `index.html` is the one place where a moment that a picture and a sound share is written down. The scenes read it through `assets/film.js`, and `soundtrack.py` reads it out of `index.html`. Its parts are the story's, and the music's sections follow them. Its turns are the cube's quarter turns, and the cube checks that the stabs, the captions and the systems lock where the cue sheet places them.
- `parts.py` draws the smeared circuit board with the code in `site/hero.py`, so the film and the page draw it the same way. Beside it the NeXT logo arrives as its coloured letters alone, because the face they are stuck on is a black NeXT cube already. They come out of the vector logo in the board's drawing through `site/board.py`, laid flat as they lie on the top of the logo's cube, and cover their face in the film as `assets/cube.svg`. It also measures the mark in `site/logo.png`: the pose the cube takes to look like it, and its top face with the letters, laid flat in `assets/cube-top.png` for the cube to carry. No cube matches the drawn mark exactly, and `parts.py` prints how far the cube's corners miss it.
- `soundtrack.py` synthesizes all of the music and mixes it with the effects into `assets/music.flac` and `assets/effects.flac`.
- `assets/admin/` holds the admin's windows and its desk, as `site/shot.py` takes them.
- Wherever the film shows the name, it shows the wordmark in `site/wordmark.svg`, cut into its letters by `wordmark` in `assets/film.js` so they can come in one after another: the word being dialed, the name under the mark after the merge, and the name on the end card.
- `site` links to `../site`, because HyperFrames serves only the project's own folder, and the film uses the page's stylesheet, type, mark, wordmark and icons.

## What belongs to somebody else

- Inconsolata in `assets/fonts/` is under the SIL Open Font License, which `OFL.txt` beside it carries.
- The three recorded effects in `assets/sfx/` are under the Pixabay Content License, as `CREDITS.md` there says.
- The two window buttons in `assets/next/` are cut out of a screenshot of NeXTSTEP 3.3 by the admin's `design/extract.py`, and are not covered by this repository's license.
- The windows in `assets/admin/` show the admin's icons, which are the original files out of a NeXTSTEP 3.3 disk image, and are not covered by this repository's license.
- GSAP is loaded from jsDelivr when the film plays or renders, and comes under [GSAP's standard license](https://gsap.com/standard-license).

NeXT, NeXTSTEP, OPENSTEP and the NeXT cube logo are registered trademarks of Apple Computer, Inc. Raspberry Pi is a trademark of Raspberry Pi Ltd.
