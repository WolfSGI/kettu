import pytest
from kettu.exceptions import ParsingException, RangeNotSatisfiable
from kettu.headers import Ranges


def test_range():

    rg = Ranges.from_string("bytes=0-1023")
    assert len(rg.values) == 1
    assert rg.unit == 'bytes'
    assert rg.values == (
        (0, 1023),
    )

    rg = Ranges.from_string("bytes=-1023")
    assert len(rg.values) == 1
    assert rg.unit == 'bytes'
    assert rg.values == (
        (-1023, -1),
    )

    rg = Ranges.from_string("knots=42-")
    assert len(rg.values) == 1
    assert rg.unit == 'knots'
    assert rg.values == (
        (42, -1),
    )


def test_range_unit_is_case_insensitive():
    """RFC 9110 § 14.1"""
    assert Ranges.from_string("Bytes =0-1") == Ranges.from_string("bytes=0-1")


def test_ranges():
    rg = Ranges.from_string("bytes=500-999, 1000-1499")
    assert len(rg.values) == 2
    assert rg.unit == 'bytes'
    assert rg.values == ((500, 999), (1000, 1499))

    rg = Ranges.from_string("bytes=0-499,1000-,500-999")
    assert len(rg.values) == 3
    assert rg.unit == 'bytes'
    assert rg.values == ((0, 499), (1000, -1), (500, 999))

    rg = Ranges.from_string("bytes=0-4,90-99,5-75,100-199,101-102")
    assert len(rg.values) == 5
    assert rg.unit == 'bytes'
    assert rg.values == ((0, 4), (90, 99), (5, 75), (100, 199), (101, 102))


def test_ranges_resolve():
    rg = Ranges.from_string("bytes=0-4,90-99,5-75,100-199,101-102")
    resolved = rg.resolve(150, merge=True)
    assert resolved.unit == "bytes"
    assert resolved.values == ((0, 75), (90, 149))

    rg = Ranges.from_string("bytes=-1,20-100,0-1,101-120")
    resolved = rg.resolve(150, merge=True)
    assert resolved.values == ((0, 1), (20, 120), (149, 149))


@pytest.mark.parametrize('header, message', [
    ('bytes', "Missing range unit, e.g. 'bytes='"),
    ('bytes=', 'Range is malformed.'),
    ('bytes=5', 'Range is malformed.'),
    ('bytes=-', 'Range offsets are missing.'),
    ('bytes=-0', 'Range is malformed.'),
    ('bytes=--5', 'Range is malformed.'),
    ('bytes=5-1', 'Range is malformed.'),
    ('bytes=a-b', 'Range is malformed.'),
    ('bytes=+1-1_0', 'Range is malformed.'),
    ('bytes=0-1,', 'Range is malformed.'),
    ('bytes=' + '9' * 5000 + '-', 'Range is malformed.'),
])
def test_range_malformed(header, message):
    with pytest.raises(ParsingException) as exc:
        Ranges.from_string(header)
    assert str(exc.value) == message


@pytest.mark.parametrize('header, values', [
    ('bytes=0-0', ((0, 0),)),
    ('bytes=99-', ((99, 99),)),
    ('bytes=90-200', ((90, 99),)),
    ('bytes=-10', ((90, 99),)),
    ('bytes=-500', ((0, 99),)),
    # Unsatisfiable ranges are discarded.
    ('bytes=500-600,0-1', ((0, 1),)),
    ('bytes=0-1,100-', ((0, 1),)),
])
@pytest.mark.parametrize('merge', [True, False])
def test_range_resolve_offsets(header, values, merge):
    resolved = Ranges.from_string(header).resolve(100, merge=merge)
    assert resolved.values == values


@pytest.mark.parametrize('header, size', [
    ('bytes=500-600', 100),
    ('bytes=100-', 100),
    ('bytes=0-', 0),
    ('bytes=-5', 0),
])
@pytest.mark.parametrize('merge', [True, False])
def test_range_not_satisfiable(header, size, merge):
    with pytest.raises(RangeNotSatisfiable) as exc:
        Ranges.from_string(header).resolve(size, merge=merge)
    assert exc.value.size == size


def test_range_not_satisfiable_is_not_a_parsing_error():
    # It would be translated into a 400 response instead of a 416.
    assert not issubclass(RangeNotSatisfiable, ValueError)
