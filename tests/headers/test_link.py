from kettu.headers.link import Link, Links


def test_simple_link():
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
