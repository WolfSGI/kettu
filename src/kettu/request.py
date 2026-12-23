from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Any, Generic, TypeVar
from kettu.exceptions import ParsingException
from kettu.headers import (
    Accept, Authorization, ContentType, Cookies, ETag, ETags, Languages,
    Ranges, parse_host, parse_http_datetime)


T = TypeVar("T")


def parse_content_length(value: str) -> int:
    if not (value.isascii() and value.isdigit() and len(value) <= 18):
        raise ParsingException("Content length is malformed.")
    return int(value)


def parse_if_range(value: str) -> ETag | datetime:
    if '"' in value:
        return ETag.from_string(value)
    return parse_http_datetime(value)


class header(Generic[T]):
    """Read-only header, parsed at the first access.

    An empty value is the same as a missing one. `ParsingException` is raised
    if the value is malformed: the framework decides what to do.
    """

    def __init__(
            self,
            name: str,
            parser: Callable[[str], T] = str,
            default: T | None = None
    ):
        self.name = name
        self.parser = parser
        self.default = default

    def parse(self, raw: str | None) -> T | None:
        if not raw:
            return self.default
        try:
            return self.parser(raw)
        except ParsingException as exc:
            raise ParsingException(f"{self.name}: {exc}") from exc
        except ValueError as exc:
            # The message could contain what the client sent.
            raise ParsingException(
                f"{self.name}: Value is malformed.") from exc

    def __get__(self, instance: Any, owner: type) -> T | None:
        if instance is None:
            return self
        if self.name not in instance._parsed:
            instance._parsed[self.name] = self.parse(
                instance.get_raw(self.name))
        return instance._parsed[self.name]

    def __set__(self, instance: Any, value: Any):
        raise AttributeError(f"{self.name} is read-only.")


def merge_headers(headers: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Merge the headers received several times. The names are lowercased."""
    merged = {}
    for name, value in headers:
        name = name.lower()
        if name in merged:
            # HTTP/2 allows the cookies to be split in several headers.
            separator = "; " if name == "cookie" else ", "
            value = merged[name] + separator + value
        merged[name] = value
    return merged


class RequestHeaders(ABC):
    """The headers of a request, whatever the transport is.

    A framework only has to implement `get_raw`.
    """

    __slots__ = ("_parsed",)

    def __init__(self):
        self._parsed = {}

    @abstractmethod
    def get_raw(self, name: str) -> str | None:
        """The value as it was received. The name is case-insensitive."""

    accept = header("Accept", Accept.from_string, default=Accept(()))
    accept_language = header(
        "Accept-Language", Languages.from_string, default=Languages(()))
    authorization = header("Authorization", Authorization.from_string)
    content_length = header("Content-Length", parse_content_length)
    content_type = header("Content-Type", ContentType.from_string)
    cookies = header("Cookie", Cookies.from_string)
    host = header("Host", parse_host)
    origin = header("Origin")
    range = header("Range", Ranges.from_string)

    # Conditional requests. RFC 9110 § 13.1.3 and § 13.1.4 : the server must
    # ignore a malformed date. This is up to the framework.
    if_match = header("If-Match", ETags.from_string)
    if_none_match = header("If-None-Match", ETags.from_string)
    if_range = header("If-Range", parse_if_range)
    if_modified_since = header("If-Modified-Since", parse_http_datetime)
    if_unmodified_since = header("If-Unmodified-Since", parse_http_datetime)

    # CORS preflight
    access_control_request_method = header("Access-Control-Request-Method")
    access_control_request_headers = header("Access-Control-Request-Headers")
