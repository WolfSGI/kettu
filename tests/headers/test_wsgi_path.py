import gc
import itertools
import tracemalloc
from pathlib import PurePosixPath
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


def test_wsgi_path_is_normalized_like_pathlib():
    pieces = ('/', '.', '..', 'a', '\n', ' ')
    for size in range(1, 6):
        for raw in map(''.join, itertools.product(pieces, repeat=size)):
            # pathlib keeps two leading slashes, but not three.
            expected = '/' + raw.lstrip('/') if raw[0] == '/' else raw
            assert parse_wsgi_path(raw) == str(PurePosixPath(expected)), raw


def test_wsgi_path_does_not_keep_the_paths():
    def memory_after(prefix):
        for i in range(200):
            parse_wsgi_path(f'/{prefix}{i}{"x" * 4000}/')
        gc.collect()
        return tracemalloc.get_traced_memory()[0]

    tracemalloc.start()
    try:
        before = memory_after('a')
        after = memory_after('b')
    finally:
        tracemalloc.stop()
    # pathlib keeps 800 kB with python 3.12.
    assert after - before < 100_000
