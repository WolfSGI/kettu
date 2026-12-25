# kettu

An HTTP toolkit for the authors of frameworks: headers, cookies, content
negotiation and multipart parsing. It does not depend on a server, nor on WSGI
or ASGI.

```
pip install kettu
```

If you come from a former version, read the
[changelog](https://github.com/WolfSGI/kettu/blob/main/CHANGELOG.md): 0.4 has
many breaking changes, and a list of steps to upgrade a framework.

## Reading a request

Each header has a class with a `from_string` method, or a function:

```python
from kettu.headers import ContentType, Cookies, Query, parse_host


content_type = ContentType.from_string("text/html; charset=utf-8")
assert content_type.mimetype == "text/html"
assert content_type.options["charset"] == "utf-8"

assert Cookies.from_string("theme=dark; lang=fr") == {
    "theme": "dark", "lang": "fr"}
assert parse_host("example.com:8080") == ("example.com", 8080)

query = Query.from_string("page=2&tag=a&tag=b")
assert query.as_int("page") == 2
assert query.getlist("tag") == ("a", "b")
```

`RequestHeaders` gathers them. Each header is parsed when it is first read.
Only `get_raw` depends on the server:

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
    "CONTENT_LENGTH": "12",
    "HTTP_ACCEPT": "text/html, application/json;q=0.5",
    "HTTP_ACCEPT_LANGUAGE": "fr-CA, en;q=0.8",
})
assert headers.content_length == 12
assert headers.cookies is None
```

### Malformed values

What a client sends can be malformed: the parsers raise a `ParsingException`,
which is usually a 400 response. Don't catch `ValueError` instead: it would
hide the errors of the application itself.

```python
from kettu.exceptions import ParsingException


try:
    ContentType.from_string("html")
except ParsingException as exc:
    assert str(exc) == "Content type is malformed."
```

## Negotiation

`negotiate` returns the preferred candidate, or `None` if the client accepts
none of them:

```python
assert headers.accept.negotiate(
    ["application/json", "text/html"]) == "text/html"
assert headers.accept.negotiate(["image/png"]) is None

# The client asked for 'fr-CA' and 'en'.
assert headers.accept_language.negotiate(["fr-FR", "de"]) is None
assert headers.accept_language.negotiate(
    ["fr-FR", "de"], strict=False) == "fr-FR"
```

With `strict=False`, another region of the same language is accepted, if none of
the languages that the client asked for is available.

## Writing a response

`ResponseHeaders` is a mapping whose names are case-insensitive. The most
common headers are also attributes, which check or convert their value:

```python
from datetime import datetime, timezone
from kettu.headers import Link
from kettu.response import ResponseHeaders


response = ResponseHeaders({"Cache-Control": "no-store"})
response.content_type = "text/html; charset=utf-8"
response.last_modified = datetime(2026, 12, 25, tzinfo=timezone.utc)
response.add("Vary", "Accept")
response.add("Vary", "Accept-Language")
response.add(Link("/page/2", "next"))
response.cookies.set("theme", "dark", httponly=True)

assert response["vary"] == "Accept, Accept-Language"
assert response["last-modified"] == "Fri, 25 Dec 2026 00:00:00 GMT"
```

`add` merges the values, or replaces the existing one if the header can only
have one. Newlines are refused, as they would allow a header injection.

Give `list(response.items())` to the server, **not a `dict`**: there is one
`Set-Cookie` pair per cookie.

## Multipart forms

The body is given in chunks of any size. The fields are strings, and the files
are file objects with a `filename`, a `content_type` and a `size`:

```python
from kettu.constants import WEB_CHARSETS
from kettu.parsers.multipart import Multipart


body = (
    b'--limit\r\n'
    b'Content-Disposition: form-data; name="title"\r\n\r\n'
    b'Report\r\n'
    b'--limit\r\n'
    b'Content-Disposition: form-data; name="doc"; filename="a.txt"\r\n'
    b'Content-Type: text/plain\r\n\r\n'
    b'Hello\r\n'
    b'--limit--\r\n'
)

parser = Multipart(
    "multipart/form-data; boundary=limit", charsets=WEB_CHARSETS)
parser.feed_data(body)
parser.close()

(_, title), (_, doc) = parser.form
assert title == "Report"
assert doc.filename == "a.txt"
assert doc.content_type == "text/plain"
assert doc.read() == b"Hello"
```

`close` raises a `ParsingException` if the body is truncated. The size of the
body is not limited: this is up to the framework, which must also close the
files at the end of the request.

### Choosing the charsets

A text field can declare its own charset. **Which ones are accepted is the
choice of the application, not of kettu**: without `charsets`, any codec known
to Python can be used. Some are not suited to what a stranger sends: a field of
less than 1 MB in `punycode` can keep a server busy for many seconds. With
Python 3.11 and 3.12, the unknown names are also kept in memory.

`WEB_CHARSETS`, used above, has the encodings of the browsers. To be stricter,
give your own list, such as `charsets=["utf-8"]`. A field with another charset
raises a `ParsingException`.

## Going further

[The documentation](https://github.com/WolfSGI/kettu/blob/main/docs/README.md)
explains the concepts and gives the API, part by part: the headers of a request
and of a response, the negotiation, each header, and the multipart parser.

## Also included

- `ETags` and `Ranges`, for conditional and partial requests,
- `Authorization`, with the parameters of `Digest`,
- `CORSPolicy`, in `kettu.cors`,
- `HTTPError`, in `kettu.exceptions`: an error with a status, a body and
  headers.
