import re
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from typing import Any
from kettu.constants import SINGLE_VALUE_HEADERS
from kettu.headers import Cookies, ContentType, ETag, Links, encode_uri
from kettu.headers.utils import cast_http_datetime
from kettu.types import HeadersT


class Unset:
    """Missing value, evaluated as False."""

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "UNSET"


UNSET = Unset()


_forbidden = re.compile(r"[\r\n\0]")


def check_header(name: str, value: str) -> tuple[str, str]:
    """A newline in a name or a value would allow a header injection."""
    if _forbidden.search(name) or _forbidden.search(value):
        raise ValueError(f"Forbidden character in header {name!r}.")
    return name, value


def cast_location(value: str) -> str:
    # The newlines would be silently removed by `encode_uri`.
    check_header("Location", value)
    return encode_uri(value)


def header_property(
        name: str,
        *,
        caster: Callable[[Any], str] | None = None,
        documentation: str = "",
) -> property:

    name = name.title()

    def getter(self: "ResponseHeaders") -> str | Unset:
        try:
            return self[name]
        except KeyError:
            return UNSET

    def setter(self: "ResponseHeaders", value: Any) -> None:
        if value is None:
            self.pop(name, None)
            return
        if caster is not None:
            value = caster(value)
        self[name] = value

    def remover(self: "ResponseHeaders") -> None:
        del self[name]

    return property(getter, setter, remover, documentation)


class ResponseHeaders(MutableMapping[str, str]):
    __slots__ = ("_cookies", "_headers")

    _cookies: Cookies | None
    _headers: dict[str, str]

    last_modified = header_property(
        'Last-Modified', caster=cast_http_datetime
    )

    accept_ranges = header_property(
        'Accept-Ranges'
    )

    content_type = header_property(
        'Content-Type', caster=ContentType.caster
    )

    etag = header_property(
        'ETag', caster=ETag.caster
    )

    expires = header_property(
        'Expires', caster=cast_http_datetime
    )

    links = header_property(
        'Link', caster=Links.caster
    )

    location = header_property(
        'Location', caster=cast_location
    )

    def __new__(
            cls,
            data: HeadersT | None = None
    ) -> "ResponseHeaders":
        if data is not None and isinstance(data, cls):
            return data
        inst = super().__new__(cls)
        inst._cookies = None
        inst._headers = {}
        if data is None:
            return inst
        if isinstance(data, Mapping):
            inst.update(data)
        else:
            for key, value in data:
                inst.add(key, value)
        return inst

    @property
    def cookies(self) -> Cookies:
        if self._cookies is None:
            self._cookies = Cookies()
        return self._cookies

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}: [{len(self)}]>"

    def __getitem__(self, name: str) -> str:
        name = name.title()
        if name == "Set-Cookie" and self._cookies:
            # The only header with several values: one per cookie.
            return tuple(  # type: ignore[return-value]
                self._cookies.as_headers())
        return self._headers[name]

    def __len__(self) -> int:
        length = len(self._headers)
        if self._cookies:
            length += 1
        return length

    def __contains__(  # type: ignore[override]
            self, name: str
    ) -> bool:
        name = name.title()
        if name == "Set-Cookie":
            return bool(self._cookies)
        return name in self._headers

    def __bool__(self) -> bool:
        return bool(self._headers) or bool(self._cookies)

    def __setitem__(self, name: str, value: str) -> None:
        name = name.title()
        if name == 'Set-Cookie':
            raise KeyError("Set-Cookie: use the 'cookies' attribute.")
        check_header(name, value)
        self._headers[name] = value

    def __delitem__(self, name: str) -> None:
        name = name.title()
        if name == "Set-Cookie" and self._cookies:
            self._cookies = None
        else:
            del self._headers[name]

    def clear(self) -> None:
        self._headers.clear()
        self._cookies = None

    def update(  # type: ignore[override]
            self, other: HeadersT = (), /, **kwargs: str
    ) -> None:
        """The cookies are merged by name, the other headers are replaced."""
        if isinstance(other, ResponseHeaders):
            self._headers.update(other._headers)
            if other._cookies:
                self.cookies.update(other._cookies)
            other = ()
        super().update(other, **kwargs)

    def copy(self) -> 'ResponseHeaders':
        """The copy can be modified without altering the original."""
        inst = self.__class__()
        inst.update(self)
        return inst

    __copy__ = copy

    def add(self, name: str, value: str, merge: bool = True) -> None:
        """Merge the value with the existing one, if the header allows it."""
        if merge and name in self and (
                name.title() not in SINGLE_VALUE_HEADERS):
            self[name] += ", " + value
        else:
            self[name] = value

    def __iter__(self) -> Iterator[str]:
        yield from self._headers.keys()
        if self._cookies:
            yield "Set-Cookie"

    def items(  # type: ignore[override]
            self
    ) -> Iterator[tuple[str, str]]:
        yield from self._headers.items()
        if self._cookies:
            # Set-Cookie can't be folded: one pair per cookie.
            for value in self._cookies.as_headers():
                yield check_header("Set-Cookie", value)

    def values(self) -> Iterator[str]:  # type: ignore[override]
        for _, value in self.items():
            yield value

    def __eq__(self, other: object) -> bool:
        # items() can yield several Set-Cookie pairs: the inherited
        # comparison casts it to a dict and would only keep the last one.
        if not isinstance(other, Mapping):
            return NotImplemented
        headers, others = dict(self), dict(other)
        # The order of the cookies does not matter.
        return (
            sorted(headers.pop("Set-Cookie", ())) ==
            sorted(others.pop("Set-Cookie", ())) and
            headers == others
        )
