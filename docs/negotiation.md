# Negotiation

The client says what it prefers, the server what it has. `negotiate` chooses,
and returns one of the candidates, or `None` if the client accepts none of them.

```python
from kettu.headers import Accept, Languages


accept = Accept.from_string("text/html, application/json;q=0.5")
assert accept.negotiate(["application/json", "text/html"]) == "text/html"
assert accept.negotiate(["application/json", "image/png"]) == "application/json"
assert accept.negotiate(["image/png"]) is None

languages = Languages.from_string("fr-CA, en;q=0.8")
assert languages.negotiate(["de", "en"]) == "en"
```

What to do with `None` is up to you. For `Accept`, this is usually a 406. For
`Accept-Language`, a page in another language is better than an error: use a
default one.

The candidate is returned as you gave it: a text, a `ContentType` or a
`Language`.

## Concepts

### Range and candidate

`Accept` is a list of *ranges*, such as `text/html`, `text/*` or `*/*`. Each one
has a *quality*, from 0 to 1, which is 1 by default. A *candidate* is what the
server can send: it is always precise.

A quality of 0 is a refusal. `*/*, image/png;q=0` means "anything but PNG":

```python
accept = Accept.from_string("*/*, image/png;q=0")
assert accept.negotiate(["image/png"]) is None
assert accept.negotiate(["image/png", "image/webp"]) == "image/webp"
```

### How a candidate is chosen

First, each candidate gets the range that describes it **the most precisely**,
even if another one has a better quality. `quality_of` gives the result:

```python
accept = Accept.from_string("text/*, text/plain;q=0.2")
assert accept.quality_of("text/html") == 1
assert accept.quality_of("text/plain") == 0.2
assert accept.quality_of("image/png") == 0
```

Then the ranges are tried in turn, and the first one that has a candidate wins:

1. by quality, the highest first;
2. for the same quality, the most precise first;
3. for the same precision, **in the order of the header**;
4. if several candidates have the same range, in the order of your list.

```python
# 2: the precise one, although your list starts with the other.
accept = Accept.from_string("*/*, text/html")
assert accept.negotiate(["application/json", "text/html"]) == "text/html"

# 3: the order of the header.
accept = Accept.from_string("application/json, text/html")
assert accept.negotiate(["text/html", "application/json"]) == (
    "application/json")

# 4: your order.
accept = Accept.from_string("text/*")
assert accept.negotiate(["text/plain", "text/html"]) == "text/plain"
```

So put your preferred candidate first, but don't expect it to win when the
client named several types without any quality.

### The parameters of a media type

A range with a parameter only accepts the candidates that have the same one. It
is also more precise than the same range without it:

```python
accept = Accept.from_string("application/json;version=2, application/json;q=0.1")
v1, v2 = "application/json", "application/json;version=2"
assert accept.negotiate([v1, v2]) == v2
assert accept.quality_of(v1) == 0.1
```

`charset` is ignored: many clients ask for one that the candidates don't
declare.

### The regions of a language

A range covers a more precise language: `en` accepts `en-GB`. The other way
round, `en-GB` accepts `en`, if there is nothing better. But `fr-CA` does not
accept `fr-FR`:

```python
assert Languages.from_string("en").negotiate(["en-GB"]) == "en-GB"
assert Languages.from_string("en-GB").negotiate(["en"]) == "en"

languages = Languages.from_string("fr-CA")
assert languages.negotiate(["fr-FR"]) is None
assert languages.negotiate(["fr-FR"], strict=False) == "fr-FR"
```

`strict=False` accepts another region, as a last resort. It never comes before
a language that the client asked for, and never returns one it refused:

```python
languages = Languages.from_string("fr-CA, en;q=0.5")
assert languages.negotiate(["fr-FR", "en"], strict=False) == "en"
```

It doesn't mix the scripts either. The script is deduced when the tag doesn't
give it: Chinese is written differently in China and in Taiwan.

```python
languages = Languages.from_string("zh-CN")
assert languages.negotiate(["zh-TW"], strict=False) is None
assert languages.negotiate(["zh-SG"], strict=False) == "zh-SG"
```

For `en`, the candidates `en` and `en-US` are worth the same: the first of your
list wins. Put the generic one first if you prefer it.

### The tags are normalized

`_` is read as `-`, the case is fixed, and the former codes are replaced:

```python
from kettu.headers import Language


assert Language("fr_ca").tag == "fr-CA"
assert Language("iw").tag == "he"
assert Languages.from_string("he").negotiate(["iw"]) == "iw"
```

A `Language` can be compared to a text, but this text must be normalized:
`Language("iw") == "iw"` is false.

### Whose mistake is it

A malformed header is the mistake of the client: `from_string` raises a
`ParsingException`. A malformed candidate is yours: `negotiate` raises a
`ValueError` that is not a `ParsingException`, so it doesn't become a 400.

```python
from kettu.exceptions import ParsingException


try:
    Accept.from_string("text/html, png")
except ParsingException as exc:
    assert str(exc) == "Media type is malformed."

try:
    accept.negotiate(["png"])
except ValueError as exc:
    assert not isinstance(exc, ParsingException)
```

A single malformed range makes the whole header malformed. Two mistakes of the
default client of Java are accepted: `*` instead of `*/*`, and `q=.2`.

## API

### `Accept`

A tuple of `MediaType`, sorted: by quality, then by precision.
`Accept(())` accepts anything.

- `Accept.from_string(header)`: an empty text is malformed.
- `negotiate(candidates)`: the preferred candidate, or `None`.
- `quality_of(candidate)`: from 0, refused, to 1.
- `as_header()`, `caster(value)`.

### `MediaType`

`MediaType(maintype, subtype, options={}, quality=1.0)`, a range of `Accept`. It
is a [`ContentType`](headers.md#contenttype), with:

| Attribute     | |
|---------------|---|
| `maintype`    | `text`, or `*` |
| `subtype`     | `html`, or `*` |
| `quality`     | a `float` |
| `options`     | the parameters, without the quality |
| `required`    | those that a candidate must have: all but `charset` |
| `specificity` | its precision, to compare it to others |

- `match(candidate)`: whether the range accepts it, whatever the quality is.

### `Languages`

A tuple of `Language`, sorted like `Accept`. `Languages(())` accepts anything.

- `Languages.from_string(header)`: an empty text is malformed.
- `negotiate(candidates, *, strict=True)`: the preferred candidate, or `None`.
- `quality_of(candidate)`: from 0, refused, to 1. It is always strict.
- `as_header()`, `caster(value)`.

### `Language`

`Language(tag, quality=1.0)`. A malformed tag raises a `ValueError`, and
`Language.from_string`, which also reads the quality, a `ParsingException`.

| Attribute     | |
|---------------|---|
| `language`    | a `LanguageTag`: `language`, `script`, `territory`, `others`. `None` for `*` |
| `tag`         | the normalized tag, without the quality |
| `quality`     | a `float` |

- `match(other)`: whether the range accepts this language, whatever the quality
  is.
- `match_level(other)`: how precisely. 0: no match, 1: with `*`, 2: with a more
  generic language, 3 and more: the range covers it.
- `covers(other)`: every part of this tag is in the other one.
- `is_variant_of(other)`: the same language and the same script, whatever the
  region is.

`str()` gives the header, with the quality: use `tag` for an attribute `lang`.
