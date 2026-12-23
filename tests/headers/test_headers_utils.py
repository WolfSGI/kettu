from kettu.headers import utils


def test_encode_uri():
    uri = "http://www.mysite.com/a file with spaces.html"
    assert utils.encode_uri(uri) == (
        "http://www.mysite.com/a%20file%20with%20spaces.html"
    )

    uri = "http://test.fr/url!/éléphant?search=gris & africain"
    assert utils.encode_uri(uri) == (
        "http://test.fr/url%21/%C3%A9l%C3%A9phant?search=gris%20%26%20africain"
    )


def test_encode_uri_only_once():
    encoded = utils.encode_uri('/é a?b=ç d#è')
    assert encoded == '/%C3%A9%20a?b=%C3%A7%20d#%C3%A8'
    assert utils.encode_uri(encoded) == encoded

    # A percent that does not encode anything is a character like any other.
    assert utils.encode_uri('/100%/50%a') == '/100%25/50%25a'
