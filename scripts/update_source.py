# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Sync source.json's version list with Seanime Tenji's GitHub releases.

Run with `uv run scripts/update_source.py`. Set GH_TOKEN for a higher API rate
limit. Hand-written metadata in source.json is left alone; only
`apps[0].versions` and `apps[0].appPermissions.privacy` are regenerated.

A release already in source.json (same download URL and sha256) is reused, so
an IPA is only downloaded the first time its release is seen.
"""

import hashlib
import json
import os
import plistlib
import re
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

UPSTREAM = "5rahim/seanime-tenji"
BUNDLE_ID = "app.seanime.tenji"
# The iOS build; excludes the tvOS IPA (seanime-tenji-tv-…) and .sha256 sidecars.
IPA_ASSET = re.compile(r"^seanime-tenji-v[^/]*\.ipa$")
# Changelog bullets scoped only to other platforms, e.g. "Player(Android TV):" or "TV:".
OTHER_PLATFORM = re.compile(r"android|\btv\b|tvos", re.IGNORECASE)
SOURCE_PATH = Path(__file__).resolve().parent.parent / "source.json"

type Json = dict[str, Any]


def fetch(url: str) -> urllib.request.Request:
    """Build a request with GitHub headers and the optional GH_TOKEN."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "altstore-source-updater"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def releases() -> list[Json]:
    with urllib.request.urlopen(fetch(f"https://api.github.com/repos/{UPSTREAM}/releases?per_page=100")) as r:
        return [rel for rel in json.load(r) if not rel["draft"] and not rel["prerelease"]]


def ipa_asset(release: Json) -> Json | None:
    matches = [a for a in release["assets"] if IPA_ASSET.match(a["name"])]
    if len(matches) > 1:
        sys.exit(f"{release['tag_name']}: expected one iOS IPA, found {[a['name'] for a in matches]}")
    return matches[0] if matches else None


def changelog(body: str | None) -> str:
    """Bullets before the first `###` heading, minus ones scoped to Android or TV."""
    head = (body or "").split("\n###", 1)[0]
    bullets = [line[2:].strip() for line in head.splitlines() if line.startswith("- ")]
    ios = [b for b in bullets if not OTHER_PLATFORM.search(b.split(":", 1)[0])]
    return "\n".join(f"• {b}" for b in ios) or "See the release notes on GitHub."


def read_ipa(asset: Json, sha256: str) -> tuple[Json, dict[str, str]]:
    """Download the IPA, verify it, and return its Info.plist plus privacy usage strings."""
    with tempfile.TemporaryFile() as tmp:
        digest = hashlib.sha256()
        with urllib.request.urlopen(fetch(asset["browser_download_url"])) as r:
            while chunk := r.read(1 << 20):
                digest.update(chunk)
                tmp.write(chunk)
        if digest.hexdigest() != sha256 or tmp.tell() != asset["size"]:
            sys.exit(f"{asset['name']}: download does not match the API's size/digest")

        with zipfile.ZipFile(tmp) as ipa:
            names = ipa.namelist()
            plist_path = next(n for n in names if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n))
            app_dir = plist_path.removesuffix("Info.plist")
            # Upstream ships unsigned IPAs, so there are no entitlements to declare.
            # A signed build may carry entitlements AltStore checks; stop and let a human update the script.
            if any(
                n.startswith(f"{app_dir}_CodeSignature/") or n == f"{app_dir}embedded.mobileprovision" for n in names
            ):
                sys.exit(f"{asset['name']}: IPA is now signed; entitlements must be declared in source.json")
            info: Json = plistlib.loads(ipa.read(plist_path))

    if info["CFBundleIdentifier"] != BUNDLE_ID:
        sys.exit(f"{asset['name']}: bundle ID is {info['CFBundleIdentifier']}, expected {BUNDLE_ID}")
    privacy = {k: v for k, v in info.items() if k.endswith("UsageDescription")}
    return info, privacy


def main() -> None:
    source: Json = json.loads(SOURCE_PATH.read_text())
    app = source["apps"][0]
    cached = {v["downloadURL"]: v for v in app["versions"]}
    privacy: dict[str, str] = dict(app["appPermissions"]["privacy"])

    rels = releases()
    if not rels or ipa_asset(rels[0]) is None:
        sys.exit("Newest upstream release has no iOS IPA; did the asset naming change?")

    versions: list[Json] = []
    # Oldest first, so the newest IPA's usage strings win in the privacy union.
    for rel in sorted(rels, key=lambda r: r["published_at"]):
        asset = ipa_asset(rel)
        if asset is None:
            print(f"Skipping {rel['tag_name']}: no iOS IPA")
            continue
        url = asset["browser_download_url"]
        sha256 = asset["digest"].removeprefix("sha256:")
        if (entry := cached.get(url)) and entry.get("sha256") == sha256:
            versions.append(entry)
            continue

        print(f"Reading {asset['name']}")
        info, ipa_privacy = read_ipa(asset, sha256)
        privacy |= ipa_privacy
        versions.append(
            {
                "version": info["CFBundleShortVersionString"],
                "buildVersion": info["CFBundleVersion"],
                "date": rel["published_at"],
                "localizedDescription": changelog(rel["body"]),
                "downloadURL": url,
                "size": asset["size"],
                "sha256": sha256,
                "minOSVersion": info["MinimumOSVersion"],
            }
        )

    # AltStore treats the first entry as the latest version.
    app["versions"] = versions[::-1]
    app["appPermissions"]["privacy"] = dict(sorted(privacy.items()))
    SOURCE_PATH.write_text(json.dumps(source, indent=2, ensure_ascii=False) + "\n")
    print(f"Latest: {app['versions'][0]['version']} ({len(versions)} versions)")


if __name__ == "__main__":
    main()
