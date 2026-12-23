import locale
import pytest
from datetime import datetime, timezone, timedelta
from kettu.exceptions import ParsingException
from kettu.headers.utils import (
    parse_http_datetime, serialize_http_datetime
)


def test_http_date_parsing():
    strdt = "Wed, 21 Oct 2015 07:28:00 GMT"
    assert parse_http_datetime(strdt) == datetime(
        2015, 10, 21, 7, 28, tzinfo=timezone.utc
    )

    strdt = "Monday, 06-Nov-06 09:19:47 GMT"
    assert parse_http_datetime(strdt) == datetime(
        2006, 11, 6, 9, 19, 47,tzinfo=timezone.utc
    )


def test_http_date_serialization():
    tz = timezone(timedelta(hours=2), name="CET")
    dt = datetime(2015, 10, 21, 7, 28, tzinfo=tz)
    assert serialize_http_datetime(dt) == "Wed, 21 Oct 2015 05:28:00 GMT"


def test_http_date_always_has_a_timezone():
    expected = datetime(1994, 11, 6, 8, 49, 37, tzinfo=timezone.utc)
    for value in (
            'Sun, 06 Nov 1994 08:49:37 GMT',
            'Sunday, 06-Nov-94 08:49:37 GMT',
            'Sun Nov  6 08:49:37 1994',
            'Sun, 06 Nov 1994 08:49:37 -0000',
    ):
        dt = parse_http_datetime(value)
        assert dt.tzinfo is not None
        assert dt == expected
        assert serialize_http_datetime(dt) == 'Sun, 06 Nov 1994 08:49:37 GMT'


def test_http_date_naive_datetime_is_utc():
    dt = datetime(2015, 2, 4, 7, 8, 9, 123456)
    assert serialize_http_datetime(dt) == 'Wed, 04 Feb 2015 07:08:09 GMT'


def test_http_date_does_not_depend_on_the_locale():
    dt = datetime(2015, 2, 4, 7, 8, 9)
    previous = locale.setlocale(locale.LC_TIME)
    try:
        for name in ('fr_FR.UTF-8', 'de_DE.UTF-8', 'es_ES.UTF-8'):
            try:
                locale.setlocale(locale.LC_TIME, name)
            except locale.Error:
                continue
            break
        else:
            pytest.skip('No suitable locale.')
        assert dt.strftime('%a %b') != 'Wed Feb'
        assert serialize_http_datetime(dt) == 'Wed, 04 Feb 2015 07:08:09 GMT'
    finally:
        locale.setlocale(locale.LC_TIME, previous)


@pytest.mark.parametrize('value', ['foo', 'Wed, 99 Oct 2015 07:28:00 GMT'])
def test_http_date_malformed(value):
    with pytest.raises(ParsingException) as exc:
        parse_http_datetime(value)
    assert str(exc.value) == 'Date is malformed.'
