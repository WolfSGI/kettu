from typing import Literal, Protocol
from http import HTTPStatus
from collections.abc import Iterable, Iterator, Mapping, Sequence


HTTPMethod = Literal[
    "GET", "HEAD", "PUT", "DELETE", "PATCH", "POST", "OPTIONS"]
HTTPMethods = Sequence[HTTPMethod]


class Header(Protocol):
    """A value that knows which header it belongs to."""

    @property
    def header_name(self) -> str: ...

    def as_header(self) -> str: ...


Boundary = str | bytes
Charset = str | bytes
MIMEType = str | bytes
HTTPCode = HTTPStatus | int
StatusCode = str | bytes
BodyT = str | bytes | Iterator[bytes]
HeaderT = Header | str
HeadersT = Mapping[str, str] | Iterable[tuple[str, str]]
