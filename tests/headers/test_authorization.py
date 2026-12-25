import pytest
from base64 import b64encode
from kettu.exceptions import ParsingException
from kettu.headers import Authorization, BasicAuthParams, DigestAuthParams


def test_authorization_header():
    auth = Authorization.from_string('Bearer SomeTokenValue')
    assert auth == ('bearer', 'SomeTokenValue')

    auth = Authorization.from_string('  Bearer   SomeTokenValue')
    assert auth == ('bearer', 'SomeTokenValue')

    auth = Authorization.from_string(' Bearer   Some Token Value     ')
    assert auth == ('bearer', 'Some Token Value')


def test_authorization_digest():
    auth = Authorization.from_string("""Digest realm="testrealm@host.com",
               qop="auth,auth-int",
               nonce="dcd98b7102dd2f0e8b11d0f600bfb0c093",
               opaque="5ccc069c403ebaf9f0171e9517f40e41"
    """)
    assert auth == (
        'digest',
        DigestAuthParams(
            realm='testrealm@host.com',
            nonce='dcd98b7102dd2f0e8b11d0f600bfb0c093',
            qop='auth,auth-int',
            opaque='5ccc069c403ebaf9f0171e9517f40e41'
        )
    )

    auth = Authorization.from_string("""Digest username="Mufasa",
               realm="testrealm@host.com",
               nonce="dcd98b7102dd2f0e8b11d0f600bfb0c093",
               uri="/dir/index.html",
               qop=auth,
               nc=00000001,
               cnonce="0a4f113b",
               response="6629fae49393a05397450978507c4ef1",
               opaque="5ccc069c403ebaf9f0171e9517f40e41"
    """)

    assert auth == (
        'digest',
        DigestAuthParams(
            realm='testrealm@host.com',
            username='Mufasa',
            uri="/dir/index.html",
            nonce='dcd98b7102dd2f0e8b11d0f600bfb0c093',
            nc='00000001',
            cnonce='0a4f113b',
            qop='auth',
            response='6629fae49393a05397450978507c4ef1',
            opaque='5ccc069c403ebaf9f0171e9517f40e41'
        )
    )

    auth = Authorization.from_string("""Digest realm="api@example.org",
               qop="auth",
               algorithm=SHA-512-256,
               nonce="5TsQWLVdgBdmrQ0XsxbDODV+57QdFR34I9HAbC/RVvkK",
               opaque="HRPCssKJSGjCrkzDg8OhwpzCiGPChXYjwrI2QmXDnsOS",
               userhash=true
    """)
    assert auth == (
        'digest',
        DigestAuthParams(
            realm='api@example.org',
            algorithm='SHA-512-256',
            nonce='5TsQWLVdgBdmrQ0XsxbDODV+57QdFR34I9HAbC/RVvkK',
            qop='auth',
            opaque='HRPCssKJSGjCrkzDg8OhwpzCiGPChXYjwrI2QmXDnsOS',
            userhash='true'
        )
    )


def test_authorization_digest_unknown_parameters():
    auth = Authorization.from_string(
        'Digest realm="a", foo="b", auth-param=1, uri="/"')
    assert auth.credentials == DigestAuthParams(realm='a', uri='/')


def test_authorization_digest_case_insensitive():
    auth = Authorization.from_string('DIGEST Realm="a", NC=00000001')
    assert auth == ('digest', DigestAuthParams(realm='a', nc='00000001'))


def test_authorization_digest_quoted_values():
    # Neither the commas nor the equal signs are separators in quotes.
    auth = Authorization.from_string(
        'Digest uri="/?a=b, nonce=c", realm="", nonce="abc==",opaque=xyz==')
    assert auth.credentials == DigestAuthParams(
        uri='/?a=b, nonce=c', realm='', nonce='abc==', opaque='xyz=='
    )

    # Escaped quotes do not end the value, which is kept as it is.
    auth = Authorization.from_string(
        r'Digest username="a \"b\", realm=c", realm="d"')
    assert auth.credentials == DigestAuthParams(
        username=r'a \"b\", realm=c', realm='d'
    )


def test_authorization_digest_malformed():
    for value in ('Digest', 'Digest foo', 'Digest ,,=', 'Digest realm="a'):
        assert Authorization.from_string(value).scheme == 'digest'


@pytest.mark.parametrize('credentials', [
    ('Ana', 's3cret'), ('', ''), ('Ana', 'a:b'), ('Zoé', '€')])
def test_basic_credentials(credentials):
    encoded = b64encode(':'.join(credentials).encode()).decode()
    scheme, received = Authorization.from_string(f'Basic {encoded}')
    assert (scheme, received) == ('basic', encoded)
    assert BasicAuthParams.from_string(received) == credentials


@pytest.mark.parametrize('value', [
    '',
    'QW5h',  # no colon
    'QW5hOnMzY3JldA',  # no padding
    'QW5h OnM=',
    'é',
    '/zo=',  # not UTF-8
])
def test_basic_credentials_malformed(value):
    with pytest.raises(ParsingException):
        BasicAuthParams.from_string(value)
