import pytest
from kettu.headers import ContentType


def test_content_type():

    header = (
        '''Message/Partial; number=2; total=3; '''
        '''id="oc=jpbe0M2Yt4s@thumper.bellcore.com";'''
    )

    ct = ContentType.from_string(header)
    assert ct.mimetype == "message/partial"
    assert ct.options == {
        'number': '2',
        'total': '3',
        'id': 'oc=jpbe0M2Yt4s@thumper.bellcore.com'
    }

    ct = ContentType.from_string('')
    assert ct.mimetype == ""
    assert ct.options == {}


def test_content_type_as_string():

    header = (
        '''Message/Partial; number=2; total=3; '''
        '''id="oc=jpbe0M2Yt4s@thumper.bellcore.com";'''
    )

    ct = ContentType.from_string(header)
    assert str(ct) == (
        'message/partial;id="oc=jpbe0M2Yt4s@thumper.bellcore.com";'
        'number=2;total=3'
    )
    assert ContentType.from_string(str(ct)) == ct


@pytest.mark.parametrize('value, header', [
    ('utf-8', 'a/b;x=utf-8'),
    ('a b;c', 'a/b;x="a b;c"'),
    ('a=b', 'a/b;x="a=b"'),
    ('', 'a/b;x=""'),
    ('say "hi"', r'a/b;x="say \"hi\""'),
    ('back\\slash', r'a/b;x="back\\slash"'),
    ('trailing\\', r'a/b;x="trailing\\"'),
    ('two\nlines', 'a/b;x="two%0D%0Alines"'),
])
def test_content_type_parameters_roundtrip(value, header):
    ct = ContentType('a/b', {'x': value})
    assert ct.as_header() == header
    assert ContentType.from_string(header).options == {'x': value}


def test_content_type_header_injection():
    ct = ContentType.from_string('a/b; x="1%0D%0ASet-Cookie: a=b"')
    header = ct.as_header()
    assert '\r' not in header
    assert '\n' not in header


def test_content_type_equality():
    ct = ContentType.from_string('text/html; charset=utf-8')
    assert ct == ContentType.from_string('text/html;charset="utf-8"')
    assert ct != ContentType.from_string('text/html; charset=latin-1')
    assert ct != ContentType.from_string('text/html')
    assert ct != ContentType.from_string('text/plain; charset=utf-8')
    # The options are ignored when comparing to a string.
    assert ct == 'text/html'
    assert ct != 'text/plain'
    assert ct != 3


def test_content_type_caster():
    assert ContentType.caster('A/B; c="d"') == 'a/b;c=d'
    assert ContentType.caster(ContentType('a/b', {'c': 'd'})) == 'a/b;c=d'
