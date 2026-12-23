import pytest
from kettu.response import ResponseHeaders


@pytest.mark.parametrize('value', [
    '"cookies"',
    '"cache", "cookies"',
    '"cache","cookies"',
    '"*"',
])
def test_clear_site_data_property(value):
    headers = ResponseHeaders()
    assert not headers.clear_site_data

    headers.clear_site_data = value
    assert headers.clear_site_data == value
    assert headers['Clear-Site-Data'] == value
    assert list(headers.items()) == [('clear-site-data', value)]

    headers.clear_site_data = None
    assert 'Clear-Site-Data' not in headers


@pytest.mark.parametrize('value', [
    'cookies',
    '*',
    '"cache", cookies',
    '"cache" "cookies"',
    '"cookies',
    '"cookies",',
    '',
])
def test_clear_site_data_requires_quotes(value):
    # A browser would not clear anything, without any error.
    headers = ResponseHeaders()
    with pytest.raises(ValueError, match='Invalid Clear-Site-Data'):
        headers.clear_site_data = value
    assert 'Clear-Site-Data' not in headers


def test_clear_site_data_add_merges_the_types():
    headers = ResponseHeaders()
    headers.add('Clear-Site-Data', '"cache"')
    headers.add('Clear-Site-Data', '"cookies"')
    assert headers.clear_site_data == '"cache", "cookies"'


def test_clear_site_data_injection():
    headers = ResponseHeaders()
    with pytest.raises(ValueError):
        headers.clear_site_data = '"cookies\r\nX-Evil: 1"'
    assert 'Clear-Site-Data' not in headers
