import pytest
from kettu.exceptions import ParsingException
from webtest.app import TestRequest as Request
from kettu.headers import Query


def test_query():
    q = Query.from_string('')
    assert isinstance(q, Query)
    assert len(q) == 0


def test_default():
    q = Query.from_string('')
    assert q.get('whatever', 1) == 1
    assert q.get('whatever', default=1) == 1

    q = Query.from_string('page=1')
    assert q.get('page', '1') == '1'
    assert q.get('page') == '1'
    assert q.get('page', 2) == '1'
    assert q.get('page', default=2) == '1'


def test_float_should_cast_to_float():
    request = Request.blank('/?key=1', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_float('key') == 1.0

    request = Request.blank('/?key=42.1', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_float('key') == 42.1

    request = Request.blank('/?key=-75', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_float('key') == -75

    request = Request.blank('/?key=-75.5', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_float('key') == -75.5

    request = Request.blank('/?key=-75,5', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    with pytest.raises(ValueError):
        query.as_int('key')

    request = Request.blank('/?key=dang!', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    with pytest.raises(ValueError):
        query.as_int('key')


def test_bool_should_cast_to_boolean():
    for value in Query.TRUE_STRINGS:
        request = Request.blank(f'/?key={value}', method='GET')
        query = Query.from_string(request.environ['QUERY_STRING'])
        assert query.as_bool('key') is True

    for value in Query.FALSE_STRINGS:
        request = Request.blank(f'/?key={value}', method='GET')
        query = Query.from_string(request.environ['QUERY_STRING'])
        assert query.as_bool('key') is False

    for value in Query.NONE_STRINGS:
        request = Request.blank(f'/?key={value}', method='GET')
        query = Query.from_string(request.environ['QUERY_STRING'])
        assert query.as_bool('key') is None

    request = Request.blank('/?key=Z', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    with pytest.raises(ValueError) as exc:
        query.as_bool('key')
    assert str(exc.value) == "Query parameter 'key' is not a boolean."


def test_int_should_cast_to_int():
    request = Request.blank('/?key=1', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_int('key') == 1

    request = Request.blank('/?key=42', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_int('key') == 42

    request = Request.blank('/?key=-75', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    assert query.as_int('key') == -75

    request = Request.blank('/?key=75.5', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    with pytest.raises(ValueError):
        query.as_int('key')

    request = Request.blank('/?key=dang!', method='GET')
    query = Query.from_string(request.environ['QUERY_STRING'])
    with pytest.raises(ValueError):
        query.as_int('key')


def test_lenient_parsing():
    assert Query.from_string('flag') == {'flag': ('',)}
    assert Query.from_string('a=1&debug') == {'a': ('1',), 'debug': ('',)}
    assert Query.from_string('a=1&') == {'a': ('1',)}
    assert Query.from_string('&&') == {}


def test_strict_parsing():
    assert Query.from_string('a=1', strict_parsing=True) == {'a': ('1',)}
    with pytest.raises(ValueError):
        Query.from_string('flag', strict_parsing=True)


@pytest.mark.parametrize('method, value, expected', [
    ('as_int', '12', 12),
    ('as_float', '1.5', 1.5),
    ('as_bool', 'On', True),
    ('as_bool', 'no', False),
    ('as_bool', 'null', None),
])
def test_cast(method, value, expected):
    query = Query.from_string(f'a={value}&a=other')
    assert getattr(query, method)('a') == expected
    assert getattr(query, method)('a', default='unused') == expected


@pytest.mark.parametrize('method, message', [
    ('as_int', "Query parameter 'a' is not an integer."),
    ('as_float', "Query parameter 'a' is not a number."),
    ('as_bool', "Query parameter 'a' is not a boolean."),
])
def test_malformed_cast(method, message):
    query = Query.from_string('a=<script>')
    # The default is for the missing parameters only.
    for options in ({}, {'default': 1}):
        with pytest.raises(ParsingException) as exc:
            getattr(query, method)('a', **options)
        assert str(exc.value) == message


@pytest.mark.parametrize('method', ['as_int', 'as_float', 'as_bool'])
def test_missing_cast(method):
    cast = getattr(Query.from_string('b=1'), method)
    with pytest.raises(KeyError):
        cast('a')
    assert cast('a', default=1) == 1
    assert cast('a', default=None) is None


def test_flags():
    query = Query.from_string('flag&empty=&off=0')
    assert query.as_bool('flag') is True
    assert query.as_bool('empty') is True
    assert query.as_bool('off') is False
    assert query.as_bool('absent', default=False) is False
