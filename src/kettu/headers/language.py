from typing import Any, Union, Sequence
from langcodes import Language as LangCode
from kettu.exceptions import ParsingException
from kettu.headers.constants import WEIGHT_PARAM, Specificity


class Language:
    __slots__ = ("language", "quality", "specificity")

    quality: float
    language: LangCode | None
    specificity: Specificity

    def __init__(
            self,
            locale: str,
            quality: float = 1.0
    ):
        self.quality = quality
        if locale != "*":
            self.language = LangCode.get(locale)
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

    def __str__(self):
        if not self.language:
            return "*"
        return self.language.to_tag()

    def as_header(self):
        return f"{str(self)};q={self.quality}"

    @classmethod
    def caster(cls, value: str):
        return cls.from_string(value).as_header()

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, Language):
            if self.quality == other.quality:
                return self.specificity > other.specificity
            return self.quality > other.quality
        raise TypeError()

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, Language):
            return self.language == other.language
        if isinstance(other, str):
            return str(self) == other
        return False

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
        mine, theirs = self.language.maximize(), other.language.maximize()
        return (
            mine.language == theirs.language and
            mine.script == theirs.script
        )

    def match_level(self, other: Union[str, 'Language']) -> int:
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

    def match(self, other: Union[str, 'Language']) -> bool:
        return self.match_level(other) > 0


class Languages(tuple[Language, ...]):

    def __new__(cls, values: Sequence[Language]):
        if values:
            return super().__new__(cls, sorted(values))
        return super().__new__(cls, (Language('*'),))

    def as_header(self):
        return ','.join((lang.as_header() for lang in self))

    @classmethod
    def from_string(cls, header: str):
        langs = [
            Language.from_string(value.strip())
            for value in header.split(',') if value.strip()
        ]
        if not langs:
            raise ParsingException("At least one language is expected.")
        return cls(langs)

    @classmethod
    def caster(cls, value: str):
        return cls.from_string(value).as_header()

    def _range_for(
            self, candidate: str | Language) -> tuple[Language | None, int]:
        if isinstance(candidate, str):
            candidate = Language(candidate)
        best, best_level = None, 0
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

    def _select(self, ranges):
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
            supported: Sequence[str | Language],
            *,
            strict: bool = True
    ):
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
