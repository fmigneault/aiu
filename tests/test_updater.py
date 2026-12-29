import subprocess
import sys
from types import SimpleNamespace
from unicodedata import normalize

import pytest

from aiu import main as main_module
from aiu import parser, updater
from aiu.config import Config
from aiu.main import main
from aiu.typedefs import AudioConfig
from aiu.updater import apply_audio_config, filter_shared_items, update_file_names


@pytest.mark.parametrize(["missing_module"], [("yt_dlp",), ("ytm",)])
def test_cli_without_youtube_dependencies(missing_module):
    # type: (str) -> None
    """
    Tests that CLI help remains available when optional YouTube dependencies are not installed.
    """
    script = (
        "import sys\n"
        "sys.modules[sys.argv[1]] = None\n"
        "from aiu.main import cli\n"
        "sys.argv = ['aiu', '--help']\n"
        "sys.exit(cli())\n"
    )
    result = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", script, missing_module],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "--help" in result.stdout


def test_link_requires_youtube_dependencies(tmp_path, monkeypatch, caplog):
    # type: (...) -> None
    """
    Tests that a link request reports how to install missing optional YouTube dependencies.
    """
    monkeypatch.setattr(main_module, "youtube_available", False)
    assert main(search_path=str(tmp_path), link="https://music.youtube.com/playlist?list=example") is False
    assert "pip install 'aiu[yt-music]'" in caplog.text


@pytest.mark.parametrize(
    ["samples", "expect"],
    [
        (
            [
                ["test", "test", "test", "other", "value"],
                ["test", "test", "test", "something", "else"],
                ["test", "test", "test", "another"],
            ],
            [
                ["other", "value"],
                ["something", "else"],
                ["another"],
            ]
        ),
        (
                [
                    ["test", "test", "test", "other", "value"],
                    ["test", "test", "something", "else"],
                    ["test", "test", "test", "another"],
                ],
                [
                    ["test", "other", "value"],
                    ["something", "else"],
                    ["test", "another"],
                ]
        ),
        (
                [
                    ["test", "no", "other", "value"],
                    ["test", "test", "something", "else"],
                    ["test", "test", "test", "another"],
                ],
                [
                    ["no", "other", "value"],
                    ["test", "something", "else"],
                    ["test", "test", "another"],
                ]
        ),
        (
                [
                    ["no", "other", "value"],
                    ["test", "test", "something", "else"],
                    ["test", "test", "test", "another"],
                ],
                [
                    ["no", "other", "value"],
                    ["test", "test", "something", "else"],
                    ["test", "test", "test", "another"],
                ]
        )
    ]
)
def test_filter_shared(samples, expect):
    result = filter_shared_items(samples)
    assert result == expect


@pytest.mark.parametrize(
    ["format_bilingual", "expected"],
    [
        # note:
        #  'ft.' handling is done by exception renames,
        #  so it doesn't apply when involving only bilingual format without any loaded ``Config.EXCEPTIONS_RENAME``
        (True, "MoonLIGHT 「月明かり」 (ft. GUEST)"),
        (False, "MoonLIGHT (月明かり) (ft. GUEST)"),
    ],
)
def test_bilingual_title_applied_to_tags_and_renamed_file(tmp_path, monkeypatch, format_bilingual, expected):
    # type: (...) -> None
    """
    Tests that formatting occurs after matching and is shared by ID3 tags and track-prefixed filenames.
    """
    path = tmp_path / "source.mp3"
    path.touch()
    tag = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    config = AudioConfig([{"title": "MoonLIGHT (月明かり) (ft. GUEST)", "track": 1}], shared=True)
    result = apply_audio_config([str(path)], config, format_bilingual=format_bilingual)
    update_file_names(result, None, prefix_track=True)
    assert tag.title == expected
    assert result[0].title.value == expected
    assert (tmp_path / f"1 {normalize('NFKD', expected)}.mp3").exists()


@pytest.mark.parametrize(
    ["no_beautify", "no_bilingual_title", "expected"],
    [
        (True, False, "MoonLIGHT 「月明かり」 (ft. GUEST)"),
        (False, False, "MoonLIGHT 「月明かり」 (feat. GUEST)"),
        (True, True, "MoonLIGHT (月明かり) (ft. GUEST)"),
    ],
)
def test_main_bilingual_title_options(tmp_path, monkeypatch, no_beautify, no_bilingual_title, expected):
    # type: (...) -> None
    """
    Tests independent casing and title-formatting options through the update and rename pipeline.
    """
    path = tmp_path / "source.mp3"
    path.touch()
    exceptions = tmp_path / "exceptions.cfg"
    exceptions.write_text("\n  # comment\nmoonlight: Incorrect\nft.: feat.\n\n", encoding="utf-8")
    tag = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    monkeypatch.setattr(parser, "guessMimetype", lambda file: "audio/mpeg" if file.endswith(".mp3") else None)
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "STOPWORDS_MATCH", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})

    result = main(
        search_path=str(tmp_path), title="MoonLIGHT (月明かり) (ft. GUEST)", track=1,
        exceptions_rename_config=str(exceptions), exceptions_rename=["MoonLIGHT", "guest:GUEST"],
        no_beautify=no_beautify, no_bilingual_title=no_bilingual_title, prefix_track=True,
        match_artist=False, no_output=True, no_result=True,
    )

    assert result[0].title.value == expected
    assert tag.title == expected
    assert (tmp_path / f"1 {normalize('NFKD', expected)}.mp3").exists()


def test_main_no_fetch_repairs_existing_bilingual_names(tmp_path, monkeypatch):
    # type: (...) -> None
    """
    Tests rerunning metadata updates repairs spacing in an already formatted bilingual title.
    """
    path = tmp_path / "1 Moonlight「月明かり」.mp3"  # purposely missing a space between English/Japanese
    path.touch()
    tag = SimpleNamespace(title="Moonlight「月明かり」", save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    monkeypatch.setattr(parser, "guessMimetype", lambda file: "audio/mpeg" if file.endswith(".mp3") else None)
    monkeypatch.setattr(main_module, "youtube_available", True)
    monkeypatch.setattr(main_module, "get_artist_albums", lambda *_args, **_kwargs: [])
    monkeypatch.setattr(main_module, "get_album_metadata", lambda _: (
        None, [{"track": 1, "title": "月明かり - Moonlight"}],
    ))
    monkeypatch.setattr(Config, "STOPWORDS_MATCH", [])
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})

    options = {
        "search_path": str(tmp_path), "link": "https://music.youtube.com/playlist?list=example",
        "no_fetch": True, "prefix_track": True, "rename_title": True, "match_artist": False,
        "no_output": True, "no_result": True,
    }
    result = main(**options)
    expected_title = "Moonlight 「月明かり」"
    expected_path = tmp_path / f"1 {expected_title}.mp3"
    assert result[0].title.value == expected_title
    assert tag.title == expected_title
    assert expected_path.exists()
    assert not path.exists()
    repeated = main(**options)
    assert repeated[0].title.value == expected_title
    assert str(repeated[0].file) == str(expected_path)


def test_main_default_feature_mapping(tmp_path, monkeypatch):
    # type: (...) -> None
    """
    Tests that the default exception configuration formats featuring credits in tags and file names.
    """
    path = tmp_path / "source.mp3"
    path.touch()
    tag = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    monkeypatch.setattr(parser, "guessMimetype", lambda file: "audio/mpeg" if file.endswith(".mp3") else None)
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "STOPWORDS_MATCH", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})

    result = main(
        search_path=str(tmp_path), title="MoonLIGHT (月明かり) (ft. GUEST)", track=1,
        exceptions_rename=["MoonLIGHT", "GUEST"], prefix_track=True,
        match_artist=False, no_output=True, no_result=True,
    )
    expected = "MoonLIGHT 「月明かり」 (feat. GUEST)"
    assert result[0].title.value == expected
    assert tag.title == expected
    assert (tmp_path / f"1 {normalize('NFKD', expected)}.mp3").exists()


@pytest.mark.parametrize(
    ["no_beautify", "config", "inline", "title", "expected"],
    [
        (False, "feat.: with\nver.: cut\n", [], "MoonLIGHT (月明かり) (feat. GUEST) (Piano Ver.)",
         "MoonLIGHT 「月明かり」 (with GUEST) (Piano cut)"),
        (True, "feat.: with\nver.: cut\n", [], "MoonLIGHT (月明かり) (feat. GUEST) (Piano Ver.)",
         "MoonLIGHT 「月明かり」 (feat. GUEST) (Piano Ver.)"),
        (True, "feat.: with\nver.: cut\n", [], "MoonLIGHT (月明かり) (WITH GUEST) (Piano Cut)",
         "MoonLIGHT 「月明かり」 (WITH GUEST) (Piano Cut)"),
        (False, "feat.: feat.\nft.: feat.\nver.: Version\n", ["feat.:ft."],
         "MoonLIGHT (月明かり) (feat. GUEST) (Piano Ver.)",
         "MoonLIGHT 「月明かり」 (ft. GUEST) (Piano Version)"),
    ],
)
def test_main_configured_qualifier_wording(tmp_path, monkeypatch, no_beautify, config, inline, title, expected):
    # type: (...) -> None
    """
    Tests configured qualifier mappings and original wording through tag updates and file renaming.
    """
    path = tmp_path / "source.mp3"
    path.touch()
    exceptions = tmp_path / "exceptions.cfg"
    exceptions.write_text(config, encoding="utf-8")
    tag = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    monkeypatch.setattr(parser, "guessMimetype", lambda file: "audio/mpeg" if file.endswith(".mp3") else None)
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "STOPWORDS_MATCH", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})

    result = main(
        search_path=str(tmp_path), title=title, track=1,
        exceptions_rename_config=str(exceptions), exceptions_rename=["MoonLIGHT", "GUEST"] + inline,
        no_beautify=no_beautify, prefix_track=True, match_artist=False, no_output=True, no_result=True,
    )
    assert result[0].title.value == expected
    assert tag.title == expected
    assert (tmp_path / f"1 {normalize('NFKD', expected)}.mp3").exists()


def test_cli_bilingual_and_casing_options(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests that repeated inline casing rules and the title-formatting switch reach the update operation.
    """
    received = {}
    monkeypatch.setattr(main_module.sys, "argv", [
        "aiu", "--no-bilingual-title", "-e", "YOASOBI", "--exception", "word:WORD",
        "-s", "avec", "--stopword", "de",
    ])
    monkeypatch.setattr(main_module, "main", lambda **kwargs: received.update(kwargs) or True)
    assert main_module.cli() == 0
    assert received["no_bilingual_title"] is True
    assert received["exceptions_rename"] == ["YOASOBI", "word:WORD"]
    assert received["stopwords_rename"] == ["avec", "de"]


def test_multi_album_forwards_bilingual_options(tmp_path, monkeypatch):
    # type: (...) -> None
    """
    Tests that artist-wide updates preserve title formatting and inline casing rules for every album.
    """
    received = {}
    monkeypatch.setattr(main_module, "youtube_available", True)
    monkeypatch.setattr(main_module, "get_artist_albums", lambda *_args, **_kwargs: [
        {"name": "Album", "link": "album-link"},
    ])
    monkeypatch.setattr(
        main_module, "multi_fetch_albums", lambda *args, **kwargs: received.update(kwargs) or [],
    )
    assert main(
        search_path=str(tmp_path), output_dir=str(tmp_path), link="artist-link",
        no_bilingual_title=True, exceptions_rename=["YOASOBI"], stopwords_rename=["avec"], no_result=True,
    )
    assert received["no_bilingual_title"] is True
    assert received["exceptions_rename"] == ["YOASOBI"]
    assert received["stopwords_rename"] == ["avec"]


def test_main_inline_stopwords_extend_file_per_invocation(tmp_path, monkeypatch):
    # type: (...) -> None
    """
    Tests combined file and inline stopwords without leaking inline rules to subsequent updates.
    """
    path = tmp_path / "source.mp3"
    path.touch()
    stopwords = tmp_path / "stopwords.cfg"
    stopwords.write_text(" AVEC \n", encoding="utf-8")
    tag = SimpleNamespace(save=lambda: None)
    monkeypatch.setattr(updater, "get_audio_file", lambda _: SimpleNamespace(tag=tag))
    monkeypatch.setattr(parser, "guessMimetype", lambda file: "audio/mpeg" if file.endswith(".mp3") else None)
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "STOPWORDS_MATCH", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})

    kwargs = {
        "search_path": str(tmp_path), "title": "Voyage AVEC ÉTOILE SUR Mer", "match_artist": False,
        "stopwords_rename_config": str(stopwords), "no_rename": True, "no_output": True, "no_result": True,
    }
    result = main(stopwords_rename=[" Sur ", "Étoile"], **kwargs)
    assert result[0].title.value == "Voyage avec étoile sur Mer"
    assert tag.title == "Voyage avec étoile sur Mer"

    result = main(**kwargs)
    assert result[0].title.value == "Voyage avec Étoile Sur Mer"
