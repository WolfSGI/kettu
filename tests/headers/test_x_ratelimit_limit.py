import pytest
from kettu.headers import cast_integer
from kettu.response import ResponseHeaders, header_property


class RateLimitHeaders(ResponseHeaders):
    x_ratelimit_limit = header_property(
        'X-RateLimit-Limit', multiple=False, caster=cast_integer)


def test_x_ratelimit_limit_property():
    headers = RateLimitHeaders()
    headers.x_ratelimit_limit = 100
    assert headers.x_ratelimit_limit == '100'
    assert list(headers.items()) == [('x-ratelimit-limit', '100')]


def test_x_ratelimit_limit_invalid_property():
    headers = RateLimitHeaders()
    with pytest.raises(ValueError) as exc:
        headers.x_ratelimit_limit = 'abc'
    assert str(exc.value) == "Invalid X-RateLimit-Limit: 'abc'."
