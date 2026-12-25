# The headers of a response

`ResponseHeaders` is a mapping of texts. The names are case-insensitive, and the
most common headers are also attributes, which convert and check their value.

```python
from datetime import datetime, timezone
from kettu.response import ResponseHeaders


headers = ResponseHeaders({"Cache-Control": "no-store"})
headers.content_type = "text/html; charset=utf-8"
headers.content_length = 12
headers.last_modified = datetime(2026, 12, 25, tzinfo=timezone.utc)
headers["X-Request-Id"] = "a1"

assert list(headers.items()) == [
    ("cache-control", "no-store"),
    ("content-type", "text/html;charset=utf-8"),
    ("content-length", "12"),
    ("last-modified", "Fri, 25 Dec 2026 00:00:00 GMT"),
    ("x-request-id", "a1"),
]
```

The names are given in lower case, as HTTP/2 and ASGI require.

## Concepts

### Give the pairs to the server

`items` yields one `set-cookie` pair **per cookie**. Give `list(headers.items())`
to `start_response`, never a `dict` made of it, which would only keep the last
cookie.

### Three ways to write

| | An existing value | The value |
|---|---|---|
| `headers.vary = value`     | is replaced             | is converted and checked |
| `headers["Vary"] = value`  | is replaced             | must be a text, written as it is |
| `headers.add("Vary", value)` | is completed, or replaced | must be a text, written as it is |

Only the attributes know the syntax of a header:

```python
try:
    headers.content_type = "html"
except ValueError as exc:
    assert str(exc) == "Invalid Content-Type: 'html'."

headers["Content-Type"] = "html"
assert headers.content_type == "html"
headers.content_type = "text/html"
```

A mistake raises a `ValueError` that is not a `ParsingException`: it comes from
the code, not from the client. A value that is not a text raises a `TypeError`,
such as `headers["Age"] = 5`.

### Merging or replacing

`add` completes a header that is a list, and replaces one that can only have one
value:

```python
headers.add("Vary", "Accept")
headers.add("Vary", "Accept-Language")
assert headers.vary == "Accept, Accept-Language"

headers.add("Content-Type", "text/plain")
assert headers.content_type == "text/plain"
```

An unknown header is supposed to be a list. The duplicates are not removed:
adding `Accept` twice gives `Accept, Accept`.

### Missing headers

An attribute is `UNSET` if the header is missing. It is evaluated as false, but
**it is not `None`**:

```python
from kettu.response import UNSET


assert headers.etag is UNSET
assert not headers.etag
assert headers.get("ETag") is None
```

`headers.etag = None` removes the header, and does nothing if it is missing.
`del headers.etag` raises a `KeyError` in this case.

### The cookies

They are written through `cookies`, which is a [`Cookies`](headers.md#cookies):

```python
headers = ResponseHeaders()
headers.cookies.set("theme", "dark", httponly=True)
headers.cookies.set("lang", "fr")

assert headers["Set-Cookie"] == (
    "theme=dark; Path=/; HttpOnly", "lang=fr; Path=/")
assert len(list(headers.items())) == 2
```

`Set-Cookie` is the only header whose value is a tuple. Writing it with
`headers["Set-Cookie"] = ...` raises a `KeyError`.

### The objects that know their header

A `Link`, a `Cookie`, or any object with a `header_name` and an `as_header`
method, is added alone:

```python
from kettu.headers import Cookie, ETag, Link


headers = ResponseHeaders()
headers.add(Link("/page/2", "next"))
headers.add(Link("/page/9", "last"))
headers.add(ETag("v1"))
headers.add(Cookie("theme", "dark"))

assert headers.links == "</page/2>; rel=next, </page/9>; rel=last"
assert headers.etag == '"v1"'
assert "theme" in headers.cookies
```

`headers.links = [...]` replaces them all. It takes a list, even for a single
link.

### No injection

A carriage return, a newline or a null character in a value raises a
`ValueError`, however it is written. So does a name that is not a token. A user
can't add a header through a value that you copy:

```python
try:
    headers["X-Name"] = "Ana\r\nSet-Cookie: admin=1"
except ValueError as exc:
    assert "Forbidden character" in str(exc)
```

The rest is not checked. The servers write the headers in latin-1: a `€` in a
value is accepted here, and refused by the server. `location` and
`content_location` encode their URL, but don't check **where it leads**: don't
redirect to a URL given by a client.

### Copying

`ResponseHeaders(data)` accepts a mapping, or pairs. From a mapping, each value
replaces the previous one. From pairs, they are added:

```python
headers = ResponseHeaders([("Vary", "Accept"), ("Vary", "Cookie")])
assert headers.vary == "Accept, Cookie"
```

If the data is already a `ResponseHeaders`, **the same object is returned**. Use
`copy` to have another one:

```python
assert ResponseHeaders(headers) is headers

other = headers.copy()
other.vary = "Origin"
assert headers.vary == "Accept, Cookie"
```

### Declaring your own

`header_property` declares a header in a subclass. `multiple` tells `add` whether
to merge, and `caster` converts what is assigned:

```python
import re
from kettu.headers import cast_integer, text_guard
from kettu.response import header_property


class MyHeaders(ResponseHeaders):
    __slots__ = ()

    ratelimit = header_property(
        "X-RateLimit-Limit", multiple=False, caster=cast_integer)
    request_id = header_property(
        "X-Request-Id", multiple=False,
        caster=text_guard(re.compile(r"[^a-z0-9-]")))


headers = MyHeaders()
headers.ratelimit = 100
headers.add("x-ratelimit-limit", "50")
assert headers["X-RateLimit-Limit"] == "50"

try:
    headers.request_id = "a b"
except ValueError as exc:
    assert str(exc) == "Invalid X-Request-Id: 'a b'."
```

Without `__slots__ = ()`, a mistake in the name of an attribute is not an error
anymore: `headers.ratelimits = 100` would be accepted, and never sent.

To merge in another way, inherit from `header_property` and override `add`. Here,
the duplicates are removed:

```python
class unique_values(header_property):

    def add(self, instance, value):
        existing = self.__get__(instance, type(instance))
        values = existing.split(", ") if existing else []
        if value not in values:
            super().add(instance, value)


class VaryOnce(ResponseHeaders):
    __slots__ = ()

    vary = unique_values("Vary", multiple=True)


headers = VaryOnce()
headers.add("Vary", "Accept")
headers.add("Vary", "Accept")
assert headers.vary == "Accept"
```

## API

### `kettu.response.ResponseHeaders`

`ResponseHeaders(data=None)`. A `MutableMapping`, with:

- `add(name, value)`, or `add(header)`: complete a header, or replace it.
- `cookies`: the `Cookies` of the response.
- `items()`: the pairs to give to the server.
- `update(other)`: the cookies are merged by name, the other headers are
  replaced.
- `copy()`: an independent object. The cookies themselves are shared.
- `==` compares with any mapping, whatever the case of the names is.

### The attributes

Those that convert or check their value:

| Attribute | Accepts |
|-----------|---------|
| `content_type`                                 | a text or a `ContentType` |
| `content_disposition`                          | a text, sent as it is, or a `ContentDisposition` |
| `etag`                                         | a text or an `ETag` |
| `links`                                        | a text or several `Link` |
| `location`, `content_location`                 | a URL, encoded by `encode_uri` |
| `date`, `expires`, `last_modified`             | a `datetime`, or the text of a date |
| `retry_after`                                  | a number of seconds, a `datetime` or the text of a date |
| `content_length`, `age`, `access_control_max_age` | an integer, or its text. Never negative |
| `clear_site_data`                              | a list of quoted values: `'"cache", "cookies"'` |

The others are texts:

- merged by `add`: `accept_ranges`, `access_control_allow_headers`,
  `access_control_allow_methods`, `access_control_expose_headers`, `allow`,
  `cache_control`, `content_encoding`, `content_language`,
  `content_security_policy`, `content_security_policy_report_only`,
  `permissions_policy`, `referrer_policy`, `vary`, `www_authenticate`;
- replaced by `add`: `access_control_allow_credentials`,
  `access_control_allow_origin`, `content_range`,
  `cross_origin_embedder_policy`, `cross_origin_opener_policy`,
  `cross_origin_resource_policy`, `server`, `strict_transport_security`,
  `x_content_type_options`, `x_frame_options`.

In the first table, `links` and `clear_site_data` are merged, the others are
replaced.

### `kettu.response.header_property`

`header_property(name, *, multiple, caster=None, documentation="")`

- `add(headers, value)`: to override, to merge in another way.
- `write(headers, value)`: write a text, once it is ready. It refuses the
  forbidden characters.

### The casters

In `kettu.headers`. Each one takes what the developer gives, and returns the text
of the header, or raises a `ValueError`:

| Function | |
|----------|---|
| `cast_integer(value)`       | an integer that is not negative, or its text |
| `cast_http_datetime(value)` | a `datetime`, or the text of a date |
| `cast_retry_after(value)`   | a number of seconds, or a date |
| `cast_quoted_list(value)`   | a list whose values are all between double quotes |
| `text_guard(pattern)`       | create a caster, that refuses what the regular expression finds |

The `caster` methods of `ContentType`, `ETag` and `Links` work in the same way.
