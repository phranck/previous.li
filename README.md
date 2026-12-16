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

[previous.li](https://previous.li/) is the website for Previously, which boots a Raspberry Pi into NeXTSTEP or OPENSTEP. For installation instructions, see [Previously for Raspberry Pi OS](https://github.com/phranck/previously) or [Previously BM](https://github.com/phranck/previously-bm). You can also [download individual card images](https://previous.li/nextfiles/).

## Editing the site

Open [index.html](index.html) directly to preview the homepage. Its styles, scripts and artwork live in [site/](site/).

After changing shared markup or assets, run these commands from the repository root with [Python 3.14](.python-version). The first updates content hashes in asset URLs. The second rebuilds the download page using those URLs.

```bash
python3 site/stamp.py
python3 nextfiles/build.py
```

Review and commit the generated changes with your edits. Add `--check` to each command to verify the files without writing.

## Maintenance

- [Board artwork and credits](docs/board-artwork.md) · [Web Admin screenshots and MacServer setup](docs/admin-screenshots.md) · [Promo film and credits](promo/README.md)
- [Card images](docs/card-images.md) · [System archives](docs/system-archives.md) · [Window Maker Live APT mirror](docs/apt-mirror.md)
- [Publication manifest](.github/publish/README.md) · [Verification guide](.github/parity/README.md) · [Integration report](.github/parity/integration.md)

[Publish](.github/workflows/publish.yml) checks the generated files and rehearses deployment offline on pull requests. On `main` it uploads the public files over SFTP to `website/`. The workflow lists the required secrets and uses [pinned host keys](.github/known_hosts).

## License

This repository has been published under the [MIT](https://layered.mit-license.org) license.
