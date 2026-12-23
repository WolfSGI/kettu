import pytest
from kettu.exceptions import ParsingException
from kettu.headers import Accept, ContentType, MediaType


def test_accept():
    accept = Accept.from_string(
        "text/html, application/xhtml+xml, application/xml;q=0.9, */*;q=0.8"
    )
    assert len(accept) == 4
    assert accept == (
        "text/html", "application/xhtml+xml", "application/xml", "*/*"
    )

    accept = Accept.from_string("text/*, text/html")
    assert len(accept) == 2
    assert accept == ("text/html", "text/*")

    accept = Accept.from_string(
        "application/json;q=0.8, text/html;q=0.7, text/*;q=0.5")
    assert accept.negotiate(('application/json', 'text/html')) == (
        'application/json'
    )
    assert accept.negotiate(('text/plain',)) == 'text/plain'
    assert accept.negotiate(('image/jpg',)) is None


@pytest.mark.parametrize('weight, quality', [
    ('0', 0.0), ('0.', 0.0), ('0.000', 0.0), ('0.5', 0.5), ('0.555', 0.555),
    ('.5', 0.5), ('1', 1.0), ('1.', 1.0), ('1.0', 1.0), ('1.000', 1.0),
])
@pytest.mark.parametrize('param', ['q', 'Q'])
def test_accept_valid_weights(param, weight, quality):
    parsed = Accept.from_string(f'text/html;{param}={weight}')
    assert parsed[0].quality == quality


@pytest.mark.parametrize('weight', [
    '.', '2', '1.1', '1.001', '0.1234', '1.0000', '-1', '01', 'abc',
])
def test_accept_invalid_weights(weight):
    with pytest.raises(ValueError):
        Accept.from_string(f'text/html;q={weight}')


def test_accept_java_default():
    # Neither '*' nor '.2' are valid.
    accept = Accept.from_string(
        'text/html, image/gif, image/jpeg, *; q=.2, */*; q=.2')
    assert accept.quality_of('text/html') == 1
    assert accept.quality_of('application/json') == 0.2


def test_accept_null_weight_is_an_exclusion():
    accept = Accept.from_string('application/json;q=0, text/html;q=1')
    assert accept == ('text/html', 'application/json')
    assert accept.quality_of('application/json') == 0
    assert accept.negotiate(('application/json', 'text/html')) == 'text/html'
    assert accept.negotiate(('application/json',)) is None

    accept = Accept.from_string('text/html;q=0, */*')
    assert accept.negotiate(('text/html', 'text/plain')) == 'text/plain'
    assert accept.negotiate(('text/html',)) is None

    # A valid header that accepts nothing.
    accept = Accept.from_string('*/*;q=0')
    assert accept.negotiate(('text/html',)) is None


def test_accept_most_specific_range_takes_precedence():
    accept = Accept.from_string('text/html;q=0.1, text/*;q=0.5, */*')
    assert accept.quality_of('text/html') == 0.1
    assert accept.quality_of('text/plain') == 0.5
    assert accept.quality_of('image/png') == 1.0
    assert accept.negotiate(
        ('text/html', 'text/plain', 'image/png')) == 'image/png'
    assert accept.negotiate(('text/html', 'text/plain')) == 'text/plain'

    accept = Accept.from_string('text/*;q=0, text/html')
    assert accept.negotiate(('text/plain', 'text/html')) == 'text/html'


def test_accept_supported_order_settles_ties():
    accept = Accept.from_string('*/*')
    assert accept.negotiate(('text/plain', 'text/html')) == 'text/plain'
    assert accept.negotiate(()) is None


def test_mediatype_equality():
    html = MediaType.from_string('text/html')
    assert html == MediaType.from_string('text/html')
    assert html != MediaType.from_string('image/png')
    assert html != MediaType.from_string('text/html;level=1')
    assert html == ContentType.from_string('text/html')
    assert html != ContentType.from_string('image/png')
    assert html == 'text/html'
    assert html != 'image/png'
    assert (html == 3) is False


def test_mediatype_quality():
    media = MediaType('text', 'html', {'level': '1'}, 0.5)
    assert media.as_header() == 'text/html;level=1;q=0.5'
    assert MediaType('text', 'html', {}).as_header() == 'text/html'
    assert MediaType('text', 'html', {}, 0).as_header() == 'text/html;q=0'
    assert MediaType('text', 'html', {}, 0.001).as_header() == (
        'text/html;q=0.001')

    # The quality is not an option of the media type.
    media = MediaType.from_string('text/html;q=0.250;level=1')
    assert media.options == {'level': '1'}
    assert media.quality == 0.25
    assert media.as_header() == 'text/html;level=1;q=0.25'
    assert media == MediaType.from_string('text/html;level=1;q=0.25')


def test_accept_main_type_is_not_a_pattern():
    for value in ('te*/*', 'tex/*'):
        accept = Accept.from_string(value)
        assert accept.negotiate(('text/html',)) is None
    assert Accept.from_string('text/*').negotiate(('text/html',))
    assert not Accept.from_string('text/*').negotiate(('textual/html',))


def test_accept_commas_in_quotes():
    accept = Accept.from_string(r'a/b;x="1,2";q=0.5 ,, c/d;y="\",", e/f')
    assert accept == ('c/d', 'e/f', 'a/b')
    assert accept[0].options == {'y': '",'}
    assert accept[2].options == {'x': '1,2'}
    assert Accept.from_string(accept.as_header()) == accept

    # The quoted string is not terminated.
    assert Accept.from_string('a/b, c/d;x="1, e/f') == ('a/b', 'c/d')


def test_mediatype_abbreviated_wildcard():
    # Sent by the default client of java.
    assert MediaType.from_string('*').as_header() == '*/*'
    accept = Accept.from_string('image/gif, *; q=0.2')
    assert accept.quality_of('text/html') == 0.2


def test_accept_negotiation_with_instances():
    html = MediaType('text', 'html', {'level': '1'})
    json = ContentType('application/json', {'charset': 'utf-8'})
    # The candidate itself is returned, with its options.
    accept = Accept.from_string('text/html;q=0.5, application/*')
    assert accept.negotiate((html, json)) is json
    assert accept.negotiate((html,)) is html


@pytest.mark.parametrize('value, message', [
    ('', 'At least one media type is expected.'),
    (' , ', 'At least one media type is expected.'),
    ('*/html', 'Media type is malformed.'),
    ('text', 'Media type is malformed.'),
    ('text/', 'Media type is malformed.'),
    (';q=1', 'Media type is malformed.'),
    ('/html', 'Media type is malformed.'),
    ('a/b/c', 'Media type is malformed.'),
    ('a b/c', 'Media type is malformed.'),
    ('[t]ext/*', 'Media type is malformed.'),
    ('text/html, a/b/c', 'Media type is malformed.'),
    ('a/b;q=2', 'Media type quality is malformed.'),
])
def test_accept_malformed(value, message):
    with pytest.raises(ParsingException) as exc:
        Accept.from_string(value)
    assert str(exc.value) == message


def test_mediatype_caster():
    assert MediaType.caster('A/B; q=0.5') == 'a/b;q=0.5'
    assert MediaType.caster(MediaType('a', 'b', {}, 0.5)) == 'a/b;q=0.5'


def test_accept_caster():
    assert Accept.caster('a/b;q=0.5, C/D') == 'c/d,a/b;q=0.5'
    assert Accept.caster(Accept.from_string('a/b, c/d')) == 'a/b,c/d'


@pytest.mark.parametrize('accept', ['text/html', 'text/*', '*/*'])
@pytest.mark.parametrize('candidate', [
    'text/html; charset=utf-8',
    'text/html;charset=utf-8',
    'Text/HTML',
    ContentType('text/html', {'charset': 'utf-8'}),
])
def test_accept_candidate_with_parameters(accept, candidate):
    accept = Accept.from_string(accept)
    # The candidate is returned as it was given.
    assert accept.negotiate([candidate, 'image/png']) is candidate
    assert accept.quality_of(candidate) == 1


def test_accept_excluded_candidate_with_parameters():
    accept = Accept.from_string('text/html;q=0, */*;q=0.5')
    assert accept.quality_of('text/html; charset=utf-8') == 0
    assert accept.negotiate(['text/html; charset=utf-8']) is None


@pytest.mark.parametrize('candidate, quality', [
    ('text/html;level=1', 1),
    ('text/html', 0.7),
    ('text/plain', 0.3),
    ('image/jpeg', 0.5),
    ('text/html;level=2', 0.4),
    ('text/html;level=3', 0.7),
])
def test_accept_parameters_precedence(candidate, quality):
    # The example of RFC 9110 § 12.5.1.
    accept = Accept.from_string(
        'text/*;q=0.3, text/html;q=0.7, text/html;level=1, '
        'text/html;level=2;q=0.4, */*;q=0.5'
    )
    assert accept.quality_of(candidate) == quality


def test_accept_negotiation_with_parameters():
    accept = Accept.from_string('text/plain;version=2, text/plain;q=0.5')
    assert accept.negotiate(
        ['text/plain', 'text/plain;version=1', 'text/plain; version=2']
    ) == 'text/plain; version=2'

    accept = Accept.from_string('text/plain;version=2')
    assert accept.negotiate(['text/plain', 'text/plain;version=1']) is None


@pytest.mark.parametrize('candidate', [
    'application/json', 'application/json;charset=latin-1'])
def test_accept_charset_is_not_required(candidate):
    accept = Accept.from_string('application/json;charset=utf-8')
    assert accept.negotiate([candidate]) == candidate


def test_accept_as_key():
    first = Accept.from_string('text/html, */*;q=0.5')
    second = Accept.from_string('*/*;q=0.5, text/html')
    assert len({first, second}) == 1


def test_mediatype_equality_with_quality():
    assert MediaType('a', 'b', {}, 0.5) == MediaType('a', 'b', {}, 0.5)
    assert MediaType('a', 'b', {}, 0.5) != MediaType('a', 'b', {})
    # The other types have no quality to compare.
    assert MediaType('a', 'b', {}, 0.5) == ContentType('a/b', {})
    assert MediaType('a', 'b', {}, 0.5) == 'a/b'
    assert Accept.from_string('a/b;q=0') != Accept.from_string('a/b')


def test_accept_as_string():
    accept = Accept.from_string('text/html, */*;q=0.5')
    assert str(accept) == accept.as_header() == 'text/html,*/*;q=0.5'
    assert repr(accept) == '(<MediaType: text/html>, <MediaType: */*;q=0.5>)'


def test_mediatype_without_options():
    media = MediaType('text', 'html', quality=0.5)
    assert media == MediaType.from_string('text/html;q=0.5')
    assert media.options == {}


def test_accept_invalid_candidate():
    # A ParsingException would be translated into a 400 response.
    accept = Accept.from_string('text/html')
    for method in (accept.quality_of, lambda c: accept.negotiate([c])):
        with pytest.raises(ValueError) as exc:
            method('html')
        assert not isinstance(exc.value, ParsingException)
        assert str(exc.value) == "Invalid content type: 'html'."
