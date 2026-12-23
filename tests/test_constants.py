from kettu.constants import EMPTY_STATUSES, REDIRECT_STATUSES


def test_statuses():
    assert not EMPTY_STATUSES & REDIRECT_STATUSES
    assert EMPTY_STATUSES == {100, 101, 102, 103, 204, 205, 304}
    assert REDIRECT_STATUSES == {300, 301, 302, 303, 305, 307, 308}
