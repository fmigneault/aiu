import os

import pytest

import aiu.tags as t
from aiu.config import Config
from aiu.parser import (
    FORMAT_MODE_ANY,
    FORMAT_MODE_CSV,
    FORMAT_MODE_JSON,
    FORMAT_MODE_LIST,
    FORMAT_MODE_TAB,
    FORMAT_MODE_YAML,
    parse_audio_config,
)
from aiu.typedefs import (
    AudioConfig,
    AudioInfo,
    Duration,
    FormatInfo,
    IntField,
    StrField,
)

CONFIG_DIR = os.path.join(os.path.dirname(__file__), "configs")


def test_parser_config_csv_basic():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-basic.csv"), "csv")
    assert isinstance(config, list)
    assert len(config) == 2
    assert config[0][t.TAG_TRACK] == 2
    assert config[0][t.TAG_TRACK].raw == "02"
    assert config[0][t.TAG_TITLE].raw == "test"
    assert config[0][t.TAG_ARTIST].raw == "test-artist"
    assert config[1][t.TAG_TRACK] == 1
    assert config[1][t.TAG_TRACK].raw == "1"
    assert config[1][t.TAG_TITLE].raw == "song"
    assert config[1][t.TAG_ARTIST].raw == "other artist"


def test_parser_config_csv_typing():
    """
    Validate config formats, fields, properties and key getters.
    """
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-basic.csv"), FORMAT_MODE_CSV)
    assert isinstance(config, list)
    assert isinstance(config, AudioConfig)
    assert len(config) == 2
    for c in config:
        assert isinstance(c, dict)
        assert isinstance(c, AudioInfo)
        assert isinstance(c[t.TAG_TRACK], IntField)
        assert isinstance(c.track, IntField)
        assert isinstance(c[t.TAG_TITLE], StrField)
        assert isinstance(c.title, StrField)
        assert isinstance(c[t.TAG_ARTIST], StrField)
        assert isinstance(c.artist, StrField)


@pytest.mark.parametrize(
    ["filename", "mode"],
    [
        ("config-basic.json", FORMAT_MODE_JSON),
        ("config-basic.yaml", FORMAT_MODE_YAML),
    ],
)
def test_parser_config_objects_basic(filename, mode):
    # type: (str, FormatInfo) -> None
    """
    Tests structured metadata parsing preserves Unicode, casing, row order and typed track details.
    """
    config = parse_audio_config(os.path.join(CONFIG_DIR, filename), mode)
    assert isinstance(config, AudioConfig)
    assert len(config) == 2
    assert all(isinstance(info, AudioInfo) for info in config)
    assert [info.title.value for info in config] == ["MoonLIGHT「月明かり」", "Étoile"]
    assert [info.artist.value for info in config] == ["ARTIST", "Other Artist"]
    assert [info.track.raw for info in config] == ["02", 1]
    assert [int(info.track) for info in config] == [2, 1]
    assert all(isinstance(info.track, IntField) for info in config)
    assert all(isinstance(info.title, StrField) for info in config)
    assert all(isinstance(info.duration, Duration) for info in config)
    assert [info.duration for info in config] == [Duration("03:59"), Duration("1:02:03")]


@pytest.mark.parametrize(
    ["mode", "content"],
    [
        (FORMAT_MODE_JSON, '{"title": "Single", "track": 1, "duration": "03:59"}'),
        (FORMAT_MODE_YAML, 'title: Single\ntrack: 1\nduration: "03:59"\n'),
        (FORMAT_MODE_ANY, '{"title": "Single", "track": 1, "duration": "03:59"}'),
        (FORMAT_MODE_ANY, 'title: Single\ntrack: 1\nduration: "03:59"\n'),
    ],
)
def test_parser_config_single_object(tmp_path, mode, content):
    # type: (...) -> None
    """
    Tests that a single metadata object is accepted without requiring a surrounding list.
    """
    path = tmp_path / "metadata"
    path.write_text(content, encoding="utf-8")
    config = parse_audio_config(str(path), mode)
    assert len(config) == 1
    assert config[0].title.value == "Single"
    assert config[0].track == 1
    assert config[0].duration == Duration("03:59")


def test_parser_config_tab_basic():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-tab-basic.txt"), FORMAT_MODE_TAB)
    assert isinstance(config, list)
    assert len(config) == 3
    assert config[0][t.TAG_TRACK].raw is None
    assert config[0][t.TAG_TITLE].raw == "some song"
    assert isinstance(config[0][t.TAG_DURATION], Duration)
    assert config[0][t.TAG_DURATION] == Duration(minutes=1, seconds=23)
    assert config[1][t.TAG_TRACK].raw is None
    assert config[1][t.TAG_TITLE].raw == "song"
    assert isinstance(config[1][t.TAG_DURATION], Duration)
    assert config[1][t.TAG_DURATION] == Duration(minutes=4, seconds=56)
    assert config[2][t.TAG_TRACK].raw is None
    assert config[2][t.TAG_TITLE].raw == "I Love Long Songs"
    assert isinstance(config[2][t.TAG_DURATION], Duration)
    assert config[2][t.TAG_DURATION] == Duration(hours=1, minutes=2, seconds=17)


def test_parser_config_tab_numbered():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-tab-number.txt"), FORMAT_MODE_TAB)
    assert isinstance(config, list)
    assert len(config) == 2
    assert config[0][t.TAG_TRACK].raw == "1"
    assert config[0][t.TAG_TITLE].raw == "song 1"
    assert isinstance(config[0][t.TAG_DURATION], Duration)
    assert config[0][t.TAG_DURATION] == Duration(minutes=3, seconds=59)
    assert config[1][t.TAG_TRACK].raw == "2"
    assert config[1][t.TAG_TITLE].raw == "song 2"
    assert isinstance(config[1][t.TAG_DURATION], Duration)
    assert config[1][t.TAG_DURATION] == Duration(minutes=4, seconds=50)


def test_parser_config_tab_crazy():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-tab-crazy.txt"), FORMAT_MODE_TAB)
    tests = [
        ("1", "blah"), ("2", "test"), ("3", "ok"), ("4", "what..."), ("5", "so fly"), ("6", "yep"),
        ("7", "am i a joke to you?"), ("8", "lol"), ("9", "why not"), ("10", "hahaha"), (None, "what is this?")
    ]
    assert isinstance(config, list)
    assert len(config) == len(tests)
    for i, test in enumerate(tests):
        assert config[i][t.TAG_TRACK].raw == test[0]
        assert config[i][t.TAG_TITLE].raw == test[1]


def test_parser_config_tab_time_and_beautify():
    Config.STOPWORDS_RENAME = []    # ignore
    config_raw = parse_audio_config(os.path.join(CONFIG_DIR, "config-tab-time.txt"), FORMAT_MODE_TAB)
    Config.STOPWORDS_RENAME = ["a", "in", "and", "to", "with"]
    config_clean = config_raw.beautify()
    assert isinstance(config_raw, list)
    assert len(config_raw) == 8
    for conf_raw, conf_clean, result in zip(config_raw, config_clean, [
        {t.TAG_TRACK: 1,
         "title_raw": "Nothing to say",
         "title_clean": "Nothing to Say",
         t.TAG_DURATION: Duration(minutes=1, seconds=23)},
        {t.TAG_TRACK: 2,
         "title_raw": "A random song",
         "title_clean": "A Random Song",
         t.TAG_DURATION: Duration(minutes=4, seconds=56)},
        {t.TAG_TRACK: 3,
         "title_raw": "I Love Long Songs",
         "title_clean": "I Love Long Songs",
         t.TAG_DURATION: Duration(hours=1, minutes=2, seconds=17)},
        {t.TAG_TRACK: 4,
         "title_raw": "Got 1 number in here",
         "title_clean": "Got 1 Number in Here",
         t.TAG_DURATION: Duration(minutes=3, seconds=29)},
        {t.TAG_TRACK: 5,
         "title_raw": "Have 2 here: 6, and there 11",
         "title_clean": "Have 2 Here: 6, and There 11",
         t.TAG_DURATION: Duration(minutes=3, seconds=29)},
        {t.TAG_TRACK: 6,
         "title_raw": "Have fun with this: 1:23",
         "title_clean": "Have Fun with This: 1:23",
         t.TAG_DURATION: Duration(minutes=2, seconds=54)},
        {t.TAG_TRACK: 7,
         "title_raw": "At 4:20 is when it happens",
         "title_clean": "At 4:20 Is When It Happens",
         t.TAG_DURATION: Duration(hours=3, minutes=20, seconds=54)},
        {t.TAG_TRACK: 8,
         "title_raw": "Some absolutely crazy long song",
         "title_clean": "Some Absolutely Crazy Long Song",
         t.TAG_DURATION: Duration(hours=104, minutes=56, seconds=20)},
    ]):
        assert conf_clean[t.TAG_TITLE] == result["title_clean"]
        assert conf_raw[t.TAG_TITLE] == result["title_raw"]
        assert conf_raw[t.TAG_TRACK] == result[t.TAG_TRACK]
        assert conf_raw[t.TAG_DURATION] == result[t.TAG_DURATION]


def test_parser_config_list_both():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-list-both.lst"), FORMAT_MODE_LIST)
    assert isinstance(config, list)
    assert len(config) == 3
    assert config[0][t.TAG_TRACK].raw == "1"
    assert config[0][t.TAG_TITLE].raw == "song 1"
    assert isinstance(config[0][t.TAG_DURATION], Duration)
    assert config[0][t.TAG_DURATION] == Duration(minutes=3, seconds=59)
    assert config[1][t.TAG_TRACK].raw == "2"
    assert config[1][t.TAG_TITLE].raw == "song 2"
    assert isinstance(config[1][t.TAG_DURATION], Duration)
    assert config[2][t.TAG_DURATION] == Duration(minutes=4, seconds=50)
    assert config[2][t.TAG_TRACK].raw == "3"
    assert config[2][t.TAG_TITLE].raw == "song 3"
    assert isinstance(config[2][t.TAG_DURATION], Duration)
    assert config[2][t.TAG_DURATION] == Duration(minutes=1, seconds=23)


def test_parser_config_list_track():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-list-track.lst"), FORMAT_MODE_LIST)
    assert isinstance(config, list)
    assert len(config) == 3
    assert config[0][t.TAG_TRACK].raw == "1"
    assert config[0][t.TAG_TITLE].raw == "song 1"
    assert t.TAG_DURATION not in config[0]
    assert config[0].get(t.TAG_DURATION) is None
    assert config[1][t.TAG_TRACK].raw == "2"
    assert config[1][t.TAG_TITLE].raw == "song 2"
    assert t.TAG_DURATION not in config[1]
    assert config[1].get(t.TAG_DURATION) is None
    assert config[2][t.TAG_TRACK].raw == "3"
    assert config[2][t.TAG_TITLE].raw == "song 3"
    assert t.TAG_DURATION not in config[2]
    assert config[2].get(t.TAG_DURATION) is None


def test_parser_config_list_duration():
    Config.STOPWORDS_RENAME = []  # ignore
    config = parse_audio_config(os.path.join(CONFIG_DIR, "config-list-duration.lst"), FORMAT_MODE_LIST)
    assert isinstance(config, list)
    assert len(config) == 3
    assert t.TAG_TRACK not in config[0]
    assert config[0].get(t.TAG_TRACK) is None
    assert config[0][t.TAG_TITLE].raw == "song 1"
    assert isinstance(config[0][t.TAG_DURATION], Duration)
    assert config[0][t.TAG_DURATION] == Duration(minutes=3, seconds=59)
    assert config[1].get(t.TAG_TRACK) is None
    assert config[1][t.TAG_TITLE].raw == "song 2"
    assert isinstance(config[1][t.TAG_DURATION], Duration)
    assert config[1][t.TAG_DURATION] == Duration(minutes=4, seconds=50)
    assert config[2].get(t.TAG_TRACK) is None
    assert config[2][t.TAG_TITLE].raw == "song 3"
    assert isinstance(config[2][t.TAG_DURATION], Duration)
    assert config[2][t.TAG_DURATION] == Duration(minutes=1, seconds=23)


@pytest.mark.parametrize(
    ["filename", "mode"],
    [
        ("config-basic.csv", FORMAT_MODE_CSV),
        ("config-basic.json", FORMAT_MODE_JSON),
        ("config-basic.yaml", FORMAT_MODE_YAML),
        ("config-tab-basic.txt", FORMAT_MODE_TAB),
        ("config-tab-number.txt", FORMAT_MODE_TAB),
        ("config-list-both.lst", FORMAT_MODE_LIST),
        ("config-list-track.lst", FORMAT_MODE_LIST),
        ("config-list-duration.lst", FORMAT_MODE_LIST),
    ],
)
def test_parser_config_any_format(tmp_path, filename, mode):
    # type: (...) -> None
    """
    Tests that automatic format detection yields the same metadata as explicit parser selection.
    """
    path = os.path.join(CONFIG_DIR, filename)
    expected = parse_audio_config(path, mode)
    with open(path, encoding="utf-8") as source:
        contents = source.read()
    unknown_path = tmp_path / "metadata.unknown"
    unknown_path.write_text(contents, encoding="utf-8")
    actual = parse_audio_config(str(unknown_path), FORMAT_MODE_ANY)
    assert isinstance(actual, AudioConfig)
    assert actual.value == expected.value


@pytest.mark.parametrize(
    ["mode", "content"],
    [
        (FORMAT_MODE_JSON, '"not a metadata object"'),
        (FORMAT_MODE_YAML, "not a metadata object"),
        (FORMAT_MODE_ANY, "not a metadata object"),
    ],
)
def test_parser_config_rejects_non_metadata(tmp_path, mode, content):
    # type: (...) -> None
    """
    Tests that scalar text is rejected instead of being accepted as structured or automatically detected metadata.
    """
    path = tmp_path / "metadata"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="no more parsing method"):
        parse_audio_config(str(path), mode)
