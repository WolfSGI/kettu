import pytest
from biscuits import Cookie
from kettu.headers import Cookie as HeaderCookie, Cookies


def test_cookies_from_string():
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


def test_cookie_as_header():
    cookie = HeaderCookie('a', 'b', path='/x', httponly=True)
    assert isinstance(cookie, Cookie)
    assert cookie.header_name == 'Set-Cookie'
    assert cookie.as_header() == str(cookie) == 'a=b; Path=/x; HttpOnly'


@pytest.mark.parametrize('kind', [Cookie, HeaderCookie])
def test_cookies_no_injection(kind):
    cookies = Cookies()
    cookies['a'] = kind('a', 'b', path='/\r\nX: y')
    with pytest.raises(ValueError):
        list(cookies.as_headers())


def test_cookie_no_injection():
    with pytest.raises(ValueError):
        HeaderCookie('a', 'b', path='/\r\nX: y').as_header()
