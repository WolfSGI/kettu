from http import HTTPStatus
from kettu.types import HTTPCode, HeadersT


class ParsingException(ValueError):
    """A value is malformed. This is usually a 400 response."""


class ContentTooLarge(ParsingException):
    """A limit was exceeded. A framework can answer 413 instead of 400."""


class RangeNotSatisfiable(Exception):
    """None of the requested ranges overlaps the content.

    This is not a parsing error: the ranges are valid, but not for this
    content. It is not a ValueError either, not to be handled as such.

    The size is meant for the `Content-Range: bytes */size` header of the
    416 response.
    """
    def __init__(self, size: int):
        super().__init__(f"No satisfiable range for a size of {size}.")
        self.size = size


class HTTPError(Exception):
    """Error meant to become a response.

    Some statuses need headers: Allow for a 405, WWW-Authenticate for a 401,
    Content-Range for a 416...
    """
    def __init__(
            self,
            status: HTTPCode,
            body: str | bytes | None = None,
            headers: HeadersT | None = None
    ):
        self.status = HTTPStatus(status)
        body = self.status.description if body is None else body
        if isinstance(body, str):
            body = body.encode("utf-8")
        elif not isinstance(body, bytes):
            raise ValueError("Body must be string or bytes.")
        self.body: bytes = body
        self.headers: HeadersT | None = headers
