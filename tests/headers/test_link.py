import pytest
from kettu.exceptions import ParsingException
from kettu.headers.link import Link, Links


def test_link_simple():
    link = Link("http://example.com/TheBook/chapter2", "previous")
    assert link.as_header() == (
        "<http://example.com/TheBook/chapter2>; rel=previous"
    )
    parsed_link = link.from_string(link.as_header())
    assert link == parsed_link

    link = Link("/", "http://example.net/foo")
    assert link.as_header() == '</>; rel="http://example.net/foo"'
    parsed_link = link.from_string(link.as_header())
    assert link == parsed_link

    link = Link("/terms", "copyright", anchor="#foo")
    assert link.as_header() == '</terms>; rel=copyright; anchor="#foo"'
    parsed_link = link.from_string(link.as_header())
    assert link == parsed_link


def test_links():
    value = (
        "<http://example.com/TheBook/chapter2>; rel=previous,"
        '</terms>; rel=copyright; anchor="#foo"'
    )
    links = Links.from_string(value)
    assert len(links) == 2
    assert links == [
        Link("http://example.com/TheBook/chapter2", "previous"),
        Link("/terms", "copyright", anchor="#foo")
    ]


def test_link_equality():
    link = Link("/a", "next", title="A", hreflang=["fr", "en"], foo="bar")
    same = Link("/a", "next", title="A", hreflang=["fr", "en"], foo="bar")
    assert link == same
    assert hash(link) == hash(same)
    assert len({link, same}) == 1

    assert link != Link("/a", "next")
    assert Link("/a", "next") != Link("/b", "next")
    assert Link("/a", "next") != Link("/a", "previous")
    assert Link("/a", "next") != Link("/a", "next", foo="bar")
    assert Link("/a", "next") != "/a"
    assert Links([Link("/a", "next")]) != Links([Link("/b", "next")])


@pytest.mark.parametrize('link, header', [
    (Link('/a?p=1&q=2#f', 'next'), '</a?p=1&q=2#f>; rel=next'),
    (Link('/a%20b,c;d', 'next'), '</a%20b,c;d>; rel=next'),
    (Link('/a', 'next last'), '</a>; rel="next last"'),
    (Link('/a', 'next', title='a, b; c=d'),
     '</a>; rel=next; title="a, b; c=d"'),
    (Link('/a', 'next', title='say "hi" \\o/'),
     r'</a>; rel=next; title="say \"hi\" \\o/"'),
    (Link('/a', 'next', title=''), '</a>; rel=next; title=""'),
    (Link('/a', 'next', title_star=('fr', 'été, "déjà"')),
     "</a>; rel=next; title*=UTF-8'fr'"
     "%C3%A9t%C3%A9%2C%20%22d%C3%A9j%C3%A0%22"),
    (Link('/a.css', 'preload', type_hint='text/css'),
     '</a.css>; rel=preload; type="text/css"'),
    (Link('/a', 'alternate', hreflang='fr'),
     '</a>; rel=alternate; hreflang=fr'),
    (Link('/a', 'alternate', hreflang=['fr', 'en']),
     '</a>; rel=alternate; hreflang=fr; hreflang=en'),
    (Link('/a', 'next', anchor='/b?c=d#e'),
     '</a>; rel=next; anchor="/b?c=d#e"'),
    (Link('/a', 'preload', crossorigin='anonymous'),
     '</a>; rel=preload; crossorigin'),
    (Link('/a', 'preload', crossorigin='use-credentials'),
     '</a>; rel=preload; crossorigin="use-credentials"'),
    (Link('/a', 'preload', foo='bar', note='a b', nopush=None),
     '</a>; rel=preload; foo=bar; note="a b"; nopush'),
])
def test_link_roundtrip(link, header):
    assert link.as_header() == header
    assert Link.from_string(header) == link


def test_link_encoded_target():
    assert Link('/é t"é>', 'next').as_header() == (
        '</%C3%A9%20t%22%C3%A9%3E>; rel=next')


def test_links_roundtrip():
    links = Links([
        Link('/a,b', 'next', title='c, <d>; rel=e'),
        Link('/f', 'preload', type_hint='text/css', nopush=None),
    ])
    assert Links.from_string(links.as_header()) == links
    assert Links.from_string('') == []
    assert Links.from_string(' , </a>;rel=b,, ') == [Link('/a', 'b')]


def test_link_parameters_parsing():
    link = Link.from_string(
        '</a>;REL = "next";rel=last; type=text/css; crossorigin=""')
    assert link == Link(
        '/a', 'next', type_hint='text/css', crossorigin='anonymous')

    # The names of our own attributes are ordinary extensions.
    link = Link.from_string('</a>; rel=b; target=c; self=d; type_hint=e')
    assert link.target == '/a'
    assert link.type_hint is None
    assert link.extensions == {'target': 'c', 'self': 'd', 'type_hint': 'e'}


@pytest.mark.parametrize('header', [
    '/a; rel=b',
    '</a>',
    '</a>; title=b',
    '</a>; rel',
    '</a; rel=b',
    '</a> rel=b',
    '</a>; rel="b',
    "</a>; rel=b; title*=foo",
    "</a>; rel=b; title*=nope'fr'foo",
    "</a>; rel=b; title*=ISO-8859-1'fr'%E9",
    "</a>; rel=b; title*=UTF-8'fr'%FF",
])
def test_link_malformed(header):
    with pytest.raises(ParsingException):
        Link.from_string(header)
    with pytest.raises(ParsingException):
        Links.from_string(header)


@pytest.mark.parametrize('charset', ['UTF-8', 'utf-8'])
def test_link_extended_title(charset):
    link = Link.from_string(f"</a>; rel=b; title*={charset}'fr'%C3%A9t%C3%A9")
    assert link.title_star == ('fr', 'été')


def test_link_expects_a_single_one():
    for header in ('', '</a>; rel=b, </c>; rel=d'):
        with pytest.raises(ParsingException):
            Link.from_string(header)


def test_link_unknown_crossorigin():
    with pytest.raises(ValueError):
        Link('/a', 'b', crossorigin='foo').as_header()


def test_link_lone_percent():
    assert Link('/100%', 'next').as_header() == '</100%25>; rel=next'


def test_links_as_string():
    links = Links([Link('/a', 'next', title='b')])
    assert str(links) == str(links[0]) == '</a>; rel=next; title="b"'
    assert repr(links) == '[<Link: /a; rel=next>]'

    # This link can not be serialized.
    assert repr(Link('/a', 'b', crossorigin='c')) == '<Link: /a; rel=b>'
