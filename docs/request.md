# The headers of a request

`RequestHeaders` gathers the headers that a framework reads. It doesn't know
where they come from: a subclass tells it, with a single method.

```python
from kettu.request import RequestHeaders


class WSGIHeaders(RequestHeaders):

    def __init__(self, environ):
        super().__init__()
        self.environ = environ

    def get_raw(self, name):
        key = name.upper().replace("-", "_")
        if key not in ("CONTENT_TYPE", "CONTENT_LENGTH"):
            key = "HTTP_" + key
        return self.environ.get(key)


headers = WSGIHeaders({
    "CONTENT_TYPE": "application/json; charset=utf-8",
    "CONTENT_LENGTH": "12",
    "HTTP_HOST": "example.com:8080",
})
assert headers.content_type.mimetype == "application/json"
assert headers.content_length == 12
assert headers.host == ("example.com", 8080)
```

## Concepts

### Each header is parsed once, when it is read

Creating the object costs nothing. A header is parsed at its first access, and
the result is kept: a later change in the source is not seen.

```python
headers.environ["HTTP_HOST"] = "other.org"
assert headers.host == ("example.com", 8080)
assert headers.get_raw("Host") == "other.org"
```

The attributes are read-only.

### Missing, empty or malformed

A missing header is `None`, and so is an empty one:

```python
assert headers.cookies is None
assert WSGIHeaders({"HTTP_RANGE": ""}).range is None
```

`accept` and `accept_language` are the exceptions. Without them, the client
accepts anything, and `negotiate` returns the first candidate:

```python
assert headers.accept.negotiate(["text/html", "image/png"]) == "text/html"
```

A malformed header raises a `ParsingException`, whose message starts with the
name of the header:

```python
from kettu.exceptions import ParsingException


try:
    WSGIHeaders({"CONTENT_LENGTH": "-1"}).content_length
except ParsingException as exc:
    assert str(exc) == "Content-Length: Content length is malformed."
```

This happens **when the header is read**, not when the object is created. The
simplest is to catch this exception around the whole request, and to answer 400.
A failure is not kept: reading the same header again raises it again.

### What a framework should ignore

A 400 is not always the right answer. HTTP asks a server to ignore:

- a malformed date in `If-Modified-Since` and `If-Unmodified-Since`;
- a `Range` whose unit it doesn't know;
- `If-Modified-Since`, if there is an `If-None-Match`, and
  `If-Unmodified-Since`, if there is an `If-Match`.

`evaluate_conditions` does it for the dates. The range is up to you.

### Answering a 304 or a 412

The conditional headers tell what the client already has. `If-None-Match` and
`If-Modified-Since` avoid sending it again, with a 304. `If-Match` and
`If-Unmodified-Since` avoid overwriting the changes of someone else, with a 412.

`evaluate_conditions` compares them with the etag and the date of the content,
in the order given by HTTP. It returns the status to answer, or `None` if the
request has to be processed:

```python
from datetime import datetime, timezone
from kettu.conditions import evaluate_conditions
from kettu.headers import ETag


etag = ETag("v2")
date = datetime(2026, 12, 25, tzinfo=timezone.utc)

headers = WSGIHeaders({"HTTP_IF_NONE_MATCH": '"v1", W/"v2"'})
assert evaluate_conditions(headers, "GET", etag, date) == 304

headers = WSGIHeaders({"HTTP_IF_MATCH": '"v1"'})
assert evaluate_conditions(headers, "PUT", etag, date) == 412

headers = WSGIHeaders({"HTTP_IF_MODIFIED_SINCE": "today"})
assert evaluate_conditions(headers, "GET", etag, date) is None
```

- **Call it before you change anything**, and send the etag and the date in the
  304 too.
- **The content must exist.** If it doesn't, an `If-Match` is a 412, and an
  `If-None-Match` is always satisfied.
- Give what you have: the etag, the date or both. The microseconds of the date
  are ignored, since the header has none.
- `If-Range` is not evaluated: see [the ranges](headers.md#ranges).

### The headers received several times

A WSGI server has already merged them. ASGI gives a list of pairs instead:
`merge_headers` makes a dict of it, with the names in lower case.

```python
from kettu.request import merge_headers


class ASGIHeaders(RequestHeaders):

    def __init__(self, scope):
        super().__init__()
        self.merged = merge_headers(
            (name.decode("latin-1"), value.decode("latin-1"))
            for name, value in scope["headers"])

    def get_raw(self, name):
        return self.merged.get(name.lower())


headers = ASGIHeaders({"headers": [
    (b"accept", b"text/html"),
    (b"accept", b"application/json;q=0.5"),
    (b"cookie", b"theme=dark"),
    (b"cookie", b"lang=fr"),
]})
assert len(headers.accept) == 2
assert headers.cookies == {"theme": "dark", "lang": "fr"}
```

The values are joined with a comma, and the cookies with a semicolon. A header
that must be unique is merged too: two `Content-Length` give `12, 12`, which is
malformed.

**Decode the values in latin-1**, as WSGI does. The parsers rely on it: this is
how the UTF-8 of a cookie is recognized.

### Adding a header

`header` declares one more: its name, its parser and its default value. The
parser receives the raw text. A `ValueError` it raises becomes a
`ParsingException`, without its message, which could repeat what the client
sent.

```python
from kettu.headers import Links
from kettu.request import header


class MyHeaders(WSGIHeaders):
    links = header("Link", Links.from_string)
    request_id = header("X-Request-Id")
    depth = header("Depth", int, default=0)


headers = MyHeaders({"HTTP_X_REQUEST_ID": "a1", "HTTP_DEPTH": "many"})
assert headers.request_id == "a1"
assert headers.links is None
assert MyHeaders({}).depth == 0

try:
    headers.depth
except ParsingException as exc:
    assert str(exc) == "Depth: Value is malformed."
```

A header that is already declared can be declared again, with another parser.

## API

### `kettu.request.RequestHeaders`

An abstract class. Call `super().__init__()` if you write an `__init__`.

- `get_raw(name)`: to implement. The value as it was received, or `None`. The
  name can be in any case.

| Attribute                        | Type, when it is present |
|----------------------------------|--------------------------|
| `accept`                         | [`Accept`](negotiation.md#accept), never `None` |
| `accept_language`                | [`Languages`](negotiation.md#languages), never `None` |
| `access_control_request_headers` | `str` |
| `access_control_request_method`  | `str` |
| `authorization`                  | [`Authorization`](headers.md#authorization) |
| `content_length`                 | `int` |
| `content_type`                   | [`ContentType`](headers.md#contenttype) |
| `cookies`                        | `dict[str, str]`: see [the cookies](headers.md#cookies) |
| `host`                           | `tuple[str, int \| None]`: the name and the port |
| `if_match`, `if_none_match`      | [`ETags`](headers.md#etags) |
| `if_modified_since`, `if_unmodified_since` | `datetime`, with a timezone |
| `if_range`                       | `ETag` or `datetime` |
| `origin`                         | `str` |
| `range`                          | [`Ranges`](headers.md#ranges) |

### `kettu.request.header`

`header(name, parser=str, default=None)`: a descriptor, for a subclass of
`RequestHeaders`.

### `kettu.request.merge_headers`

`merge_headers(pairs)`: a dict whose names are in lower case. The values of a
same name are joined.

### `kettu.conditions.evaluate_conditions`

`evaluate_conditions(headers, method, etag=None, last_modified=None)`: 304, 412
or `None`, as an `HTTPStatus`. `headers` is a `RequestHeaders`. A malformed etag
raises a `ParsingException`, a malformed date is ignored.
