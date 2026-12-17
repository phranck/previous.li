# Publication contract

Run `python3 .github/publish/test_publish.py` from the checkout with Git,
Python 3.14 and lftp installed. The test uses a temporary file:// destination.
To inspect the deployment plan, run `python3 .github/publish/publish.py PATH`
with a new staging path. CI runs the plan from the parent of `site/`.

`public.txt` lists tracked public files. The arm64 Packages index supplies the
changing Previous package names. Review new site and APT paths before release.
Only `retired.txt` authorizes removals, one exact legacy source path per line.
Review consumers before adding entries. Unlisted stale files, including old
packages, remain until separately reviewed. Never follow the old `promo/site`
symlink or recursively delete directories.

Keep published HTML, CSS, JavaScript and SVG free of comments, including
inline styles, scripts and embedded SVG images. Publish license notices
separately in `LICENSE`, `site/NOTICE.txt` and the font license files.
Run the publication tests after regenerating assets or pages.

## Consumer inventory

Checked GitHub code references and the published pages at 9c00b0f.
GitHub search cannot identify private downloads or unindexed clients.

- Both installation guides link directly to Raspberry Pi Imager manifests.
  Retire the two former shell pointers. Keep .htaccess for asset caching.
- Previously setup and archive clients use apt/wmlive. The bare-metal system
  fetcher uses nextfiles/systems. Keep the 302 index and leave manual 7z
  files and SHA-256 sidecars outside both upload and removal lists.
- Project READMEs embed site/shots/readme-hero.png. Social previews use
  site/shots/og.png. Keep all site artwork, the pixel editor, preview,
  fonts, licenses, manifest icons, film and poster at their existing paths.
- The Raspberry Pi OS packaging tools, previously-admin design/mark.py and
  previously-bm scripts/build/docs_logo.py fetch artwork from raw GitHub.
  Keep those Git paths and the web copies of all eight splashes, logo and hero.
- No indexed web consumers were found for promo production sources, mirror
  tooling or Python generators. The pages play site/film directly. These
  sources remain in Git alongside the repository README and tests.
