import pytest
from kettu.headers import utils


def test_encode_uri():
    uri = "http://www.mysite.com/a file with spaces.html"
    assert utils.encode_uri(uri) == (
        "http://www.mysite.com/a%20file%20with%20spaces.html"
    )

    # These are two parameters: 'search' and ' africain'.
    uri = "http://test.fr/url!/éléphant?search=gris & africain"
    assert utils.encode_uri(uri) == (
        "http://test.fr/url!/%C3%A9l%C3%A9phant?search=gris%20&%20africain"
    )


@pytest.mark.parametrize('uri', [
    '/s?a=1&b=2', '/s?q=a+b', '/a:b@c,d;e', "/a!$&'()*+,;=", '/s?a=%26',
])
def test_encode_uri_keeps_the_delimiters(uri):
    assert utils.encode_uri(uri) == uri


def test_encode_uri_only_once():
    encoded = utils.encode_uri('/é a?b=ç d#è')
    assert encoded == '/%C3%A9%20a?b=%C3%A7%20d#%C3%A8'
    assert utils.encode_uri(encoded) == encoded

    # A percent that does not encode anything is a character like any other.
    assert utils.encode_uri('/100%/50%a') == '/100%25/50%25a'


def test_encode_uri_no_injection():
    for uri in ('/a\r\nX: y', '/a\nb', '/a\0b'):
        with pytest.raises(ValueError):
            utils.encode_uri(uri)
