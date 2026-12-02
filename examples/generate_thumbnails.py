"""Run the upload, resize, and creator delivery example."""

import json
import os
import sys
from pathlib import Path

# Allow the documented `python3 examples/...` command to import the package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.thumbnail_pipeline import MediaAsset, client_from_environment, generate_thumbnail


BASE64_IMAGE_DATA = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "YAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def main() -> None:
    bucket = os.environ.get("INFRAI_BUCKET", "media-thumbnails")
    client = client_from_environment()
    client.create_bucket(bucket)
    try:
        asset = MediaAsset("creator-cover.jpg", 1920, 1080, BASE64_IMAGE_DATA)
        result = generate_thumbnail(asset, client, bucket)
        print(json.dumps(result, indent=2))
    finally:
        client.cleanup_bucket(bucket)


if __name__ == "__main__":
    main()
