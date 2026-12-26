import pytest
from kettu.cors import CORSPolicy


def test_default_policy():
    policy = CORSPolicy()
    assert list(policy.headers()) == [('Access-Control-Allow-Origin', '*')]
    assert list(policy.preflight(origin='https://a.example')) == [
        ('Access-Control-Allow-Origin', '*')
    ]


def test_full_policy():
    policy = CORSPolicy(
        origin='https://a.example',
        methods=['GET', 'PUT'],
        allow_headers=['X-In'],
        expose_headers=['X-Out'],
        credentials=True,
        max_age=0
    )
    expected = {
        'Access-Control-Allow-Origin': 'https://a.example',
        'Access-Control-Allow-Methods': 'GET, PUT',
        'Access-Control-Allow-Headers': 'X-In',
        'Access-Control-Expose-Headers': 'X-Out',
        'Access-Control-Max-Age': '0',
        'Access-Control-Allow-Credentials': 'true',
    }
    assert dict(policy.headers()) == expected
    assert dict(policy.preflight(origin='https://a.example')) == {
        **expected, 'Vary': 'Origin'
    }


def test_preflight_echoes_the_request():
    policy = CORSPolicy()
    assert dict(policy.preflight(
        origin='https://a.example', acr_method='PUT', acr_headers='X-In'
    )) == {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'PUT',
        'Access-Control-Allow-Headers': 'X-In',
    }


def test_preflight_other_origin():
    policy = CORSPolicy(origin='https://a.example')
    assert list(policy.preflight(origin='https://b.example')) == [
        ('Access-Control-Allow-Origin', 'https://a.example'),
        ('Vary', 'Origin'),
    ]


def test_preflight_without_origin():
    policy = CORSPolicy(origin='https://a.example', methods=['GET'])
    assert list(policy.preflight(acr_method='PUT')) == [
        ('Access-Control-Allow-Methods', 'GET')]


def test_credentials_require_an_explicit_origin():
    with pytest.raises(ValueError) as exc:
        CORSPolicy(credentials=True)
    assert str(exc.value) == 'Credentials require an explicit origin.'

    assert CORSPolicy(origin='https://a.example', credentials=True)
    assert CORSPolicy(credentials=False)
