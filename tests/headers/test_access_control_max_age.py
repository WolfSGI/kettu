import pytest
from kettu.cors import CORSPolicy
from kettu.response import ResponseHeaders


INVALID = [-1, 1.5, True, '', 'abc', '60s']


@pytest.mark.parametrize('value, expected', [
    (0, '0'),
    (60, '60'),
    ('60', '60'),
])
def test_access_control_max_age_property(value, expected):
    headers = ResponseHeaders()
    assert not headers.access_control_max_age

    headers.access_control_max_age = value
    assert headers.access_control_max_age == expected
    assert list(headers.items()) == [('access-control-max-age', expected)]

    headers.access_control_max_age = None
    assert 'Access-Control-Max-Age' not in headers


@pytest.mark.parametrize('value', INVALID)
def test_access_control_max_age_invalid_property(value):
    headers = ResponseHeaders()
    with pytest.raises(ValueError) as exc:
        headers.access_control_max_age = value
    assert str(exc.value) == f'Invalid Access-Control-Max-Age: {value!r}.'
    assert 'Access-Control-Max-Age' not in headers


def test_access_control_max_age_add_replaces():
    headers = ResponseHeaders({'Access-Control-Max-Age': '1'})
    headers.add('Access-Control-Max-Age', '2')
    assert headers.access_control_max_age == '2'


@pytest.mark.parametrize('value', [0, 60])
def test_access_control_max_age_policy(value):
    policy = CORSPolicy(max_age=value)
    expected = ('Access-Control-Max-Age', str(value))
    assert expected in list(policy.headers())
    assert expected in list(policy.preflight())


@pytest.mark.parametrize('value', INVALID)
def test_access_control_max_age_invalid_policy(value):
    with pytest.raises(ValueError) as exc:
        CORSPolicy(max_age=value)
    assert str(exc.value) == f'Invalid max_age: {value!r}.'
