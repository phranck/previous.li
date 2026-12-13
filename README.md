<div align="center">

[![website](https://img.shields.io/website?url=https%3A%2F%2Fprevious.li&style=flat&up_color=e53935&label=website)](https://previous.li/)
[![deploy](https://img.shields.io/github/actions/workflow/status/phranck/previous.li/publish.yml?branch=main&style=flat&color=fb8c00&label=deploy)](https://github.com/phranck/previous.li/actions/workflows/publish.yml)
[![license](https://img.shields.io/github/license/phranck/previous.li?style=flat&color=f9a825)](https://layered.mit-license.org)
[![last commit](https://img.shields.io/github/last-commit/phranck/previous.li?style=flat&color=43a047&label=last%20commit)](https://github.com/phranck/previous.li/commits/main)
[![code size](https://img.shields.io/github/languages/code-size/phranck/previous.li?style=flat&color=1e88e5&label=code%20size)](https://github.com/phranck/previous.li)
[![stars](https://img.shields.io/github/stars/phranck/previous.li?style=flat&color=8e24aa)](https://github.com/phranck/previous.li)

<img src="site/shots/readme-hero.png" alt="A gray circuit board and the NeXT cube rushing at each other, each trailing a smear, with a pressed Merge button and the cursor that pressed it between them, over the name Previously and the line about a Raspberry Pi that boots directly into NeXTSTEP." width="860">

</div>

# previous.li

The website for Previously, a Raspberry Pi that boots directly into NeXTSTEP. It offers both versions: [Previously for Raspberry Pi OS](https://github.com/phranck/previously) and [Previously on bare metal](https://github.com/phranck/previously-bm). What each one is and how to install it is explained there.

There is no build step. Open `index.html` and it is the page.

The workflow `Publish` validates the [public file manifest](.github/publish/README.md) and rehearses publication offline. On main it uploads assets before pages over SFTP to `website/` and removes only listed legacy files. It accepts only the host keys in `.github/known_hosts`, and it reads the secrets `NEXTFILES_FTP_URL` (`sftp://<host>`), `NEXTFILES_FTP_USER` and `NEXTFILES_FTP_PASSWORD`.

`.htaccess` serves [install.sh](install.sh) and [install-bm.sh](install-bm.sh) as plain text. Both pointers fetch reviewed installers by commit and verify SHA-256 before running them. The installers still use the latest release package or Imager manifest. [Updating the installer pins](.github/installers/README.md) explains the trust boundary and required PR review.

See the [integrated verification report](.github/parity/integration.md) for regeneration checks, browser comparisons, public downloads and measured transfer.

Every file the page loads is named with a stamp of its content, such as `site/site.css?v=1a2b3c4d`. After changing one of them, run `python3 site/stamp.py` and commit what it changes. The `Stamps` check fails a pull request whose stamps no longer match their files.

`promo/` is the source of a 32 second film about Previously, with sound. [Its README](promo/README.md) says how the film is made. The page plays a copy of it from `site/film/`, which `site/film.py` makes out of the render.

## Regenerating the board artwork offline

`site/boards/` contains unchanged copies of the Pi 4, CM4, Pi 5 and CM5 drawings from [previously-admin at ce694136fae88ffbf422ac23ac1c306315bd582e](https://github.com/phranck/previously-admin/tree/ce694136fae88ffbf422ac23ac1c306315bd582e/web/parts) (copyright 2026 Layered, [MIT](LICENSE)). `site/board.py` checks each file against `BOARD_SHA256` before using it.

With Python 3.14, NumPy, Pillow with WOFF2 support, SciPy (for the film parts), `rsvg-convert` and Oxipng 10.1.1 already installed, run these commands from a clean checkout. The generators overwrite the tracked artwork. The final comparison should show no changes with the same rendering tools.

```bash
python3 site/hero.py
python3 site/logo.py
python3 site/splash.py
python3 promo/parts.py
python3 site/test_board.py
git diff --exit-code -- site promo/assets
```

To update the drawings, review the source and license at a specific commit, copy all four `web/parts/board-*.svg` files, update the revision above and use `shasum -a 256 site/boards/*.svg` to update the pins. Review any regenerated differences before refreshing stamps.

## The pictures of the admin

The page shows a picture of the web admin for each version, `site/shots/workspace-linux.png` and `site/shots/workspace-bm.png`, and the install tab picked decides which. Each picture's `<img>` in `index.html` says in `data-release` which release it shows.

`site/refresh_shots.py` keeps them current, and no Raspberry Pi takes part. It asks GitHub for the newest release of [previously](https://github.com/phranck/previously) and [previously-bm](https://github.com/phranck/previously-bm). For a picture that shows an older release, it fetches the commit of [previously-admin](https://github.com/phranck/previously-admin) that the release pins as its submodule. That commit holds the built `web/` folder a backend serves. `site/admin_replay.py` serves that folder on the loopback address and answers every question of the interface from the version's recording in `recordings/`. `/api/pi` names the release being pictured. `site/shot.py` takes the picture in WebKit without a window, at 1120 by 832 points and two device pixels to the point. The run compresses it with Oxipng, writes `data-release`, runs `site/stamp.py`, and commits and pushes to main, which publishes the site.

A recording maps each request of the interface, such as `GET /api/status`, to what a real admin answered. Activity Monitor's stream is kept as its chunks with the time between them, and plays again from its start. `interface/answers.d.ts` of the pinned interface is the contract. The job stops a version whose recording lacks a route that `GetAnswers` names, or that the interface asks for while the picture is taken, so a new interface never yields a picture of a desk with gaps. `python3 -m unittest discover -s site -p 'test_refresh_shots.py'` checks both recordings against the interfaces the newest releases pin, and the workflow `Admin pictures` runs it.

A version needs a new recording when its interface asks for something its recording lacks. `record` puts the pinned interface in front of a running admin of that version, takes a picture through it as the job does, asks every route of the contract the picture did not ask, and writes the recording. An admin that keeps its readings behind a password takes it from a file.

```bash
.venv/bin/python site/refresh_shots.py record bm http://next4.fritz.box:8810 --password-file ~/.local/share/previously/test-admin-password
```

The recording of Previously for Raspberry Pi OS comes from its admin, started on a Mac as the tests in `admin/browser/conftest.py` of phranck/previously start it, with a home that holds a NeXTstation in `previous.cfg` and the NeXTSTEP 3.3 disk. On a Mac that admin reads no board, no emulator and the Mac's own disk. `--board-from bm` takes those readings from the recording of Previously BM, which was taken on a Raspberry Pi 4, and the sound card from that admin's own tests.

```bash
.venv/bin/python site/refresh_shots.py record linux http://127.0.0.1:18810 --board-from bm
```

The job runs on the MacServer. launchd starts it every 15 minutes from its own clone, as [the property list](launchd/work.layered.previous-li-shots.plist) says. It is a daemon that runs as phranck. The job writes what it did to `refresh.log` in that clone. The clone pushes over the SSH host `github-previous-li`, with a deploy key of this repository that has write access, and signs its commits with the MacServer's `~/.ssh/id_rsa`, which needs no passphrase.

To set it up on the MacServer, add the host to `~/.ssh/config`:

```text
Host github-previous-li
  HostName github.com
  User git
  IdentityFile ~/.ssh/previous_li_deploy
  IdentitiesOnly yes
```

Then make the key, give it to the repository, and install the job:

```bash
ssh-keygen -t ed25519 -N "" -C "previous.li shots" -f ~/.ssh/previous_li_deploy
gh repo deploy-key add ~/.ssh/previous_li_deploy.pub --repo phranck/previous.li --allow-write --title "MacServer admin pictures"
git clone git@github-previous-li:phranck/previous.li.git ~/previous-li-shots
cd ~/previous-li-shots
git config gpg.format ssh
git config user.signingkey ~/.ssh/id_rsa.pub
git config commit.gpgsign true
/usr/bin/python3 -m venv .venv
.venv/bin/pip install playwright
.venv/bin/python -m playwright install webkit
brew install oxipng
sudo install -o root -g wheel -m 644 launchd/work.layered.previous-li-shots.plist /Library/LaunchDaemons/
sudo launchctl bootstrap system /Library/LaunchDaemons/work.layered.previous-li-shots.plist
```

Run `.venv/bin/python site/refresh_shots.py --local` in a checkout to take the pictures without committing anything.

## The copy of the Window Maker Live archive

Previously installs the emulator Previous from the [Window Maker Live](https://wmlive.sourceforge.net/) archive at `wmlive.rumbero.org`. Some networks cannot reach that server, so `apt/wmlive/` holds a copy that Previously falls back to. The site serves it at `https://previous.li/apt/wmlive/`.

The copy holds the suite `wmlive-trixie` with its signed files and its arm64 index files byte for byte, and every arm64 package of `previous` its index names. That is all a Pi asks for. Because the files are identical, the archive's own signature covers them, and apt treats the copy as the same archive.

`mirror/copy_wmlive.py` makes the copy. It checks the signature against the archive's key in `mirror/wmlive.rumbero.org.asc` and refuses any other key. It checks every file against the SHA-256 in the index, and it writes nothing unless everything checks out. The workflow `Mirror Window Maker Live` runs it every six hours and commits what changed.

## System archives and the page of card images

`https://previous.li/nextfiles/systems/` holds the NeXTSTEP and OPENSTEP archives Previously installs, each `<name>.7z` with its `<name>.7z.sha256` beside it. The admin of Previously fetches a further system from there. They are uploaded by hand into `website/nextfiles/systems/` and are not in the repository. `nextfiles/archives.json` records their names, sizes and SHA-256 for the mirror's parity check, and the page does not list them.

`https://previous.li/nextfiles/cards/<linux|bm>/v<version>/` holds the card images of each version of Previously, one per system, which the releases of [phranck/previously](https://github.com/phranck/previously) and [phranck/previously-bm](https://github.com/phranck/previously-bm) upload. The page at `https://previous.li/nextfiles/` lists those of the newest release of each version with their size and the SHA-256 of the unpacked image. It takes them from the list for Raspberry Pi Imager that the release attaches on GitHub, so nobody copies a value.

```bash
python3 nextfiles/build.py --import-cards
```

That command asks GitHub for the newest releases and writes `nextfiles/cards.json`. It refuses an image that lies outside its release's folder. The workflow `Card images` runs it every hour, commits the page when it changed, and starts `Publish`.

Run `python3 nextfiles/build.py` to regenerate the page from `nextfiles/cards.json`. Run `python3 nextfiles/build.py --check` to compare it without writing. Neither command needs the images or the network.

When replacing archives, import the complete set first. The importer checks all six files against their SHA-256 sidecars before writing only names, byte counts and hashes. Commit the metadata with the archives' upload.

```bash
python3 nextfiles/build.py --import-archives /path/to/archives
```

The page takes its stylesheets, fonts, wordmark and foot from `index.html` and its icons from `site/icons.svg`, so run it again after `site/stamp.py` has changed a stamp. `nextfiles/systems/index.php` sends whoever opens `systems/` back to the page. The workflow `Archive page` tests the builder, and `Publish` uploads the page with the rest of the site.

## License

This repository has been published under the [MIT](https://layered.mit-license.org) license.
