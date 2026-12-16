# Web Admin screenshots

The install tabs select `site/shots/workspace-linux.png` or `site/shots/workspace-bm.png`. Each of these images in `index.html` carries a `data-release` attribute.

## Refresh locally

Run this from the repository root with Playwright, WebKit and Oxipng installed as described below.

```bash
.venv/bin/python site/refresh_shots.py --local
```

[The refresh script](../site/refresh_shots.py) compares each image with the latest release of [Previously for Raspberry Pi OS](https://github.com/phranck/previously) or [Previously BM](https://github.com/phranck/previously-bm). If the versions differ, it fetches the [Web Admin](https://github.com/phranck/previously-admin) commit pinned by that release. It serves the interface locally, replays responses from [recordings](../recordings/) and captures the result in headless WebKit. No Pi is needed for replay.

The script compresses each new screenshot, updates `data-release` and refreshes the asset stamps. **Keep `--local` for manual runs.** Without it, the script pulls, commits and pushes changes to the configured upstream.

## Update a recording

The script skips a screenshot if the recording lacks a route required by the pinned interface or requested during capture. The [Admin pictures workflow](../.github/workflows/shots.yml) checks the recordings against the pinned interfaces. To run that check with GitHub access, use `python3 -m unittest discover -s site -p 'test_refresh_shots.py'`.

Use `record` with a running admin of the corresponding edition to replace its recording. The examples below use local test hosts. Supply the password in a file if required.

```bash
.venv/bin/python site/refresh_shots.py record bm http://next4.fritz.box:8810 --password-file ~/.local/share/previously/test-admin-password
```

For a Raspberry Pi OS admin running on a Mac, configure a NeXTstation in `previous.cfg` with a NEXTSTEP 3.3 disk. Use `--board-from bm` to copy board, emulator and activity readings from the BM recording. If sound data is missing, the script supplies an idle HDMI card. These values illustrate the interface and do not establish hardware compatibility.

```bash
.venv/bin/python site/refresh_shots.py record linux http://127.0.0.1:18810 --board-from bm
```

## MacServer setup

The [launchd configuration](../launchd/work.layered.previous-li-shots.plist) runs the job as `phranck` at load and every 15 minutes in a dedicated clone. It logs to `refresh.log` there. The setup below assumes an existing SSH signing key at `~/.ssh/id_rsa` usable without interaction and creates a separate write-enabled deploy key. Use a fresh key path.

To set it up on the MacServer, add the host to `~/.ssh/config`.

```text
Host github-previous-li
  HostName github.com
  User git
  IdentityFile ~/.ssh/previous_li_deploy
  IdentitiesOnly yes
```

Then make the key, give it to the repository, and install the job.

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
