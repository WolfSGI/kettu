import typing as t
from encodings import normalize_encoding
from encodings.aliases import aliases
from functools import lru_cache
from io import BytesIO
from multifruits import Parser, extract_filename, parse_content_disposition
from kettu.exceptions import ParsingException
from kettu.headers.content_type import ContentType


# The charset is chosen by the client: some of the codecs known to python
# are slow enough to block a server ('punycode' takes a quadratic time).
SUPPORTED_CHARSETS = frozenset((
    "ascii",
    "cp1252",
    "iso8859-1",
    "utf-16",
    "utf-16-be",
    "utf-16-le",
    "utf-8",
))


@lru_cache(maxsize=128)
def charset_key(charset: str) -> str:
    """Resolve the aliases ('latin1', 'UTF8'...) of a charset.

    `codecs.lookup` would keep every unknown name sent by the clients in
    memory: its cache is unbounded in python 3.11 and 3.12. This one must
    stay bounded for the same reason.
    """
    name = normalize_encoding(charset).lower()
    return aliases.get(name, name)


class Multipart:
    """Responsible for the parsing of multipart encoded body.

    `close` must be called once all the data has been fed: this is the only
    way to detect a truncated body.

    `charsets` are the charsets a text part can declare, under any of their
    aliases. A part that does not declare any is always decoded as UTF-8.
    """

    __slots__ = (
        "form",
        "_charsets",
        "_parser",
        "_complete",
        "_current",
        "_current_headers",
        "_current_params",
        "_current_charset",
    )

    # A buffer for a text, a file with additional attributes otherwise.
    _current: t.Any
    _current_headers: dict[bytes, bytes]
    _current_params: dict[bytes, bytes]
    _current_charset: str | None

    def __init__(
            self,
            content_type: str,
            *,
            charsets: t.Iterable[str] = SUPPORTED_CHARSETS
    ) -> None:
        self._charsets = frozenset(map(charset_key, charsets))
        try:
            self._parser = Parser(self, content_type.encode())
        except ValueError as exc:
            raise ParsingException("Boundary is missing.") from exc
        self._complete = False
        self.form: list[tuple[str, t.Any]] = []

    def feed_data(self, data: bytes) -> None:
        try:
            self._parser.feed_data(data)
        except ParsingException:
            raise
        except ValueError as exc:
            raise ParsingException("Multipart body is malformed.") from exc

    def close(self) -> None:
        """Check that the final boundary was reached."""
        if not self._complete:
            raise ParsingException("Multipart body is truncated.")

    def on_part_begin(self) -> None:
        self._current_headers = {}

    def on_header(self, field: bytes, value: bytes) -> None:
        # Header names are case-insensitive.
        self._current_headers[field.lower()] = value

    def on_headers_complete(self) -> None:
        disposition_type, params = parse_content_disposition(
            self._current_headers.get(b"content-disposition", b"")
        )
        if not disposition_type:
            raise ParsingException("Content-Disposition is missing.")

        self._current_params = params
        # RFC 7578 § 4.4 : text/plain is the default.
        content_type = (
            self._current_headers.get(b"content-type") or b"text/plain")
        parsed = ContentType.from_string(content_type.decode("latin-1"))

        # A part is a file if it has a filename, even an empty one.
        # Without filename, anything but text is handled as a file too:
        # there is no way to represent it as a string.
        if (
                b"filename" in params or b"filename*" in params or
                not parsed.mimetype.startswith("text/")
        ):
            self._current_charset = None
            self._current = BytesIO()
            self._current.filename = extract_filename(params)
            self._current.size = 0
            self._current.content_type = content_type
            self._current.params = params
        else:
            charset = "utf-8"
            if declared := parsed.options.get("charset"):
                charset = charset_key(declared)
                if charset not in self._charsets:
                    raise ParsingException("Charset is not supported.")
            self._current_charset = charset
            self._current = bytearray()

    def on_data(self, data: bytes) -> None:
        if self._current_charset is None:
            self._current.write(data)
            self._current.size += len(data)
        else:
            # Decoding is done once the part is complete: a chunk can end
            # in the middle of a multibyte character.
            self._current += data

    def on_part_complete(self) -> None:
        name = self._current_params.get(b"name", b"").decode()
        if self._current_charset is None:
            self._current.seek(0)
            if not self._current.filename:
                if not self._current.size:
                    # This is an empty file with no name
                    # We do *not* save it.
                    self._current = None
                    return
                # at this point, we've got content but no name.
                # generate one.
                self._current.filename = str(id(self._current))
            self.form.append((name, self._current))
        else:
            self.form.append(
                (name, self._current.decode(self._current_charset)))
        self._current = None

    def on_body_complete(self) -> None:
        self._complete = True
