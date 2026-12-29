from typing import TYPE_CHECKING

import pytest

from aiu.clean import beautify_string, format_bilingual_title
from aiu.config import Config

if TYPE_CHECKING:
    from aiu.clean import StringFormatter


@pytest.mark.parametrize(
    ["test_string", "expect_string", "word_formatter", "stop_word_formatter", "first_word_formatter"],
    [
        ("This IS A TEsT", "this is a test", str.lower, str.lower, str.lower),
        ("This IS A TEsT", "this Is a Test", str.capitalize, str.lower, str.lower),
        ("This IS A TEsT", "This Is a Test", str.capitalize, str.lower, str.capitalize),
    ]
)
def test_beautify_string(test_string, expect_string, word_formatter, stop_word_formatter, first_word_formatter):
    # type: (str, str, StringFormatter, StringFormatter, StringFormatter) -> None
    Config.STOPWORDS_RENAME = ["a"]
    result = beautify_string(test_string, word_formatter, stop_word_formatter, first_word_formatter)
    assert result == expect_string


def test_beautify_string_multi_spaces():
    test_string = "This  is    a test  "
    expect_string = "This Is a Test"
    Config.STOPWORDS_RENAME = ["a"]
    result = beautify_string(test_string)
    assert result == expect_string


@pytest.mark.parametrize(
    "whitespace",
    "\t\n\r\v\f",
)
def test_beautify_string_whitespaces(whitespace):
    test_string = f"This is{whitespace}a test."
    expect_string = "This Is a Test."
    Config.STOPWORDS_RENAME = ["a"]
    result = beautify_string(test_string)
    assert result == expect_string


@pytest.mark.parametrize(
    ["test_string", "expect_string"],
    [
        (
            "This IS A TEsT. This IS A TEsT! This IS A TEsT?",
            "This Is a Test. This Is a Test! This Is a Test?",
        ),
    ]
)
def test_beautify_string_punctuation(test_string, expect_string):
    Config.STOPWORDS_RENAME = ["a"]
    result = beautify_string(test_string)
    assert result == expect_string


def test_beautify_string_punctuation_without_following_space(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests capitalization after punctuation when no later word separator is present.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})
    assert beautify_string("song (ft. guest)") == "Song (Ft. Guest)"
    assert beautify_string("one.two") == "One.Two"


@pytest.mark.parametrize(
    ["title", "expected"],
    [
        ("Moonlight (月明かり)", "Moonlight 「月明かり」"),
        ("月明かり（Moonlight）", "Moonlight 「月明かり」"),
        ("Moonlight/月明かり", "Moonlight 「月明かり」"),
        ("Light (ﾋｶﾘ)", "Light 「ﾋｶﾘ」"),
        ("Dream (꿈)", "Dream 「꿈」"),
        ("Moon (月亮)", "Moon 「月亮」"),
        ("月明かり - Moonlight", "Moonlight 「月明かり」"),
        ("Moonlight「月明かり」", "Moonlight 「月明かり」"),
        ("Moonlight 「月明かり」", "Moonlight 「月明かり」"),
        ("Moonlight   「月明かり」", "Moonlight 「月明かり」"),
        ("Moonlight (月明かり) [Featuring Guest] (Piano Ver.)",
         "Moonlight 「月明かり」 (Featuring Guest) (Piano Ver.)"),
        ("Moonlight feat. Guest / 月明かり", "Moonlight 「月明かり」 (feat. Guest)"),
        ("Moonlight ft. Guest / 月明かり", "Moonlight 「月明かり」 (ft. Guest)"),
        ("Moonlight (月明かり) (Ft.  GUEST)", "Moonlight 「月明かり」 (Ft.  GUEST)"),
        ("Moonlight feat. Guest - 月明かり", "Moonlight 「月明かり」 (feat. Guest)"),
        ("月明かり / Moonlight (Acoustic Version)", "Moonlight 「月明かり」 (Acoustic Version)"),
        ("Tokyoの夜", "Tokyoの夜"),
        ("アイドル (YOASOBI ver.)", "アイドル (YOASOBI ver.)"),
        ("Moonlight (Japanese Version)", "Moonlight (Japanese Version)"),
        ("Moonlight (夜のTokyo)", "Moonlight (夜のTokyo)"),
        ("Moonlight (feat. Guest)", "Moonlight (feat. Guest)"),
    ],
)
def test_format_bilingual_title(monkeypatch, title, expected):
    # type: (str, str) -> None
    """
    Tests conservative title-pair formatting and preservation of ambiguous mixed-script titles.
    """
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {})
    assert format_bilingual_title(title) == expected


@pytest.mark.parametrize(
    ["title", "expected"],
    [
        ("Moonlight (月明かり) (with Guest)", "Moonlight 「月明かり」 (with Guest)"),
        ("Moonlight with Guest / 月明かり", "Moonlight 「月明かり」 (with Guest)"),
        ("月明かり / Moonlight (Piano Cut)", "Moonlight 「月明かり」 (Piano Cut)"),
        ("Moonlight (月明かり) (With. Guest)", "Moonlight 「月明かり」 (With. Guest)"),
    ],
)
def test_format_bilingual_title_configured_qualifiers(monkeypatch, title, expected):
    # type: (pytest.MonkeyPatch, str, str) -> None
    """
    Tests recognition of configured featuring and version aliases without rewriting their wording.
    """
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"feat.": "with", "ver.": "Cut"})
    assert format_bilingual_title(title) == expected


def test_beautify_string_case_insensitive_exceptions(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests exception mappings restore requested casing without replacing substrings inside words.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"yoasobi": "YOASOBI", "ver.": "Version"})
    assert beautify_string("yoasobi and yoasobism (ver.)") == "YOASOBI And Yoasobism (Version)"
    assert beautify_string("yoasobiの夜") == "YOASOBIの夜"


def test_beautify_string_exception_replacements_do_not_cascade(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests that one exception mapping does not undo another mapping's replacement.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"feat.": "ft.", "ft.": "feat."})
    assert beautify_string("feat. Guest and ft. Other", word_formatter=str) == "ft. Guest and feat. Other"


def test_beautify_string_overlapping_exception_boundaries(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests that a rejected longer exception does not hide a valid mixed-script boundary match.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"love猫": "other", "love": "LOVE"})
    assert beautify_string("love猫猫", word_formatter=str) == "LOVE猫猫"


@pytest.mark.parametrize(
    ["text", "expected"],
    [
        ("éart", "éart"),
        ("arté", "arté"),
        ("art\u0301", "art\u0301"),
        ("rock-art", "rock-art"),
        ("art-rock", "art-rock"),
        ("猫-art", "猫-art"),
        ("art-猫", "art-猫"),
        ("-art-", "-ART-"),
        ("one - art - two", "one - ART - two"),
        ("猫artの夜", "猫ARTの夜"),
    ],
)
def test_beautify_string_exception_word_boundaries(monkeypatch, text, expected):
    # type: (pytest.MonkeyPatch, str, str) -> None
    """
    Tests Unicode and hyphenated word boundaries while allowing styled and mixed-script exceptions.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"art": "ART"})
    assert beautify_string(text, word_formatter=str) == expected


def test_beautify_string_east_asian_exception_boundary(monkeypatch):
    # type: (pytest.MonkeyPatch) -> None
    """
    Tests that East Asian exceptions do not match inside longer East Asian words.
    """
    monkeypatch.setattr(Config, "STOPWORDS_RENAME", [])
    monkeypatch.setattr(Config, "EXCEPTIONS_RENAME", {"猫": "犬"})
    assert beautify_string("猫猫 猫", word_formatter=str) == "猫猫 犬"
