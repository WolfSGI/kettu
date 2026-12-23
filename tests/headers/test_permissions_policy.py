import pytest
from kettu.response import ResponseHeaders


def test_permissions_policy_property():
    headers = ResponseHeaders()
    assert not headers.permissions_policy

    value = 'geolocation=(self "https://example.com"), camera=()'
    headers.permissions_policy = value
    assert headers.permissions_policy == value
    assert headers['Permissions-Policy'] == value
    assert list(headers.items()) == [('permissions-policy', value)]

    headers.permissions_policy = None
    assert 'Permissions-Policy' not in headers


def test_permissions_policy_add_merges_the_features():
    headers = ResponseHeaders()
    headers.add('Permissions-Policy', 'camera=()')
    headers.add('Permissions-Policy', 'geolocation=(self)')
    assert headers.permissions_policy == 'camera=(), geolocation=(self)'


def test_permissions_policy_assignment_replaces():
    headers = ResponseHeaders({'Permissions-Policy': 'camera=*'})
    headers.permissions_policy = 'camera=()'
    assert headers.permissions_policy == 'camera=()'


def test_permissions_policy_injection():
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.permissions_policy = 'camera=()\r\nX-Evil: 1'
    assert 'Permissions-Policy' not in headers
