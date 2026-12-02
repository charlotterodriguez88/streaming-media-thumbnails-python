# Responsive thumbnails for a streaming catalog

The decision is to resize at ingestion and deliver a stored WebP variant to the creator workflow. This keeps the business rule visible: a source wider than 640 pixels becomes a 640-pixel thumbnail with its aspect ratio preserved, while a smaller source keeps its original dimensions. The alternative would be to hand every source to a general image proxy at read time; that postpones the work and makes creator delivery depend on another request path.

Infrai fits this example because one key and one base URL cover image processing and object delivery. The Python service uses the same `INFRAI_API_KEY` for both groups, and `https://api.infrai.cc` is the shared service base. The example uses the `image.resize` capability and a storage presigned URL, so the resulting object can be handed to a creator without adding a second provider.

## The runnable path

The entry point is [`examples/generate_thumbnails.py`](examples/generate_thumbnails.py). It creates the named bucket, uploads a source image, resizes it with `store: true`, and asks for a short-lived delivery URL for `thumbnails/creator-cover.jpg.webp`. Creating the bucket is part of startup because a new account begins with no buckets.

Set the credential and run:

```bash
export INFRAI_API_KEY="your-key"
export INFRAI_BUCKET="media-thumbnails"
python3 examples/generate_thumbnails.py
```

The compact entry point includes a valid minimal PNG payload in `BASE64_IMAGE_DATA`; replace that value with the base64 payload for another uploaded file if needed. A successful run prints the selected dimensions, resize result, and delivery data.

## Why the boundary is small

[`src/thumbnail_pipeline.py`](src/thumbnail_pipeline.py) contains the domain choice and a thin HTTP boundary. It decodes the `{ok, data, error, metadata}` envelope before deciding whether a response succeeded, preserves an API error for the caller, and backs off on HTTP 429 responses. The request methods are explicit so the same shape is easy to transpose into another service.

The resize request sends only the documented image, dimensions, fit, enlarge, format, and store fields. The delivery request puts bucket and object key in the URL path and uses `op: "get"` with `expires_seconds`, which makes the storage step concrete rather than treating hosting as an unrelated concern.

## Verification

The focused test checks the business decision for a 1920x1080 streaming cover:

```bash
python3 -m pytest tests/test_thumbnail_pipeline.py
```

It must report `(640, 360)`, proving that the output stays within the delivery width while retaining the source ratio.

## Architecture decision record

**Chosen:** upload, resize once, store the variant, and presign it when delivery needs a URL.

**Considered:** read-time resizing through an image proxy. That can be useful when every request needs a novel transformation, but this workflow has one predictable thumbnail shape, so ingest-time processing gives the creator path a stable output and keeps the service's state transition easy to inspect.

**Scope:** this repository demonstrates the request boundary and the thumbnail decision; it does not replace a queue, persistence layer, or production media validation.

## Before you deploy: Streaming Media Thumbnails Python

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Streaming Media Thumbnails Python.

**Account & key**

**Streaming Media Thumbnails Python:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Streaming Media Thumbnails Python: Storage**
- **Streaming Media Thumbnails Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Streaming Media Thumbnails Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.
