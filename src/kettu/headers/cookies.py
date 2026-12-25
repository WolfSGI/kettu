import re
from collections.abc import Iterator
from datetime import datetime
from typing import Any
from biscuits import Cookie as BaseCookie, parse
from kettu.headers.utils import (
    is_http_token, prevent_injection, text_guard)


# RFC 6265 § 4.1.1 : a semicolon would start another attribute.
check_attribute = text_guard(re.compile(r"[^ -:<-~]"))


# A header is made of bytes, but python handles it as a string. Latin-1 is
# used to hold them (PEP 3333): each character is a byte, from 0 to 255.

def text_to_wire(value: str) -> str:
    """Hold the UTF-8 bytes of a text in a string."""
    return value.encode("utf-8").decode("latin-1")


def wire_to_text(value: str) -> str:
    """Read the UTF-8 bytes held by a string. Leave anything else as it is."""
    if value.isascii():
        return value
    try:
        return value.encode("latin-1").decode("utf-8")
    except UnicodeError:
        return value


def serialize_cookie(cookie: BaseCookie | str) -> str:
    """The value of a Set-Cookie header, in UTF-8.

    biscuits only escapes the value: the rest is checked here, since it can
    be modified at any time.
    """
    if isinstance(cookie, str):
        # Already serialized, like the cookies of `http_session`.
        return prevent_injection(cookie)

    if not is_http_token(cookie.name):
        raise ValueError(f"Invalid cookie name: {cookie.name!r}.")
    for attribute in (cookie.path, cookie.domain, cookie.samesite):
        if attribute:
            check_attribute(attribute)

    # biscuits leaves out a null max_age. Only our own class tells it from a
    # missing one.
    is_removed = isinstance(cookie, Cookie) and cookie.max_age == 0
    if not cookie.value.isascii():
        # biscuits writes each character as a single byte.
        cookie = BaseCookie(
            cookie.name,
            text_to_wire(cookie.value),
            path=cookie.path,
            domain=cookie.domain,
            secure=cookie.secure,
            httponly=cookie.httponly,
            max_age=cookie.max_age or 0,
            expires=cookie.expires,
            samesite=cookie.samesite,
        )
    header: str = BaseCookie.__str__(cookie)
    return header + "; Max-Age=0" if is_removed else header


class Cookie(BaseCookie):
    """A cookie of a response."""

    header_name = "Set-Cookie"

    def __init__(
            self,
            name: str,
            value: str,
            path: str | None = "/",
            domain: str | None = None,
            secure: bool = False,
            httponly: bool = False,
            max_age: int | None = None,
            expires: datetime | None = None,
            samesite: str | None = None,
    ):
        super().__init__(
            name, value, path, domain, secure, httponly, max_age or 0,
            expires, samesite)
        self._max_age = max_age

    @property
    def max_age(self) -> int | None:
        """In seconds. 0 removes the cookie, None is a missing value."""
        return self._max_age

    @max_age.setter
    def max_age(self, value: int | None) -> None:
        BaseCookie.max_age.__set__(self, value or 0)
        self._max_age = value

    def as_header(self) -> str:
        return serialize_cookie(self)

    def __str__(self) -> str:
        return self.as_header()


class Cookies(dict[str, BaseCookie | str]):
    """A Cookies management class, built on top of biscuits."""

    def set(self, name: str, *args: Any, **kwargs: Any) -> None:
        self[name] = Cookie(name, *args, **kwargs)

    @staticmethod
    def from_string(value: str) -> dict[str, str]:
        """Parse a Cookie header, which only holds names and values."""
        cookies = parse(value)
        # The other values are in ASCII.
        if "\\" in value or not value.isascii():
            for name, content in cookies.items():
                cookies[name] = wire_to_text(content)
        return cookies

    def as_headers(self) -> Iterator[str]:
        """Yield one Set-Cookie value per cookie.

        Set-Cookie can't be folded into a single header (RFC 6265 § 3).
        """
        for cookie in self.values():
            yield serialize_cookie(cookie)
