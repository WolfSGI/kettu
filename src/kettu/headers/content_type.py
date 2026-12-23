from collections.abc import Mapping, Sequence
from typing import Any, TypeVar
from frozendict import frozendict
from kettu.exceptions import ParsingException
from kettu.headers.constants import WEIGHT, Specificity
from kettu.headers.utils import (
    match_media_type, parse_header, quality_suffix, quote_parameter,
    split_header)


# It can be shared, as it can not be modified. Creating one is slow where
# `frozendict` has no compiled version, like on python 3.13.
NO_OPTIONS: Mapping[str, str] = frozendict()


class ContentType:
    __slots__ = ("mimetype", "options")

    mimetype: str
    options: Mapping[str, str]
    header_name = "Content-Type"

    def __init__(
            self,
            mimetype: str,
            options: Mapping[str, str] = NO_OPTIONS,
    ):
        self.mimetype = mimetype
        self.options = options

    @classmethod
    def from_string(cls, value: str) -> "ContentType":
        mimetype, params = parse_header(value)
        matched = match_media_type(mimetype)
        if matched is None or "*" in matched.groups():
            raise ParsingException("Content type is malformed.")
        return cls(
            mimetype=mimetype,
            options=frozendict(params) if params else NO_OPTIONS
        )

    def as_header(self) -> str:
        header = self.mimetype
        for name, value in self.options.items():
            header += f";{name}={quote_parameter(value)}"
        return header

    @classmethod
    def caster(cls, value: "str | ContentType") -> str:
        if isinstance(value, ContentType):
            return value.as_header()
        return cls.from_string(value).as_header()

    def __bool__(self) -> bool:
        return bool(self.mimetype)

    def __str__(self) -> str:
        return self.as_header()

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: {self}>"

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, ContentType):
            return (
                self.mimetype == other.mimetype and
                self.options == other.options
            )
        if isinstance(other, str):
            return self.mimetype == other
        return False

    def __hash__(self) -> int:
        # The same as the string it is equal to.
        return hash(self.mimetype)


class MediaType(ContentType):
    __slots__ = (
        "specificity", "maintype", "subtype", "quality", "required")

    maintype: str
    subtype: str
    specificity: tuple[Specificity, int]
    required: Mapping[str, str]
    header_name = "Accept"

    def __init__(
            self,
            maintype: str,
            subtype: str,
            options: Mapping[str, str] = NO_OPTIONS,
            quality: float = 1.0,
    ):
        mimetype = maintype + '/' + subtype
        self.quality = quality
        self.maintype = maintype
        self.subtype = subtype

        # Clients often ask for a charset the candidates do not declare.
        self.required = {
            name: value for name, value in options.items()
            if name != "charset"
        }
        if maintype == "*" and subtype == "*":
            specificity = Specificity.NONSPECIFIC
        elif subtype == "*":
            specificity = Specificity.PARTIALLY_SPECIFIC
        else:
            specificity = Specificity.SPECIFIC
        # RFC 9110 § 12.5.1 : the parameters make a range more specific.
        self.specificity = specificity, len(self.required)
        super().__init__(mimetype, options)

    @classmethod
    def from_string(cls, value: str) -> "MediaType":
        mimetype, params = parse_header(value)
        if mimetype == "*":
            # Not valid, but java clients send it: 'text/html, *; q=.2'
            mimetype = "*/*"
        matched = match_media_type(mimetype)
        if matched is None:
            raise ParsingException("Media type is malformed.")
        maintype, subtype = matched.groups()
        if maintype == "*" and subtype != "*":
            raise ParsingException("Media type is malformed.")

        q = params.pop('q', None)
        if q is not None:
            if not WEIGHT.match(q):
                raise ParsingException("Media type quality is malformed.")
            quality = float(q)
        else:
            quality = 1.0
        return cls(
            maintype=maintype,
            subtype=subtype,
            options=frozendict(params) if params else NO_OPTIONS,
            quality=quality
        )

    def as_header(self) -> str:
        return super().as_header() + quality_suffix(self.quality)

    @classmethod
    def caster(  # type: ignore[override]
            cls, value: "str | MediaType"
    ) -> str:
        if isinstance(value, MediaType):
            return value.as_header()
        return cls.from_string(value).as_header()

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, MediaType) and self.quality != other.quality:
            return False
        return super().__eq__(other)

    # Defining __eq__ removes the inherited method.
    __hash__ = ContentType.__hash__

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, MediaType):
            if self.quality == other.quality:
                return self.specificity > other.specificity
            return self.quality > other.quality
        raise TypeError()

    def match(self, other: str | ContentType) -> bool:
        if not isinstance(other, ContentType):
            other = ContentType.from_string(other)
        if not self.required.items() <= other.options.items():
            return False
        if self.maintype == "*":
            return True
        if self.subtype == "*":
            return other.mimetype.partition('/')[0] == self.maintype
        return self.mimetype == other.mimetype


CandidateT = TypeVar("CandidateT", bound=str | ContentType)


class Accept(tuple[MediaType, ...]):

    header_name = "Accept"

    def __new__(cls, values: Sequence[MediaType]) -> "Accept":
        if values:
            return super().__new__(cls, sorted(values))
        return super().__new__(cls, (MediaType('*', '*'),))

    def as_header(self) -> str:
        return ','.join((media.as_header() for media in self))

    def __str__(self) -> str:
        return self.as_header()

    @classmethod
    def from_string(cls, header: str) -> "Accept":
        medias = [
            MediaType.from_string(value) for value in split_header(header)
        ]
        if not medias:
            raise ParsingException("At least one media type is expected.")
        return cls(medias)

    @classmethod
    def caster(cls, value: "str | Accept") -> str:
        if isinstance(value, Accept):
            return value.as_header()
        return cls.from_string(value).as_header()

    def _range_for(self, candidate: str | ContentType) -> MediaType | None:
        # Parsed only once, whatever the number of ranges is.
        if not isinstance(candidate, ContentType):
            try:
                candidate = ContentType.from_string(candidate)
            except ParsingException as exc:
                # An error of the developer, not of the client.
                raise ValueError(
                    f"Invalid content type: {candidate!r}.") from exc
        return max(
            (media for media in self if media.match(candidate)),
            key=lambda media: media.specificity,
            default=None
        )

    def quality_of(self, candidate: str | ContentType) -> float:
        """Quality of a candidate, 0 meaning "not acceptable".

        RFC 9110 § 12.5.1 : the most specific range takes precedence.
        """
        accepted = self._range_for(candidate)
        return accepted.quality if accepted is not None else 0.0

    def negotiate(self, supported: Sequence[CandidateT]) -> CandidateT | None:
        """Return the preferred candidate or None if none is acceptable.

        The order of `supported` settles the ties.
        """
        ranges = [(c, self._range_for(c)) for c in supported]
        for accepted in self:
            if not accepted.quality:
                break  # sorted by quality: only exclusions remain.
            for candidate, media in ranges:
                if media is accepted:
                    return candidate
        return None
