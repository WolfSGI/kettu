import re
from collections.abc import Mapping, MutableMapping
from kettu.constants import SINGLE_VALUE_HEADERS
from kettu.headers import Cookies, ContentType, ETag, Links
from kettu.headers.utils import cast_http_datetime
from kettu.types import HeadersT


class Unset:
    """Missing value, evaluated as False."""

    def __bool__(self):
        return False

    def __repr__(self):
        return "UNSET"


UNSET = Unset()


_forbidden = re.compile(r"[\r\n\0]")


def check_header(name: str, value: str) -> tuple[str, str]:
    """A newline in a name or a value would allow a header injection."""
    if _forbidden.search(name) or _forbidden.search(value):
        raise ValueError(f"Forbidden character in header {name!r}.")
    return name, value


def header_property(
        name: str,
        *,
        caster=None,
        documentation="",
):

    name = name.title()

    def getter(self):
        try:
            return self[name]
        except KeyError:
            return UNSET

    def setter(self, value):
        if value is None:
            self.pop(name, None)
            return
        if caster is not None:
            value = caster(value)
        self[name] = value

    def remover(self):
        del self[name]

    return property(getter, setter, remover, documentation)


class ResponseHeaders(MutableMapping[str, str]):
    __slots__ = ("_cookies", "_links", "_headers")

    _cookies: Cookies | None
    _links: Links | None
    _headers: MutableMapping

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

    location = header_property(
        'Location',
    )

    def __new__(
            cls,
            data: HeadersT | None = None
    ):
        if data is not None and isinstance(data, cls):
            return data
        inst = super().__new__(cls)
        inst._cookies = None
        inst._links = None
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

    @property
    def links(self) -> Links:
        if self._links is None:
            self._links = Links()
        return self._links

    def __repr__(self):
        return f"<{self.__class__.__name__}: [{len(self)}]>"

    def __getitem__(self, name: str):
        name = name.title()
        if name == "Set-Cookie":
            # There is one header per cookie.
            raise KeyError("Set-Cookie: use the 'cookies' attribute.")
        if name == "Link" and self._links:
            return self._links.as_header()
        return self._headers[name]

    def __len__(self):
        length = len(self._headers)
        if self._cookies:
            length += 1
        if self._links:
            length += 1
        return length

    def __contains__(self, name: str):
        name = name.title()
        if name == "Link":
            return bool(self._links)
        if name == "Set-Cookie":
            return bool(self._cookies)
        return name in self._headers

    def __bool__(self):
        return (
            bool(self._headers) or
            bool(self._cookies) or
            bool(self._links)
        )

    def __setitem__(self, name: str, value: str):
        name = name.title()
        if name == 'Set-Cookie':
            raise KeyError("Set-Cookie: use the 'cookies' attribute.")
        if name == 'Link':
            raise KeyError("Link: use the 'links' attribute.")
        check_header(name, value)
        self._headers[name] = value

    def __delitem__(self, name: str):
        name = name.title()
        if name == "Set-Cookie":
            self._cookies = None
        elif name == "Link":
            self._links = None
        else:
            del self._headers[name]

    def clear(self):
        self._headers.clear()
        self._cookies = None
        self._links = None

    def update(self, other: HeadersT = (), /, **kwargs: str):
        """The cookies are merged by name, the links are replaced."""
        if isinstance(other, ResponseHeaders):
            self._headers.update(other._headers)
            if other._cookies:
                self.cookies.update(other._cookies)
            if other._links:
                self._links = Links(other._links)
            other = ()
        super().update(other, **kwargs)

    def copy(self) -> 'ResponseHeaders':
        """The copy can be modified without altering the original."""
        inst = self.__class__()
        inst.update(self)
        return inst

    __copy__ = copy

    def add(self, name: str, value: str, merge: bool = True):
        """Merge the value with the existing one, if the header allows it."""
        if merge and name in self and (
                name.title() not in SINGLE_VALUE_HEADERS):
            self[name] += ", " + value
        else:
            self[name] = value

    def __iter__(self):
        yield from self._headers.keys()
        if self._cookies:
            yield "Set-Cookie"
        if self._links:
            yield "Link"

    def items(self):
        yield from self._headers.items()
        if self._cookies:
            # Set-Cookie can't be folded: one pair per cookie.
            for value in self._cookies.as_headers():
                yield check_header("Set-Cookie", value)
        if self._links:
            yield check_header("Link", self._links.as_header())

    def values(self):
        for _, value in self.items():
            yield value

    def __eq__(self, other):
        # items() can yield several Set-Cookie pairs: the inherited
        # comparison casts it to a dict and would only keep the last one.
        if not isinstance(other, Mapping):
            return NotImplemented
        items = list(self.items())
        others = list(other.items())
        return len(items) == len(others) and all(
            item in others for item in items
        )
