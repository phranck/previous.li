# Card images

The [download page](https://previous.li/nextfiles/) lists images for [Previously for Raspberry Pi OS](https://github.com/phranck/previously) and [Previously BM](https://github.com/phranck/previously-bm). Releases provide the images under `/nextfiles/cards/<linux|bm>/v<version>/`. The size refers to the compressed download and the SHA-256 to the **unpacked** image.

[Card images](../.github/workflows/cards.yml) runs hourly. It reads the Raspberry Pi Imager manifests from the latest GitHub releases, rebuilds the page and commits changes. On `main`, changes trigger publication. To refresh both files manually, run these commands from the repository root.

```bash
python3 nextfiles/build.py --import-cards
python3 nextfiles/build.py
```

The import updates [cards.json](../nextfiles/cards.json) and rejects images outside the expected release directory. The second command works offline. It reads the saved metadata, shared markup and asset URLs from [the homepage](../index.html) and symbols from [icons.svg](../site/icons.svg). Regenerate after updating asset stamps.

Use `python3 nextfiles/build.py --check` to compare the generated page without writing. The [Archive page workflow](../.github/workflows/nextfiles.yml) also runs the builder tests.
