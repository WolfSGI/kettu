from kettu.constants import (
    EMPTY_STATUSES, REDIRECT_STATUSES, SINGLE_VALUE_HEADERS)


def test_statuses():
    assert not EMPTY_STATUSES & REDIRECT_STATUSES
    assert EMPTY_STATUSES == {100, 101, 102, 103, 204, 205, 304}
    assert REDIRECT_STATUSES == {300, 301, 302, 303, 305, 307, 308}


def test_single_value_headers_format():
    for name in SINGLE_VALUE_HEADERS:
        assert name == name.title()
