# The headers, one by one

Every class and function of this page is in `kettu.headers`. `Accept` and
`Accept-Language` have [their own page](negotiation.md).

They work alone: you don't need `RequestHeaders` to parse a value.

| To read                             | Use |
|-------------------------------------|-----|
| `Content-Type`                      | [`ContentType`](#contenttype) |
| the query string                    | [`Query`](#query) |
| `Cookie`, or to write `Set-Cookie`  | [`Cookies`](#cookies) |
| `Authorization`                     | [`Authorization`](#authorization) |
| to write `Content-Disposition`      | [`ContentDisposition`](#contentdisposition) |
| `ETag`, `If-Match`, `If-None-Match` | [`ETag`](#etag) and [`ETags`](#etags) |
| `Range`                             | [`Ranges`](#ranges) |
| `Link`                              | [`Link` and `Links`](#link-and-links) |
| `Host`                              | [`parse_host`](#host-and-path) |
| the path of a WSGI request          | [`parse_wsgi_path`](#host-and-path) |
| a date                              | [`parse_http_datetime`](#dates) |
| any other header                    | [`parse_header`, `parse_list_header`](#any-other-header) |

What is malformed raises a `ParsingException`:

```python
from kettu.exceptions import ParsingException


def is_refused(parser, value):
    try:
        parser(value)
    except ParsingException:
        return True
    return False
```

## ContentType

A type, and its parameters in `options`. The type and the names of the
parameters are in lower case, but not the values:

```python
from kettu.headers import ContentType


content_type = ContentType.from_string("Text/HTML; Charset=UTF-8")
assert content_type.mimetype == "text/html"
assert content_type.options == {"charset": "UTF-8"}
assert content_type.as_header() == "text/html;charset=UTF-8"

assert is_refused(ContentType.from_string, "html")
assert is_refused(ContentType.from_string, "text/*")
```

The type must be valid, but **a malformed parameter is ignored**, such as one
with spaces around the equal sign. If a name comes twice, the last one wins:

```python
content_type = ContentType.from_string("text/plain; charset = utf-8; a=1; a=2")
assert content_type.options == {"a": "2"}
```

### Comparing

With a text, only the type counts. With another `ContentType`, the parameters
count too, in their exact case:

```python
html = ContentType.from_string("text/html; charset=utf-8")
assert html == "text/html"
assert html != "text/html; charset=utf-8"
assert html != ContentType("text/html")
```

To test the type of a request, compare it to a text, or use `mimetype`.

### API

- `ContentType(mimetype, options={})`: nothing is checked, nor put in lower
  case.
- `mimetype`, `options`: `options` can't be modified when it comes from
  `from_string`.
- `from_string(value)`, `as_header()`, `caster(value)`.

## Query

A query string is a dict that can't be modified. A name can come several times,
so **each value is a tuple**. `get` gives the first one:

```python
from kettu.headers import Query


query = Query.from_string("page=2&tag=a&tag=b&debug")
assert query.get("tag") == "a"
assert query.getlist("tag") == ("a", "b")
assert query["tag"] == ("a", "b")
assert query.get("missing") is None
assert query.getlist("missing") == []
```

### Converting

`as_int`, `as_float` and `as_bool` convert the first value. There are three
cases:

```python
# It is there.
assert query.as_int("page") == 2

# It is missing: this is a KeyError, unless there is a default.
assert query.as_int("size", 20) == 20
try:
    query.as_int("size")
except KeyError:
    pass

# It is malformed: the default is not used.
assert is_refused(lambda value: Query.from_string(value).as_int("n", 1), "n=x")
assert is_refused(lambda value: Query.from_string(value).as_int("n", 1), "n=")
```

A `KeyError` is not a `ParsingException`: in most of the frameworks, it becomes
a 500. Give a default, unless you have checked the presence.

`as_bool` ignores the case:

| Value                              | Result  |
|------------------------------------|---------|
| `t`, `true`, `yes`, `1`, `on`, or no value | `True`  |
| `f`, `false`, `no`, `0`, `off`     | `False` |
| `n`, `none`, `null`                | `None`  |
| anything else                      | a `ParsingException` |

```python
assert query.as_bool("debug") is True
assert Query.from_string("debug=off").as_bool("debug") is False
```

A subclass can change `TRUE_STRINGS`, `FALSE_STRINGS` and `NONE_STRINGS`.

`as_int` accepts whatever `int` does: spaces around the number, `1_000`, a sign
and the digits of other alphabets. A negative page is up to you. `as_float`
refuses `nan` and `inf`.

### Parsing options

`Query.from_string(value, ...)` has the same options as
`urllib.parse.parse_qs`:

| Option              | Default     | |
|---------------------|-------------|---|
| `keep_blank_values` | `True`      | keep `a` and `a=`, with an empty text |
| `strict_parsing`    | `False`     | refuse a field without an equal sign |
| `encoding`          | `"utf-8"`   | |
| `errors`            | `"replace"` | with `"strict"`, what can't be decoded is refused |
| `max_num_fields`    | `None`      | refuse more fields than this |
| `separator`         | `"&"`       | `;` is not a separator |

There is no limit to the number of fields by default. The servers limit the
length of a URL, but not the one of a form: give `max_num_fields` if you parse a
body with it.

## Cookies

The two directions are not alike. A client sends names and values, and nothing
else: this is a simple `dict`.

```python
from kettu.headers import Cookies


cookies = Cookies.from_string('theme=dark; lang="fr"')
assert cookies == {"theme": "dark", "lang": "fr"}
```

If a name comes twice, the last one wins. What is not a pair is ignored: a
`Cookie` header is never malformed.

A semicolon always separates two cookies, and nothing else does. The values are
unescaped, whether they were written by python or by a script with
`encodeURIComponent`:

```python
cookies = Cookies.from_string(r'a="x\073y"; b=x%3By; c=x,y; d=100%')
assert cookies == {"a": "x;y", "b": "x;y", "c": "x,y", "d": "100%"}
```

The size of the header is not limited: the server does it.

A server sends cookies with attributes. `Cookies` holds those of a response:

```python
cookies = Cookies()
cookies.set("theme", "dark", httponly=True, secure=True, samesite="Lax")
cookies.set("lang", "fr", max_age=3600)

assert list(cookies.as_headers()) == [
    "theme=dark; Path=/; Secure; HttpOnly; SameSite=Lax",
    "lang=fr; Max-Age=3600; Path=/",
]
```

There is one header per cookie: they can't be merged. You rarely call
`as_headers` yourself, [`ResponseHeaders`](response.md#the-cookies) does it.

Without `httponly`, `secure` nor `samesite`, none of them is sent: kettu doesn't
choose for you.

### Removing a cookie

Send it again with `max_age=0`, and the same path and domain as the original:

```python
cookies = Cookies()
cookies.set("theme", "", max_age=0)
assert list(cookies.as_headers()) == ['theme=""; Path=/; Max-Age=0']
```

`del cookies["theme"]` only takes it out of the response: the browser keeps the
one it has.

### What a cookie can contain

Any text is accepted as a value: it is escaped, and written in UTF-8. Don't
encode it yourself: `%20` would be written `%2520`, and read back as `%20`. The
name must be a token, without spaces nor semicolons, and the `path`, `domain`
and `samesite` can't have a semicolon. This is checked when the cookie is
written, by a `ValueError`:

```python
cookies = Cookies()
cookies.set("name", "é; b")
assert Cookies.from_string(next(cookies.as_headers()))["name"] == "é; b"

cookies.set("user:name", "Ana")
try:
    list(cookies.as_headers())
except ValueError as exc:
    assert str(exc) == "Invalid cookie name: 'user:name'."
```

### API

- `Cookies()`: a dict of `Cookie`, by name. A text is accepted too, for a cookie
  that is already written.
- `Cookies.set(name, value, **options)`: add a `Cookie`.
- `Cookies.from_string(value)`: a `dict[str, str]`, not a `Cookies`.
- `Cookies.as_headers()`: yield the values of the `Set-Cookie` headers.
- `Cookie(name, value, path="/", domain=None, secure=False, httponly=False,
  max_age=None, expires=None, samesite=None)`: `max_age` is a number of
  seconds, `0` to remove the cookie, and `expires` a `datetime`,
  in any timezone. A naive one is read as UTC. `as_header()` gives the value of
  the header.

## Authorization

A named tuple: the `scheme`, in lower case, and the `credentials`, as they were
received. `BasicAuthParams` decodes those of the `basic` scheme:

```python
from kettu.headers import Authorization, BasicAuthParams


scheme, credentials = Authorization.from_string("Basic QW5hOnMzY3JldA==")
assert scheme == "basic"
assert credentials == "QW5hOnMzY3JldA=="

username, password = BasicAuthParams.from_string(credentials)
assert (username, password) == ("Ana", "s3cret")
assert is_refused(BasicAuthParams.from_string, "s3cret")
```

Check the scheme first: the credentials of another one are malformed for
`BasicAuthParams`. They can also be empty, for a header such as `Bearer`.

With `Digest`, the credentials are a `DigestAuthParams`, a named tuple with an
attribute for each parameter. A missing one is `None`, and an unknown one is
ignored:

```python
scheme, digest = Authorization.from_string(
    'Digest username="Ana", realm="shop", nc=00000001, qop=auth')
assert scheme == "digest"
assert digest.username == "Ana"
assert digest.nc == "00000001"
assert digest.opaque is None
```

Its attributes are `realm`, `username`, `uri`, `algorithm`, `nonce`, `nc`,
`cnonce`, `qop`, `response`, `opaque` and `userhash`, which is `"false"` by
default. The quotes are removed, but the backslashes of an escaped value are
kept: the client computed its digest with them.

Nothing is verified: this is the work of the application.
`Authorization.from_string` never fails, so check what you need.

## ContentDisposition

Tell a browser to save a content instead of showing it, and under which name:

```python
from kettu.headers import ContentDisposition


assert ContentDisposition("attachment", "invoice.pdf").as_header() == (
    'attachment; filename="invoice.pdf"')
assert ContentDisposition("attachment", "10 €.pdf").as_header() == (
    "attachment; filename=\"10 _.pdf\"; filename*=UTF-8''10%20%E2%82%AC.pdf")
```

A browser reads `filename*`, and the simplified name is for the older clients.
**Any filename is accepted**, even with quotes or newlines: it can come from a
user. Don't write this header by hand with such a name.

With `inline`, the content is shown, and the name is only used if the user saves
it.

### API

- `ContentDisposition(disposition, filename=None)`. It can't be modified.
- `as_header()`: a `ValueError` is raised if the disposition is not a token.
- `caster(value)`: a text is not checked.

## ETag

The version of a content. A *weak* one tells that two contents are equivalent,
without being the same byte for byte.

```python
from kettu.headers import ETag


assert ETag("v1").as_header() == '"v1"'
assert ETag("v1", weak=True).as_header() == 'W/"v1"'
assert ETag.from_string('W/"v1"') == ETag("v1", weak=True)
```

Give the value **without its quotes**: they are added.

There are two comparisons, and `==` is neither of them:

```python
strong, weak = ETag("v1"), ETag("v1", weak=True)

assert strong.compare(strong)
assert not strong.compare(weak)
assert strong.compare(weak, weak=True)
```

- the strong one, by default, for `If-Match` and `If-Range`: both must be
  strong;
- the weak one, for `If-None-Match`: only the value counts.

`==` tells if the two objects are the same. With a text, it compares the value
alone.

### API

- `ETag(value, weak=False)`: a named tuple.
- `compare(other, *, weak=False)`.
- `from_string(value)`: it accepts a value without quotes, and never fails.
- `as_header()`: raise a `ValueError` if the value has a space, a double quote,
  or anything but visible ASCII characters. `str(etag)` doesn't check anything.
- `caster(value)`.

## ETags

The value of `If-Match` and `If-None-Match`: a frozenset of `ETag`. Use `match`,
not `in`:

```python
from kettu.headers import ETags


etags = ETags.from_string('"v1", W/"v2"')
assert etags.match(ETag("v1"))
assert not etags.match(ETag("v2"))
assert etags.match(ETag("v2"), weak=True)
assert ETags.from_string("*").match(ETag("anything"))
```

`*` matches any etag: it means "if the content exists". With `If-None-Match: *`,
a `PUT` only creates, and never replaces.

[An example with a 304](request.md#answering-a-304-or-a-412) is on the page of the
request.

### API

- `ETags(etags)`, `from_string(value)`: an empty text is malformed.
- `match(etag, *, weak=False)`.
- `as_header()`, `caster(value)`.

## Ranges

`Range` asks for a part of a content. The header is parsed first, without
knowing the size:

```python
from kettu.headers import Ranges


ranges = Ranges.from_string("bytes=0-99, 200-, -50")
assert ranges.unit == "bytes"
assert ranges.values == ((0, 99), (200, -1), (-50, -1))
```

`-1` as an end means "up to the end", and a negative start is "the last N bytes".
`resolve` gives the actual offsets, once the size is known. **Both are
included**: the length is `last - first + 1`.

```python
assert ranges.resolve(1000).values == ((0, 99), (200, 999), (950, 999))
assert ranges.resolve(150).values == ((0, 99), (100, 149))
```

What starts after the end is discarded. If nothing is left, this is a
`RangeNotSatisfiable`, for a 416. It is not a `ParsingException`: the header is
valid, but not for this content.

```python
from kettu.exceptions import RangeNotSatisfiable
from kettu.response import ResponseHeaders


def get_part(content, header):
    """The status, the headers and the body, for a single range."""
    headers = ResponseHeaders({"Accept-Ranges": "bytes"})
    size = len(content)
    ranges = Ranges.from_string(header)
    if ranges.unit != "bytes" or len(ranges.values) > 1:
        return 200, headers, content
    try:
        (first, last), = ranges.resolve(size).values
    except RangeNotSatisfiable as exc:
        headers.content_range = f"bytes */{exc.size}"
        return 416, headers, b""
    headers.content_range = f"bytes {first}-{last}/{size}"
    return 206, headers, content[first:last + 1]


status, headers, body = get_part(b"Hello world", "bytes=6-")
assert (status, body) == (206, b"world")
assert headers.content_range == "bytes 6-10/11"

status, headers, body = get_part(b"Hello world", "bytes=50-")
assert (status, headers.content_range) == (416, "bytes */11")
```

### What is up to you

- **The unit is not checked**: ignore the header if it is not `bytes`. It is
  always in lower case.
- **The number of ranges is not limited.** A client can ask a thousand times for
  the whole content. `resolve(size, merge=True)` joins those that overlap or
  touch each other. You can also answer with the whole content, as above: a
  server is always allowed to.
- `If-Range`: ignore the ranges if the content has changed.

```python
ranges = Ranges.from_string("bytes=0-9, 5-20, 21-30, 40-")
assert ranges.resolve(50, merge=True).values == ((0, 30), (40, 49))
```

### API

- `Ranges(unit, values)`: a named tuple.
- `from_string(value)`.
- `resolve(size, merge=False)`: a new `Ranges`. The order of the client is kept,
  unless they are merged.

## Link and Links

A `Link` tells how another URL is related to the content: the next page, or a
style sheet to preload.

```python
from kettu.headers import Link, Links


assert Link("/page/2", "next").as_header() == "</page/2>; rel=next"

# 'as' is a keyword of python.
style = Link("/a.css", "preload", **{"as": "style"})
assert style.as_header() == "</a.css>; rel=preload; as=style"

links = Links.from_string('</a>; rel=next; title="A, b", </c>; rel=prev')
assert [link.target for link in links] == ["/a", "/c"]
assert links[0].title == "A, b"
```

In a response, use `headers.add(Link("/page/2", "next"))`: see
[the objects](response.md#the-objects-that-know-their-header).

A link without a `rel` is malformed. The target is encoded when it is written,
without encoding twice what already is.

### API

`Link(target, rel, title=None, title_star=None, anchor=None, hreflang=None,
type_hint=None, crossorigin=None, **extensions)`

| Attribute     | |
|---------------|---|
| `title_star`  | a title in any language: `("fr", "Été")`. It is always written in UTF-8 |
| `hreflang`    | a language, or several |
| `type_hint`   | the parameter `type` |
| `crossorigin` | `anonymous` or `use-credentials`. Anything else is a `ValueError` when it is written |
| `extensions`  | the other parameters: a dict, or `None`. A parameter without a value is `None` |

Use `title_star` for a title that is not in ASCII: `title` is written as it is.

- `Link.from_string(value)`: exactly one link.
- `Links`: a list of `Link`. `Links.from_string(value)` accepts an empty text.
- `Links.add(target, rel, ...)`: create a `Link` and append it.
- `as_header()`, on both. `caster(value)`, on `Links`: a text or several links.

## Host and path

`parse_host` gives the name, in lower case, and the port or `None`. An IPv6
address keeps its brackets:

```python
from kettu.headers import parse_host


assert parse_host("Example.com:8080") == ("example.com", 8080)
assert parse_host("example.com") == ("example.com", None)
assert parse_host("[::1]:80") == ("[::1]", 80)
assert is_refused(parse_host, "user@example.com")
```

A valid host is not an honest one: the client can send any name. Compare it to
those you serve before you put it in a URL.

`parse_wsgi_path` reads the `PATH_INFO` of WSGI, whose UTF-8 bytes are held in a
text. It also normalizes the slashes and the `.` segments:

```python
from kettu.headers import parse_wsgi_path


assert parse_wsgi_path("/caf\xc3\xa9") == "/café"
assert parse_wsgi_path("/a//b/./c/") == "/a/b/c"
assert parse_wsgi_path("//evil.com") == "/evil.com"
assert parse_wsgi_path("") == "/"
```

**`..` is kept**: to read a file, check that the result is still in your
directory. The final slash is lost: read the environ if it matters to you.

```python
assert parse_wsgi_path("/files/../secret") == "/files/../secret"
```

`encode_uri` prepares a URL for a header. It keeps the delimiters, and what is
already encoded:

```python
from urllib.parse import urlencode
from kettu.headers import encode_uri


assert encode_uri("/été?a=1&b=x y") == "/%C3%A9t%C3%A9?a=1&b=x%20y"
assert encode_uri("/a%20b") == "/a%20b"

# A value that contains a delimiter must be encoded first.
query = urlencode({"q": "a&b"})
assert encode_uri(f"/search?{query}") == "/search?q=a%26b"
```

The name of the host is not encoded: convert an international one yourself. A
newline raises a `ValueError`.

## Dates

```python
from datetime import datetime, timezone
from kettu.headers import parse_http_datetime, serialize_http_datetime


date = parse_http_datetime("Fri, 25 Dec 2026 08:30:00 GMT")
assert date == datetime(2026, 12, 25, 8, 30, tzinfo=timezone.utc)
assert serialize_http_datetime(date) == "Fri, 25 Dec 2026 08:30:00 GMT"
```

- `parse_http_datetime(value)`: the result always has a timezone. Don't compare
  it to a naive `datetime`: python raises a `TypeError`.
- `serialize_http_datetime(date)`: any timezone is converted. **A naive date is
  read as UTC**, not as the local time: use `datetime.now(timezone.utc)`.

## Any other header

`parse_header` splits a value and its parameters, and `parse_list_header` a list
separated by commas. They are lenient, and never fail:

```python
from kettu.headers import parse_header, parse_list_header


assert parse_header('Attachment; filename="a;b.txt"') == (
    "attachment", {"filename": "a;b.txt"})
assert parse_list_header('a, "b, c", d') == ("a", "b, c", "d")
```

- `parse_header(value)`: the value and the names of the parameters are in lower
  case. A malformed parameter is ignored. `%22` and `%0D%0A` are decoded in the
  parameters, as the browsers encode them in a form.
- `parse_list_header(value)`: a tuple. The quotes around an item are removed.

The functions that write a value, such as `cast_integer` and `text_guard`, are
on [the page of the response](response.md#the-casters).
