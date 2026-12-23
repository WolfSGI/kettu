# Changelog

## 0.4 (unreleased)

### Breaking changes

**Errors**

- All the parsers raise `ParsingException` on malformed input, always with a
  message. It is a subclass of `ValueError`. None of them raises `HTTPError`
  anymore: `Ranges.from_string` used to.

**Cookies and response headers**

- `Cookies.as_header()` is removed. Use `Cookies.as_headers()`, which yields
  one value per cookie.
- `ResponseHeaders.items()` yields one `Set-Cookie` pair per cookie. Do not
  turn it into a `dict`: only the last cookie would remain.
- `ResponseHeaders` rejects `\r`, `\n` and `\0` in names and values with a
  `ValueError`. Cookies and links are checked by `items()`.
- Header values must be strings: anything else raises a `TypeError`.
- `UNSET` is evaluated as false.

**Negotiation**

- `Accept` and `Languages` keep the entries with a null quality, at the end.
  The `keep_null` parameter of `from_string` is removed.
- `Languages.negotiate()` honors the region: `fr-CA` does not match `fr-FR`
  anymore, unless `strict=False` is given.

**Multipart**

- Empty fields are kept, as `(name, "")`.
- A part is a file if it has a `filename`. Without one, a `text/*` part is a
  string, decoded with its own charset. Other types are still file objects.
- The unused `files` slot is removed.

**Others**

- `Ranges.resolve()` discards the ranges starting after the end, and raises
  `RangeNotSatisfiable` if none is left.
- `bytes_multipart` is removed.
- `Query.from_string()` is lenient by default (`strict_parsing=False`).
- `ContentType` equality takes the options into account.
- `ContentType.as_header()` quotes the parameters that require it.
- `Link.from_string()` requires the target to be between angle brackets.
- `CORSPolicy` rejects `credentials=True` with the `*` origin.
- `orjson` is not a dependency anymore.

### Added

- `Languages.negotiate(..., strict=False)`: accept another region of the same
  language, if the script is the same.
- `Accept.quality_of()` and `Languages.quality_of()`.
- `Language.covers()`, `Language.is_variant_of()` and
  `Language.match_level()`.
- `ETag.compare(..., weak=True)`: weak comparison, for `If-None-Match`.
- `ETags.match()`, with support for the `*` wildcard.
- `Multipart.close()`: raise `ParsingException` if the body is truncated.
- `RangeNotSatisfiable`, with the `size` needed by a 416 response.
- `ResponseHeaders` can be created from any mapping or iterable of pairs.

### Fixed

- `Accept`, `Accept-Language`: `q=1` and `q=0` were rejected.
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
- `ResponseHeaders`: `values()` failed with cookies, `clear()` kept the
  cookies and the links, and setting a missing property to `None` failed.
- `CORSPolicy.preflight()`: `max_age` and `credentials` were missing.
- `parse_host()`: an empty port (`example.com:`) is supported.
- Packaging: the subpackages are declared.

### Upgrading a framework

1. Translate `ValueError` into a 400 response wherever a header is parsed.
   This covers `ParsingException`.
2. Translate `RangeNotSatisfiable` into a 416 response, with
   `Content-Range: bytes */{size}`.
3. Call `Multipart.close()` after the last `feed_data()`.
4. Pass `list(headers.items())` to `start_response`.
5. Handle the `None` returned by `negotiate()`: a 406 response for `Accept`,
   preferably a default language for `Accept-Language`.
