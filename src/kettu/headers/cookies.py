from collections.abc import Iterator
from typing import Any
from biscuits import Cookie, parse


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
            yield str(cookie)
