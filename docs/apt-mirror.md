# Window Maker Live APT mirror

Previously for Raspberry Pi OS can use the copy in [apt/wmlive](../apt/wmlive/) when it cannot reach the [Window Maker Live](https://wmlive.sourceforge.net/) archive at `wmlive.rumbero.org`. The site serves this fallback at `https://previous.li/apt/wmlive/`.

The mirror keeps the signed `wmlive-trixie` release files and arm64 indexes byte for byte. It copies only the `previous` packages listed in that index.

[The copy script](../mirror/copy_wmlive.py) verifies both signatures with the [archive key](../mirror/wmlive.rumbero.org.asc), checks that the signed snapshots agree and verifies the index and package hashes before updating the mirror. It removes obsolete files from the local package pool and suite. Server removals follow the separate [publication rules](../.github/publish/README.md).

[Mirror Window Maker Live](../.github/workflows/mirror-wmlive.yml) runs every six hours, commits changes and starts publication on `main`.
