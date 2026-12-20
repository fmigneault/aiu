import pytest

pytest.importorskip("yt_dlp")
pytest.importorskip("ytm")

from aiu.youtube import BaseYoutubeDLP


def test_downloader_includes_default_clients_for_missing_android_formats():
    """
    Tests that the downloader retains Android while allowing other clients to supply audio formats.
    """
    downloader = BaseYoutubeDLP._yt_dlp_factory({"format": "bestaudio/best", "quiet": True})

    assert downloader.params["extractor_args"]["youtube"]["player_client"] == ["android", "default"]
    assert downloader.params["format"] == "bestaudio/best"
