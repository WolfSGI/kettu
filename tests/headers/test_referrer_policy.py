import pytest
from kettu.response import ResponseHeaders


def test_referrer_policy_property():
    headers = ResponseHeaders()
    assert not headers.referrer_policy

    headers.referrer_policy = 'no-referrer'
    assert headers.referrer_policy == 'no-referrer'
    assert headers['Referrer-Policy'] == 'no-referrer'
    assert list(headers.items()) == [('referrer-policy', 'no-referrer')]

    headers.referrer_policy = None
    assert 'Referrer-Policy' not in headers


def test_referrer_policy_add_keeps_the_fallback_first():
    # A browser uses the last policy that it knows.
    headers = ResponseHeaders()
    headers.add('Referrer-Policy', 'no-referrer')
    headers.add('Referrer-Policy', 'strict-origin-when-cross-origin')
    assert headers.referrer_policy == (
        'no-referrer, strict-origin-when-cross-origin')


def test_referrer_policy_assignment_replaces():
    headers = ResponseHeaders({'Referrer-Policy': 'unsafe-url'})
    headers.referrer_policy = 'same-origin'
    assert headers.referrer_policy == 'same-origin'


def test_referrer_policy_injection():
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.referrer_policy = 'no-referrer\r\nX-Evil: 1'
    assert 'Referrer-Policy' not in headers
