from typing import Mapping, Any, Sequence
from frozendict import frozendict
from kettu.exceptions import ParsingException
from kettu.headers.constants import WEIGHT, Specificity
from kettu.types import MIMEType
from kettu.headers.utils import (
    parse_header, quote_parameter, split_header)


class ContentType:
    __slots__ = ("mimetype", "options")

    mimetype: MIMEType
    options: Mapping[str, str]

    def __init__(
            self,
            mimetype: MIMEType,
            options: Mapping[str, str],
    ):
        self.mimetype = mimetype
        self.options = options

    @classmethod
    def from_string(cls, value: str):
        mimetype, params = parse_header(value)
        return cls(
            mimetype=mimetype,
            options=frozendict(params)
        )

    def as_header(self) -> str:
        return self.mimetype + "".join(
            f";{k}={quote_parameter(v)}"
            for k, v in sorted(self.options.items())
        )

    @classmethod
    def caster(cls, value: "str | ContentType"):
        if isinstance(value, ContentType):
            return value.as_header()
        return cls.from_string(value).as_header()

    def __bool__(self):
        return bool(self.mimetype)

    def __str__(self):
        return self.as_header()

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, ContentType):
            return (
                self.mimetype == other.mimetype and
                self.options == other.options
            )
        if isinstance(other, str):
            return self.mimetype == other
        return False


class MediaType(ContentType):
    __slots__ = (
        "specificity", "maintype", "subtype", "quality")

    maintype: str
    subtype: str
    specificity: Specificity

    def __init__(
            self,
            maintype: str,
            subtype: str,
            options: Mapping[str, str],
            quality: float = 1.0,
    ):
        mimetype = maintype + '/' + subtype
        self.quality = quality
        self.maintype = maintype
        self.subtype = subtype

        if maintype == "*" and subtype == "*":
            self.specificity = Specificity.NONSPECIFIC
        elif subtype == "*":
            self.specificity = Specificity.PARTIALLY_SPECIFIC
        else:
            self.specificity = Specificity.SPECIFIC
        super().__init__(mimetype, options)

    @classmethod
    def from_string(cls, value: str):
        mimetype, params = parse_header(value)
        if mimetype == "*":
            maintype = "*"
            subtype = "*"
        elif "/" in mimetype:
            maintype, _, subtype = mimetype.partition("/")
            if not subtype:
                subtype = "*"
            elif maintype == '*' and subtype != '*':
                raise ParsingException("Media type is malformed.")
        else:
            maintype = mimetype
            subtype = "*"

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
            options=frozendict(params),
            quality=quality
        )

    def as_header(self) -> str:
        header = super().as_header()
        if self.quality != 1:
            # Up to 3 decimals, without the trailing zeros.
            header += f";q={round(self.quality, 3):g}"
        return header

    @classmethod
    def caster(cls, value: "str | MediaType"):
        if isinstance(value, MediaType):
            return value.as_header()
        return cls.from_string(value).as_header()

    def __lt__(self, other: Any) -> bool:
        if isinstance(other, MediaType):
            if self.quality == other.quality:
                return self.specificity > other.specificity
            return self.quality > other.quality
        raise TypeError()

    def match(self, other: str | ContentType) -> bool:
        if isinstance(other, ContentType):
            other = other.mimetype
        if self.specificity == Specificity.NONSPECIFIC:
            return True
        if self.specificity == Specificity.PARTIALLY_SPECIFIC:
            return other.partition('/')[0] == self.maintype
        return self.mimetype == other


class Accept(tuple[MediaType, ...]):

    def __new__(cls, values: Sequence[MediaType]):
        if values:
            return super().__new__(cls, sorted(values))
        return super().__new__(cls, (MediaType('*', '*', {}),))

    def as_header(self):
        return ','.join((media.as_header() for media in self))

    @classmethod
    def from_string(cls, header: str):
        medias = [
            MediaType.from_string(value) for value in split_header(header)
        ]
        if not medias:
            raise ParsingException("At least one media type is expected.")
        return cls(medias)

    @classmethod
    def caster(cls, value: "str | Accept"):
        if isinstance(value, Accept):
            return value.as_header()
        return cls.from_string(value).as_header()

    def _range_for(self, candidate: str | MediaType) -> MediaType | None:
        return max(
            (media for media in self if media.match(candidate)),
            key=lambda media: media.specificity,
            default=None
        )

    def quality_of(self, candidate: str | MediaType) -> float:
        """Quality of a candidate, 0 meaning "not acceptable".

        RFC 9110 § 12.5.1 : the most specific range takes precedence.
        """
        accepted = self._range_for(candidate)
        return accepted.quality if accepted is not None else 0.0

    def negotiate(self, supported: Sequence[str | MediaType]):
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
