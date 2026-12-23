import pytest
from kettu.response import ResponseHeaders


@pytest.mark.parametrize('value, expected', [
    (0, '0'),
    (60, '60'),
    ('60', '60'),
])
def test_age_property(value, expected):
    headers = ResponseHeaders()
    assert not headers.age

    headers.age = value
    assert headers.age == expected
    assert list(headers.items()) == [('age', expected)]

    headers.age = None
    assert 'Age' not in headers


@pytest.mark.parametrize('value', [-1, 1.5, True, '', 'abc', '60s'])
def test_age_invalid_property(value):
    headers = ResponseHeaders()
    with pytest.raises(ValueError) as exc:
        headers.age = value
    assert str(exc.value) == f'Invalid Age: {value!r}.'
    assert 'Age' not in headers


def test_age_add_replaces():
    headers = ResponseHeaders({'Age': '1'})
    headers.add('Age', '2')
    assert headers.age == '2'
