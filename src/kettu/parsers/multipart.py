import typing as t
from encodings import normalize_encoding
from encodings.aliases import aliases
from functools import lru_cache
from io import BytesIO
from tempfile import TemporaryFile
from multifruits import Parser, extract_filename, parse_content_disposition
from kettu.exceptions import ContentTooLarge, ParsingException
from kettu.headers.content_type import ContentType


MAX_PARTS = 1000

# In bytes, for all the texts and the headers of the form.
MAX_TEXT_SIZE = 1024 * 1024

# In bytes, for each file. A larger one becomes a temporary file.
MAX_FILE_MEMORY = 64 * 1024

# An unfinished header is kept in memory by the parser.
MAX_HEADER_SIZE = 16 * 1024


@lru_cache(maxsize=128)
def charset_key(charset: str) -> str:
    """Resolve the aliases ('latin1', 'UTF8'...) of a charset.

    `codecs.lookup` would keep every unknown name sent by the clients in
    memory: its cache is unbounded in python 3.11 and 3.12. This one must
    stay bounded for the same reason.
    """
    name = normalize_encoding(charset).lower()
    return aliases.get(name, name)


def move_to_tempfile(file: t.Any) -> t.Any:
    """Copy a file kept in memory, with its attributes."""
    tempfile: t.Any = TemporaryFile()
    tempfile.write(file.getbuffer())
    vars(tempfile).update(vars(file))
    return tempfile


class Multipart:
    """Responsible for the parsing of multipart encoded body.

    `close` must be called once all the data has been fed: this is the only
    way to detect a truncated body.

    `charsets` restricts the charsets a text part can declare, under any of
    their aliases. By default, a part can use any codec known to python. The
    client chooses it, and at least one is slow enough to block a server
    ('punycode'): a framework should give a list, such as `WEB_CHARSETS`. A
    part that does not declare any charset is always decoded as UTF-8.

    `ContentTooLarge` is raised if there are more parts than `max_parts`, or
    more text than `max_text_size`. A file larger than `max_file_memory`
    becomes a temporary file, whose size is not limited: the framework knows
    the size of the body. It should also close the files. Without
    `use_tempfiles`, `ContentTooLarge` is raised instead.
    """

    __slots__ = (
        "form",
        "_charsets",
        "_max_parts",
        "_max_text_size",
        "_max_file_memory",
        "_use_tempfiles",
        "_parts",
        "_text_size",
        "_pending",
        "_parser",
        "_complete",
        "_current",
        "_current_headers",
        "_current_params",
        "_current_charset",
        "_current_is_tempfile",
    )

    _charsets: frozenset[str] | None
    # A buffer for a text, a file with additional attributes otherwise.
    _current: t.Any
    _current_headers: dict[bytes, bytes]
    _current_params: dict[bytes, bytes]
    _current_charset: str | None
    _current_is_tempfile: bool

    def __init__(
            self,
            content_type: str,
            *,
            charsets: t.Iterable[str] | None = None,
            max_parts: int = MAX_PARTS,
            max_text_size: int = MAX_TEXT_SIZE,
            max_file_memory: int = MAX_FILE_MEMORY,
            use_tempfiles: bool = True
    ) -> None:
        self._charsets = (
            None if charsets is None
            else frozenset(map(charset_key, charsets)))
        try:
            self._parser = Parser(self, content_type.encode())
        except ValueError as exc:
            raise ParsingException("Boundary is missing.") from exc
        self._max_parts = max_parts
        self._max_text_size = max_text_size
        self._max_file_memory = max_file_memory
        self._use_tempfiles = use_tempfiles
        self._parts = 0
        self._text_size = 0
        self._pending = 0
        self._complete = False
        self.form: list[tuple[str, t.Any]] = []

    def feed_data(self, data: bytes) -> None:
        # Set to 0 by the parser, as soon as it makes some progress.
        self._pending += len(data)
        try:
            self._parser.feed_data(data)
        except ParsingException:
            raise
        except ValueError as exc:
            raise ParsingException("Multipart body is malformed.") from exc
        if self._pending > MAX_HEADER_SIZE and not self._complete:
            raise ContentTooLarge("Multipart header is too large.")

    def _count_text(self, data: bytes) -> None:
        self._text_size += len(data)
        if self._text_size > self._max_text_size:
            raise ContentTooLarge("Multipart form has too much text.")

    def close(self) -> None:
        """Check that the final boundary was reached."""
        if not self._complete:
            raise ParsingException("Multipart body is truncated.")

    def on_part_begin(self) -> None:
        self._pending = 0
        self._parts += 1
        if self._parts > self._max_parts:
            raise ContentTooLarge("Multipart form has too many parts.")
        self._current_headers = {}

    def on_header(self, field: bytes, value: bytes) -> None:
        self._pending = 0
        self._count_text(field + value)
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
            self._current_is_tempfile = False
            self._current = BytesIO()
            self._current.filename = extract_filename(params)
            self._current.size = 0
            self._current.content_type = content_type
            self._current.params = params
        else:
            charset = "utf-8"
            if declared := parsed.options.get("charset"):
                charset = charset_key(declared)
                if (
                        self._charsets is not None and
                        charset not in self._charsets
                ):
                    raise ParsingException("Charset is not supported.")
            self._current_charset = charset
            self._current = bytearray()

    def on_data(self, data: bytes) -> None:
        self._pending = 0
        if self._current_charset is None:
            self._current.write(data)
            self._current.size += len(data)
            if (
                    not self._current_is_tempfile and
                    self._current.size > self._max_file_memory
            ):
                if not self._use_tempfiles:
                    raise ContentTooLarge("Multipart file is too large.")
                self._current = move_to_tempfile(self._current)
                self._current_is_tempfile = True
        else:
            self._count_text(data)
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
            try:
                value = self._current.decode(self._current_charset)
            except LookupError as exc:
                if self._charsets is not None:
                    # A mistake in the given list, not in the request.
                    raise
                raise ParsingException("Charset is not supported.") from exc
            self.form.append((name, value))
        self._current = None

    def on_body_complete(self) -> None:
        self._complete = True
