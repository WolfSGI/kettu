from abc import ABCMeta
from collections.abc import Callable, Iterator, Mapping, MutableMapping
from functools import lru_cache
from typing import Any, overload
from kettu.headers import (
    ContentDisposition, ContentType, Cookie, Cookies, ETag, Links,
    encode_uri)
from kettu.headers.casters import (
    cast_http_datetime, cast_integer, cast_quoted_list, cast_retry_after)
from kettu.headers.utils import check_header_name, prevent_injection
from kettu.types import HeaderT, HeadersT


class Unset:
    """Missing value, evaluated as False."""

    def __bool__(self) -> bool:
        return False

    def __repr__(self) -> str:
        return "UNSET"


UNSET = Unset()


class header_property:
    """A header of a response, read as a string.

    `multiple` tells if the header is a list: `ResponseHeaders.add` merges the
    values, or replaces the existing one.
    """

    def __init__(
            self,
            name: str,
            *,
            multiple: bool,
            caster: Callable[[Any], str] | None = None,
            documentation: str = "",
    ):
        # The names are case-insensitive. HTTP/2 and ASGI need the lower case.
        self.name = check_header_name(name.lower())
        self.label = name
        self.multiple = multiple
        self.caster = caster
        self.__doc__ = documentation

    @overload
    def __get__(self, instance: None, owner: type) -> "header_property": ...

    @overload
    def __get__(self, instance: Any, owner: type) -> str | Unset: ...

    def __get__(self, instance: Any, owner: type) -> Any:
        if instance is None:
            return self
        try:
            return instance[self.name]
        except KeyError:
            return UNSET

    def write(self, instance: "ResponseHeaders", value: str) -> None:
        """Every value is written here."""
        if self.name == "set-cookie":
            raise KeyError("Set-Cookie: use the 'cookies' attribute.")
        instance._headers[self.name] = prevent_injection(value)

    def __set__(self, instance: Any, value: Any) -> None:
        if value is None:
            instance.pop(self.name, None)
            return
        if self.caster is not None:
            try:
                value = self.caster(value)
            except ValueError as exc:
                # An error of the developer, not of the client.
                raise ValueError(f"Invalid {self.label}: {value!r}.") from exc
        self.write(instance, value)

    def __delete__(self, instance: Any) -> None:
        del instance[self.name]

    def add(self, instance: "ResponseHeaders", value: str) -> None:
        """Merge the value with the existing one, or replace it."""
        existing = instance._headers.get(self.name)
        if self.multiple and existing:
            value = existing + ", " + value
        self.write(instance, value)


class HeadersMeta(ABCMeta):
    """Index the headers declared by a class and its parents.

    This is done once, when the class is created.
    """

    _properties: dict[str, header_property]

    def __init__(
            cls,
            name: str,
            bases: tuple[type, ...],
            namespace: dict[str, Any],
            **kwargs: Any
    ):
        super().__init__(name, bases, namespace, **kwargs)
        # From the parents to the class, which has the last word.
        cls._properties = {
            declared.name: declared
            for parent in reversed(cls.__mro__)
            for declared in vars(parent).values()
            if isinstance(declared, header_property)
        }

    @lru_cache(maxsize=256)
    def get_property(cls, name: str) -> header_property:
        """RFC 9110 § 5.3 : the values of an unknown header are merged."""
        return cls._properties.get(name.lower()) or header_property(
            name, multiple=True)


class ResponseHeaders(MutableMapping[str, str], metaclass=HeadersMeta):
    __slots__ = ("_cookies", "_headers")

    _cookies: Cookies | None
    _headers: dict[str, str]

    accept_ranges = header_property('Accept-Ranges', multiple=True)
    access_control_allow_credentials = header_property(
        'Access-Control-Allow-Credentials', multiple=False)
    access_control_allow_headers = header_property(
        'Access-Control-Allow-Headers', multiple=True)
    access_control_allow_methods = header_property(
        'Access-Control-Allow-Methods', multiple=True)
    access_control_allow_origin = header_property(
        'Access-Control-Allow-Origin', multiple=False)
    access_control_expose_headers = header_property(
        'Access-Control-Expose-Headers', multiple=True)
    access_control_max_age = header_property(
        'Access-Control-Max-Age', multiple=False, caster=cast_integer)
    age = header_property('Age', multiple=False, caster=cast_integer)
    allow = header_property('Allow', multiple=True)
    cache_control = header_property('Cache-Control', multiple=True)
    clear_site_data = header_property(
        'Clear-Site-Data', multiple=True, caster=cast_quoted_list)
    content_disposition = header_property(
        'Content-Disposition', multiple=False,
        caster=ContentDisposition.caster)
    content_encoding = header_property('Content-Encoding', multiple=True)
    content_language = header_property('Content-Language', multiple=True)
    content_length = header_property(
        'Content-Length', multiple=False, caster=cast_integer)
    content_location = header_property(
        'Content-Location', multiple=False, caster=encode_uri)
    content_range = header_property('Content-Range', multiple=False)
    content_security_policy = header_property(
        'Content-Security-Policy', multiple=True)
    content_security_policy_report_only = header_property(
        'Content-Security-Policy-Report-Only', multiple=True)
    content_type = header_property(
        'Content-Type', multiple=False, caster=ContentType.caster)
    cross_origin_embedder_policy = header_property(
        'Cross-Origin-Embedder-Policy', multiple=False)
    cross_origin_opener_policy = header_property(
        'Cross-Origin-Opener-Policy', multiple=False)
    cross_origin_resource_policy = header_property(
        'Cross-Origin-Resource-Policy', multiple=False)
    date = header_property('Date', multiple=False, caster=cast_http_datetime)
    etag = header_property('ETag', multiple=False, caster=ETag.caster)
    expires = header_property(
        'Expires', multiple=False, caster=cast_http_datetime)
    last_modified = header_property(
        'Last-Modified', multiple=False, caster=cast_http_datetime)
    links = header_property('Link', multiple=True, caster=Links.caster)
    location = header_property('Location', multiple=False, caster=encode_uri)
    permissions_policy = header_property('Permissions-Policy', multiple=True)
    referrer_policy = header_property('Referrer-Policy', multiple=True)
    retry_after = header_property(
        'Retry-After', multiple=False, caster=cast_retry_after)
    server = header_property('Server', multiple=False)
    strict_transport_security = header_property(
        'Strict-Transport-Security', multiple=False)
    vary = header_property('Vary', multiple=True)
    www_authenticate = header_property('WWW-Authenticate', multiple=True)
    x_content_type_options = header_property(
        'X-Content-Type-Options', multiple=False)
    x_frame_options = header_property('X-Frame-Options', multiple=False)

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
        name = name.lower()
        if name == "set-cookie" and self._cookies:
            # The cookies can not be merged into a single value.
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
        name = name.lower()
        if name == "set-cookie":
            return bool(self._cookies)
        return name in self._headers

    def __bool__(self) -> bool:
        return bool(self._headers) or bool(self._cookies)

    def __setitem__(self, name: str, value: str) -> None:
        type(self).get_property(name).write(self, value)

    def __delitem__(self, name: str) -> None:
        name = name.lower()
        if name == "set-cookie" and self._cookies:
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

    def add(self, header: HeaderT, value: str | None = None) -> None:
        """Add a value to the existing ones.

        It replaces the existing one if the header can only have a single
        value. An object like a `Link` or a `Cookie` is given alone: it knows
        its own name.
        """
        if isinstance(header, Cookie):
            self.cookies[header.name] = header
            return
        if isinstance(header, str):
            name = header
        else:
            name, value = header.header_name, header.as_header()
        if value is None:
            raise TypeError(f"Header {name!r} has no value.")
        type(self).get_property(name).add(self, value)

    def __iter__(self) -> Iterator[str]:
        yield from self._headers.keys()
        if self._cookies:
            yield "set-cookie"

    def items(  # type: ignore[override]
            self
    ) -> Iterator[tuple[str, str]]:
        yield from self._headers.items()
        if self._cookies:
            # Set-Cookie can't be folded: one pair per cookie.
            for value in self._cookies.as_headers():
                yield "set-cookie", value

    def values(self) -> Iterator[str]:  # type: ignore[override]
        for _, value in self.items():
            yield value

    def __eq__(self, other: object) -> bool:
        # items() can yield several Set-Cookie pairs: the inherited
        # comparison casts it to a dict and would only keep the last one.
        if not isinstance(other, Mapping):
            return NotImplemented
        headers = dict(self)
        others = {name.lower(): value for name, value in dict(other).items()}
        # The order of the cookies does not matter.
        return (
            sorted(headers.pop("set-cookie", ())) ==
            sorted(others.pop("set-cookie", ())) and
            headers == others
        )
