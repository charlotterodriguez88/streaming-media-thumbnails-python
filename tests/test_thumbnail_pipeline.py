from src.thumbnail_pipeline import MediaAsset, thumbnail_size


def test_thumbnail_decision_preserves_ratio_for_streaming_cover() -> None:
    asset = MediaAsset("cover.jpg", 1920, 1080, "encoded")

    assert thumbnail_size(asset) == (640, 360)
