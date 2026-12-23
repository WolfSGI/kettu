import pytest
from datetime import datetime, timezone
from kettu.exceptions import ParsingException
from kettu.headers import ETag
from kettu.request import RequestHeaders, header, merge_headers


class DictHeaders(RequestHeaders):
    """What a framework has to do, with a dict as a source."""

    def __init__(self, headers):
        super().__init__()
        self.source = merge_headers(headers)
        self.reads = []

    def get_raw(self, name):
        self.reads.append(name)
        return self.source.get(name.lower())


NAMES = [
    name for name, value in vars(RequestHeaders).items()
    if isinstance(value, header)
]


def test_get_raw_is_required():
    with pytest.raises(TypeError):
        RequestHeaders()


def test_values():
    headers = DictHeaders([
        ('Accept', 'text/html;q=0.5, application/json'),
        ('Accept-Language', 'fr-CA'),
        ('Authorization', 'Bearer abc'),
        ('Content-Length', '12'),
        ('Content-Type', 'text/plain; charset=utf-8'),
        ('Cookie', 'a=1; b=2'),
        ('Host', 'example.com:8080'),
        ('Origin', 'https://a.example'),
        ('Range', 'bytes=0-9'),
        ('If-Match', '"abc"'),
        ('If-None-Match', 'W/"abc"'),
        ('If-Modified-Since', 'Wed, 21 Oct 2015 07:28:00 GMT'),
        ('If-Unmodified-Since', 'Wed Oct 21 07:28:00 2015'),
        ('Access-Control-Request-Method', 'PUT'),
        ('Access-Control-Request-Headers', 'X-Token'),
    ])
    date = datetime(2015, 10, 21, 7, 28, tzinfo=timezone.utc)
    assert headers.accept == ('application/json', 'text/html')
    assert headers.accept_language == ('fr-CA',)
    assert headers.authorization == ('bearer', 'abc')
    assert headers.content_length == 12
    assert headers.content_type.options == {'charset': 'utf-8'}
    assert headers.cookies == {'a': '1', 'b': '2'}
    assert headers.host == ('example.com', 8080)
    assert headers.origin == 'https://a.example'
    assert headers.range.values == ((0, 9),)
    assert headers.if_match.match(ETag('abc'))
    assert headers.if_none_match.match(ETag('abc'), weak=True)
    assert headers.if_modified_since == date
    assert headers.if_unmodified_since == date
    assert headers.access_control_request_method == 'PUT'
    assert headers.access_control_request_headers == 'X-Token'


@pytest.mark.parametrize('value, expected', [
    ('"abc"', ETag('abc')),
    ('W/"abc"', ETag('abc', weak=True)),
    ('Wed, 21 Oct 2015 07:28:00 GMT',
     datetime(2015, 10, 21, 7, 28, tzinfo=timezone.utc)),
])
def test_if_range(value, expected):
    assert DictHeaders([('If-Range', value)]).if_range == expected


@pytest.mark.parametrize('name', NAMES)
def test_missing_or_empty(name):
    empty = DictHeaders([(getattr(RequestHeaders, name).name, '')])
    for headers in (DictHeaders([]), empty):
        value = getattr(headers, name)
        if name == 'accept':
            assert value.negotiate(('a/b',)) == 'a/b'
        elif name == 'accept_language':
            assert value.negotiate(('fr',)) == 'fr'
        else:
            assert value is None


@pytest.mark.parametrize('name, raw, message', [
    ('Accept', 'a/b;q=5', 'Accept: Media type quality is malformed.'),
    ('Content-Length', '-1', 'Content-Length: Content length is malformed.'),
    ('Content-Length', '1_0', 'Content-Length: Content length is malformed.'),
    ('Host', 'a:b', 'Host: Port is malformed.'),
    ('Range', 'bytes=a-b', 'Range: Range is malformed.'),
    ('If-Range', 'foo', 'If-Range: Date is malformed.'),
    ('If-Modified-Since', 'foo', 'If-Modified-Since: Date is malformed.'),
    ('If-Unmodified-Since', 'foo', 'If-Unmodified-Since: Date is malformed.'),
])
def test_malformed(name, raw, message):
    headers = DictHeaders([(name, raw)])
    for _ in range(2):
        with pytest.raises(ParsingException) as exc:
            getattr(headers, name.lower().replace('-', '_'))
        assert str(exc.value) == message


def test_parsed_once_and_read_only():
    headers = DictHeaders([('Accept', 'a/b')])
    assert headers.accept is headers.accept
    assert headers.range is headers.range
    assert headers.reads == ['Accept', 'Range']
    with pytest.raises(AttributeError):
        headers.accept = None


def test_custom_headers():

    class MyHeaders(DictHeaders):
        token = header('X-Token')
        limit = header('X-Limit', int, default=10)

    headers = MyHeaders([('X-Token', 'abc')])
    assert headers.token == 'abc'
    assert headers.limit == 10
    assert headers.accept.negotiate(('a/b',)) == 'a/b'

    with pytest.raises(ParsingException) as exc:
        MyHeaders([('X-Limit', '<script>')]).limit
    assert str(exc.value) == 'X-Limit: Value is malformed.'


def test_merge_headers():
    assert merge_headers([
        ('Accept', 'a/b'), ('COOKIE', 'a=1'), ('accept', 'c/d'),
        ('Host', 'example.com'), ('Cookie', 'b=2'),
    ]) == {
        'accept': 'a/b, c/d',
        'cookie': 'a=1; b=2',
        'host': 'example.com',
    }
