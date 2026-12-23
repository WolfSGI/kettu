import pytest
from kettu.exceptions import ParsingException
from kettu.request import parse_content_length
from kettu.response import ResponseHeaders


@pytest.mark.parametrize('value, expected', [
    (0, '0'),
    (12, '12'),
    ('12', '12'),
    (10 ** 12, '1000000000000'),
])
def test_content_length_property(value, expected):
    headers = ResponseHeaders()
    assert not headers.content_length

    headers.content_length = value
    assert headers.content_length == expected
    assert list(headers.items()) == [('content-length', expected)]

    headers.content_length = None
    assert 'Content-Length' not in headers


@pytest.mark.parametrize('value', [
    -1, 1.5, True, '', 'abc', '-1', '+1', '1_0', ' 12', '1.5', '²', '١٢',
    '12\r\nX: y', b'12'])
def test_content_length_invalid_property(value):
    headers = ResponseHeaders()
    with pytest.raises(ValueError) as exc:
        headers.content_length = value
    assert str(exc.value) == f'Invalid Content-Length: {value!r}.'
    assert 'Content-Length' not in headers


def test_content_length_add_replaces():
    headers = ResponseHeaders({'Content-Length': '1'})
    headers.add('Content-Length', '2')
    assert headers.content_length == '2'


@pytest.mark.parametrize('value, expected', [
    ('0', 0),
    ('12', 12),
    ('9' * 18, 10 ** 18 - 1),
])
def test_content_length_parse(value, expected):
    assert parse_content_length(value) == expected


@pytest.mark.parametrize('value', [
    'abc', '-1', '+1', '1_0', ' 12', '²', '١٢', '9' * 19])
def test_content_length_parse_malformed(value):
    with pytest.raises(ParsingException):
        parse_content_length(value)
