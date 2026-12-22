import pytest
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
    ('1', 1.0), ('1.', 1.0), ('1.0', 1.0), ('1.000', 1.0),
])
@pytest.mark.parametrize('param', ['q', 'Q'])
def test_valid_weights(param, weight, quality):
    parsed = Accept.from_string(f'text/html;{param}={weight}')
    assert parsed[0].quality == quality


@pytest.mark.parametrize('weight', [
    '.5', '2', '1.1', '1.001', '0.1234', '1.0000', '-1', '01', 'abc',
])
def test_invalid_weights(weight):
    with pytest.raises(ValueError):
        Accept.from_string(f'text/html;q={weight}')


def test_null_weight_is_an_exclusion():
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


def test_most_specific_range_takes_precedence():
    accept = Accept.from_string('text/html;q=0.1, text/*;q=0.5, */*')
    assert accept.quality_of('text/html') == 0.1
    assert accept.quality_of('text/plain') == 0.5
    assert accept.quality_of('image/png') == 1.0
    assert accept.negotiate(
        ('text/html', 'text/plain', 'image/png')) == 'image/png'
    assert accept.negotiate(('text/html', 'text/plain')) == 'text/plain'

    accept = Accept.from_string('text/*;q=0, text/html')
    assert accept.negotiate(('text/plain', 'text/html')) == 'text/html'


def test_supported_order_settles_ties():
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
