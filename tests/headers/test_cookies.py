from biscuits import Cookie
from kettu.headers import Cookies


def test_request_parse_cookies():
    # A simple cookie
    cookie = Cookie(name='key', value='value')
    cookies = Cookies.from_string(str(cookie))
    assert cookies['key'] == 'value'

    # No cookie
    cookies = Cookies.from_string("")
    assert not cookies


def test_cookies_as_headers():
    cookies = Cookies()
    assert list(cookies.as_headers()) == []

    cookies.set('a', 'b')
    cookies.set('c', 'd')
    assert list(cookies.as_headers()) == ['a=b; Path=/', 'c=d; Path=/']
