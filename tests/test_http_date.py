import locale
import pytest
from datetime import datetime, timezone, timedelta
from kettu.headers.utils import (
    parse_http_datetime, serialize_http_datetime
)


def test_http_datetime():
    strdt = "Wed, 21 Oct 2015 07:28:00 GMT"
    assert parse_http_datetime(strdt) == datetime(
        2015, 10, 21, 7, 28, tzinfo=timezone.utc
    )

    strdt = "Monday, 06-Nov-06 09:19:47 GMT"
    assert parse_http_datetime(strdt) == datetime(
        2006, 11, 6, 9, 19, 47,tzinfo=timezone.utc
    )


def test_dumps_datetime_as_http():
    tz = timezone(timedelta(hours=2), name="CET")
    dt = datetime(2015, 10, 21, 7, 28, tzinfo=tz)
    assert serialize_http_datetime(dt) == "Wed, 21 Oct 2015 05:28:00 GMT"


def test_dates_always_have_a_timezone():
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


def test_naive_datetime_is_utc():
    dt = datetime(2015, 2, 4, 7, 8, 9, 123456)
    assert serialize_http_datetime(dt) == 'Wed, 04 Feb 2015 07:08:09 GMT'


def test_dates_do_not_depend_on_the_locale():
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
