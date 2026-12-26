import re
from dataclasses import dataclass
from typing import ClassVar
from urllib.parse import quote
from kettu.headers.utils import is_http_token


# RFC 6266 appendix D : some browsers also decode the '%' and the backslashes.
_unsafe = re.compile(r'[^ -~]|["%\\]')


@dataclass(frozen=True, slots=True)
class ContentDisposition:
    """Tell a browser to save a content, and under which name.

    Any filename is accepted, even if it comes from a user.
    """

    header_name: ClassVar[str] = "Content-Disposition"

    disposition: str
    filename: str | None = None

    def as_header(self) -> str:
        if not is_http_token(self.disposition):
            raise ValueError(f"Invalid disposition: {self.disposition!r}.")
        if self.filename is None:
            return self.disposition
        simplified = _unsafe.sub("_", self.filename)
        header = f'{self.disposition}; filename="{simplified}"'
        if simplified != self.filename:
            # RFC 8187. It takes precedence over the simplified one.
            encoded = quote(self.filename, safe="", errors="replace")
            header += f"; filename*=UTF-8''{encoded}"
        return header

    def __str__(self) -> str:
        return self.as_header()

    @classmethod
    def caster(cls, value: "str | ContentDisposition") -> str:
        """A text is sent as it is."""
        return value if isinstance(value, str) else value.as_header()
