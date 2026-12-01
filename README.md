<img src="assets/icon.png" width="64" height="64" alt="">

# Seanime Tenji AltStore Source

An unofficial, auto-updating [AltStore](https://altstore.io) and [SideStore](https://sidestore.io) source for [Seanime Tenji](https://seanime.app/docs/tenji/), the iOS client for Seanime.

## Add the source

- **AltStore:** [altstore://source?url=https://raw.githubusercontent.com/Ari-03/Seanime-Tenji-Altstore-Source/main/source.json](altstore://source?url=https://raw.githubusercontent.com/Ari-03/Seanime-Tenji-Altstore-Source/main/source.json)
- **SideStore:** [sidestore://source?url=https://raw.githubusercontent.com/Ari-03/Seanime-Tenji-Altstore-Source/main/source.json](sidestore://source?url=https://raw.githubusercontent.com/Ari-03/Seanime-Tenji-Altstore-Source/main/source.json)
- **Manually:** add `https://raw.githubusercontent.com/Ari-03/Seanime-Tenji-Altstore-Source/main/source.json` under Sources.

If tapping a link does nothing (GitHub sometimes strips custom URL schemes), copy the URL and add it manually.

## How it updates

A [GitHub Actions workflow](.github/workflows/update.yml) runs every 6 hours. It checks [5rahim/seanime-tenji](https://github.com/5rahim/seanime-tenji/releases) for new releases, reads each new iOS IPA's version, build number, and privacy keys, and commits an updated `source.json`. Downloads link straight to the official release assets; nothing is re-hosted.

To check right away, open the **Actions** tab, pick **Update source**, and press **Run workflow**.

To run it locally:

```sh
GH_TOKEN=$(gh auth token) uv run scripts/update_source.py
```

Hand-edited metadata in `source.json` (names, descriptions, tint, icon) is kept. Only the version list and privacy keys are regenerated.

Not affiliated with the Seanime developers.
