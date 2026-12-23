import pytest
from kettu.headers import parse_list_header


@pytest.mark.parametrize('value, expected', [
    ('', ()),
    ('a', ('a',)),
    ('a, b,c', ('a', 'b', 'c')),
    # As sent by the proxies.
    ('203.0.113.7, 10.0.0.1', ('203.0.113.7', '10.0.0.1')),
    # The commas in quotes are not separators, and the quotes are removed.
    ('"a, b", c', ('a, b', 'c')),
    (r'"a\"b"', ('a"b',)),
    ('""', ('',)),
    # Only the quotes around the whole value are removed.
    ('for="[::1]:80";proto=http, for=b',
     ('for="[::1]:80";proto=http', 'for=b')),
    ('"a', ('"a',)),
])
def test_list_header(value, expected):
    assert parse_list_header(value) == expected
