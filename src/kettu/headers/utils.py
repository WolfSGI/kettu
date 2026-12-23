import re
from urllib.request import parse_http_list
from urllib.parse import quote, urlsplit, urlunsplit
from pathlib import PurePosixPath
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from kettu.exceptions import ParsingException


# Borrowed from Sanic
# CGI parse header is deprecated.
_token = r"([\w!#$%&'*+\-.^_`|~]+)"
_quoted = r'"((?:[^"\\]|\\.)*)"'
_param = re.compile(rf";\s*{_token}=(?:{_token}|{_quoted})", re.ASCII)
_is_token = re.compile(_token, re.ASCII).fullmatch
_escaped = re.compile(r'\\(["\\])')
# An unterminated quoted string goes up to the end of the value.
_list_item = re.compile(
    r'(?:[^,"]|"(?:[^"\\]|\\.?)*(?:"|\Z))+', re.DOTALL)
_newline = re.compile(r"\r\n|\r|\n")
_lone_percent = re.compile(r"%(?![0-9A-Fa-f]{2})")


# RFC 3986 § 3.3 to 3.5: what is allowed without being encoded, besides the
# unreserved characters that `quote` never encodes.
_safe_uri_path_chars = "/:@!$&'()*+,;="
_safe_uri_query_chars = _safe_uri_path_chars + "?"
_safe_uri_fragment_chars = _safe_uri_query_chars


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
    if _is_token(value):
        return value
    # A raw newline would allow a header injection.
    return quote_string(_newline.sub("%0D%0A", value))


def quote_uri(value: str, safe: str) -> str:
    """Percent-encode a value, without encoding twice what already is."""
    return quote(_lone_percent.sub("%25", value), safe=safe + "%")


def encode_uri(value: str) -> str:
    """Encode what is not allowed in a URI, and keep its delimiters.

    '&' always separates two parameters: a value that contains one must be
    encoded before the URI is assembled, with `urllib.parse.urlencode`.
    """
    (scheme, netloc, path, query, fragment) = urlsplit(value)
    if path:
        path = quote_uri(path, safe=_safe_uri_path_chars)
    if query:
        query = quote_uri(query, safe=_safe_uri_query_chars)
    if fragment:
        fragment = quote_uri(fragment, safe=_safe_uri_fragment_chars)
    return urlunsplit((scheme, netloc, path, query, fragment))


def parse_list_header(value: str) -> tuple[str]:
    return tuple((dequote(header) for header in parse_http_list(value)))


def split_header(value: str) -> list[str]:
    """Split a list of values, ignoring the commas in quoted strings.

    Unlike `parse_list_header`, the quotes are kept.
    """
    items = (item.strip() for item in _list_item.findall(value))
    return [item for item in items if item]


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
    if isinstance(value, str):
        value = parse_http_datetime(value)
    return serialize_http_datetime(value)


def parse_port(value: str) -> int | None:
    # RFC 3986 § 3.2.3 : the port can be empty.
    if not value:
        return None
    if not (value.isascii() and value.isdigit() and len(value) <= 5):
        raise ParsingException("Port is malformed.")
    return int(value)


def parse_host(value: str) -> tuple[str | None, int | None]:
    # RFC 3986 § 3.2.2
    # IP-literal containing an IPv6 (or later) address
    if value.startswith('['):
        # In cast of an IP-Literal, we keep the brackets.
        pos = value.rfind(']:')
        # Does it contain a port ?
        if pos != -1:
            return value[:pos + 1], parse_port(value[pos + 2:])
        return value, None

    # Basic domain or IPv4, with or without port
    name, _, port = value.partition(':')
    return name, parse_port(port)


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
