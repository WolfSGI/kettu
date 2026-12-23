import pytest
from datetime import datetime, timedelta, timezone
from kettu.response import ResponseHeaders


@pytest.mark.parametrize('value, expected', [
    (0, '0'),
    (60, '60'),
    ('60', '60'),
    (datetime(2026, 1, 1, 12, tzinfo=timezone.utc),
     'Thu, 01 Jan 2026 12:00:00 GMT'),
    (datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=1))),
     'Thu, 01 Jan 2026 11:00:00 GMT'),
    ('Thu, 01 Jan 2026 12:00:00 GMT', 'Thu, 01 Jan 2026 12:00:00 GMT'),
])
def test_retry_after_property(value, expected):
    headers = ResponseHeaders()
    assert not headers.retry_after

    headers.retry_after = value
    assert headers.retry_after == expected
    assert list(headers.items()) == [('retry-after', expected)]

    headers.retry_after = None
    assert 'Retry-After' not in headers


@pytest.mark.parametrize('value', [
    -1, 1.5, True, '', 'abc', '-1', '1.5', '60s', 'tomorrow'])
def test_retry_after_invalid_property(value):
    headers = ResponseHeaders()
    with pytest.raises(ValueError) as exc:
        headers.retry_after = value
    assert str(exc.value) == f'Invalid Retry-After: {value!r}.'
    assert 'Retry-After' not in headers


def test_retry_after_add_replaces():
    headers = ResponseHeaders({'Retry-After': '1'})
    headers.add('Retry-After', '2')
    assert headers.retry_after == '2'
