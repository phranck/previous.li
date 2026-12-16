# Regenerating the board artwork offline

`site/boards/` contains unchanged copies of the Pi 4, CM4, Pi 5 and CM5 drawings from [previously-admin at ce694136fae88ffbf422ac23ac1c306315bd582e](https://github.com/phranck/previously-admin/tree/ce694136fae88ffbf422ac23ac1c306315bd582e/web/parts) (copyright 2026 Layered, [MIT](../LICENSE)). `site/board.py` checks each file against `BOARD_SHA256` before using it.

With Python 3.14, NumPy, Pillow with WOFF2 support, SciPy (for the film parts), `rsvg-convert` and Oxipng 10.1.1 already installed, run these commands from the root of a clean checkout. The generators overwrite the tracked artwork. The final comparison should show no changes with the same rendering tools.

```bash
python3 site/hero.py
python3 site/logo.py
python3 site/splash.py
python3 promo/parts.py
python3 site/test_board.py
git diff --exit-code -- site promo/assets
```

To update the drawings, review the source and license at a specific commit, copy all four `web/parts/board-*.svg` files, update the revision above and use `shasum -a 256 site/boards/*.svg` to update the pins. Review any regenerated differences before refreshing stamps.
