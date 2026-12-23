import copy
import pytest
import hamcrest
from datetime import datetime
from types import MappingProxyType
from kettu.response import ResponseHeaders, UNSET
from kettu.exceptions import ParsingException
from kettu.headers import ETag, Link, Links


def test_links_property():
    headers = ResponseHeaders()
    assert headers.links is UNSET
    assert "Link" not in headers

    headers.links = "</a>;rel=next"
    assert headers.links == '</a>; rel=next'
    assert headers == {'Link': '</a>; rel=next'}

    headers.links = Links([
        Link("http://example.com/TheBook/chapter2", "previous"),
        Link("/", "next", anchor="#top"),
    ])
    assert headers['Link'] == (
        '<http://example.com/TheBook/chapter2>; rel=previous, '
        '</>; rel=next; anchor="#top"'
    )
    assert len(headers) == 1

    with pytest.raises(ParsingException):
        headers.links = '/a'

    del headers.links
    assert headers == {}


def test_links_are_merged():
    headers = ResponseHeaders()
    headers.add('Link', '</a>; rel=next')
    headers.add('Link', Link('/b', 'last').as_header())
    assert headers.links == '</a>; rel=next, </b>; rel=last'


def test_location_property():
    headers = ResponseHeaders()
    assert headers.location is UNSET
    headers.location = "/somepath"
    assert headers.location == '/somepath'
    assert headers == {
        'Location': '/somepath'
    }

    # location assignment encodes the url.
    headers.location = "http://search.co.uk/my query?param=песец"
    encoded = (
        "http://search.co.uk/my%20query"
        "?param=%D0%BF%D0%B5%D1%81%D0%B5%D1%86"
    )
    assert headers.location == encoded
    assert len(headers) == 1

    # What is already encoded is kept.
    headers.location = encoded
    assert headers.location == encoded

    # The mapping gives a full control on the value.
    headers['Location'] = '/my query'
    assert headers.location == '/my query'


def test_etag_property():
    headers = ResponseHeaders()
    assert headers.etag is UNSET
    headers.etag = "whatever"
    assert headers.etag == '"whatever"'
    assert headers == {
        'Etag': '"whatever"'
    }
    del headers.etag
    assert headers == {}

    headers.etag = "whatever"
    headers.etag = "however"
    assert headers == {
        'Etag': '"however"'
    }

    headers.etag = ETag("some value", weak=True)
    assert headers.etag == 'W/"some value"'


def test_content_type_property():
    headers = ResponseHeaders()
    assert headers.content_type is UNSET
    headers.content_type = "application/json"
    assert headers.content_type == "application/json"
    assert headers == {
        'Content-Type': "application/json"
    }
    del headers.content_type
    assert headers == {}

    headers.content_type = "text/plain"
    headers.content_type = "text/html; charset=UTF-8"
    assert headers == {
        'Content-Type': "text/html;charset=UTF-8"
    }

    with pytest.raises(ParsingException):
        headers.content_type = "html"


def test_expires_property():
    headers = ResponseHeaders()
    assert headers.expires is UNSET
    headers.expires = datetime(2024, 4, 4, 18, 7, 00)
    assert headers.expires == "Thu, 04 Apr 2024 18:07:00 GMT"
    assert headers == {
        'Expires': "Thu, 04 Apr 2024 18:07:00 GMT"
    }
    assert len(headers) == 1
    del headers.expires
    assert headers == {}
    assert len(headers) == 0


def test_last_modified_property():
    headers = ResponseHeaders()
    assert headers.last_modified is UNSET
    headers.last_modified = datetime(2024, 4, 4, 18, 7, 00)
    assert headers.last_modified == "Thu, 04 Apr 2024 18:07:00 GMT"
    assert headers == {
        'Last-Modified': "Thu, 04 Apr 2024 18:07:00 GMT"
    }
    assert len(headers) == 1
    del headers.last_modified
    assert headers == {}
    assert len(headers) == 0


def test_empty_headers():
    headers = ResponseHeaders()
    assert list(headers.items()) == []
    assert len(headers) == 0


def test_add_headers():
    headers = ResponseHeaders({'X-Header': 'test'})
    assert list(headers.items()) == [('X-Header', 'test')]
    assert len(headers) == 1

    headers.add('X-Header', 'Another test')
    assert list(headers.items()) == [
        ('X-Header', 'test, Another test')
    ]
    assert len(headers) == 1


def test_headers_idempotency():
    headers = ResponseHeaders({'X-Header': 'test'})
    assert ResponseHeaders(headers) is headers


def test_headers_update():
    headers = ResponseHeaders({'X-Header': 'test'})
    headers.update({'X-Header': 'foo'})
    assert headers["x-header"] == "foo"

    headers.update({'Whatever': '1'})
    assert headers["whatever"] == "1"


def test_response_cookies():
    headers = ResponseHeaders()
    assert len(headers) == 0
    assert "Set-Cookies" not in headers

    headers.cookies.set('test', "{'this': 'is json'}")
    assert len(headers) == 1
    assert 'test' in headers.cookies
    assert list(headers.items()) == [
        ('Set-Cookie', 'test="{\'this\': \'is json\'}"; Path=/')
    ]
    assert list(headers) == ['Set-Cookie']
    assert "Set-Cookie" in headers

    del headers["Set-Cookie"]
    assert len(headers) == 0
    assert list(headers.items()) == []
    assert list(headers) == []


def test_multiple_cookies_are_not_folded():
    headers = ResponseHeaders({'X-Header': 'test'})
    headers.cookies.set('a', 'b')
    headers.cookies.set('c', 'd')
    assert list(headers.items()) == [
        ('X-Header', 'test'),
        ('Set-Cookie', 'a=b; Path=/'),
        ('Set-Cookie', 'c=d; Path=/'),
    ]
    # Still a single header name.
    assert list(headers) == ['X-Header', 'Set-Cookie']
    assert len(headers) == 2


def test_headers_equality_with_cookies():
    first = ResponseHeaders()
    first.cookies.set('a', 'b')
    first.cookies.set('c', 'd')

    second = ResponseHeaders()
    second.cookies.set('c', 'd')
    second.cookies.set('a', 'b')
    assert first == second

    second.cookies.set('a', 'other')
    assert first != second
    assert first != {'Set-Cookie': 'c=d; Path=/'}


def test_headers_init():
    """Coalescence of headers does NOT garanty order of headers.
    It garanties the order of the header values, though.
    """
    headers = ResponseHeaders([
        ('X-Header', 'test'),
        ('X-Robots-Tag', 'noarchive'),
        ('X-Robots-Tag', 'google: noindex, nosnippet')
    ])

    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('X-Header', 'test'),
            ('X-Robots-Tag', 'noarchive, google: noindex, nosnippet'),
        )
    )

    headers.add('X-Robots-Tag', 'otherbot: noindex')
    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('X-Header', 'test'),
            ('X-Robots-Tag', ('noarchive, google: noindex, nosnippet, '
                               'otherbot: noindex')),
        )
    )

    assert list(headers) == ['X-Header', "X-Robots-Tag"]


def test_headers_coalescence_with_cookies_no_direct_assignation():
    headers = ResponseHeaders()
    headers.cookies.set('test', "{'this': 'is json'}")
    headers.add('X-Robots-Tag', 'otherbot: noindex')

    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('X-Robots-Tag', 'otherbot: noindex'),
            ('Set-Cookie', 'test="{\'this\': \'is json\'}"; Path=/')
        )
    )

    with pytest.raises(KeyError):
        headers.add('Set-Cookie', 'other=foobar')


def test_unset_is_false():
    headers = ResponseHeaders()
    assert not headers.location
    assert repr(headers.location) == 'UNSET'


def test_property_set_to_none():
    headers = ResponseHeaders()
    headers.etag = None
    assert headers.etag is UNSET

    headers.etag = 'abc'
    headers.etag = None
    assert headers.etag is UNSET


def test_weak_etag_as_string():
    headers = ResponseHeaders()
    headers.etag = 'W/"abc"'
    assert headers.etag == 'W/"abc"'


def test_cookies_and_links_in_mapping():
    headers = ResponseHeaders({'X-Header': 'test'})
    headers.cookies.set('a', 'b')
    headers.cookies.set('c', 'd')
    headers.links = '</next>; rel=next'

    assert list(headers.values()) == [
        'test', '</next>; rel=next', 'a=b; Path=/', 'c=d; Path=/'
    ]
    assert headers['link'] == '</next>; rel=next'

    assert headers['set-cookie'] == ('a=b; Path=/', 'c=d; Path=/')

    # The cookies are only written through the attribute.
    with pytest.raises(KeyError, match='cookies'):
        headers['Set-Cookie'] = 'a=b'

    headers.clear()
    assert not headers
    assert list(headers.items()) == []
    with pytest.raises(KeyError):
        headers['Link']


@pytest.mark.parametrize('value', ['a\r\nX: y', 'a\nX: y', 'a\rb', 'a\0b'])
def test_no_header_injection(value):
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers['X-Header'] = value
    with pytest.raises(ValueError):
        headers[value] = 'test'
    with pytest.raises(ValueError):
        headers.add('X-Header', value)
    with pytest.raises(ValueError):
        headers.location = value
    with pytest.raises(ValueError):
        ResponseHeaders({'X-Header': value})
    assert not headers

    headers.cookies.set('a', 'b', path=value)
    with pytest.raises(ValueError):
        list(headers.items())

    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.links = [Link('/', 'next', title=value)]
    assert not headers


def test_headers_from_iterables():
    pairs = [('X-Header', 'a'), ('X-Header', 'b'), ('X-Other', 'c')]
    expected = {'X-Header': 'a, b', 'X-Other': 'c'}
    assert ResponseHeaders(pairs) == expected
    assert ResponseHeaders(tuple(pairs)) == expected
    assert ResponseHeaders(pair for pair in pairs) == expected
    assert ResponseHeaders(MappingProxyType(expected)) == expected


def test_headers_subclass():

    class MyHeaders(ResponseHeaders):
        pass

    headers = ResponseHeaders({'X-Header': 'test'})
    headers.cookies.set('a', 'b')
    headers.links = '</next>; rel=next'

    copied = MyHeaders(headers)
    assert isinstance(copied, MyHeaders)
    assert copied == headers

    copied.clear()
    assert len(headers) == 3


def test_update_with_headers():
    headers = ResponseHeaders({'X-Header': 'a', 'X-Kept': 'b'})
    headers.cookies.set('a', '1')
    headers.cookies.set('b', '1')
    headers.links = '</old>; rel=next'

    other = ResponseHeaders({'X-Header': 'c'})
    other.cookies.set('b', '2')
    headers.update(other)
    assert list(headers.items()) == [
        ('X-Header', 'c'), ('X-Kept', 'b'), ('Link', '</old>; rel=next'),
        ('Set-Cookie', 'a=1; Path=/'), ('Set-Cookie', 'b=2; Path=/'),
    ]

    other.links = '</new>; rel=next'
    headers.update(other)
    assert headers.links == '</new>; rel=next'


def test_update_with_other_types():
    headers = ResponseHeaders()
    headers.update()
    headers.update([('X-A', 'a')])
    headers.update({'X-B': 'b'}, expires='c')
    assert headers == {'X-A': 'a', 'X-B': 'b', 'Expires': 'c'}


@pytest.mark.parametrize('copier', [ResponseHeaders.copy, copy.copy])
def test_copy(copier):
    headers = ResponseHeaders({'X-Header': 'a'})
    headers.cookies.set('a', 'b')
    headers.links = '</next>; rel=next'
    copied = copier(headers)
    assert copied == headers
    assert copied is not headers

    copied['X-Header'] = 'b'
    copied.cookies.set('c', 'd')
    copied.links = '</last>; rel=last'
    assert list(headers.items()) == [
        ('X-Header', 'a'),
        ('Link', '</next>; rel=next'),
        ('Set-Cookie', 'a=b; Path=/'),
    ]


def test_single_value_headers_are_not_merged():
    headers = ResponseHeaders([
        ('Content-Type', 'text/html'),
        ('content-type', 'text/plain'),
        ('ETag', '"a"'),
        ('ETag', '"b"'),
        ('Vary', 'Accept'),
        ('Vary', 'Origin'),
    ])
    assert headers == {
        'Content-Type': 'text/plain',
        'Etag': '"b"',
        'Vary': 'Accept, Origin'
    }


@pytest.mark.parametrize('name', ['expires', 'last_modified'])
def test_dates_as_strings(name):
    headers = ResponseHeaders()
    setattr(headers, name, 'Wed, 21 Oct 2015 09:28:00 +0200')
    assert getattr(headers, name) == 'Wed, 21 Oct 2015 07:28:00 GMT'
    with pytest.raises(ParsingException):
        setattr(headers, name, 'tomorrow')


def test_set_cookie_in_mapping():
    headers = ResponseHeaders({'X-Header': 'test'})
    assert headers.get('Set-Cookie') is None
    with pytest.raises(KeyError):
        headers['Set-Cookie']
    with pytest.raises(KeyError):
        del headers['Set-Cookie']

    headers.cookies.set('a', 'b')
    headers.cookies.set('c', 'd')
    cookies = ('a=b; Path=/', 'c=d; Path=/')
    assert headers.get('Set-Cookie') == cookies
    assert dict(headers) == {'X-Header': 'test', 'Set-Cookie': cookies}
    assert headers == dict(headers)

    assert headers.pop('Set-Cookie', None) == cookies
    assert not headers.cookies
    assert headers == {'X-Header': 'test'}


def test_set_cookie_can_not_be_added():
    headers = ResponseHeaders()
    headers.cookies.set('a', 'b')
    with pytest.raises(KeyError, match='cookies'):
        headers.add('Set-Cookie', 'c=d')
