# Immich Bulk Crop

Copies the edit history from one photo to every other photo in an Immich album. It is useful for applying the same crop and other edits across a batch of photos.

The script performs a dry run by default. Use `--apply` to make changes.

## Usage

```sh
pip install requests

export IMMICH_URL="https://immich.example.com"
export IMMICH_API_KEY="your-api-key"

python crop.py --album-id "ALBUM_UUID" --reference-id "REFERENCE_ASSET_UUID"
python crop.py --album-id "ALBUM_UUID" --reference-id "REFERENCE_ASSET_UUID" --apply
```

Use `--overwrite` to replace edits that already exist on target photos.
