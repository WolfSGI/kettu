import re
from typing import NamedTuple
from kettu.exceptions import ParsingException
from kettu.headers.utils import text_guard


# A quoted etag can contain commas.
_etag = re.compile(r'(?:[Ww]/)?"[^"]*"|[^\s,][^,]*')

# RFC 9110 § 8.8.3 : visible characters only, but the double quote.
check_etag = text_guard(re.compile(r"[^!#-~]"))


class ETag(NamedTuple):
    value: str
    weak: bool = False

    # Not an attribute: it would be a field of the tuple.
    @property
    def header_name(self) -> str:
        return "ETag"

    def __str__(self) -> str:
        if self.weak:
            return f'W/"{self.value}"'
        return f'"{self.value}"'

    def as_header(self) -> str:
        """The clients can send any value: it is only checked here."""
        check_etag(self.value)
        return str(self)

    def __hash__(self) -> int:
        return hash(self.value)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, str):
            return self.value == other
        return tuple.__eq__(self, other)

    def __ne__(self, other: object) -> bool:
        # The method inherited from tuple ignores our __eq__.
        return not self == other

    @classmethod
    def from_string(cls, value: str) -> 'ETag':
        weak = False
        value = value.strip()
        if value.startswith(('W/', 'w/')):
            weak = True
            value = value[2:]

        # Etag value SHOULD be quoted.
        return cls(value.strip('"'), weak=weak)

    def compare(self, other: 'ETag', *, weak: bool = False) -> bool:
        """RFC 9110 § 8.8.3.2 : strong comparison by default.

        If-None-Match uses the weak one, If-Match the strong one.
        """
        if self.value != other.value:
            return False
        return weak or not (self.weak or other.weak)

    @classmethod
    def caster(cls, value: "str | ETag") -> str:
        if isinstance(value, ETag):
            return value.as_header()
        return cls.from_string(value).as_header()


ANY = ETag('*')


class ETags(frozenset[ETag]):
    # IfMatch / IfMatchNone

    def match(self, etag: ETag, *, weak: bool = False) -> bool:
        """The wildcard matches any etag."""
        return any(
            candidate == ANY or candidate.compare(etag, weak=weak)
            for candidate in self
        )

    def as_header(self) -> str:
        if ANY in self:
            return '*'
        return ','.join((str(etag) for etag in self))

    def __str__(self) -> str:
        return self.as_header()

    @classmethod
    def from_string(cls, header: str) -> 'ETags':
        etags = [ETag.from_string(value) for value in _etag.findall(header)]
        if not etags:
            raise ParsingException("At least one etag is expected.")
        return cls(etags)

    @classmethod
    def caster(cls, value: "str | ETags") -> str:
        if isinstance(value, ETags):
            return value.as_header()
        return cls.from_string(value).as_header()
