import re
from collections.abc import Sequence
from functools import lru_cache
from typing import Any, NamedTuple, TypeVar
from langcodes.data_dicts import (
    LANGUAGE_REPLACEMENTS, LIKELY_SUBTAGS, TERRITORY_REPLACEMENTS)
from kettu.exceptions import ParsingException
from kettu.headers.constants import WEIGHT_PARAM, Specificity
from kettu.headers.utils import quality_suffix


# RFC 5646 § 2.1. Each subtag is recognized by its length and its position: the
# time is proportional to the length of the tag.
match_language_tag = re.compile(
    r"([a-z]{2,3})"
    r"((?:-[a-z]{3}){0,3})"  # extended languages
    r"(?:-([a-z]{4}))?"  # script
    r"(?:-([a-z]{2}|[0-9]{3}))?"  # territory
    r"((?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*)"  # variants
    r"((?:-[a-wyz0-9](?:-[a-z0-9]{2,8})+)*)"  # extensions
    r"((?:-x(?:-[a-z0-9]{1,8})+)?)"  # private use
).fullmatch
is_private_tag = re.compile(r"x(?:-[a-z0-9]{1,8})+").fullmatch


class LanguageTag(NamedTuple):
    language: str | None = None
    script: str | None = None
    territory: str | None = None
    others: tuple[str, ...] = ()

    @property
    def likely_script(self) -> str | None:
        """The script, deduced from the rest of the tag if it is missing."""
        if self.script is not None:
            return self.script
        for key in (f"{self.language}-{self.territory}", self.language):
            if (likely := LIKELY_SUBTAGS.get(key)) is not None:
                return likely.split('-')[1]
        return None

    def to_tag(self) -> str:
        subtags = (
            self.language or 'und', self.script, self.territory, *self.others)
        return '-'.join(subtag for subtag in subtags if subtag is not None)


@lru_cache(maxsize=256)
def parse_language_tag(value: str) -> LanguageTag:
    """Parse and normalize a BCP 47 language tag.

    `langcodes` only gives the data. Its own parser is recursive: it fails
    with a `RecursionError` on a tag of a few thousand characters.

    The same tags always come back. The cache must stay bounded, since the
    clients choose them.
    """
    value = value.lower().replace("_", "-")
    # Some replacements apply to a whole tag: 'zh-min-nan' gives 'nan'.
    value = LANGUAGE_REPLACEMENTS.get(value, value).lower()
    matched = match_language_tag(value)
    if matched is None:
        if is_private_tag(value):
            return LanguageTag(value)
        raise ValueError(f"Invalid language tag: {value!r}.")

    language, extended, script, territory, *others = matched.groups()
    replacement = LANGUAGE_REPLACEMENTS.get(language)
    if replacement is not None:
        # 'sh' gives 'sr-Latn', and 'cnr' gives 'sr-ME'. What the tag tells
        # explicitly takes precedence.
        language, _, implied = replacement.lower().partition("-")
        if len(implied) == 4:
            script = script or implied
        else:
            territory = territory or implied
    elif language == "und":
        language = None
    if script:
        script = script.title()
    if territory:
        territory = TERRITORY_REPLACEMENTS.get(territory, territory.upper())
    # From the first extended language to the private use, in this order.
    return LanguageTag(language, script or None, territory or None, tuple(
        subtags[1:] for subtags in (extended, *others) if subtags))


class Language:
    __slots__ = ("language", "quality", "specificity")

    quality: float
    language: LanguageTag | None
    specificity: Specificity
    header_name = "Accept-Language"

    def __init__(
            self,
            locale: str,
            quality: float = 1.0
    ):
        self.quality = quality
        if locale != "*":
            self.language = parse_language_tag(locale)
            self.specificity = (
                Specificity.SPECIFIC if (
                    self.language.territory or self.language.script
                )
                else Specificity.PARTIALLY_SPECIFIC
            )
        else:
            self.language = None
            self.specificity = Specificity.NONSPECIFIC

    @classmethod
    def from_string(cls, value: str) -> 'Language':
        locale, _, rest = value.partition(';')
        rest = rest.strip()
        quality = 1.0
        if rest:
            matched = WEIGHT_PARAM.match(rest)
            if not matched:
                raise ParsingException("Language quality is malformed.")
            quality = float(matched.group(1))
        try:
            return cls(locale.strip(), quality)
        except ValueError as exc:
            raise ParsingException("Language tag is malformed.") from exc

    @property
    def tag(self) -> str:
        """The tag alone, without the quality."""
        if self.language is None:
            return "*"
        return self.language.to_tag()

    def as_header(self) -> str:
        return self.tag + quality_suffix(self.quality)

    def __str__(self) -> str:
        return self.as_header()

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self}>"

    @classmethod
    def caster(cls, value: "str | Language") -> str:
        if isinstance(value, Language):
            return value.as_header()
        return cls.from_string(value).as_header()

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, Language):
            if self.quality == other.quality:
                return self.specificity > other.specificity
            return self.quality > other.quality
        raise TypeError()

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, Language):
            return (
                self.language == other.language and
                self.quality == other.quality
            )
        if isinstance(other, str):
            return self.tag == other
        return False

    def __hash__(self) -> int:
        # The same as the string it is equal to.
        return hash(self.tag)

    def covers(self, other: 'Language') -> bool:
        """Every subtag of this range is found in the other language."""
        if self.language is None:
            return True
        if other.language is None:
            return False
        mine, theirs = self.language, other.language
        return (
            mine.language == theirs.language and
            mine.script in (None, theirs.script) and
            mine.territory in (None, theirs.territory)
        )

    def is_variant_of(self, other: 'Language') -> bool:
        """Same language and same script, whatever the region.

        The script is deduced when it is not explicit: 'fr-CA' is a variant
        of 'fr-FR', but 'zh-TW' (Hant) is not a variant of 'zh-CN' (Hans).
        """
        if self.language is None or other.language is None:
            return False
        mine, theirs = self.language, other.language
        return (
            mine.language == theirs.language and
            mine.likely_script == theirs.likely_script
        )

    def match_level(self, other: 'str | Language') -> int:
        """How precisely this range matches a language, 0 being no match.

        1: wildcard
        2: fallback on a more generic language ('en-GB' for 'en')
        3+: the range covers the language ('en' for 'en-GB'),
            the more subtags in the range, the higher.
        """
        if self.language is None:
            return 1
        if isinstance(other, str):
            other = Language(other)
        if other.language is None:
            return 0
        if self.covers(other):
            return (
                3 + bool(self.language.script) + bool(self.language.territory)
            )
        if other.covers(self):
            return 2
        return 0

    def match(self, other: 'str | Language') -> bool:
        return self.match_level(other) > 0


LanguageT = TypeVar("LanguageT", bound=str | Language)


class Languages(tuple[Language, ...]):

    header_name = "Accept-Language"

    def __new__(cls, values: Sequence[Language]) -> 'Languages':
        if values:
            return super().__new__(cls, sorted(values))
        return super().__new__(cls, (Language('*'),))

    def as_header(self) -> str:
        return ','.join((lang.as_header() for lang in self))

    def __str__(self) -> str:
        return self.as_header()

    @classmethod
    def from_string(cls, header: str) -> 'Languages':
        langs = [
            Language.from_string(value.strip())
            for value in header.split(',') if value.strip()
        ]
        if not langs:
            raise ParsingException("At least one language is expected.")
        return cls(langs)

    @classmethod
    def caster(cls, value: "str | Languages") -> str:
        if isinstance(value, Languages):
            return value.as_header()
        return cls.from_string(value).as_header()

    def _range_for(
            self, candidate: str | Language) -> tuple[Language | None, int]:
        if isinstance(candidate, str):
            try:
                candidate = Language(candidate)
            except ValueError as exc:
                # An error of the developer, not of the client.
                raise ValueError(f"Invalid language: {candidate!r}.") from exc
        best: Language | None = None
        best_level = 0
        for accepted in self:
            level = accepted.match_level(candidate)
            if level == 2 and not accepted.quality:
                # Excluding 'en-GB' does not exclude 'en'.
                continue
            if level > best_level:
                best, best_level = accepted, level
        return best, best_level

    def quality_of(self, candidate: str | Language) -> float:
        """Quality of a candidate, 0 meaning "not acceptable".

        The most precise range takes precedence.
        """
        accepted, _ = self._range_for(candidate)
        return accepted.quality if accepted is not None else 0.0

    def _select(
            self,
            ranges: Sequence[tuple[LanguageT, Language | None, int]]
    ) -> tuple[LanguageT, Language] | tuple[None, None]:
        """Preferred candidate, along with the range that accepted it."""
        for accepted in self:
            if not accepted.quality:
                break  # sorted by quality: only exclusions remain.
            matches = [
                (level, candidate) for candidate, lang, level in ranges
                if lang is accepted
            ]
            if matches:
                return max(matches, key=lambda match: match[0])[1], accepted
        return None, None

    def negotiate(
            self,
            supported: Sequence[LanguageT],
            *,
            strict: bool = True
    ) -> LanguageT | None:
        """Return the preferred candidate or None if none is acceptable.

        For a same range, the most precise match wins. The order of
        `supported` settles the ties.

        If `strict` is False, another region of an accepted language can be
        returned ('fr-FR' for 'fr-CA'). It never takes precedence over a
        language that was explicitly accepted, nor over a wildcard of
        higher quality, and never returns an excluded language.
        """
        ranges = [(c, *self._range_for(c)) for c in supported]
        choice, accepted = self._select(ranges)
        if strict or (accepted is not None and accepted.language is not None):
            return choice

        # Nothing matched, or only a wildcard did.
        threshold = accepted.quality if accepted is not None else 0.0
        for lang in self:
            if not lang.quality or lang.quality < threshold:
                break
            for candidate, governing, _ in ranges:
                if governing is not None and (
                        governing.language is not None or
                        not governing.quality
                ):
                    # The client already gave its opinion on this one.
                    continue
                if isinstance(candidate, str):
                    variant = Language(candidate)
                else:
                    variant = candidate
                if variant.is_variant_of(lang):
                    return candidate
        return choice
