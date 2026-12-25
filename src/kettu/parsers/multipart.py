import typing as t
from encodings import normalize_encoding
from encodings.aliases import aliases
from functools import lru_cache
from io import BytesIO
from tempfile import TemporaryFile
from multipart import (
    MultipartError, MultipartSegment, ParserLimitReached, PushMultipartParser,
    parse_content_disposition)
from kettu.exceptions import ContentTooLarge, ParsingException
from kettu.headers.content_type import ContentType
from kettu.headers.utils import parse_header


MAX_PARTS = 1000

# In bytes, for all the texts and the headers of the form.
MAX_TEXT_SIZE = 1024 * 1024

# In bytes, for each file. A larger one becomes a temporary file.
MAX_FILE_MEMORY = 64 * 1024

# In bytes, for each header of a part.
MAX_HEADER_SIZE = 16 * 1024

# RFC 7578 § 4.8 : only three headers have a meaning, the others are ignored.
MAX_HEADERS = 8


@lru_cache(maxsize=128)
def charset_key(charset: str) -> str:
    """Resolve the aliases ('latin1', 'UTF8'...) of a charset.

    `codecs.lookup` would keep every unknown name sent by the clients in
    memory: its cache is unbounded in python 3.11 and 3.12. This one must
    stay bounded for the same reason.
    """
    name = normalize_encoding(charset).lower()
    return aliases.get(name, name)


def has_name(segment: MultipartSegment) -> bool:
    """RFC 7578 § 4.2 : the name is required, but it can be empty.

    Outside of its strict mode, the parser gives an empty name to the parts
    that have none.
    """
    disposition = dict(segment.headerlist)["Content-Disposition"]
    return parse_content_disposition(disposition)[1] is not None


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
        "_opening",
        "_start",
        "_parser",
        "_current",
        "_current_name",
        "_current_charset",
        "_current_is_tempfile",
    )

    _charsets: frozenset[str] | None
    # The first bytes of the body, until the boundary is checked.
    _start: bytes | None
    # A buffer for a text, a file with additional attributes otherwise.
    _current: t.Any
    _current_name: str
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
        # The MIME type itself is the business of the framework.
        boundary = parse_header(content_type)[1].get("boundary")
        if not boundary:
            raise ParsingException("Boundary is missing.")
        try:
            # Its strict mode refuses the line break that follows the final
            # boundary, if it is not in the same chunk.
            self._parser = PushMultipartParser(
                boundary,
                max_header_size=MAX_HEADER_SIZE,
                max_header_count=MAX_HEADERS)
        except MultipartError as exc:
            raise ParsingException("Boundary is malformed.") from exc
        self._max_parts = max_parts
        self._max_text_size = max_text_size
        self._max_file_memory = max_file_memory
        self._use_tempfiles = use_tempfiles
        self._parts = 0
        self._text_size = 0
        self._opening = b"\r\n--" + boundary.encode()
        self._start = b""
        self.form: list[tuple[str, t.Any]] = []

    def _count_text(self, size: int) -> None:
        self._text_size += size
        if self._text_size > self._max_text_size:
            raise ContentTooLarge("Multipart form has too much text.")

    def _start_file(
            self, content_type: str, filename: str | None) -> None:
        self._current_charset = None
        self._current_is_tempfile = False
        self._current = BytesIO()
        self._current.filename = filename
        self._current.size = 0
        self._current.content_type = content_type

    def _start_text(self, declared: str | None) -> None:
        charset = charset_key(declared) if declared else "utf-8"
        if (
                declared and self._charsets is not None and
                charset not in self._charsets
        ):
            raise ParsingException("Charset is not supported.")
        self._current_charset = charset
        self._current = bytearray()

    def _start_part(self, segment: MultipartSegment) -> None:
        self._parts += 1
        if self._parts > self._max_parts:
            raise ContentTooLarge("Multipart form has too many parts.")
        self._count_text(sum(
            len(name) + len(value) for name, value in segment.headerlist))

        # The parser only sees them if they are in the last received chunk.
        if any("\n" in value for _, value in segment.headerlist):
            raise ParsingException(
                "Multipart body is malformed: "
                "Invalid line break in segment header.")

        if not segment.name and not has_name(segment):
            raise ParsingException(
                "Multipart body is malformed: Missing name of a part.")
        self._current_name = segment.name
        mimetype, charset = "text/plain", None
        content_type = segment.header("Content-Type")
        if content_type:
            parsed = ContentType.from_string(content_type)
            mimetype, charset = parsed.mimetype, parsed.options.get("charset")
        else:
            # RFC 7578 § 4.4 : this is the default.
            content_type = mimetype

        # A part is a file if it has a filename, even an empty one.
        # Without filename, anything but text is handled as a file too:
        # there is no way to represent it as a string.
        if segment.filename is not None or not mimetype.startswith("text/"):
            self._start_file(content_type, segment.filename)
        else:
            self._start_text(charset)

    def _write_file(self, data: bytes) -> None:
        self._current.size += len(data)
        if (
                not self._current_is_tempfile and
                self._current.size > self._max_file_memory
        ):
            if not self._use_tempfiles:
                raise ContentTooLarge("Multipart file is too large.")
            self._current = move_to_tempfile(self._current)
            self._current_is_tempfile = True
        self._current.write(data)

    def _add_data(self, data: bytes) -> None:
        if self._current_charset is None:
            self._write_file(data)
        else:
            self._count_text(len(data))
            # Decoding is done once the part is complete: a chunk can end
            # in the middle of a multibyte character.
            self._current += data

    def _complete_file(self) -> None:
        file = self._current
        file.seek(0)
        if not file.filename:
            if not file.size:
                # This is an empty file with no name
                # We do *not* save it.
                return
            # at this point, we've got content but no name.
            # generate one.
            file.filename = str(id(file))
        self.form.append((self._current_name, file))

    def _complete_text(self, charset: str) -> None:
        try:
            value = self._current.decode(charset)
        except LookupError as exc:
            if self._charsets is not None:
                # A mistake in the given list, not in the request.
                raise
            raise ParsingException("Charset is not supported.") from exc
        except ValueError as exc:
            raise ParsingException("Multipart body is malformed.") from exc
        self.form.append((self._current_name, value))

    def _complete_part(self) -> None:
        if self._current_charset is None:
            self._complete_file()
        else:
            self._complete_text(self._current_charset)
        self._current = None

    def _check_start(self, start: bytes) -> bool:
        """Tell if the body starts with a boundary, once there is enough data.

        The parser would silently skip everything before the first boundary: a
        part would be lost if its boundary is damaged.
        """
        size = len(self._opening)
        if len(start) < size:
            return False
        if not start.startswith((self._opening, self._opening[2:])):
            raise ParsingException(
                "Multipart body does not start with a boundary.")
        return True

    def feed_data(self, data: bytes) -> None:
        if not data:
            # For the parser, this is the end of the body.
            return
        if self._start is not None:
            data = self._start + data
            if not self._check_start(data):
                self._start = data
                return
            self._start = None
        try:
            for event in self._parser.parse(data):
                if event is None:
                    self._complete_part()
                elif isinstance(event, MultipartSegment):
                    self._start_part(event)
                else:
                    self._add_data(event)
        except ParserLimitReached as exc:
            raise ContentTooLarge("Multipart header is too large.") from exc
        except MultipartError as exc:
            raise ParsingException(
                f"Multipart body is malformed: {exc.args[0]}.") from exc

    def close(self) -> None:
        """Check that the final boundary was reached."""
        try:
            self._parser.close()  # type: ignore[no-untyped-call]
        except MultipartError as exc:
            raise ParsingException("Multipart body is truncated.") from exc
