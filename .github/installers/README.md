# Updating the installer pins

Both public commands still pipe the pointer from previous.li into Bash. The
pointer downloads a single file into a private directory and checks its SHA-256
with `sha256sum` or `shasum -a 256` before passing it the arguments and an
empty stdin. The pin protects the installer bytes. Users still trust the site,
its deployment and the reviewed pins. Downstream downloads, including packages,
Imager and images, follow the upstream installers' own policies.

| Pointer | Reviewed source | Release compatibility |
| --- | --- | --- |
| [install.sh](../../install.sh) | [Previously at e5a0ce4](https://github.com/phranck/previously/blob/e5a0ce4875f5c41fc2da1308c9bc49db79bc95b8/install.sh) | [v1.12.6](https://github.com/phranck/previously/releases/tag/v1.12.6) supplies previously_all.deb for arm64, including for --update-admin. |
| [install-bm.sh](../../install-bm.sh) | [Bare metal at 82691c6](https://github.com/phranck/previously-bm/blob/82691c6ab521db0161f4eb23d6fff8f3779e2f83/scripts/install/install.sh) | [v0.2.2](https://github.com/phranck/previously-bm/releases/tag/v0.2.2) supplies previously-bm.rpi-imager-manifest. The installer was added after this release. |

## Reviewed PRs only

1. Read the entire candidate at a full upstream commit. Check arguments, host
   requirements and downloads against the current stable release. Repeat this
   compatibility check when release assets or their formats change.
2. Compare the raw GitHub download byte for byte with the blob in a trusted
   local checkout. Use the repository name, commit and path from the review.
   Run in Bash with an absolute checkout path and a fresh temporary directory.

   ```bash
   (
     set -eu
     work=$(mktemp -d)
     trap 'rm -rf "$work"' EXIT
     git -C "$checkout" show "$commit:$path" > "$work/local"
     curl -q -fsSL --proto '=https' -o "$work/raw" \
       "https://raw.githubusercontent.com/phranck/$repo/$commit/$path"
     cmp "$work/local" "$work/raw"
     shasum -a 256 "$work/local"
   )
   ```

3. Update the commit and digest together in [generate.py](generate.py) and
   refresh the table above. From the site repository root, run

   ```bash
   python3 .github/installers/generate.py
   python3 -B .github/installers/test_pointers.py -v
   shellcheck install.sh install-bm.sh .github/installers/pointer.sh.in
   ```

4. Review the generated files in the same PR. Include the byte comparison,
   release checks and offline test results for the reviewer to reproduce.
