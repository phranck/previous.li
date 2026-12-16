# System archives

The Web Admin fetches NeXTSTEP and OPENSTEP archives from `https://previous.li/nextfiles/systems/`. Opening the directory [redirects](../nextfiles/systems/index.php) to the [card images page](https://previous.li/nextfiles/), which does not list the archives.

Keep the six `.7z` files and their matching `.7z.sha256` files outside Git. Before replacing them, run the importer from the repository root with the complete set.

```bash
python3 nextfiles/build.py --import-archives /path/to/archives
```

The importer verifies the filenames and checksums before writing names, byte counts and SHA-256 hashes to [archives.json](../nextfiles/archives.json) for [parity checks](../.github/parity/README.md). Upload the archives and checksum files manually to `website/nextfiles/systems/` and commit the corresponding metadata. The [publication workflow](../.github/workflows/publish.yml) leaves those uploads in place.
