import re
from urllib.parse import quote, unquote_to_bytes
from collections.abc import Iterable, Iterator, Sequence
from typing import Any
from kettu.exceptions import ParsingException
from kettu.headers.utils import (
    quote_parameter, quote_string, quote_uri, unescape)


_safe_uri_chars = ":/?#[]@!$&'()*+,;="

_link = re.compile(
    r'\s*<([^<>]*)>\s*((?:;(?:[^",;]|"(?:[^"\\]|\\.)*")*)*)')
_link_param = re.compile(
    r';\s*([^\s=;,"]+)\s*(?:=\s*(?:"((?:[^"\\]|\\.)*)"|([^\s;,"]*)))?')


def split_links(value: str) -> Iterator[tuple[str, str]]:
    """Split a header into targets and raw parameters.

    The commas can be part of a target or of a quoted string.
    """
    position = 0
    while position < len(value):
        if value[position] in ', \t':
            position += 1
            continue
        matched = _link.match(value, position)
        if matched is None:
            raise ParsingException("Link is malformed.")
        position = matched.end()
        if position < len(value) and value[position] != ',':
            raise ParsingException("Link is malformed.")
        yield matched[1], matched[2]


def parse_link_params(value: str) -> Iterator[tuple[str, str | None]]:
    """Parameters without a value, like 'crossorigin', give None."""
    for matched in _link_param.finditer(value):
        name, quoted, token = matched.groups()
        yield name.lower(), token if quoted is None else unescape(quoted)


def parse_extended_value(value: str) -> tuple[str, str]:
    """Parse the charset'language'value form of RFC 8187.

    The only charset is UTF-8. The result is a tuple of the language and the
    decoded value.
    """
    try:
        charset, language, encoded = value.split("'", 2)
        decoded = unquote_to_bytes(encoded).decode("utf-8")
    except ValueError as exc:
        raise ParsingException("Extended value is malformed.") from exc
    if charset.lower() != "utf-8":
        raise ParsingException("Extended value is not in UTF-8.")
    return language, decoded


class Link:

    header_name = "Link"

    __slots__ = (
        "target",
        "rel",
        "title",
        "title_star",
        "anchor",
        "hreflang",
        "type_hint",
        "crossorigin",
        "extensions",
    )

    def __init__(
            self,
            target: str,
            rel: str,
            title: str | None = None,
            title_star: tuple[str, str] | None = None,
            anchor: str | None = None,
            hreflang: str | Sequence[str] | None = None,
            type_hint: str | None = None,
            crossorigin: str | None = None,
            **extensions: str | None
    ):
        if hreflang is not None and not isinstance(hreflang, str):
            hreflang = tuple(hreflang)
        self.target = target
        self.rel = rel
        self.title = title
        self.title_star = title_star
        self.anchor = anchor
        self.hreflang = hreflang
        self.type_hint = type_hint
        self.crossorigin = crossorigin
        self.extensions = extensions or None

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Link):
            return NotImplemented
        return all(
            getattr(self, name) == getattr(other, name)
            for name in self.__slots__
        )

    def __hash__(self) -> int:
        # The extensions are left out: a dict is not hashable.
        return hash((
            self.target,
            self.rel,
            self.title,
            self.title_star,
            self.anchor,
            self.hreflang,
            self.type_hint,
            self.crossorigin,
        ))

    @classmethod
    def from_params(cls, target: str, params: str) -> 'Link':
        values: dict[str, str | None] = {}
        hreflang: list[str] = []
        for name, value in parse_link_params(params):
            if name == 'hreflang':
                hreflang.append(value or '')
            else:
                # RFC 8288 § 3 : only the first occurrence counts.
                values.setdefault(name, value)

        rel = values.pop('rel', None)
        if rel is None:
            raise ParsingException("Link has no 'rel' parameter.")

        title_star = None
        extended = values.pop('title*', None)
        if extended is not None:
            title_star = parse_extended_value(extended)

        crossorigin = None
        if 'crossorigin' in values:
            crossorigin = values.pop('crossorigin') or 'anonymous'

        link = cls(
            target,
            rel,
            title=values.pop('title', None),
            title_star=title_star,
            anchor=values.pop('anchor', None),
            hreflang=hreflang[0] if len(hreflang) == 1 else hreflang or None,
            type_hint=values.pop('type', None),
            crossorigin=crossorigin,
        )
        # Not given as keywords: an extension could be named 'target'.
        link.extensions = values or None
        return link

    @classmethod
    def from_string(cls, value: str) -> 'Link':
        links = list(split_links(value))
        if len(links) != 1:
            raise ParsingException("Exactly one link is expected.")
        return cls.from_params(*links[0])

    def as_header(self) -> str:
        header = '<' + quote_uri(self.target, safe=_safe_uri_chars) + '>'
        if '//' in self.rel:
            rel = quote_uri(self.rel, safe=_safe_uri_chars + ' ')
        else:
            rel = self.rel
        header += '; rel=' + quote_parameter(rel)

        if self.title is not None:
            header += '; title=' + quote_string(self.title)

        if self.title_star is not None:
            language, title = self.title_star
            header += f"; title*=UTF-8'{language}'{quote(title, safe='')}"

        if self.type_hint is not None:
            header += '; type=' + quote_string(self.type_hint)

        if self.hreflang is not None:
            if isinstance(self.hreflang, str):
                header += '; hreflang=' + self.hreflang
            else:
                for language in self.hreflang:
                    header += '; hreflang=' + language

        if self.anchor is not None:
            header += '; anchor=' + quote_string(
                quote_uri(self.anchor, safe=_safe_uri_chars))

        if self.crossorigin is not None:
            crossorigin = self.crossorigin.lower()
            if crossorigin == 'anonymous':
                header += '; crossorigin'
            elif crossorigin == 'use-credentials':
                header += '; crossorigin="use-credentials"'
            else:
                raise ValueError(
                    f"Unknown crossorigin: {self.crossorigin!r}.")

        if self.extensions is not None:
            for name, value in self.extensions.items():
                header += '; ' + name
                if value is not None:
                    header += '=' + quote_parameter(value)

        return header

    def __str__(self) -> str:
        return self.as_header()

    def __repr__(self) -> str:
        # Not `as_header`: it can raise an error.
        return f"<{self.__class__.__name__}: {self.target}; rel={self.rel}>"


class Links(list[Link]):

    header_name = "Link"

    def as_header(self) -> str:
        return ', '.join((link.as_header() for link in self))

    def __str__(self) -> str:
        return self.as_header()

    @classmethod
    def from_string(cls, value: str) -> 'Links':
        return cls(
            Link.from_params(target, params)
            for target, params in split_links(value)
        )

    @classmethod
    def caster(cls, value: 'str | Iterable[Link]') -> str:
        if isinstance(value, str):
            value = cls.from_string(value)
        return cls(value).as_header()

    def add(self, *args: Any, **kwargs: Any) -> None:
        link = Link(*args, **kwargs)
        self.append(link)
