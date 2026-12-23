import pytest
from kettu import headers
from kettu.exceptions import ParsingException
from kettu.parsers.multipart import Multipart


@pytest.mark.parametrize('parser, value, message', [
    (headers.Accept.from_string, '', 'At least one media type is expected.'),
    (headers.Accept.from_string, ' , ', 'At least one media type is expected.'),
    (headers.Accept.from_string, '*/html', 'Media type is malformed.'),
    (headers.Accept.from_string, 'a/b;q=2', 'Media type quality is malformed.'),
    (headers.Languages.from_string, '', 'At least one language is expected.'),
    (headers.Languages.from_string, 'x!!y', 'Language tag is malformed.'),
    (headers.Languages.from_string, 'fr;q=2', 'Language quality is malformed.'),
    (headers.ETags.from_string, '', 'At least one etag is expected.'),
    (headers.parse_http_datetime, 'foo', 'Date is malformed.'),
    (headers.parse_http_datetime, 'Wed, 99 Oct 2015 07:28:00 GMT',
     'Date is malformed.'),
    (headers.parse_host, 'a:abc', 'Port is malformed.'),
    (headers.parse_host, 'a:+80', 'Port is malformed.'),
    (headers.parse_host, '[::1]:abc', 'Port is malformed.'),
    (headers.parse_host, 'a:' + '9' * 5000, 'Port is malformed.'),
    (headers.parse_wsgi_path, '/\xff', 'Path is not valid UTF-8.'),
    (headers.parse_wsgi_path, '/\u20ac', 'Path is not valid UTF-8.'),
])
def test_parsing_errors(parser, value, message):
    with pytest.raises(ParsingException) as exc:
        parser(value)
    assert str(exc.value) == message


def test_query_errors():
    with pytest.raises(ParsingException):
        headers.Query.from_string('flag', strict_parsing=True)
    with pytest.raises(ParsingException):
        headers.Query.from_string('a=1&b=2', max_num_fields=1)


@pytest.mark.parametrize('body, message', [
    (b'--B\r\nX: y\r\n\r\nz\r\n--B--\r\n', 'Content-Disposition is missing.'),
    (b'--B\r\nContent-Disposition: form-data; name="a"\r\n\r\n\xff\r\n--B--\r\n',
     'Multipart body is malformed.'),
])
def test_multipart_errors(body, message):
    parser = Multipart('multipart/form-data; boundary=B')
    with pytest.raises(ParsingException) as exc:
        parser.feed_data(body)
    assert str(exc.value) == message


def test_empty_port():
    # The port is optional, even after the colon.
    assert headers.parse_host('example.com:') == ('example.com', None)
    assert headers.parse_host('[::1]:') == ('[::1]', None)


def test_multipart_without_boundary():
    with pytest.raises(ParsingException) as exc:
        Multipart('multipart/form-data')
    assert str(exc.value) == 'Boundary is missing.'
