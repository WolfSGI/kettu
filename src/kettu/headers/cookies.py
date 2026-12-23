from collections.abc import Iterator
from typing import Any
from biscuits import Cookie as BaseCookie, parse
from kettu.headers.utils import prevent_injection


class Cookie(BaseCookie):
    """A cookie of a response."""

    header_name = "Set-Cookie"

    def as_header(self) -> str:
        return prevent_injection(str(self))


class Cookies(dict[str, Cookie]):
    """A Cookies management class, built on top of biscuits."""

    def set(self, name: str, *args: Any, **kwargs: Any) -> None:
        self[name] = Cookie(name, *args, **kwargs)

    @staticmethod
    def from_string(value: str) -> dict[str, str]:
        """Parse a Cookie header, which only holds names and values."""
        return parse(value)

    def as_headers(self) -> Iterator[str]:
        """Yield one Set-Cookie value per cookie.

        Set-Cookie can't be folded into a single header (RFC 6265 § 3).
        """
        for cookie in self.values():
            # The attributes are not checked when they are set.
            yield prevent_injection(str(cookie))
