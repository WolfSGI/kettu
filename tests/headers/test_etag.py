import pytest
from kettu.exceptions import ParsingException
from kettu.headers import ETag, ETags
from kettu.response import ResponseHeaders


def test_etag():
    etag = '"33a64df551425fcc55e4d42a148795d9f25f89d4"'
    e = ETag.from_string(etag)
    assert e == "33a64df551425fcc55e4d42a148795d9f25f89d4"
    assert e.weak is False
    assert e.as_header() == '"33a64df551425fcc55e4d42a148795d9f25f89d4"'

    etag = 'W/"0815"'
    e = ETag.from_string(etag)
    assert e == "0815"
    assert e.weak is True
    assert e.as_header() == 'W/"0815"'


def test_etags_if_match():
    im = ETags.from_string('"33a64df551425fcc55e4d42a148795d9f25f89d4"')
    assert len(im) == 1
    assert im == {ETag("33a64df551425fcc55e4d42a148795d9f25f89d4")}
    assert "33a64df551425fcc55e4d42a148795d9f25f89d4" in im

    im = ETags((ETag("33a64df551425fcc55e4d42a148795d9f25f89d4", weak=True)))
    assert "33a64df551425fcc55e4d42a148795d9f25f89d4" in im

    im = ETags.from_string(
        '"33a64df551425fcc55e4d42a148795d9f25f89d4",' +
        '"ebeb4dbc1362d124452335a71286c21d",' +
        'W/"sdfe7vvc5sf68aaerv85"'
    )
    assert len(im) == 3
    assert im == {
        ETag("33a64df551425fcc55e4d42a148795d9f25f89d4"),
        ETag("ebeb4dbc1362d124452335a71286c21d"),
        ETag("sdfe7vvc5sf68aaerv85", weak=True)
    }
    assert im == {
        "33a64df551425fcc55e4d42a148795d9f25f89d4",
        "ebeb4dbc1362d124452335a71286c21d",
        "sdfe7vvc5sf68aaerv85"
    }


def test_etag_equality():
    etag = ETag('a')
    assert etag == 'a'
    assert not etag != 'a'
    assert etag != 'b'
    assert etag == ETag('a')
    assert not etag != ETag('a')
    assert etag != ETag('a', weak=True)
    assert etag != 3


def test_etag_comparison():
    strong, weak = ETag('a'), ETag('a', weak=True)
    assert strong.compare(strong)
    assert not strong.compare(weak)
    assert not weak.compare(weak)

    assert strong.compare(strong, weak=True)
    assert strong.compare(weak, weak=True)
    assert weak.compare(weak, weak=True)
    assert not strong.compare(ETag('b'), weak=True)


@pytest.mark.parametrize('value, header', [
    ('abc', '"abc"'),
    ('"abc"', '"abc"'),
    ('W/"abc"', 'W/"abc"'),
    (ETag('abc', weak=True), 'W/"abc"'),
])
def test_etag_caster(value, header):
    assert ETag.caster(value) == header


def test_etags_with_commas():
    etags = ETags.from_string('"a,b", W/"c,d" ,"", e')
    assert etags == {
        ETag('a,b'), ETag('c,d', weak=True), ETag(''), ETag('e')
    }
    assert ETags.from_string(etags.as_header()) == etags

    for value in ('', '  ', ',,'):
        with pytest.raises(ParsingException) as exc:
            ETags.from_string(value)
        assert str(exc.value) == 'At least one etag is expected.'


def test_etags_match():
    etags = ETags.from_string('"a", W/"b"')
    assert etags.match(ETag('a'))
    assert not etags.match(ETag('b'))
    assert etags.match(ETag('b'), weak=True)
    assert not etags.match(ETag('c'), weak=True)
    assert not ETags().match(ETag('a'))


def test_etags_wildcard():
    etags = ETags.from_string('*')
    assert etags.match(ETag('a'))
    assert etags.match(ETag('a', weak=True))
    assert etags.as_header() == '*'


def test_etags_caster():
    assert ETags.caster('W/"a"') == 'W/"a"'
    assert ETags.caster(ETags([ETag('a')])) == '"a"'


def test_etags_as_string():
    assert str(ETags([ETag('a', weak=True)])) == 'W/"a"'


@pytest.mark.parametrize('value', [
    'a"b', 'a b', 'a\tb', 'a\r\nX: y', 'a\0', 'a\x7f', 'é', '€'])
@pytest.mark.parametrize('weak', [True, False])
def test_etag_invalid_value(value, weak):
    etag = ETag(value, weak=weak)
    with pytest.raises(ValueError):
        etag.as_header()

    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.etag = value
    with pytest.raises(ValueError):
        headers.add(etag)
    assert 'ETag' not in headers


@pytest.mark.parametrize('value', [
    '', 'a,b', "!#$%&'()*+-./:;<=>?@[\\]^_`{|}~"])
def test_etag_valid_value(value):
    headers = ResponseHeaders()
    headers.etag = value
    assert headers.etag == f'"{value}"'
    assert ETags.from_string(headers.etag) == {ETag(value)}


def test_etag_received_with_an_invalid_value():
    # What a client sends can always be read and displayed.
    etags = ETags.from_string('"a b", "é"')
    assert etags == {ETag('a b'), ETag('é')}
    assert str(ETag('a b')) == '"a b"'
    assert str(ETags([ETag('a b')])) == '"a b"'
