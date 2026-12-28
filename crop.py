
#!/usr/bin/env python3

import argparse
import json
import os
import sys
import requests

def main():
    parser = argparse.ArgumentParser(
        description="Copy Immich photo edits across an album"
    )
    parser.add_argument("--url", default=os.getenv("IMMICH_URL"))
    parser.add_argument("--api-key", default=os.getenv("IMMICH_API_KEY"))
    parser.add_argument("--album-id", required=True)
    parser.add_argument("--reference-id", required=True)
    parser.add_argument("--apply", action="store_true",
                        help="Actually apply changes (default is dry run)")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace existing edits on target photos")
    parser.add_argument("--debug", action="store_true",
                        help="Print API responses for troubleshooting")

    args = parser.parse_args()

    if not args.url or not args.api_key:
        sys.exit("Set IMMICH_URL and IMMICH_API_KEY")

    base = args.url.rstrip("/") + "/api"

    session = requests.Session()
    session.headers.update({
        "x-api-key": args.api_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
    })

    def get(path):
        response = session.get(base + path)
        response.raise_for_status()
        data = response.json()
        if args.debug:
            print(f"DEBUG GET {path}:\n{json.dumps(data, indent=2)}",
                  file=sys.stderr)
        return data

    def post(path, body):
        response = session.post(base + path, json=body)
        response.raise_for_status()
        data = response.json()
        if args.debug:
            print(f"DEBUG POST {path}:\n{json.dumps(data, indent=2)}",
                  file=sys.stderr)
        return data

    def put(path, body):
        response = session.put(base + path, json=body)
        response.raise_for_status()
        if args.debug:
            print(f"DEBUG PUT {path} ({response.status_code}):\n{response.text}",
                  file=sys.stderr)
        return response

    # Retrieve album assets using the v3 metadata search API.
    assets = []
    page = 1
    page_size = 250

    while True:
        result = post("/search/metadata", {
            "albumIds": [args.album_id],
            "page": page,
            "size": page_size,
            "withExif": True,
        })

        page_assets = result.get("assets", {}).get("items", [])
        assets.extend(page_assets)

        print(f"Retrieved page {page}: {len(page_assets)} assets")

        if len(page_assets) < page_size:
            break

        page += 1

    if not assets:
        sys.exit("No assets returned by album search API")

    reference = next(
        (a for a in assets if a["id"] == args.reference_id),
        None
    )

    if reference is None:
        sys.exit("Reference photo is not in the specified album")

    # Get the reference photo's edit history.
    reference_edits = get(
        f"/assets/{args.reference_id}/edits"
    )

    edits = reference_edits.get("edits", [])

    if not edits:
        sys.exit("Reference photo has no edits")

    print("Reference edits:")
    for edit in edits:
        print(f"  {edit['action']}: {edit['parameters']}")

    # Only copy actual edit actions.
    payload = {"edits": [
        {
            "action": edit["action"],
            "parameters": edit["parameters"],
        }
        for edit in edits
    ]}

    print(f"\nAlbum contains {len(assets)} assets")
    print(f"Mode: {'APPLY' if args.apply else 'DRY RUN'}\n")

    success = 0
    skipped = 0
    failed = 0

    for asset in assets:
        asset_id = asset["id"]

        if asset_id == args.reference_id:
            continue

        name = asset.get("originalFileName", asset_id)

        try:
            # Check existing edits.
            existing = get(f"/assets/{asset_id}/edits")
            if existing.get("edits") and not args.overwrite:
                print(f"SKIP {name}: already has edits")
                skipped += 1
                continue

            # Check image dimensions from search results.
            exif = asset.get("exifInfo") or {}

            width = exif.get("exifImageWidth") or exif.get("width")
            height = exif.get("exifImageHeight") or exif.get("height")

            crop = next(
                (e for e in edits if e["action"] == "crop"),
                None
            )

            if crop and width and height:
                p = crop["parameters"]

                if (p["x"] + p["width"] > width or
                        p["y"] + p["height"] > height):
                    print(f"SKIP {name}: crop exceeds image dimensions")
                    skipped += 1
                    continue

            if not args.apply:
                print(f"WOULD APPLY {name}")
                success += 1
                continue

            put(f"/assets/{asset_id}/edits", payload)
            print(f"APPLIED {name}")
            success += 1

        except Exception as exc:
            print(f"ERROR {name}: {exc}")
            failed += 1

    print("\nFinished")
    print(f"Successful: {success}")
    print(f"Skipped:    {skipped}")
    print(f"Failed:     {failed}")


if __name__ == "__main__":
    main()
