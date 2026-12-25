import codecs
import encodings
import pytest
from io import BufferedRandom, BytesIO
from kettu.constants import WEB_CHARSETS
from kettu.exceptions import ContentTooLarge, ParsingException
from kettu.parsers.multipart import Multipart, charset_key


def parse(*parts: bytes, chunk_size: int | None = None, **options):
    body = b''.join(b'--foo\r\n' + part + b'\r\n' for part in parts)
    body += b'--foo--\r\n'
    parser = Multipart('multipart/form-data; boundary=foo', **options)
    size = chunk_size or len(body)
    for start in range(0, len(body), size):
        parser.feed_data(body[start:start + size])
    parser.close()
    return parser.form


def field(name: str, value: str) -> bytes:
    return (
        f'Content-Disposition: form-data; name="{name}"\r\n\r\n{value}'
    ).encode()


def test_multipart_fields():
    assert parse(field('a', '1'), field('b', '2'), field('a', '3')) == [
        ('a', '1'), ('b', '2'), ('a', '3')
    ]


@pytest.mark.parametrize('chunk_size', [None, 1, 2, 3, 7])
def test_multipart_multibyte_characters_split_between_chunks(chunk_size):
    form = parse(
        field('name', 'éléphant'), field('icon', '🦊'),
        chunk_size=chunk_size
    )
    assert form == [('name', 'éléphant'), ('icon', '🦊')]


def test_multipart_invalid_encoding():
    with pytest.raises(ParsingException) as exc:
        parse(b'Content-Disposition: form-data; name="a"\r\n\r\n\xff')
    assert str(exc.value) == 'Multipart body is malformed.'


def test_multipart_missing_boundary():
    with pytest.raises(ParsingException) as exc:
        Multipart('multipart/form-data')
    assert str(exc.value) == 'Boundary is missing.'


def test_multipart_empty_field_is_kept():
    assert parse(field('a', ''), field('b', '2')) == [('a', ''), ('b', '2')]


@pytest.mark.parametrize('disposition, content_type', [
    (b'Content-Disposition', b'Content-Type'),
    (b'content-disposition', b'content-type'),
    (b'CONTENT-DISPOSITION', b'CONTENT-TYPE'),
])
@pytest.mark.parametrize('chunk_size', [None, 1])
def test_multipart_file(disposition, content_type, chunk_size):
    [(name, file)] = parse(
        disposition + b': form-data; name="pic"; filename="fox.png"\r\n' +
        content_type + b': image/png\r\n\r\n\xff\xd8\x00',
        chunk_size=chunk_size
    )
    assert name == 'pic'
    assert file.filename == 'fox.png'
    assert file.content_type == 'image/png'
    assert file.size == 3
    assert file.read() == b'\xff\xd8\x00'


def test_multipart_empty_file_without_name_is_discarded():
    # This is what a browser sends for a file input left empty.
    assert parse(
        b'Content-Disposition: form-data; name="pic"; filename=""\r\n'
        b'Content-Type: application/octet-stream\r\n\r\n'
    ) == []


def test_multipart_missing_content_disposition():
    with pytest.raises(ValueError) as exc:
        parse(b'X-Header: foo\r\n\r\nbar')
    assert str(exc.value) == (
        'Multipart body is malformed: '
        'Missing Content-Disposition segment header.')


@pytest.mark.parametrize('disposition', [
    b'form-data', b'form-data; filename="a.txt"', b'form-data; x="a"'])
def test_multipart_missing_name(disposition):
    with pytest.raises(ParsingException) as exc:
        parse(b'Content-Disposition: ' + disposition + b'\r\n\r\nx')
    assert str(exc.value) == (
        'Multipart body is malformed: Missing name of a part.')


def test_multipart_empty_name_is_kept():
    assert parse(field('', 'x')) == [('', 'x')]


def test_multipart_file_without_content_type():
    [(name, file)] = parse(
        b'Content-Disposition: form-data; name="pic"; filename="fox"\r\n\r\n'
        b'\xff\xd8'
    )
    assert name == 'pic'
    assert file.filename == 'fox'
    assert file.content_type == 'text/plain'
    assert file.read() == b'\xff\xd8'


def test_multipart_empty_file_with_name_is_kept():
    [(name, file)] = parse(
        b'Content-Disposition: form-data; name="doc"; filename="a.txt"'
        b'\r\n\r\n'
    )
    assert file.filename == 'a.txt'
    assert file.size == 0


@pytest.mark.parametrize('content_type, raw', [
    ('', 'é'.encode()),
    ('text/plain', 'é'.encode()),
    ('text/plain; charset=utf-8', 'é'.encode()),
    ('text/plain; charset="iso-8859-1"', b'\xe9'),
])
def test_multipart_text_field_with_content_type(content_type, raw):
    assert parse(
        b'Content-Disposition: form-data; name="a"\r\n'
        b'Content-Type: ' + content_type.encode() + b'\r\n\r\n' + raw
    ) == [('a', 'é')]


@pytest.mark.parametrize('charset, encoding', [
    ('UTF-8', 'utf-8'),
    ('utf8', 'utf-8'),
    ('latin1', 'latin-1'),
    ('windows-1252', 'cp1252'),
    ('utf-16', 'utf-16'),
    ('utf-16le', 'utf-16-le'),
    ('utf-16be', 'utf-16-be'),
    ('latin9', 'iso-8859-15'),
    ('mac-roman', 'mac-roman'),
])
def test_multipart_any_charset_by_default(charset, encoding):
    assert parse(
        b'Content-Disposition: form-data; name="a"\r\n'
        b'Content-Type: text/plain; charset=' + charset.encode() +
        b'\r\n\r\n' + 'été'.encode(encoding)
    ) == [('a', 'été')]


def test_multipart_ascii_charset():
    assert parse(
        b'Content-Disposition: form-data; name="a"\r\n'
        b'Content-Type: text/plain; charset=us-ascii\r\n\r\nfoo'
    ) == [('a', 'foo')]


@pytest.mark.parametrize('charset', [b'nope', b'zlib', b'"a\x00b"'])
def test_multipart_unknown_charset(charset):
    with pytest.raises(ParsingException):
        parse(
            b'Content-Disposition: form-data; name="a"\r\n'
            b'Content-Type: text/plain; charset=' + charset + b'\r\n\r\nfoo'
        )


@pytest.mark.parametrize('charset', [
    b'nope', b'punycode', b'latin-1', b'zlib', b'"a\x00b"',
])
def test_multipart_refused_charset(charset):
    # Rejected as soon as the headers are read: no data is buffered.
    parser = Multipart(
        'multipart/form-data; boundary=foo', charsets=['utf-8'])
    with pytest.raises(ParsingException) as exc:
        parser.feed_data(
            b'--foo\r\nContent-Disposition: form-data; name="a"\r\n'
            b'Content-Type: text/plain; charset=' + charset + b'\r\n\r\n'
        )
    assert str(exc.value) == 'Charset is not supported.'


def text_part(charset: str, value: bytes) -> bytes:
    return (
        b'--foo\r\nContent-Disposition: form-data; name="a"\r\n'
        b'Content-Type: text/plain; charset=' + charset.encode() +
        b'\r\n\r\n' + value + b'\r\n--foo--\r\n'
    )


def test_multipart_custom_charsets():
    # The names are compared once their aliases are resolved.
    content_type = 'multipart/form-data; boundary=foo'
    parser = Multipart(content_type, charsets=['Shift-JIS', 'latin-1'])
    parser.feed_data(text_part('sjis', '日本'.encode('shift-jis')))
    assert parser.form == [('a', '日本')]

    parser = Multipart(content_type, charsets=['Shift-JIS', 'latin-1'])
    with pytest.raises(ParsingException) as exc:
        parser.feed_data(text_part('utf-8', b'foo'))
    assert str(exc.value) == 'Charset is not supported.'


@pytest.mark.parametrize('charsets', [None, (), ['latin-1']])
def test_multipart_undeclared_charset_is_always_utf8(charsets):
    parser = Multipart(
        'multipart/form-data; boundary=foo', charsets=charsets)
    parser.feed_data(b'--foo\r\n' + field('a', 'é') + b'\r\n--foo--\r\n')
    assert parser.form == [('a', 'é')]


def test_multipart_web_charsets():
    # All known to python, and listed once.
    for charset in WEB_CHARSETS:
        codecs.lookup(charset)
    assert len(set(map(charset_key, WEB_CHARSETS))) == len(WEB_CHARSETS)

    content_type = 'multipart/form-data; boundary=foo'
    parser = Multipart(content_type, charsets=WEB_CHARSETS)
    parser.feed_data(text_part('sjis', '日本'.encode('shift-jis')))
    assert parser.form == [('a', '日本')]
    for charset in ('punycode', 'utf-7', 'unicode_escape'):
        with pytest.raises(ParsingException):
            Multipart(content_type, charsets=WEB_CHARSETS).feed_data(
                text_part(charset, b'foo'))


def test_multipart_custom_charsets_unknown_name():
    # The error comes from the developer, not from the client: it is not
    # a ParsingException.
    parser = Multipart(
        'multipart/form-data; boundary=foo', charsets=['nope'])
    with pytest.raises(LookupError):
        parser.feed_data(text_part('nope', b'foo'))


def test_multipart_refused_charsets_are_not_cached():
    # Names chosen by the client must not reach the cache of the codecs.
    for charset in ('kettu-unknown', 'kettu-other'):
        with pytest.raises(ParsingException):
            Multipart(
                'multipart/form-data; boundary=foo', charsets=['utf-8']
            ).feed_data(text_part(charset, b'foo'))
    assert not [name for name in encodings._cache if 'kettu' in name]


def test_multipart_file_charset_is_not_checked():
    # The content of a file is not decoded.
    [(name, part)] = parse(
        b'Content-Disposition: form-data; name="a"; filename="a.txt"\r\n'
        b'Content-Type: text/plain; charset=punycode\r\n\r\nfoo'
    )
    assert part.read() == b'foo'


def test_multipart_non_text_part_without_filename():
    [(name, part)] = parse(
        b'Content-Disposition: form-data; name="data"\r\n'
        b'Content-Type: application/json\r\n\r\n{"a": 1}'
    )
    assert name == 'data'
    assert part.content_type == 'application/json'
    assert part.read() == b'{"a": 1}'


@pytest.mark.parametrize('chunk_size', [1, 1000])
@pytest.mark.parametrize('body', [
    b'',
    b'--fo',
    b'--foo\r\nContent-Disposition: form-da',
    b'--foo\r\n' + field('a', '1'),
    b'--foo\r\n' + field('a', '1') + b'\r\n--foo\r\n',
    b'--foo\r\n' + field('a', '1') + b'\r\n--foo-',
])
def test_multipart_truncated_body(body, chunk_size):
    parser = Multipart('multipart/form-data; boundary=foo')
    for start in range(0, len(body), chunk_size):
        parser.feed_data(body[start:start + chunk_size])
    with pytest.raises(ParsingException) as exc:
        parser.close()
    assert str(exc.value) == 'Multipart body is truncated.'


@pytest.mark.parametrize('end', [b'', b'\r\n', b'\r\nepilogue'])
def test_multipart_complete_body(end):
    parser = Multipart('multipart/form-data; boundary=foo')
    parser.feed_data(b'--foo\r\n' + field('a', '1') + b'\r\n--foo--' + end)
    parser.close()
    assert parser.form == [('a', '1')]


def upload(name: str, content: bytes) -> bytes:
    return (
        f'Content-Disposition: form-data; name="{name}"; filename="{name}"'
        '\r\n\r\n'
    ).encode() + content


@pytest.mark.parametrize('chunk_size', [None, 1])
def test_multipart_max_parts(chunk_size):
    parts = [field('a', '1'), field('b', '2'), upload('c', b'3')]
    assert len(parse(*parts, chunk_size=chunk_size, max_parts=3)) == 3
    with pytest.raises(ContentTooLarge) as exc:
        parse(*parts, chunk_size=chunk_size, max_parts=2)
    assert str(exc.value) == 'Multipart form has too many parts.'


@pytest.mark.parametrize('chunk_size', [None, 1])
def test_multipart_max_text_size_is_shared(chunk_size):
    # 'Content-Disposition' and 'form-data; name="a"' are counted.
    size = 2 * (19 + 19 + 100)
    parts = [field('a', 'x' * 100), field('b', 'x' * 100)]
    assert len(parse(*parts, chunk_size=chunk_size, max_text_size=size)) == 2
    with pytest.raises(ContentTooLarge) as exc:
        parse(*parts, chunk_size=chunk_size, max_text_size=size - 1)
    assert str(exc.value) == 'Multipart form has too much text.'


def test_multipart_max_text_size_ignores_the_files():
    [(name, file)] = parse(upload('a', b'x' * 1000), max_text_size=100)
    assert file.size == 1000


def test_multipart_many_headers():
    headers = b''.join(b'X-%d: a\r\n' % i for i in range(100))
    with pytest.raises(ContentTooLarge):
        parse(headers + field('a', '1'), max_text_size=500)


def test_multipart_unfinished_header():
    # The parser keeps it in memory: it would grow forever.
    parser = Multipart('multipart/form-data; boundary=foo')
    parser.feed_data(b'--foo\r\nX-Header: ')
    with pytest.raises(ContentTooLarge) as exc:
        for _ in range(100):
            parser.feed_data(b'x' * 1024)
    assert str(exc.value) == 'Multipart header is too large.'


@pytest.mark.parametrize('chunk_size', [None, 1, 7])
@pytest.mark.parametrize('size, expected', [
    (0, BytesIO),
    (100, BytesIO),
    (101, BufferedRandom),
    (500, BufferedRandom),
])
def test_multipart_large_file_is_a_tempfile(size, expected, chunk_size):
    content = bytes(i % 256 for i in range(size))
    [(name, file)] = parse(
        upload('a', content), chunk_size=chunk_size, max_file_memory=100)
    with file:
        assert isinstance(file, expected)
        assert file.filename == 'a'
        assert file.content_type == 'text/plain'
        assert file.size == size
        assert file.read() == content


@pytest.mark.parametrize('chunk_size', [None, 1])
def test_multipart_large_file_without_tempfiles(chunk_size):
    options = {
        'chunk_size': chunk_size,
        'max_file_memory': 100,
        'use_tempfiles': False,
    }
    [(name, file)] = parse(upload('a', b'x' * 100), **options)
    assert isinstance(file, BytesIO)
    assert file.read() == b'x' * 100

    with pytest.raises(ContentTooLarge) as exc:
        parse(upload('a', b'x' * 101), **options)
    assert str(exc.value) == 'Multipart file is too large.'


def test_multipart_content_too_large_is_a_parsing_exception():
    # A framework that does not handle it answers 400.
    assert issubclass(ContentTooLarge, ParsingException)


@pytest.mark.parametrize('chunk_size', [1, 1000])
@pytest.mark.parametrize('start', [b'preamble', b'preamble\r\n', b'\n', b'-'])
def test_multipart_must_start_with_a_boundary(start, chunk_size):
    # A part would be lost, if its boundary is damaged.
    body = start + b'--foo\r\n' + field('a', '1') + b'\r\n--foo--\r\n'
    parser = Multipart('multipart/form-data; boundary=foo')
    with pytest.raises(ParsingException) as exc:
        for position in range(0, len(body), chunk_size):
            parser.feed_data(body[position:position + chunk_size])
    assert str(exc.value) == 'Multipart body does not start with a boundary.'


@pytest.mark.parametrize('chunk_size', [1, 1000])
@pytest.mark.parametrize('body, expected', [
    (b'--foo--\r\n', []),
    (b'\r\n--foo\r\n' + field('a', '1') + b'\r\n--foo--', [('a', '1')]),
])
def test_multipart_accepted_starts(body, expected, chunk_size):
    parser = Multipart('multipart/form-data; boundary=foo')
    for position in range(0, len(body), chunk_size):
        parser.feed_data(body[position:position + chunk_size])
    parser.close()
    assert parser.form == expected


@pytest.mark.parametrize('sent, name', [
    ('a%22b.txt', 'a"b.txt'),
    ('100%.txt', '100%.txt'),
    ('C:\\dir\\fox.txt', 'fox.txt'),
])
def test_multipart_filename_as_sent_by_the_browsers(sent, name):
    [(_, file)] = parse(
        f'Content-Disposition: form-data; name="a"; filename="{sent}"'
        '\r\n\r\nfoo'.encode())
    assert file.filename == name


@pytest.mark.parametrize('chunk_size', [None, 1, 7])
def test_multipart_line_break_in_a_header(chunk_size):
    with pytest.raises(ParsingException) as exc:
        parse(
            b'Content-Disposition: form-data; name="a"\nX-A: b\r\n\r\nfoo',
            chunk_size=chunk_size)
    assert str(exc.value) == (
        'Multipart body is malformed: Invalid line break in segment header.')


def test_multipart_too_many_headers():
    headers = b''.join(b'X-%d: a\r\n' % i for i in range(8))
    with pytest.raises(ContentTooLarge) as exc:
        parse(headers + field('a', '1'))
    assert str(exc.value) == 'Multipart header is too large.'
