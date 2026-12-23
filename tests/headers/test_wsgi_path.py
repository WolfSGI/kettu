import pytest
from kettu.exceptions import ParsingException
from kettu.headers import parse_wsgi_path


@pytest.mark.parametrize('raw, path', [
    # PEP 3333: the root can be given as an empty path.
    ('', '/'),
    ('/', '/'),
    ('/a/b', '/a/b'),
    # UTF-8 bytes, given as latin-1 by the server.
    ('/caf\xc3\xa9', '/café'),
    ('/\xf0\x9f\xa6\x8a', '/🦊'),
    # Normalization
    ('/a/b/', '/a/b'),
    ('/a//b', '/a/b'),
    ('/a/./b', '/a/b'),
    # Two leading slashes would be another host in a redirection.
    ('//', '/'),
    ('//example.com', '/example.com'),
    ('///a//b', '/a/b'),
])
def test_wsgi_path(raw, path):
    assert parse_wsgi_path(raw) == path


def test_wsgi_path_parent_segments_are_kept():
    # They are not resolved: it is up to the framework to refuse them.
    assert parse_wsgi_path('/a/../b') == '/a/../b'


@pytest.mark.parametrize('raw', ['/\xff', '/\u20ac'])
def test_wsgi_path_malformed(raw):
    with pytest.raises(ParsingException) as exc:
        parse_wsgi_path(raw)
    assert str(exc.value) == 'Path is not valid UTF-8.'
