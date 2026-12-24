import pytest
from kettu.exceptions import ContentTooLarge
from kettu.parsers.multipart import Multipart


CONTENT_TYPE = "multipart/form-data; boundary=foo"

# The parser cuts the data at every carriage return.
CONTENT = b"\r\n--fo\r\r\n\r-line\r\n" * 20 + b"\r"


def make_file_part(name: str, content: bytes) -> bytes:
    return (
        b'--foo\r\nContent-Disposition: form-data; name="%b"; '
        b'filename="%b.bin"\r\n\r\n%b\r\n'
        % (name.encode(), name.encode(), content)
    )


BODY = (
    make_file_part("first", CONTENT)
    + make_file_part("empty", b"")
    + make_file_part("second", CONTENT[::-1])
    + b"--foo--\r\n"
)


def parse_by_chunks(body: bytes, size: int, **options) -> Multipart:
    parser = Multipart(CONTENT_TYPE, **options)
    for start in range(0, len(body), size):
        parser.feed_data(body[start:start + size])
    parser.close()
    return parser


@pytest.mark.parametrize("max_file_memory", [0, 100, 100_000])
@pytest.mark.parametrize("size", [1, 2, 3, 7, 64, 10_000])
def test_multipart_file_content_is_kept(size, max_file_memory):
    form = parse_by_chunks(
        BODY, size, max_file_memory=max_file_memory).form

    assert [
        (name, file.filename, file.size, file.read()) for name, file in form
    ] == [
        ("first", "first.bin", len(CONTENT), CONTENT),
        ("empty", "empty.bin", 0, b""),
        ("second", "second.bin", len(CONTENT), CONTENT[::-1]),
    ]
    for _, file in form:
        file.close()


@pytest.mark.parametrize("size", [1, 64, 10_000])
def test_multipart_file_limit_is_exact(size):
    limit = len(CONTENT)
    form = parse_by_chunks(
        BODY, size, max_file_memory=limit, use_tempfiles=False).form
    assert len(form) == 3

    with pytest.raises(ContentTooLarge):
        parse_by_chunks(
            BODY, size, max_file_memory=limit - 1, use_tempfiles=False)


def test_multipart_file_is_written_after_each_feed():
    parser = Multipart(CONTENT_TYPE, max_file_memory=10, use_tempfiles=False)
    with pytest.raises(ContentTooLarge):
        # The part is not complete yet.
        parser.feed_data(make_file_part("file", b"x" * 50)[:-2])
