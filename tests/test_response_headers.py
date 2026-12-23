import copy
import re
import pytest
import hamcrest
from datetime import datetime
from types import MappingProxyType
from kettu.response import ResponseHeaders, UNSET, header_property
from kettu.exceptions import ParsingException
from kettu.headers import (
    Accept, ContentType, Cookie, ETag, ETags, Language, Languages, Link, Links,
    MediaType, text_guard)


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

    with pytest.raises(ValueError):
        headers.links = '/a'

    del headers.links
    assert headers == {}


def test_links_added_one_by_one():
    headers = ResponseHeaders()
    headers.links = '</a>; rel=b'
    headers.add(Link('/style.css', 'preload', type_hint='text/css'))
    headers.add(Links([Link('/c', 'd'), Link('/e', 'f')]))
    assert headers.links == (
        '</a>; rel=b, </style.css>; rel=preload; type="text/css", '
        '</c>; rel=d, </e>; rel=f'
    )

    # An empty list is not merged.
    headers.links = []
    headers.add(Link('/a', 'b'))
    assert headers.links == '</a>; rel=b'

    # An invalid link does not alter the existing ones.
    before = headers.links
    with pytest.raises(ValueError):
        headers.add(Link('/a', 'next', title='a\r\nX: y'))
    assert headers.links == before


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

    with pytest.raises(ValueError):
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
    assert list(headers.items()) == [('x-header', 'test')]
    assert len(headers) == 1

    headers.add('X-Header', 'Another test')
    assert list(headers.items()) == [
        ('x-header', 'test, Another test')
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
        ('set-cookie', 'test="{\'this\': \'is json\'}"; Path=/')
    ]
    assert list(headers) == ['set-cookie']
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
        ('x-header', 'test'),
        ('set-cookie', 'a=b; Path=/'),
        ('set-cookie', 'c=d; Path=/'),
    ]
    # Still a single header name.
    assert list(headers) == ['x-header', 'set-cookie']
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
        ('x-header', 'test'),
        ('x-robots-tag', 'noarchive'),
        ('x-robots-tag', 'google: noindex, nosnippet')
    ])

    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('x-header', 'test'),
            ('x-robots-tag', 'noarchive, google: noindex, nosnippet'),
        )
    )

    headers.add('X-Robots-Tag', 'otherbot: noindex')
    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('x-header', 'test'),
            ('x-robots-tag', ('noarchive, google: noindex, nosnippet, '
                               'otherbot: noindex')),
        )
    )

    assert list(headers) == ['x-header', "x-robots-tag"]


def test_headers_coalescence_with_cookies_no_direct_assignation():
    headers = ResponseHeaders()
    headers.cookies.set('test', "{'this': 'is json'}")
    headers.add('X-Robots-Tag', 'otherbot: noindex')

    hamcrest.assert_that(
        list(headers.items()),
        hamcrest.contains_inanyorder(
            ('x-robots-tag', 'otherbot: noindex'),
            ('set-cookie', 'test="{\'this\': \'is json\'}"; Path=/')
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
    with pytest.raises(ValueError):
        headers['Set-Cookie']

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
        ('x-header', 'c'), ('x-kept', 'b'), ('link', '</old>; rel=next'),
        ('set-cookie', 'a=1; Path=/'), ('set-cookie', 'b=2; Path=/'),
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
        ('x-header', 'a'),
        ('link', '</next>; rel=next'),
        ('set-cookie', 'a=b; Path=/'),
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
    with pytest.raises(ValueError):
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
    assert dict(headers) == {'x-header': 'test', 'set-cookie': cookies}
    assert headers == dict(headers)

    assert headers.pop('Set-Cookie', None) == cookies
    assert not headers.cookies
    assert headers == {'X-Header': 'test'}


def test_set_cookie_can_not_be_added():
    headers = ResponseHeaders()
    headers.cookies.set('a', 'b')
    with pytest.raises(KeyError, match='cookies'):
        headers.add('Set-Cookie', 'c=d')


@pytest.mark.parametrize('first, second, expected', [
    (Link('/a', 'b'), Link('/c', 'd'), ('link', '</a>; rel=b, </c>; rel=d')),
    (MediaType('a', 'b'), Accept.from_string('c/d;q=0.5'),
     ('accept', 'a/b, c/d;q=0.5')),
    (Language('fr'), Languages.from_string('en;q=0.5'),
     ('accept-language', 'fr, en;q=0.5')),
    # These headers have a single value.
    (ETag('a'), ETag('b', weak=True), ('etag', 'W/"b"')),
    (ContentType('a/b'), ContentType('c/d'), ('content-type', 'c/d')),
])
def test_add_header_objects(first, second, expected):
    headers = ResponseHeaders()
    headers.add(first)
    headers.add(second)
    assert list(headers.items()) == [expected]


def test_add_cookies():
    headers = ResponseHeaders()
    headers.add(Cookie('a', '1'))
    headers.add(Cookie('b', '2'))
    # The cookies are merged by name.
    headers.add(Cookie('a', '3'))
    assert headers['Set-Cookie'] == ('a=3; Path=/', 'b=2; Path=/')


def test_add_etags_is_ambiguous():
    # This could be If-Match or If-None-Match.
    with pytest.raises(AttributeError):
        ResponseHeaders().add(ETags([ETag('a')]))


def test_add_custom_header_object():
    class CacheControl:
        header_name = 'Cache-Control'

        def as_header(self):
            return 'no-store'

    headers = ResponseHeaders()
    headers.add(CacheControl())
    assert headers == {'Cache-Control': 'no-store'}


def test_add_without_value():
    headers = ResponseHeaders()
    with pytest.raises(TypeError) as exc:
        headers.add('Vary')
    assert str(exc.value) == "Header 'Vary' has no value."


@pytest.mark.parametrize('name, value, message', [
    ('content_type', 'html', "Invalid Content-Type: 'html'."),
    ('links', '/a', "Invalid Link: '/a'."),
    ('expires', 'tomorrow', "Invalid Expires: 'tomorrow'."),
    ('last_modified', 'today', "Invalid Last-Modified: 'today'."),
    ('location', '/a\nb', "Invalid Location: '/a\\nb'."),
])
def test_invalid_assignment(name, value, message):
    # A ParsingException would be translated into a 400 response.
    headers = ResponseHeaders()
    with pytest.raises(ValueError) as exc:
        setattr(headers, name, value)
    assert not isinstance(exc.value, ParsingException)
    assert str(exc.value) == message
    assert not headers


@pytest.mark.parametrize('name', ['X Y: z', 'X:', 'X,Y', '\xe9', 'X\nY'])
def test_invalid_header_name(name):
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers[name] = 'test'
    with pytest.raises(ValueError):
        headers.add(name, 'test')
    assert not headers


def test_text_guard_as_caster():

    class MyHeaders(ResponseHeaders):
        request_id = header_property(
            'X-Request-ID',
            multiple=False,
            caster=text_guard(re.compile(r'[^\w-]', re.ASCII)))

    headers = MyHeaders()
    headers.request_id = 'abc-123'
    assert headers == {'X-Request-Id': 'abc-123'}
    with pytest.raises(ValueError) as exc:
        headers.request_id = 'a b'
    assert str(exc.value) == "Invalid X-Request-ID: 'a b'."
    assert headers.request_id == 'abc-123'


@pytest.mark.parametrize('name, first, second', [
    ('Access-Control-Allow-Origin', 'https://a.fr', 'https://b.fr'),
    ('Access-Control-Allow-Credentials', 'true', 'true'),
    ('Access-Control-Max-Age', '1', '2'),
    ('Content-Disposition', 'inline', 'attachment'),
    ('Strict-Transport-Security', 'max-age=1', 'max-age=2'),
    ('X-Content-Type-Options', 'nosniff', 'nosniff'),
    ('X-Frame-Options', 'DENY', 'SAMEORIGIN'),
])
def test_add_replaces_single_values(name, first, second):
    headers = ResponseHeaders()
    headers.add(name, first)
    headers.add(name, second)
    assert headers == {name: second}


@pytest.mark.parametrize('name', [
    'Access-Control-Allow-Methods', 'Access-Control-Expose-Headers', 'Allow',
    'Cache-Control', 'Content-Security-Policy', 'Vary', 'WWW-Authenticate',
])
def test_add_merges_lists(name):
    headers = ResponseHeaders()
    headers.add(name, 'a')
    headers.add(name, 'b')
    assert headers[name] == 'a, b'


def test_header_property_multiple():

    class Mixin:
        server = header_property('Server', multiple=True)

    class MyHeaders(Mixin, ResponseHeaders):
        request_id = header_property('X-Request-ID', multiple=False)
        tags = header_property('X-Tag', multiple=True)

    class Child(MyHeaders):
        tags = header_property('X-Tag', multiple=False)

    pairs = [
        ('X-Request-ID', '1'), ('x-request-id', '2'),
        ('X-Tag', 'a'), ('X-Tag', 'b'),
        ('Server', 'a'), ('Server', 'b'),
        ('ETag', '"a"'), ('ETag', '"b"'),
    ]
    headers = MyHeaders(pairs)
    assert headers.request_id == '2'
    assert headers == {
        'X-Request-Id': '2', 'X-Tag': 'a, b', 'Server': 'a, b', 'Etag': '"b"'}

    # A subclass can change its mind, without altering the parents.
    assert Child(pairs).tags == 'b'
    assert MyHeaders(pairs).tags == 'a, b'
    assert ResponseHeaders(pairs) == {
        'X-Request-Id': '1, 2', 'X-Tag': 'a, b', 'Server': 'b', 'Etag': '"b"'}


def test_header_property_multiple_is_explicit():
    with pytest.raises(TypeError):
        header_property('X-Tag')


def test_header_property_invalid_name():
    with pytest.raises(ValueError):
        header_property('X Tag', multiple=True)


def test_header_properties_names():
    for attribute, declared in vars(ResponseHeaders).items():
        if isinstance(declared, header_property):
            # `links` is the only alias.
            expected = 'link' if attribute == 'links' else attribute
            assert declared.name == expected.replace('_', '-')



def test_header_property_custom_add():

    class UniqueValues(header_property):

        def add(self, instance, value):
            existing = instance.get(self.name, '').split(', ')
            if value not in existing:
                super().add(instance, value)

    class MyHeaders(ResponseHeaders):
        vary = UniqueValues('Vary', multiple=True)

    headers = MyHeaders([
        ('Vary', 'Origin'), ('Vary', 'Accept'), ('vary', 'Origin')])
    assert headers.vary == 'Origin, Accept'


def test_assignment_replaces_lists():
    headers = ResponseHeaders()
    headers.cache_control = 'no-store'
    headers.cache_control = 'public'
    assert headers.cache_control == 'public'


def test_names_are_case_insensitive():
    headers = ResponseHeaders({'ETag': '"a"', 'x-tag': 'b'})
    assert dict(headers) == {'etag': '"a"', 'x-tag': 'b'}
    assert headers == {'ETAG': '"a"', 'X-Tag': 'b'}
    assert headers['Etag'] == '"a"'
    assert 'X-TAG' in headers
    del headers['X-tag']
    assert list(headers) == ['etag']
