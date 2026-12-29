"""
Operations for cleanup of audio metadata fields.
"""

import re
import string
from typing import TYPE_CHECKING
from unicodedata import category

from aiu.config import Config

if TYPE_CHECKING:
    from typing import Dict, Iterable, List, LiteralString, Optional, Protocol, Set, Tuple, Union

    class StringFormatter(Protocol):
        """
        Generic string formatter.
        """

        def __call__(self, s):
            # type: (Union[str, LiteralString]) -> Union[str, LiteralString]
            ...

SEPARATORS = frozenset([",", ";", ":", "!", "?", ".", ])
PUNCTUATIONS = frozenset([".", "!", "?"])
WHITESPACES_NO_SPACE = string.whitespace.replace(" ", "")
ASIAN_TITLE_CHARS = re.compile(
    r"[\u1100-\u11ff\u3040-\u30ff\u3130-\u318f\u31f0-\u31ff\u3400-\u4dbf\u4e00-\u9fff"
    r"\uac00-\ud7af\uf900-\ufaff\uff66-\uff9f\U00020000-\U0002fa1f]"
)
LATIN_TITLE_CHARS = re.compile(r"[A-Za-z]")
FEATURE_MARKERS = frozenset(["feat", "featuring", "ft"])
VERSION_MARKERS = frozenset(["ver", "version", "remix"])
BRACKETED_QUALIFIER = re.compile(r"\s*(?:\(([^()]*)\)|\[([^\[\]]*)\]|（([^（）]*)）|［([^［］]*)］)\s*$")
QUALIFIER_WORD_START = re.compile(r"(?<!\S)\S")
BARE_FEATURE_FORBIDDEN = re.compile(r"[/()\[\]（）［］]")
TITLE_SEPARATOR = re.compile(r"\s*/\s*|\s+-\s+")


def _qualifier_markers(defaults):
    # type: (Iterable[str]) -> Set[str]
    """
    Find configured aliases connected to the known qualifier markers.

    Exception mappings affect wording only during beautification. Both sides are recognized here so an
    already formatted qualifier can still be identified without changing its text.
    """
    markers = set(defaults)
    mappings = [
        (" ".join(key.casefold().split()).rstrip("."), " ".join(value.casefold().split()).rstrip("."))
        for key, value in (Config.EXCEPTIONS_RENAME or {}).items()
    ]
    while True:
        aliases = {
            alias for source, target in mappings if source in markers or target in markers
            for alias in (source, target) if alias
        }
        if aliases.issubset(markers):
            return markers
        markers.update(aliases)


def _is_feature_qualifier(value, markers):
    # type: (str, Set[str]) -> bool
    """
    Recognize a credit marker followed by a nonempty artist name.
    """
    value = " ".join(value.casefold().split())
    return any(value.startswith(marker + " ") or value.startswith(marker + ". ") for marker in markers)


def _title_qualifier(value, feature_markers, version_markers):
    # type: (str, Set[str], Set[str]) -> bool
    """
    Recognize a featuring, version or remix qualifier without changing its wording.
    """
    normalized = " ".join(value.casefold().split()).rstrip(".")
    return (
        _is_feature_qualifier(value, feature_markers) or
        any(normalized == marker or normalized.endswith(" " + marker) for marker in version_markers)
    )


def _split_title_qualifiers(title, feature_markers, version_markers):
    # type: (str, Set[str], Set[str]) -> Tuple[str, List[str]]
    """
    Remove recognized trailing qualifiers and return them in their original order.

    Bracketed qualifiers and unbracketed featuring credits are supported. Extraction stops at the first
    unrecognized suffix so it remains part of the title.
    """
    qualifiers = []
    while title:
        match = BRACKETED_QUALIFIER.search(title)
        if match:
            qualifier = next(value for value in match.groups() if value is not None).strip()
            if _title_qualifier(qualifier, feature_markers, version_markers):
                qualifiers.insert(0, qualifier)
                title = title[:match.start()].rstrip()
                continue
        for match in QUALIFIER_WORD_START.finditer(title):
            qualifier = title[match.start():].rstrip()
            if (
                match.start() and not BARE_FEATURE_FORBIDDEN.search(qualifier) and
                not TITLE_SEPARATOR.search(qualifier) and _is_feature_qualifier(qualifier, feature_markers)
            ):
                qualifiers.insert(0, qualifier)
                title = title[:match.start()].rstrip()
                break
        else:
            break
    return title, qualifiers


def format_bilingual_title(title):
    # type: (str) -> str
    """
    Format clearly separated Latin and Asian title segments with Japanese-style quotation marks ``「...」``.

    The segments may use brackets, a slash or a spaced hyphen. Recognized featuring and version qualifiers
    are moved after the formatted title. Ambiguous or mixed-script segments are returned unchanged.
    This heuristic does not check whether the segments are translations.
    """
    original = title
    feature_markers = _qualifier_markers(FEATURE_MARKERS)
    version_markers = _qualifier_markers(VERSION_MARKERS)
    title, qualifiers = _split_title_qualifiers(title, feature_markers, version_markers)
    segments = None
    for opening, closing in [("(", ")"), ("[", "]"), ("（", "）"), ("［", "］"), ("「", "」")]:
        if title.endswith(closing) and opening in title:
            first, second = title[:-len(closing)].rsplit(opening, 1)
            segments = (first.strip(), second.strip())
            break
    if segments is None:
        parts = TITLE_SEPARATOR.split(title)
        if len(parts) == 2:
            segments = tuple(part.strip() for part in parts)
    if not segments:
        return original

    left, right = segments
    left, left_qualifiers = _split_title_qualifiers(left, feature_markers, version_markers)
    right, right_qualifiers = _split_title_qualifiers(right, feature_markers, version_markers)
    if LATIN_TITLE_CHARS.search(left) and not ASIAN_TITLE_CHARS.search(left):
        english, asian = left, right
    elif LATIN_TITLE_CHARS.search(right) and not ASIAN_TITLE_CHARS.search(right):
        english, asian = right, left
    else:
        return original
    if not ASIAN_TITLE_CHARS.search(asian) or LATIN_TITLE_CHARS.search(asian):
        return original
    suffix = "".join(f" ({qualifier})" for qualifier in left_qualifiers + right_qualifiers + qualifiers)
    return f"{english} 「{asian}」{suffix}"


def _is_exception_word_char(char):
    # type: (str) -> bool
    """
    Treat Unicode letters, numbers, underscores and combining marks as parts of an exception word.
    """
    return char.isalnum() or char == "_" or category(char).startswith("M")


def _is_exception_boundary(text, index, direction, edge):
    # type: (str, int, int, str) -> bool
    """
    Check whether the character outside an exception match is a word boundary.

    The ``index`` identifies the adjacent character and ``direction`` points away from the match.
    A hyphen joins words when another word character follows in that direction.
    An Asian character can border a non-Asian match, but does not split an Asian word.
    The ``edge`` is the nearest character inside the match.
    """
    if index < 0 or index >= len(text):
        return True
    char = text[index]
    if char == "-":
        index += direction
        return index < 0 or index >= len(text) or not _is_exception_word_char(text[index])
    if _is_exception_word_char(char):
        return bool(ASIAN_TITLE_CHARS.fullmatch(char)) and not ASIAN_TITLE_CHARS.fullmatch(edge)
    return True


def _is_exception_match(match):
    # type: (re.Match) -> bool
    """
    Check whether both sides of an exception match are valid word boundaries.
    """
    value = match.group()
    return (
        _is_exception_boundary(match.string, match.start() - 1, -1, value[0]) and
        _is_exception_boundary(match.string, match.end(), 1, value[-1])
    )


def _apply_exceptions(text, exceptions):
    # type: (str, Dict[str, str]) -> str
    """
    Apply matching exceptions once against the original text without cascading replacements.

    At the same starting position, a longer valid match takes precedence over a shorter one.
    """
    matches = []  # type: List[Tuple[int, int, str]]
    for key, replacement in exceptions.items():
        if not key:
            raise ValueError("Rename exception cannot have an empty match.")
        for match in re.finditer(re.escape(key), text, flags=re.IGNORECASE):
            if _is_exception_match(match):
                matches.append((match.start(), match.end(), replacement))

    parts = []
    cursor = 0
    for start, end, replacement in sorted(matches, key=lambda item: (item[0], -item[1])):
        if start < cursor:
            continue
        parts.extend([text[cursor:start], replacement])
        cursor = end
    parts.append(text[cursor:])
    return "".join(parts)


def beautify_string(
    s,                              # type: str
    word_formatter=str.capitalize,  # type: Optional[StringFormatter]
    stop_word_formatter=str.lower,  # type: Optional[StringFormatter]
    first_word_formatter=None,      # type: Optional[StringFormatter]
):                                  # type: (...) -> str
    """
    Applies `beatification` operations for a `field` string.

    - removes invalid whitespaces
    - removes redundant spaces
    - applies the words formatter except for `stopwords` if specified (``None`` to skip, default: capitalize)
    - applies `stopwords` formatter if specified (``None`` to skip, default: lowercase)
    - applies the first word formatter of each sentence (default: same as word formatter)
    - literal replacement of case-insensitive match of `exceptions` by their explicit value
    """
    word_formatter = word_formatter or str
    stop_word_formatter = stop_word_formatter or str
    first_word_formatter = first_word_formatter or word_formatter
    for c in WHITESPACES_NO_SPACE:
        if c in s:
            s = s.replace(c, " ")
    while "  " in s:
        s = s.replace("  ", " ")
    if Config.STOPWORDS_RENAME is not None:
        word_sep_list = re.split(r"(\W+)", s)
        s = "".join(
            word_formatter(w)
            if w.lower() not in Config.STOPWORDS_RENAME
            else stop_word_formatter(w)
            for w in word_sep_list
        )
    words = s.strip().split(" ", maxsplit=1)
    words = first_word_formatter(words[0]) + (f" {words[1]}" if len(words) > 1 else "")
    for punctuation in PUNCTUATIONS:
        parts = words.split(punctuation)
        for p in range(1, len(parts)):
            if parts[p]:
                part_start = 0
                if parts[p][0] == " ":
                    part_start = 1
                part_end = parts[p].find(" ", part_start)
                if part_end < 0:
                    part_end = len(parts[p])
                parts[p] = (
                    parts[p][:part_start] +
                    word_formatter(parts[p][part_start:part_end]) +
                    parts[p][part_end:]
                )
        words = punctuation.join(parts)
    if Config.EXCEPTIONS_RENAME:
        words = _apply_exceptions(words, Config.EXCEPTIONS_RENAME)
    return words
