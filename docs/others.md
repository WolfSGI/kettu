# The rest

## The exceptions

They are in `kettu.exceptions`. What matters is who made the mistake:

| Exception             | Raised when | Usual answer |
|-----------------------|-------------|--------------|
| `ParsingException`    | what the client sent is malformed    | 400 |
| `ContentTooLarge`     | a limit of the multipart parser is exceeded | 413 |
| `RangeNotSatisfiable` | no requested range is in the content | 416 |
| `HTTPError`           | never by kettu: for the framework and the applications | its `status` |
| `ValueError`, `TypeError`, `KeyError` | the code is wrong    | 500 |

`ParsingException` is a `ValueError`, and `ContentTooLarge` a
`ParsingException`. So **catch `ParsingException`, never `ValueError`**: the
mistakes of the application would become 400 responses, and nobody would see
them.

```python
from kettu.exceptions import (
    ContentTooLarge, HTTPError, ParsingException, RangeNotSatisfiable)


def translate(exc):
    """The order matters: ContentTooLarge is a ParsingException."""
    if isinstance(exc, ContentTooLarge):
        return HTTPError(413, str(exc))
    if isinstance(exc, ParsingException):
        return HTTPError(400, str(exc))
    if isinstance(exc, RangeNotSatisfiable):
        return HTTPError(
            416, headers={"Content-Range": f"bytes */{exc.size}"})
    raise exc


assert translate(ContentTooLarge("Too much.")).status == 413
assert translate(ParsingException("Malformed.")).body == b"Malformed."
```

### HTTPError

`HTTPError(status, body=None, headers=None)`: an error that becomes a response.

```python
error = HTTPError(405, headers={"Allow": "GET, HEAD"})
assert error.status.phrase == "Method Not Allowed"
assert error.headers == {"Allow": "GET, HEAD"}

assert HTTPError(404).body == b"Nothing matches the given URI"
assert HTTPError(404, "No such page: é").body == "No such page: é".encode()
```

| Attribute | |
|-----------|---|
| `status`  | an `HTTPStatus`. An unknown one is a `ValueError` |
| `body`    | some `bytes`. A text is encoded in UTF-8. By default, the description of the status |
| `headers` | as they were given, or `None`. Pass them to the response: some statuses need them |

`RangeNotSatisfiable` has a `size`, for the `Content-Range` of the 416.

## CORS

A browser asks for a permission before a page can read the answer of another
origin. `CORSPolicy`, in `kettu.cors`, writes the headers that give it:

```python
from kettu.cors import CORSPolicy


policy = CORSPolicy(
    origin="https://app.example.com",
    methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    credentials=True,
    max_age=600,
)
```

For some requests, the browser first sends an `OPTIONS` with an
`Access-Control-Request-Method`, the *preflight*. `preflight` gives the headers
of its answer, from those of the request:

```python
headers = dict(policy.preflight(
    origin="https://app.example.com",
    acr_method="POST",
    acr_headers="Content-Type",
))
assert headers == {
    "Access-Control-Allow-Origin": "https://app.example.com",
    "Vary": "Origin",
    "Access-Control-Allow-Methods": "GET, POST",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "600",
    "Access-Control-Allow-Credentials": "true",
}
```

`headers` gives those of the actual answer:

```python
headers = dict(policy.headers())
assert headers["Access-Control-Allow-Origin"] == "https://app.example.com"
```

Four things to know:

- **CORS protects nothing on the server.** It is the browser that refuses, once
  the server has answered. Another client ignores it.
- `methods` and `allow_headers` are `None` by default: the preflight then
  **allows whatever the browser asks for**. Give a list to restrict them.
- A policy has a single origin. For another one, the answer has the origin of
  the policy, and the browser refuses.
- `credentials=True` needs an explicit origin: with `*`, a `ValueError` is
  raised, since the browsers refuse it.

| Argument         | Default | |
|------------------|---------|---|
| `origin`         | `"*"`   | who can read the answers |
| `methods`        | `None`  | the allowed methods |
| `allow_headers`  | `None`  | the headers that the page can send |
| `expose_headers` | `None`  | the headers of the answer that the page can read |
| `credentials`    | `None`  | allow the cookies |
| `max_age`        | `None`  | how long the browser keeps the answer of a preflight, in seconds. `0` disables it |

## The constants

In `kettu.constants`:

```python
from kettu.constants import EMPTY_STATUSES, REDIRECT_STATUSES, WEB_CHARSETS


assert 204 in EMPTY_STATUSES and 304 in EMPTY_STATUSES
assert 302 in REDIRECT_STATUSES and 304 not in REDIRECT_STATUSES
assert "utf-8" in WEB_CHARSETS and "punycode" not in WEB_CHARSETS
```

- `EMPTY_STATUSES`: the statuses whose response has no body.
- `REDIRECT_STATUSES`: those that need a `Location`, or accept one.
- `WEB_CHARSETS`: the encodings of the browsers, for
  [the multipart parser](multipart.md#the-charsets). It is a list to choose from:
  kettu itself is not restricted to it.

## The types

`Data`, in `kettu.datastructures`, is a named tuple for the content of a body:
`Data(form=None, json=None)`. kettu doesn't use it: it is a common ground for
the frameworks and their parsers.

`kettu.types` has the names used by the annotations. The most useful one is
`Header`, the protocol of the objects that
[`ResponseHeaders.add`](response.md#the-objects-that-know-their-header) accepts:

```python
from kettu.response import ResponseHeaders


class ServerTiming:
    header_name = "Server-Timing"

    def __init__(self, name, milliseconds):
        self.name = name
        self.milliseconds = milliseconds

    def as_header(self):
        return f"{self.name};dur={self.milliseconds}"


headers = ResponseHeaders()
headers.add(ServerTiming("db", 12))
headers.add(ServerTiming("view", 30))
assert headers["Server-Timing"] == "db;dur=12, view;dur=30"
```
