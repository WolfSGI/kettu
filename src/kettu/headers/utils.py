import re
from urllib.request import parse_http_list
from urllib.parse import quote, urlsplit, urlunsplit
from collections.abc import Callable
from pathlib import PurePosixPath
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from kettu.exceptions import ParsingException


# Borrowed from Sanic
# CGI parse header is deprecated.
_token = r"([\w!#$%&'*+\-.^_`|~]+)"
_quoted = r'"((?:[^"\\]|\\.)*)"'
_param = re.compile(rf";\s*{_token}=(?:{_token}|{_quoted})", re.ASCII)
# RFC 9110 § 5.6.2 : a token is a word without spaces nor separators, such as
# the name of a header, of a cookie or of a parameter.
is_http_token = re.compile(_token, re.ASCII).fullmatch
match_media_type = re.compile(f"{_token}/{_token}", re.ASCII).fullmatch
_escaped = re.compile(r'\\(["\\])')
# An unterminated quoted string goes up to the end of the value.
_list_item = re.compile(
    r'(?:[^,"]|"(?:[^"\\]|\\.?)*(?:"|\Z))+', re.DOTALL)
_quoted_list = re.compile(r'"[^"]*"(?:[ \t]*,[ \t]*"[^"]*")*')
_newline = re.compile(r"\r\n|\r|\n")
_is_host = re.compile(r"[A-Za-z0-9._:\[\]-]+").fullmatch
_lone_percent = re.compile(r"%(?![0-9A-Fa-f]{2})")


# RFC 3986 § 3.3 to 3.5: what is allowed without being encoded, besides the
# unreserved characters that `quote` never encodes.
_safe_uri_path_chars = "/:@!$&'()*+,;="
_safe_uri_query_chars = _safe_uri_path_chars + "?"
_safe_uri_fragment_chars = _safe_uri_query_chars


def text_guard(guard: re.Pattern[str]) -> Callable[[str], str]:
    """Create a function that refuses the characters matched by a regex."""
    def guarded_text(value: str) -> str:
        if guard.search(value):
            raise ValueError(f"Forbidden character in {value!r}.")
        return value
    return guarded_text


# RFC 9110 § 5.5 : these characters are never valid in a header.
prevent_injection = text_guard(re.compile(r"[\r\n\0]"))

# RFC 9110 § 5.1 : the name of a header is a token.
check_header_name = text_guard(
    re.compile(r"[^\w!#$%&'*+\-.^`|~]", re.ASCII))


def dequote(value: str) -> str:
    """If a value has double quotes around it, remove them.
    """
    if (len(value) >= 2 and value[0] == value[-1]) and value.startswith('"'):
        return value[1:-1]
    return value


def unescape(value: str) -> str:
    """Remove the escaping from the content of a quoted string.
    """
    return _escaped.sub(r"\1", value)


def quote_string(value: str) -> str:
    """Serialize a value as a quoted string.
    """
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def quote_parameter(value: str) -> str:
    """Serialize a header parameter value, with quotes only if needed.

    This is the reverse operation of the parsing done by `parse_header`.
    """
    if is_http_token(value):
        return value
    # A raw newline would allow a header injection.
    return quote_string(_newline.sub("%0D%0A", value))


def check_quoted_list(value: str) -> str:
    """Refuse a list whose values are not all between double quotes."""
    if not _quoted_list.fullmatch(value):
        raise ValueError(f"The values must be quoted: {value!r}.")
    return value


def is_digits(value: str) -> bool:
    """`isdigit` alone accepts other digits than the ASCII ones."""
    return value.isascii() and value.isdigit()


def cast_integer(value: int | str) -> str:
    """Write a number of bytes or of seconds: it can not be negative."""
    text = str(value)
    if not is_digits(text):
        raise ValueError(f"Not made of digits: {text!r}.")
    return text


def quality_suffix(quality: float) -> str:
    """Serialize a weight. 1 is the default: it is left out."""
    if quality == 1:
        return ""
    # Up to 3 decimals, without the trailing zeros.
    return f";q={round(quality, 3):g}"


def quote_uri(value: str, safe: str) -> str:
    """Percent-encode a value, without encoding twice what already is."""
    return quote(_lone_percent.sub("%25", value), safe=safe + "%")


def encode_uri(value: str) -> str:
    """Encode what is not allowed in a URI, and keep its delimiters.

    '&' always separates two parameters: a value that contains one must be
    encoded before the URI is assembled, with `urllib.parse.urlencode`.
    """
    # `urlsplit` would silently remove the newlines.
    (scheme, netloc, path, query, fragment) = urlsplit(
        prevent_injection(value))
    if path:
        path = quote_uri(path, safe=_safe_uri_path_chars)
    if query:
        query = quote_uri(query, safe=_safe_uri_query_chars)
    if fragment:
        fragment = quote_uri(fragment, safe=_safe_uri_fragment_chars)
    return urlunsplit((scheme, netloc, path, query, fragment))


def parse_list_header(value: str) -> tuple[str, ...]:
    return tuple((dequote(header) for header in parse_http_list(value)))


def split_header(value: str) -> list[str]:
    """Split a list of values, ignoring the commas in quoted strings.

    Unlike `parse_list_header`, the quotes are kept.
    """
    # The regex is slow, and only needed to skip the quoted strings.
    items = _list_item.findall(value) if '"' in value else value.split(",")
    return [stripped for item in items if (stripped := item.strip())]


def parse_header(value: str) -> tuple[str, dict[str, str]]:
    pos = value.find(";")
    if pos == -1:
        options = {}
    else:
        options = {
            m.group(1).lower(): (
                m.group(2) or unescape(m.group(3))
            )
            .replace("%22", '"')
            .replace("%0D%0A", "\n")
            for m in _param.finditer(value[pos:])
        }
        value = value[:pos]
    return value.strip().lower(), options


def parse_http_datetime(value: str) -> datetime:
    """The result always has a timezone.
    """
    try:
        dt = parsedate_to_datetime(value)
    except (ValueError, OverflowError) as exc:
        raise ParsingException("Date is malformed.") from exc
    if dt.tzinfo is None:
        # RFC 9110 § 5.6.7 : UTC is implied by the asctime format.
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def serialize_http_datetime(dt: datetime) -> str:
    """Returns an RFC 1123 datetime string
    """
    if dt.tzinfo is None:
        # If the datetime is naive, we assume its utc.
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    # Not strftime: the names would depend on the locale.
    return format_datetime(dt, usegmt=True)


def cast_http_datetime(value: str | datetime) -> str:
    """Write a date, given as a text or as a datetime."""
    if isinstance(value, str):
        value = parse_http_datetime(value)
    return serialize_http_datetime(value)


def cast_retry_after(value: int | str | datetime) -> str:
    """Write a number of seconds, or a date (RFC 9110 § 10.2.3)."""
    if isinstance(value, datetime):
        return serialize_http_datetime(value)
    if isinstance(value, str) and not is_digits(value):
        return cast_http_datetime(value)
    return cast_integer(value)


def parse_host(value: str) -> tuple[str, int | None]:
    """The name is lowercased. An IPv6 address keeps its brackets."""
    # `urlsplit` accepts any character in a name.
    if not _is_host(value):
        raise ParsingException("Host is malformed.")
    try:
        parts = urlsplit("//" + value)
    except ValueError as exc:
        raise ParsingException("Host is malformed.") from exc
    try:
        port = parts.port
    except ValueError as exc:
        raise ParsingException("Port is malformed.") from exc
    host = parts.hostname
    if host is None:
        raise ParsingException("Host is malformed.")
    if value.startswith("["):
        host = f"[{host}]"
    return host, port


def parse_wsgi_path(path: str) -> str:
    # according to PEP 3333 the native string representing PATH_INFO
    # (and others) can only contain unicode codepoints from 0 to 255,
    # which is why we need to decode to latin-1 instead of utf-8 here.
    # We transform it back to UTF-8
    # Note that it's valid for WSGI server to omit the value if it's
    # empty.
    if path:
        try:
            decoded = path.encode("latin-1").decode("utf-8")
        except UnicodeError as exc:
            raise ParsingException("Path is not valid UTF-8.") from exc
        if decoded.startswith("//"):
            # PurePosixPath keeps two leading slashes. As a redirection, this
            # would lead to another host.
            decoded = "/" + decoded.lstrip("/")
        return str(PurePosixPath(decoded))
    return "/"
