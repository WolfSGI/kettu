import re
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any
from biscuits import Cookie as BaseCookie
from kettu.headers.utils import (
    dequote, is_http_token, prevent_injection, text_guard)


# RFC 6265 § 4.1.1 : a semicolon would start another attribute.
check_attribute = text_guard(re.compile(r"[^ -:<-~]"))

# In a value: '%3B', used by the scripts, and '\073' or '\"', used by python.
_escaped = re.compile(r'%([0-9A-Fa-f]{2})|\\([0-3][0-7]{2})|\\(["\\])')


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


def unescape_character(matched: re.Match[str]) -> str:
    in_hexadecimal, in_octal, character = matched.groups()
    if in_hexadecimal:
        return chr(int(in_hexadecimal, 16))
    if in_octal:
        return chr(int(in_octal, 8))
    return character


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

    expires = cookie.expires
    if expires is not None and expires.tzinfo is not None:
        # biscuits writes the hour as it is, always followed by GMT.
        expires = expires.astimezone(timezone.utc)

    # '%41' would be read as 'A'. And biscuits writes each character as a
    # single byte.
    value = text_to_wire(cookie.value.replace("%", "%25"))
    header: str = BaseCookie.__str__(BaseCookie(
        cookie.name,
        value,
        path=cookie.path,
        domain=cookie.domain,
        secure=cookie.secure,
        httponly=cookie.httponly,
        max_age=cookie.max_age or 0,
        expires=expires,
        samesite=cookie.samesite,
    ))
    # biscuits leaves out a null max_age. Only our own class tells it from a
    # missing one.
    is_removed = isinstance(cookie, Cookie) and cookie.max_age == 0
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
    """The cookies of a response, by name."""

    def set(self, name: str, *args: Any, **kwargs: Any) -> None:
        self[name] = Cookie(name, *args, **kwargs)

    @staticmethod
    def from_string(value: str) -> dict[str, str]:
        """Parse a Cookie header, which only holds names and values.

        biscuits is not used here: it silently stops after 4096 characters,
        and a comma or a quote in a value makes it lose what follows.
        """
        cookies = {}
        # RFC 6265 § 5.4 : a semicolon always separates two cookies, even
        # between quotes.
        for pair in value.split(";"):
            name, has_value, content = pair.partition("=")
            if not has_value:
                continue
            content = dequote(content.strip(" \t"))
            if "%" in content or "\\" in content:
                content = _escaped.sub(unescape_character, content)
            cookies[name.strip(" \t")] = wire_to_text(content)
        return cookies

    def as_headers(self) -> Iterator[str]:
        """Yield one Set-Cookie value per cookie.

        Set-Cookie can't be folded into a single header (RFC 6265 § 3).
        """
        for cookie in self.values():
            yield serialize_cookie(cookie)
