# Changelog

## 0.6 (2026-12-26)

### Breaking changes

- The `%` of a cookie value is escaped: `a%20b` was written as it is, and read
  back as `a b`. If you encoded your values before giving them to `Cookies`,
  don't do it anymore.

### Added

- `ContentDisposition`, to write this header with any filename. A quote in the
  name could add parameters to the header, and `€` could not be sent.
  `ResponseHeaders.content_disposition` accepts it. It still accepts a text.
- `kettu.conditions.evaluate_conditions`: tell if the conditional headers of a
  request lead to a 304 or to a 412.
- `BasicAuthParams.from_string`, to decode the credentials of the `basic`
  scheme. `Authorization` still gives them as they were received.

### Changed

- `Accept-Language` is parsed and negotiated faster: the tags already seen are
  kept, up to 256 of them.
- `CORSPolicy.preflight` yields the same headers, in another order.

### Fixed

- The `expires` of a cookie is converted to UTC. The hour was written as it is,
  whatever its timezone was.
- `Ranges.unit` is in lower case: `Bytes=0-1` was not recognized.

## 0.5 (2026-12-26)

### Breaking changes

- The `content_type` of a file in a multipart form is a string, like its
  `filename`. It was in bytes: remove the `.decode()`.
- A part of a multipart form without a `name` raises a `ParsingException`. It
  was accepted, with an empty name. An explicit `name=""` still is.
- The `Cookie` header is read by kettu itself, no longer by `biscuits`, which
  still writes the cookies. Only a semicolon separates two cookies, and it
  always does, even between quotes. See below for what this fixes.

### Added

- A documentation, in `docs`, whose examples are executed by the tests.

### Fixed

- `Cookies.set(..., max_age=0)` removes the cookie: `Max-Age=0` was not sent.
  The `max_age` of a `Cookie` is `None` when it is not given, instead of `0`.
- `Cookies.from_string()` doesn't lose cookies anymore. `biscuits` ignored:
  - those after the 4096th character of the whole header;
  - those with a `%` that is not an escape, like `100%`, or with an escaped
    character that is not ASCII, like `%C3%A9`;
  - those that follow a quote that is never closed.
- `Cookies.from_string()` keeps the commas in the values. `a=x,y=z` gave two
  cookies.

## 0.4 (2026-12-25)

### Breaking changes

**Errors**

- All the parsers raise `ParsingException` on malformed input, always with a
  message. It is a subclass of `ValueError`. None of them raises `HTTPError`
  anymore: `Ranges.from_string` used to.

**Cookies and response headers**

- `Cookies.as_header()` is removed. Use `Cookies.as_headers()`, which yields
  one value per cookie.
- `ResponseHeaders.items()` yields one `Set-Cookie` pair per cookie. Do not
  turn it into a `dict`: only the last cookie would remain. `dict(headers)`
  keeps them all.
- `ResponseHeaders["Set-Cookie"]` is a tuple, with one value per cookie. It is
  the only header with several values. The cookies are still written through
  the `cookies` attribute.
- `ResponseHeaders` rejects `\r`, `\n` and `\0` in the values with a
  `ValueError`, and what is not a token in the names, like `X Y` or `X:`.
  Cookies are checked by `Cookies.as_headers()`.
- The name of a cookie must be a token, as required by RFC 6265: `a b`, `a;b`
  or `user:name` raise a `ValueError`. So does a `path`, `domain` or `samesite`
  with a semicolon, a control character or anything but ASCII.
- `ETag.as_header()` raises a `ValueError` if the value has a double quote, a
  space, a control character or anything but ASCII, as required by RFC 9110.
  `a"b` was sent as two etags. `str(etag)` does not check anything.
- `content_length`, `age` and `access_control_max_age`, in `ResponseHeaders`,
  accept an integer. They raise a `ValueError` if the value is not made of
  digits, like `abc` or `-1`. So does `CORSPolicy` for `max_age`: use `0` to
  disable the cache, `-1` is not valid.
- `ResponseHeaders.retry_after` accepts an integer, a `datetime` or a text. It
  raises a `ValueError` if this is neither a number of seconds nor a date.
- `ResponseHeaders` stores and yields the names in lower case, as required by
  HTTP/2 and ASGI: `etag` instead of `Etag`. They are still read and written
  in any case, and the equality ignores it too.
- `header_property` is a class. Its `multiple` argument is required: it tells
  if `ResponseHeaders.add()` merges the values or replaces the existing one.
- `ResponseHeaders.links` works like `etag`: it is assigned with a string or
  with several `Link`, and read as a string. Replace `headers.links.add(...)`
  with `headers.add(Link(...))`. `headers["Link"]` can be assigned too.
- The properties of `ResponseHeaders`, such as `content_type`, raise a
  `ValueError` that is not a `ParsingException` if the value is malformed, as
  this is an error of the developer.
- Header values must be strings: anything else raises a `TypeError`.
- `UNSET` is evaluated as false.
- `ResponseHeaders.add()` replaces the headers that can only have one value,
  like `Content-Type`, instead of merging them. The `merge` argument is
  removed: use `headers[name] = value` to replace a value.

**Negotiation**

- `Accept` and `Languages` keep the entries with a null quality, at the end.
  The `keep_null` parameter of `from_string` is removed.
- `Languages.negotiate()` honors the region: `fr-CA` does not match `fr-FR`
  anymore, unless `strict=False` is given.

**Multipart**

- The dependency `multifruits` is replaced by `multipart` (>= 2.0). It can't be
  installed along with `python-multipart`, which has a module of the same name.
- The body must start with a boundary, a part can't have more than 8 headers,
  and its disposition must be `form-data`. An empty form is accepted.
- `filename*` is ignored, as required by RFC 7578. The names are decoded as
  the browsers encode them (`%22`), and a Windows path is reduced to the name.
- The files do not have the attribute `params` anymore.

- Empty fields are kept, as `(name, "")`.
- A part is a file if it has a `filename`. Without one, a `text/*` part is a
  string, decoded with its own charset. Other types are still file objects.
- An unknown charset raises `ParsingException`. The `charsets` argument
  restricts those a text part can use: `Multipart(..., charsets=["utf-8"])`.
  Without it, a client can use 'punycode', which is slow enough to block a
  server: `kettu.constants.WEB_CHARSETS` has the encodings of the browsers.
- A form is limited to 1000 parts (`max_parts`) and 1 MiB of text
  (`max_text_size`). `ContentTooLarge` is raised beyond.
- A file larger than 64 KiB (`max_file_memory`) is a temporary file instead of
  a `BytesIO`: use `read()`, there is no `getvalue()`. It is refused with
  `use_tempfiles=False`.
- The unused `files` slot is removed.

**Others**

- `Ranges.resolve()` discards the ranges starting after the end, and raises
  `RangeNotSatisfiable` if none is left.
- `bytes_multipart` is removed.
- `parse_host()` raises `ParsingException` if the host is malformed, such as
  `user@host`, `a/b` or `[::1`, or if the port is above 65535. The name is
  lowercased.
- `Accept`, `MediaType` and `ContentType` raise `ParsingException` if a type is
  malformed, such as `html`, `text/`, `a/b/c` or `a b/c`. `ContentType` also
  rejects an empty value and the wildcards. `Accept` still supports a single
  `*`, sent by the default client of java.
- `Accept`: the parameters of a range are no longer ignored, except `charset`.
  `application/json;version=2` alone does not match `application/json` anymore,
  and a range with parameters takes precedence over the same one without any.
  `MediaType.specificity` is a tuple.
- `Link`: UTF-8 is the only charset accepted in `title*`, as required by
  RFC 8187.
- `ResponseHeaders.location` encodes the URL with `encode_uri()`. What is
  already encoded is kept. Use `headers["Location"]` to skip the encoding.
- `MediaType` and `Language`: the quality is part of the equality, except with
  a string or a `ContentType`. `a/b;q=0` was equal to `a/b`.
- `str()` gives the value of the header for `Accept`, `Language`, `Languages`,
  `ETags`, `Link` and `Links`, like the other ones. The tag of a `Language`,
  without the quality, is given by the new `Language.tag`.
- `Accept` and `Languages`: an invalid candidate raises a `ValueError` that is
  not a `ParsingException`, as this is an error of the developer.
- `encode_uri()` keeps the delimiters of the URI, such as `&`, `+` and `:`.
  `/s?a=1&b=2` became `/s?a=1%26b=2`, a single parameter. A value that contains
  a `&` must be encoded first, with `urllib.parse.urlencode`. A newline raises
  a `ValueError`, instead of being removed.
- `Query.from_string()` is lenient by default (`strict_parsing=False`).
- `Query.as_bool()` is true for a parameter without a value, like `?flag`.
- `Query.as_float()` raises a `ParsingException` for `nan`, `inf` and the
  numbers that are too large, like `1e400`.
- `ContentType` equality takes the options into account.
- `MediaType`: the quality is not part of `options` anymore.
- `REDIRECT_STATUSES` does not contain 304 anymore. `EMPTY_STATUSES` contains
  103 and 205.
- `ContentType.as_header()` quotes the parameters that require it.
- `ContentType.as_header()` keeps the order of the parameters, they are no
  longer sorted.
- `Link.from_string()` requires the target to be between angle brackets.
- `CORSPolicy` rejects `credentials=True` with the `*` origin.
- `Language.language` is a `LanguageTag` instead of a `langcodes.Language`.
- `Language`: a tag must start with a language of 2 or 3 letters, as required
  by RFC 5646. `a1`, `1901` or `Latn` alone are refused.
- `BodyT` moved from `kettu.response` to `kettu.types`. The type variable `F`
  is removed.
- `orjson` is not a dependency anymore.
- `constantdict` replaces `frozendict`, which has no compiled version for python
  3.11 and later. `Query` and the options of a `ContentType` are still a
  `dict` that can not be modified.

### Added

- `Languages.negotiate(..., strict=False)`: accept another region of the same
  language, if the script is the same.
- `Accept.quality_of()` and `Languages.quality_of()`.
- `Language.covers()`, `Language.is_variant_of()` and
  `Language.match_level()`.
- `ETag.compare(..., weak=True)`: weak comparison, for `If-None-Match`.
- `ETags.match()`, with support for the `*` wildcard.
- `ContentType`, `MediaType`, `Accept`, `Language` and `Languages` can be
  hashed.
- `ContentType`, `MediaType`, `Language` and `Link` have a readable `repr()`.
- `ContentType` and `MediaType`: `options` can be left out.
- `Multipart.close()`: raise `ParsingException` if the body is truncated.
- `kettu.request`: `RequestHeaders` parses the headers of a request. A
  framework only has to implement `get_raw()`, according to its transport.
  `merge_headers()` merges the headers received several times.
- `HTTPError` accepts `headers`, for the statuses that need some.
- `ResponseHeaders.add()` accepts the objects that know their own header, like
  `headers.add(Link("/a", "next"))` or `headers.add(Cookie("a", "b"))`.
  `kettu.types.Header` is the protocol to follow, `HeaderT` accepts a string
  too.
- `ResponseHeaders` declares the 38 most common headers of a response, such as
  `vary`, `cache_control` or `access_control_allow_origin`. A subclass
  can declare its own, and `header_property.add()` can be overridden to change
  the way the values are merged.
- `text_guard()` creates a function that refuses the characters matched by a
  regular expression. It can be the `caster` of a `header_property`.
- `kettu.headers.casters`: `cast_integer()`, `cast_http_datetime()`,
  `cast_retry_after()` and `cast_quoted_list()` can also be used by the
  headers of another package. They are exported by `kettu.headers`.
- `kettu.headers.Cookie` is a subclass of the one of `biscuits`.
- `ResponseHeaders.copy()`, and support for cookies in `update()`.
- The `expires` and `last_modified` properties accept strings.
- `Query.as_bool()`, `as_int()` and `as_float()` accept a `default`, for the
  missing parameters. They raise `ParsingException` on malformed values.
- `py.typed`: the type checkers can use the annotations. Every function is
  annotated.
- `RangeNotSatisfiable`, with the `size` needed by a 416 response.
- `ContentTooLarge`, a `ParsingException` that can become a 413 response.
- `ResponseHeaders` can be created from any mapping or iterable of pairs.

### Fixed

- `Language.as_header()`: a quality with more than 3 decimals was not valid.
  A quality of 1 is left out, as `MediaType` does.
- `Accept-Language`: every language sent by the clients was kept in memory
  forever. This could be used to exhaust the memory of the server.
- `Accept-Language`: a tag of a few thousand characters raised a
  `RecursionError`. The tags are not parsed by `langcodes` anymore.
- `Language`: the region of `zh-cmn-419` was ignored.
- `Accept`, `Accept-Language`: `q=1` and `q=0` were rejected.
- `Accept`, `Accept-Language`: `q=.2` is supported. It is not valid, but it is
  sent by the default client of java.
- `Accept`, `Accept-Language`: a type or a language excluded with `q=0` could
  still be selected through a wildcard. The most specific range now sets the
  quality.
- `Accept-Language`: `en-GB` could select `en-US` even if `en-GB` was
  available.
- `Multipart`: a multibyte character split between two chunks raised an
  error, and so did header names in lower case.
- `Link`, `ContentType`, `MediaType`: the equality was wrong, different
  objects could be equal. `Link` objects can be hashed.
- `Link`: commas, equal signs and semicolons in quotes, `type`, `title*`,
  extensions, parameters without a value and encoded targets are supported in
  both directions.
- `ETag`: `!=` was inconsistent with `==`, and `W/"..."` was quoted twice when
  given as a string.
- `ETags`: an etag containing a comma was split.
- `Digest` authorization: unknown parameters are ignored, the names are
  case-insensitive, and escaped quotes are supported.
- `Cookies`: the values are written and read in UTF-8. `é` was sent in latin-1
  and `€` could not be sent at all. The values that are not in UTF-8 are read
  as before.
- `ResponseHeaders`: `values()` failed with cookies, `clear()` kept the
  cookies and the links, and setting a missing property to `None` failed.
- `CORSPolicy.preflight()`: `max_age` and `credentials` were missing.
- `Accept`: a candidate with parameters (`text/html; charset=utf-8`) was never
  matched by `text/html`, even to be excluded with `q=0`.
- `Accept`: `te*/*` matched `text/html`, and the commas in quoted parameters
  split the value.
- `parse_http_datetime()`: the dates without timezone, like the ones in the
  asctime format, are in UTC. They could not be compared to other dates.
- `serialize_http_datetime()`: the result depended on the locale.
- `parse_wsgi_path()`: two leading slashes were kept. Redirecting to such a
  path would lead to another host.
- `parse_wsgi_path()`: with python 3.12, the segments of the paths sent by the
  clients were kept in memory forever.
- `Accept`, `MediaType`, `Languages`, `Language`: the casters rejected their
  own instances.
- `encode_uri()`: what was already encoded was encoded twice.
- `MediaType.as_header()`: the quality given to the constructor was missing.
- `Cookies.from_string()`: the annotation did not match the returned type.
- `parse_host()`: an empty port (`example.com:`) is supported.
- Packaging: the subpackages are declared, and the source archive contains all
  the tests and the changelog.

### Upgrading a framework

1. Translate `ParsingException` into a 400 response. Catching `ValueError`
   would hide the errors of the application itself.
2. Translate `RangeNotSatisfiable` into a 416 response, with
   `Content-Range: bytes */{size}`.
3. Pass the `headers` of `HTTPError` to the response.
4. Call `Multipart.close()` after the last `feed_data()`. Limit the size of
   the body, and close the files at the end of the request.
5. Pass `list(headers.items())` to `start_response`.
6. Handle the `None` returned by `negotiate()`: a 406 response for `Accept`,
   preferably a default language for `Accept-Language`.
