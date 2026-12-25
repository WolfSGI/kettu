import pytest
from datetime import datetime, timedelta, timezone
from kettu.conditions import evaluate_conditions
from kettu.exceptions import ParsingException
from kettu.headers import ETag
from kettu.request import RequestHeaders


BEFORE = 'Thu, 24 Dec 2026 10:00:00 GMT'
SAME = 'Fri, 25 Dec 2026 10:00:00 GMT'
DATE = datetime(2026, 12, 25, 10, tzinfo=timezone.utc)
STRONG = ETag('v2')


class Headers(RequestHeaders):

    def __init__(self, headers):
        super().__init__()
        self.headers = headers

    def get_raw(self, name):
        return self.headers.get(name)


def evaluate(headers, method='GET', etag=STRONG, last_modified=DATE):
    return evaluate_conditions(Headers(headers), method, etag, last_modified)


@pytest.mark.parametrize('headers, read, write', [
    ({}, None, None),
    ({'If-Match': '"v2"'}, None, None),
    ({'If-Match': '*'}, None, None),
    ({'If-Match': '"v1"'}, 412, 412),
    # The strong comparison is required.
    ({'If-Match': 'W/"v2"'}, 412, 412),
    ({'If-Unmodified-Since': SAME}, None, None),
    ({'If-Unmodified-Since': BEFORE}, 412, 412),
    ({'If-Unmodified-Since': 'today'}, None, None),
    ({'If-None-Match': '"v1"'}, None, None),
    ({'If-None-Match': 'W/"v2"'}, 304, 412),
    ({'If-None-Match': '*'}, 304, 412),
    ({'If-Modified-Since': SAME}, 304, None),
    ({'If-Modified-Since': BEFORE}, None, None),
    ({'If-Modified-Since': 'today'}, None, None),
    # The etags take precedence over the dates.
    ({'If-Match': '"v2"', 'If-Unmodified-Since': BEFORE}, None, None),
    ({'If-None-Match': '"v1"', 'If-Modified-Since': SAME}, None, None),
    # Both are evaluated, in this order.
    ({'If-Match': '"v2"', 'If-None-Match': '"v2"'}, 304, 412),
    ({'If-Match': '"v1"', 'If-None-Match': '"v2"'}, 412, 412),
])
def test_evaluate_conditions(headers, read, write):
    assert evaluate(headers, 'GET') == evaluate(headers, 'HEAD') == read
    assert evaluate(headers, 'PUT') == evaluate(headers, 'DELETE') == write


@pytest.mark.parametrize('headers, expected', [
    ({'If-Match': '*'}, None),
    ({'If-Match': '"v2"'}, 412),
    ({'If-None-Match': '*'}, 304),
    ({'If-None-Match': '"v2"'}, None),
    ({'If-Modified-Since': SAME}, None),
    ({'If-Unmodified-Since': BEFORE}, None),
])
def test_evaluate_conditions_without_version(headers, expected):
    assert evaluate(headers, etag=None, last_modified=None) == expected


@pytest.mark.parametrize('last_modified', [
    DATE.replace(microsecond=5),
    DATE.replace(tzinfo=None),
    DATE.astimezone(timezone(timedelta(hours=2))),
])
def test_evaluate_conditions_dates(last_modified):
    for name, expected in (
            ('If-Modified-Since', 304), ('If-Unmodified-Since', None)):
        assert evaluate({name: SAME}, last_modified=last_modified) == expected


def test_evaluate_conditions_malformed_etag():
    with pytest.raises(ParsingException):
        evaluate({'If-None-Match': ','})
