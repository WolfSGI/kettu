"""Write the value of a header, given by the developer.

They are used by the properties of `ResponseHeaders`. A `ValueError` is raised
for a value that can not be written.
"""
import re
from datetime import datetime
from kettu.headers.utils import (
    is_digits, parse_http_datetime, serialize_http_datetime)


_quoted_list = re.compile(r'"[^"]*"(?:[ \t]*,[ \t]*"[^"]*")*')


def cast_integer(value: int | str) -> str:
    """Write a number of bytes or of seconds: it can not be negative."""
    text = str(value)
    if not is_digits(text):
        raise ValueError(f"Not made of digits: {text!r}.")
    return text


def cast_http_datetime(value: str | datetime) -> str:
    """Write a date, given as a text or as a datetime."""
    if isinstance(value, str):
        value = parse_http_datetime(value)
    return serialize_http_datetime(value)


def cast_retry_after(value: int | str | datetime) -> str:
    """Write a number of seconds, or a date (RFC 9110 § 10.2.3)."""
    if isinstance(value, datetime):
        return serialize_http_datetime(value)
    if isinstance(value, str) and not is_digits(value):
        return cast_http_datetime(value)
    return cast_integer(value)


def cast_quoted_list(value: str) -> str:
    """Refuse a list whose values are not all between double quotes."""
    if not _quoted_list.fullmatch(value):
        raise ValueError(f"The values must be quoted: {value!r}.")
    return value
