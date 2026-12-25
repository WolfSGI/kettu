# The multipart parser

`multipart/form-data` is what a browser sends for a form with files. The body is
a sequence of parts, separated by a *boundary* that the Content-Type gives.

`Multipart` parses it, chunk by chunk:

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
for start in range(0, len(body), 10):
    parser.feed_data(body[start:start + 10])
parser.close()

(_, title), (_, doc) = parser.form
assert title == "Report"
assert doc.read() == b"Hello"
```

The body never has to be in memory as a whole, and the size of the chunks
doesn't matter. The parser doesn't read anything itself: this is why it works
with WSGI as well as with ASGI.

The other formats don't need kettu: `json` and `urllib.parse.parse_qsl` are
enough.

## Concepts

### Three steps

1. **Create** the parser, with the whole Content-Type. A missing boundary is a
   `ParsingException`. The type itself is not checked.
2. **Feed** it with each chunk. An empty one is ignored.
3. **Close** it after the last one.

`close` is what tells a complete body from a truncated one. Without it, a
connection lost in the middle of a file looks like a shorter form:

```python
from kettu.exceptions import ParsingException


parser = Multipart("multipart/form-data; boundary=limit")
parser.feed_data(body[:-20])
assert len(parser.form) == 1

try:
    parser.close()
except ParsingException as exc:
    assert str(exc) == "Multipart body is truncated."
```

A parser is used once: create one for each body.

### The form is a list of pairs

`form` has the name and the value of each part, in the order of the body. The
same name can come several times, as with checkboxes, so this is not a dict.

The examples below use this function:

```python
def parse(*parts, **options):
    body = b"".join(b"--limit\r\n" + part + b"\r\n" for part in parts)
    parser = Multipart("multipart/form-data; boundary=limit", **options)
    parser.feed_data(body + b"--limit--\r\n")
    parser.close()
    return parser.form


FIELD = b'Content-Disposition: form-data; name="a"'

assert parse(FIELD + b"\r\n\r\n1", FIELD + b"\r\n\r\n2") == [
    ("a", "1"), ("a", "2")]
```

### A field or a file

| The part has                             | `form` has |
|------------------------------------------|------------|
| a `filename`                             | a file |
| no `filename`, and a type `text/*` or no type | a `str` |
| no `filename`, and another type          | a file |
| an empty `filename`, and no content      | nothing |

The last one is what a browser sends for a file input that was left empty. An
empty field is kept, as an empty text.

The third one surprises: a script can send a part in `application/json`, without
a `filename`. There is no charset to make a text of it, so it is a file.

```python
(_, data), = parse(FIELD + b"\r\nContent-Type: application/json\r\n\r\n[1]")
assert data.read() == b"[1]"
```

### The files

A file is a binary file object, at its beginning, with three more attributes:

```python
(_, picture), = parse(
    FIELD + b'; filename="fox.png"\r\n'
    b"Content-Type: image/png\r\n\r\n\x89PNG")

assert picture.filename == "fox.png"
assert picture.content_type == "image/png"
assert picture.size == 4
assert picture.read() == b"\x89PNG"
```

**The name and the type are chosen by the client.**

- `filename` can be anything, `../../etc/passwd` included: never use it as a
  path. Only a Windows path, that old browsers send, is reduced to its last
  part. A file that has a content but no name gets a number, which means
  nothing.
- `content_type` is a text, as it was received: with its parameters, and in its
  original case. It is `text/plain` if the part has none. Use
  `ContentType.from_string` to compare it.
- `size` is what was really received.

```python
(_, file), = parse(FIELD + b'; filename="../../a.txt"\r\n\r\nx')
assert file.filename == "../../a.txt"
assert file.content_type == "text/plain"
```

Up to 64 KiB, a file is a `BytesIO`. Beyond, it is a temporary file on the disk,
which disappears when it is closed. Use what both have: `read`, `seek`,
iteration, but not `getvalue`.

**Close the files at the end of the request**, even after an error: those that
were complete are already in `form`.

```python
def close_files(form):
    for _, value in form:
        if not isinstance(value, str):
            value.close()


close_files(parser.form)
```

### The charsets

A field is in UTF-8, unless its part declares another charset:

```python
LATIN = FIELD + b"\r\nContent-Type: text/plain; charset=latin1\r\n\r\n\xe9"
assert parse(LATIN) == [("a", "é")]
```

**kettu doesn't choose which ones are accepted: this is the policy of the
framework.** Without `charsets`, a client can use any codec known to python.
Some are not suited to what a stranger sends: a field of less than 1 MB in
`punycode` can keep a server busy for many seconds. With Python 3.11 and 3.12,
the unknown names are also kept in memory. So give a list:

- `WEB_CHARSETS`, in `kettu.constants`: the encodings of the browsers. None of
  them is slow.
- Your own, such as `["utf-8"]`, to be stricter.

```python
assert parse(LATIN, charsets=["iso-8859-1"]) == [("a", "é")]

try:
    parse(LATIN, charsets=["utf-8"])
except ParsingException as exc:
    assert str(exc) == "Charset is not supported."
```

The aliases are known: `latin1` and `iso-8859-1` are the same. `charset_key`
gives the name used to compare them, if you have to check a charset elsewhere,
such as the one of a JSON body:

```python
from kettu.parsers.multipart import charset_key


assert charset_key("latin1") == charset_key("ISO-8859-1")
assert charset_key("UTF8") == charset_key("utf-8")
```

Two details:

- UTF-8 is always accepted for a part that declares nothing, even if it is not
  in the list.
- The list is not checked. A name that python doesn't know is only found when a
  client uses it, as a `LookupError`: this is a mistake of the developer.

The field `_charset_`, by which an old form can give the charset of all the
others, is an ordinary field: it has no effect.

### The limits

| Option             | Default | What is limited |
|--------------------|---------|-----------------|
| `max_parts`        | 1000    | the number of parts |
| `max_text_size`    | 1 MiB   | all the fields together, and the headers of all the parts |
| `max_file_memory`  | 64 KiB  | what each file keeps in memory. Beyond, it goes to the disk |
| `use_tempfiles`    | `True`  | if false, a file larger than `max_file_memory` is refused |

A part can't have more than 8 headers, nor a header of more than 16 KiB.

Beyond a limit, a `ContentTooLarge` is raised. It is a `ParsingException`: catch
it first if you want to answer 413 instead of 400.

```python
from kettu.exceptions import ContentTooLarge


try:
    parse(FIELD + b"\r\n\r\n1", FIELD + b"\r\n\r\n2", max_parts=1)
except ContentTooLarge as exc:
    assert str(exc) == "Multipart form has too many parts."
```

**The size of the body is not limited**, so neither is the space that the files
take on the disk. The framework must count what it reads, and not only trust the
Content-Length: some requests have none.

The memory used by the files is also a matter of number: 1000 parts of 64 KiB
are 64 MB. Lower `max_parts` or `max_file_memory` if this is too much.

### What is refused

The parser is stricter than most of the others, so that nothing is lost in
silence:

- the body must start with a boundary: no text before the first part;
- each part must have a `Content-Disposition: form-data`, with a `name`;
- the Content-Type of a part must be valid;
- a field must be valid in its charset.

An empty name, `name=""`, is accepted. What comes after the last boundary is
ignored.

### All together

A WSGI application, with a limit for the body:

```python
from io import BytesIO
from kettu.exceptions import HTTPError


MAX_BODY = 10 * 1024 * 1024


def read_form(environ):
    parser = Multipart(environ["CONTENT_TYPE"], charsets=WEB_CHARSETS)
    try:
        remaining = int(environ.get("CONTENT_LENGTH") or 0)
        if remaining > MAX_BODY:
            raise ContentTooLarge("The body is too large.")
        while remaining:
            chunk = environ["wsgi.input"].read(min(remaining, 8192))
            if not chunk:
                break  # `close` tells if something is missing.
            remaining -= len(chunk)
            parser.feed_data(chunk)
        parser.close()
    except ContentTooLarge as exc:
        close_files(parser.form)
        raise HTTPError(413, str(exc)) from exc
    except ParsingException as exc:
        close_files(parser.form)
        raise HTTPError(400, str(exc)) from exc
    return parser.form


form = read_form({
    "CONTENT_TYPE": "multipart/form-data; boundary=limit",
    "CONTENT_LENGTH": str(len(body)),
    "wsgi.input": BytesIO(body),
})
assert form[0] == ("title", "Report")
close_files(form)
```

The messages of kettu can be shown to the client. In this example, a missing
boundary raises before the `try`: a framework that translates every
`ParsingException` handles it in the same way.

## API

### `kettu.parsers.multipart.Multipart`

`Multipart(content_type, *, charsets=None, max_parts=1000,
max_text_size=1048576, max_file_memory=65536, use_tempfiles=True)`

- `content_type`: the whole header, as a text. Only its boundary is used.
- `charsets`: the names of the accepted charsets. `None` accepts them all.
- `feed_data(chunk)`: some `bytes`, of any size.
- `close()`: raise a `ParsingException` if the final boundary is missing.
- `form`: a list of `(name, value)`. A part is added once it is complete.

After an exception, throw the parser away: what is in `form` is only good to be
closed.

### `kettu.parsers.multipart`

- `charset_key(name)`: the normalized name of a charset. An unknown one is
  returned too: use `codecs.lookup` to check that it exists.
- `MAX_PARTS`, `MAX_TEXT_SIZE`, `MAX_FILE_MEMORY`: the default limits.
- `MAX_HEADERS`, `MAX_HEADER_SIZE`: the limits of the headers of a part, which
  can't be changed.
