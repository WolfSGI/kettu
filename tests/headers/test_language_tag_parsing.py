import pytest
from kettu.exceptions import ParsingException
from kettu.headers import Languages
from kettu.headers.language import LanguageTag, parse_language_tag


@pytest.mark.parametrize("value, expected", [
    ("fr", LanguageTag("fr")),
    ("FR_ca", LanguageTag("fr", None, "CA")),
    ("zh-hant-tw", LanguageTag("zh", "Hant", "TW")),
    ("es-419", LanguageTag("es", None, "419")),
    ("sl-rozaj-1994", LanguageTag("sl", None, None, ("rozaj-1994",))),
    ("de-DE-u-co-phonebk-x-a", LanguageTag(
        "de", None, "DE", ("u-co-phonebk", "x-a"))),
    # langcodes takes the region for an extended language.
    ("zh-cmn-419", LanguageTag("zh", None, "419", ("cmn",))),
    ("x-klingon", LanguageTag("x-klingon")),
    ("und-FR", LanguageTag(None, None, "FR")),
])
def test_language_tag_subtags(value, expected):
    assert parse_language_tag(value) == expected


@pytest.mark.parametrize("value, expected", [
    ("i-klingon", "tlh"),
    ("zh-min-nan", "nan"),
    ("sh", "sr-Latn"),
    ("sh-Cyrl", "sr-Cyrl"),
    ("cnr", "sr-ME"),
    ("cnr-RS", "sr-RS"),
    ("cnr-Latn", "sr-Latn-ME"),
    ("en-UK", "en-GB"),
])
def test_language_tag_replacements(value, expected):
    assert parse_language_tag(value).to_tag() == expected


@pytest.mark.parametrize("value", [
    "", "a", "a1", "1901", "Latn", "fr-", "-fr", "fr--CA", "fr-CA-FR",
    "fr-CA-Latn", "fr-123456789", "fr-x", "fr-u", "fr-a-b-foo", "x", "x-",
    "fr-é", "fr\n", "fr-١٢٣", "fr CA",
])
def test_language_tag_malformed(value):
    with pytest.raises(ValueError):
        parse_language_tag(value)


@pytest.mark.parametrize("tag", [
    "fr" + "-abcde" * 10_000,
    "fr" + "-a-bc" * 10_000,
    "fr-x" + "-abc" * 10_000,
])
def test_language_tag_of_any_length(tag):
    # langcodes would raise a RecursionError.
    [language] = Languages.from_string(tag)
    assert language.language.language == "fr"

    with pytest.raises(ParsingException):
        Languages.from_string(tag + "-!")
