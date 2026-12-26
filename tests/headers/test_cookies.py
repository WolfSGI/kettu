import pytest
from datetime import datetime, timedelta, timezone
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


@pytest.mark.parametrize('value, header', [
    ('é', r'a="\303\251"'),
    ('€', r'a="\342\202\254"'),
    ('🦊', r'a="\360\237\246\212"'),
    ('é;"x"', r'a="\303\251\073\"x\""'),
])
@pytest.mark.parametrize('kind', [Cookie, HeaderCookie])
def test_cookies_are_written_in_utf8(kind, value, header):
    cookies = Cookies()
    cookies['a'] = kind('a', value)
    assert list(cookies.as_headers()) == [header + '; Path=/']
    # The cookie itself did not change.
    assert cookies['a'].value == value
    assert Cookies.from_string(header) == {'a': value}


def test_cookie_utf8_value_keeps_the_attributes():
    attributes = {
        'path': '/x', 'domain': 'x.fr', 'secure': True, 'httponly': True,
        'max_age': 5, 'expires': datetime(2030, 1, 1, tzinfo=timezone.utc),
        'samesite': 'Lax',
    }
    plain = HeaderCookie('a', 'b', **attributes).as_header()
    cookie = HeaderCookie('a', 'é', **attributes)
    assert cookie.as_header() == plain.replace('a=b', r'a="\303\251"')
    assert str(cookie) == cookie.as_header()


@pytest.mark.parametrize('header, expected', [
    # Raw UTF-8, decoded as latin-1 by the server (PEP 3333).
    ('a=cafÃ©; b=1', {'a': 'café', 'b': '1'}),
    # Not UTF-8: these values are left as they are.
    (r'a="\351"', {'a': 'é'}),
    ('a=é', {'a': 'é'}),
    ('a=€', {'a': '€'}),
])
def test_cookies_from_string_encoding(header, expected):
    assert Cookies.from_string(header) == expected



@pytest.mark.parametrize('header, expected', [
    ('a=1;b=2; c = 3 ;', {'a': '1', 'b': '2', 'c': '3'}),
    ('a=; b=""', {'a': '', 'b': ''}),
    ('a=b=c', {'a': 'b=c'}),
    ('a=1; a=2', {'a': '2'}),
    # Not a pair
    ('a; ;b=1', {'b': '1'}),
])
def test_cookies_from_string_pairs(header, expected):
    assert Cookies.from_string(header) == expected


@pytest.mark.parametrize('header, expected', [
    # A comma does not separate anything.
    ('a=x,y=z; b=1', {'a': 'x,y=z', 'b': '1'}),
    ('a={"k":1,"l":2}; b=1', {'a': '{"k":1,"l":2}', 'b': '1'}),
    # A quote does not hide the next cookies.
    ('a="x; b=1', {'a': '"x', 'b': '1'}),
    ('a=x"; b=1; c="', {'a': 'x"', 'b': '1', 'c': '"'}),
])
def test_cookies_from_string_separators(header, expected):
    assert Cookies.from_string(header) == expected


@pytest.mark.parametrize('header, expected', [
    (r'a="x\"y\\z"', r'x"y\z'),
    (r'a="x\073y"', 'x;y'),
    ('a=x%3By%20z', 'x;y z'),
    ('a=caf%C3%A9', 'café'),
    # Not escaped
    ('a=100%', '100%'),
    ('a=%zz', '%zz'),
    (r'a="\9\400"', r'\9\400'),
    ('a="x\\"', 'x\\'),
    # Only once
    (r'a="\\073"', r'\073'),
    ('a=%253B', '%3B'),
])
def test_cookies_from_string_unescape(header, expected):
    assert Cookies.from_string(header + '; b=1') == {'a': expected, 'b': '1'}


def test_cookies_from_string_long_header():
    """The clients can send more than 4096 characters."""
    expected = {f'c{i}': 'x' * 1500 for i in range(5)} | {'sid': 'abc'}
    header = '; '.join(f'{name}={value}' for name, value in expected.items())
    assert Cookies.from_string(header) == expected


@pytest.mark.parametrize('name', [
    '', 'a b', 'a;b', 'a=b', 'a,b', 'a"b', 'é', '€', 'a\r\nb', 'a\0'])
@pytest.mark.parametrize('kind', [Cookie, HeaderCookie])
def test_cookies_invalid_name(kind, name):
    cookies = Cookies()
    cookies[name] = kind(name, 'x')
    with pytest.raises(ValueError) as exc:
        list(cookies.as_headers())
    assert str(exc.value) == f'Invalid cookie name: {name!r}.'


@pytest.mark.parametrize('attribute', ['path', 'domain', 'samesite'])
@pytest.mark.parametrize('value', [
    '/; Domain=x.fr', '/;', '/é', '/€', '/\t', '/\x7f', '/\r\nX: y'])
def test_cookies_invalid_attribute(attribute, value):
    cookie = HeaderCookie('a', 'b', **{attribute: value})
    with pytest.raises(ValueError):
        cookie.as_header()


def test_cookies_attribute_modified_later():
    cookie = HeaderCookie('a', 'b')
    cookie.path = '/;'
    with pytest.raises(ValueError):
        cookie.as_header()


def test_cookies_valid_attributes():
    cookie = HeaderCookie(
        '__Host-a.b_c', 'x', path='/a b/%C3%A9,"=:~', domain='x-y.fr')
    assert cookie.as_header() == (
        '__Host-a.b_c=x; Domain=x-y.fr; Path=/a b/%C3%A9,"=:~')
    assert HeaderCookie('a', 'b', path=None).as_header() == 'a=b'


@pytest.mark.parametrize('value, header', [
    ('', 'a=""'), ('b', 'a=b'), ('é', r'a="\303\251"')])
def test_cookie_null_max_age(value, header):
    """This is how a cookie is removed."""
    cookies = Cookies()
    cookies.set('a', value, max_age=0)
    assert list(cookies.as_headers()) == [header + '; Path=/; Max-Age=0']


def test_cookie_without_max_age():
    for cookie in (HeaderCookie('a', 'é'), HeaderCookie('a', 'é', max_age=None)):
        assert cookie.max_age is None
        assert cookie.as_header() == r'a="\303\251"; Path=/'


def test_cookie_max_age_modified_later():
    cookie = HeaderCookie('a', 'b')
    cookie.max_age = 5
    assert cookie.as_header() == 'a=b; Max-Age=5; Path=/'
    cookie.max_age = 0
    assert cookie.as_header() == 'a=b; Path=/; Max-Age=0'
    cookie.max_age = None
    assert cookie.as_header() == 'a=b; Path=/'


def test_cookie_positional_arguments():
    expires = datetime(2030, 1, 1, tzinfo=timezone.utc)
    arguments = 'a', 'b', '/x', 'x.fr', True, True, 5, expires, 'Lax'
    assert str(HeaderCookie(*arguments)) == str(Cookie(*arguments))


@pytest.mark.parametrize('value, header', [
    ('a%20b', 'a=a%2520b'),
    ('%C3%A9', 'a=%25C3%25A9'),
    ('100%', 'a=100%25'),
    ('é%41', r'a="\303\251%2541"'),
])
@pytest.mark.parametrize('kind', [Cookie, HeaderCookie])
def test_cookie_percent_is_read_back(kind, value, header):
    cookies = Cookies()
    cookies['a'] = kind('a', value)
    assert list(cookies.as_headers()) == [header + '; Path=/']
    assert Cookies.from_string(header) == {'a': value}


@pytest.mark.parametrize('kind', [Cookie, HeaderCookie])
def test_cookie_expires_is_written_in_utc(kind):
    cookies = Cookies()
    noon = datetime(2030, 1, 1, 12)
    for tz, hour in (
            (None, 12), (timezone.utc, 12), (timezone(timedelta(hours=5)), 7)):
        cookies['a'] = kind('a', 'b', expires=noon.replace(tzinfo=tz))
        assert list(cookies.as_headers()) == [
            f'a=b; Expires=Tue, 01 Jan 2030 {hour:02}:00:00 GMT; Path=/']


def test_cookies_already_serialized():
    cookies = Cookies()
    cookies['sid'] = 'sid=abc; Path=/; HttpOnly'
    cookies.set('a', 'b')
    assert list(cookies.as_headers()) == [
        'sid=abc; Path=/; HttpOnly', 'a=b; Path=/']

    cookies['sid'] = 'sid=abc\r\nX: y'
    with pytest.raises(ValueError):
        list(cookies.as_headers())
