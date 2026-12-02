"""Small domain workflow for creator-ready media thumbnails."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


BASE_URL = "https://api.infrai.cc"
RESIZE_CAPABILITY = "image.resize"


class InfraiError(RuntimeError):
    """An error returned in Infrai's response envelope."""


@dataclass(frozen=True)
class MediaAsset:
    filename: str
    width: int
    height: int
    content_base64: str


def thumbnail_size(asset: MediaAsset, max_width: int = 640) -> tuple[int, int]:
    """Keep the source ratio while bounding the delivered thumbnail width."""
    if asset.width <= max_width:
        return asset.width, asset.height
    return max_width, round(asset.height * max_width / asset.width)


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = BASE_URL) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        payload = None if body is None else json.dumps(body).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=payload,
            method=method,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        )
        for attempt in range(3):
            try:
                with urlopen(request, timeout=30) as response:
                    envelope = json.loads(response.read().decode("utf-8"))
                    return self._decode(envelope, response.status)
            except HTTPError as error:
                envelope = json.loads(error.read().decode("utf-8"))
                if error.code == 429 and attempt < 2:
                    delay = int(error.headers.get("Retry-After", "1"))
                    time.sleep(delay * (2**attempt))
                    continue
                return self._decode(envelope, error.code)
            except URLError:
                if attempt == 2:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("request retry budget exhausted")

    @staticmethod
    def _decode(envelope: dict[str, Any], status: int) -> dict[str, Any]:
        if not envelope.get("ok"):
            error = envelope.get("error", {"message": "request rejected"})
            raise InfraiError(f"HTTP {status}: {error}")
        return envelope.get("data", {})

    def create_bucket(self, bucket: str) -> dict[str, Any]:
        return self.request("POST", "/v1/storage/bucket/create", {"name": bucket})

    def cleanup_bucket(self, bucket: str) -> None:
        objects = self.request("GET", f"/v1/storage/object/list/{quote(bucket, safe='')}")
        entries = objects.get("objects", objects.get("items", []))
        for entry in entries:
            key = entry.get("key") if isinstance(entry, dict) else entry
            if key:
                self.request(
                    "DELETE",
                    f"/v1/storage/object/delete/{quote(bucket, safe='')}/{quote(key, safe='')}",
                )
        self.request("DELETE", f"/v1/storage/bucket/delete/{quote(bucket, safe='')}")
        try:
            self.request("GET", f"/v1/storage/object/list/{quote(bucket, safe='')}")
        except InfraiError as error:
            if "HTTP 404" not in str(error):
                raise
        else:
            # The list route returns an empty result for a deleted bucket.
            pass

    def upload(self, asset: MediaAsset) -> dict[str, Any]:
        return self.request(
            "POST",
            "/v1/image/upload",
            {"file": asset.content_base64, "filename": asset.filename},
        )

    def resize(self, image: str, width: int, height: int) -> dict[str, Any]:
        return self.request(
            "POST",
            "/v1/image/resize",
            {"image": image, "width": width, "height": height, "fit": "cover", "enlarge": False, "format": "webp", "store": True},
        )

    def serve_variant(self, bucket: str, key: str) -> dict[str, Any]:
        return self.request(
            "POST",
            f"/v1/storage/object/presign/{quote(bucket, safe='')}/{quote(key, safe='')}",
            {"op": "get", "expires_seconds": 900, "response_disposition": "inline"},
        )


def generate_thumbnail(asset: MediaAsset, client: InfraiClient, bucket: str) -> dict[str, Any]:
    width, height = thumbnail_size(asset)
    uploaded = client.upload(asset)
    image = {"image_id": uploaded.get("image_id", "")}
    resized = client.resize(image, width, height)
    served = client.serve_variant(bucket, f"thumbnails/{asset.filename}.webp")
    return {"width": width, "height": height, "resize": resized, "delivery": served}


def client_from_environment() -> InfraiClient:
    key = os.environ.get("INFRAI_API_KEY")
    if not key:
        raise RuntimeError("Set INFRAI_API_KEY before running the example")
    return InfraiClient(key)
