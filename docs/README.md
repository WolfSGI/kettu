# Documentation of kettu

The [README](../README.md) shows each part in a few lines. These pages take
them in turn: first the concepts, then the API.

1. [The headers of a request](request.md): `RequestHeaders`, what to implement,
   and what to do with a malformed value.
2. [Negotiation](negotiation.md): `Accept` and `Accept-Language`, and how a
   candidate is chosen.
3. [The headers, one by one](headers.md): content type, query, cookies,
   authorization, etags, ranges, links, host, path and dates.
4. [The headers of a response](response.md): `ResponseHeaders`, its properties
   and how to declare your own.
5. [The multipart parser](multipart.md): fields, files, charsets and limits.
6. [The rest](others.md): exceptions, CORS, constants and types.

To write a framework, read the request, the response and the multipart parser.
The two other pages on headers can be read when you need them.

## The ideas behind kettu

- **It is a toolkit, not a framework.** kettu reads and writes values. It never
  sends a response, and it knows neither WSGI nor ASGI.
- **The policy belongs to the framework.** Which charsets are accepted, how
  large a body can be, whether a malformed header is a 400 or is ignored: kettu
  gives the means, and the framework chooses.
- **The client and the developer are not wrong in the same way.** What a client
  sends raises a `ParsingException`. A mistake in the code raises something
  else, such as a `ValueError` or a `TypeError`. See
  [the exceptions](others.md#the-exceptions).
- **What is read can be written.** Most of the headers have a `from_string` and
  an `as_header`, and `str()` gives the value of the header.

## The names used everywhere

| Name                 | What it does |
|----------------------|--------------|
| `from_string(value)` | parse what a client sent. Raise a `ParsingException` if it is malformed |
| `as_header()`        | the value to send. Can raise a `ValueError` if the object can't be written |
| `caster(value)`      | the value to send, from a text or from an object. Used by `ResponseHeaders` |
| `header_name`        | the name of the header, for `ResponseHeaders.add` |

Not every class has the four of them: a `Query` is not a header, and nobody
writes an `Authorization` in a response.

## About the examples

The examples of a page follow each other, as a single module, and they are
executed by the tests of kettu.

[wolf](https://github.com/WolfSGI/wolf) is a framework built on kettu: its
`wolf.app.request`, `wolf.app.parsers` and `wolf.app.nodes` modules are a
complete example of what these pages describe.
