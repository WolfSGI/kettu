import langcodes
import pytest
from langcodes.data_dicts import LANGUAGE_REPLACEMENTS, LIKELY_SUBTAGS
from kettu.exceptions import ParsingException
from kettu.headers import Languages, Language
from kettu.headers.constants import Specificity
from kettu.headers.language import LanguageTag, parse_language_tag

def test_language():
    lang = Language.from_string('en-EN;q=0.5')
    assert lang.language.language == "en"
    assert lang.language.territory == "EN"
    assert lang == "en-EN"
    assert lang.quality == 0.5

    lang = Language.from_string('en-EN ; q=0.555')
    assert lang.language.language == "en"
    assert lang.language.territory == "EN"
    assert lang == "en-EN"
    assert lang.quality == 0.555
    assert lang.as_header() == "en-EN;q=0.555"


def test_language_wildcard_comparison():
    lang = Language.from_string('*')
    assert lang.specificity == Specificity.NONSPECIFIC
    assert lang.language == None

    assert lang != 'en'
    assert lang.match('en')
    assert lang.match('en-US')


def test_language_partially_specific_comparison():
    lang = Language.from_string('en')
    assert lang.specificity == Specificity.PARTIALLY_SPECIFIC

    assert lang != 'en-US'
    assert lang.match('en')
    assert lang.match('en-US')
    assert not lang.match('fr')


def test_languages():
    langs = Languages.from_string(
        'en-EN;q=0.5, fr-FR;q=0.8, de; q=0.3, ru; q=0.0'
    )
    assert len(langs) == 4
    assert langs == ('fr-FR', 'en-EN', 'de', 'ru')
    assert langs[0].quality == 0.8
    assert langs[1].quality == 0.5
    assert langs[2].quality == 0.3
    assert langs[3].quality == 0.0
    assert langs.as_header() == 'fr-FR;q=0.8,en-EN;q=0.5,de;q=0.3,ru;q=0'

    langs = Languages.from_string("*;q=0.5, en-EN;q=0.5")
    assert len(langs) == 2
    assert langs == ('en-EN', '*')
    assert langs.as_header() == 'en-EN;q=0.5,*;q=0.5'


def test_language_negotiation():
    langs = Languages.from_string(
        'en-EN;q=0.5, fr-FR;q=0.8, de; q=0.3, ru; q=0.0'
    )
    assert langs.negotiate(('fr-FR', 'en-EN')) == 'fr-FR'
    assert langs.negotiate(('ru', 'de-DE')) == 'de-DE'

    langs = Languages.from_string('en-EN;q=0.5')
    assert langs.negotiate(('fr-FR', 'en')) == 'en'

    langs = Languages.from_string('fi-FI')
    assert langs.negotiate(('fr-FR', 'en')) is None


@pytest.mark.parametrize('weight, quality', [
    ('0', 0.0), ('0.', 0.0), ('0.000', 0.0), ('0.5', 0.5), ('0.555', 0.555),
    ('.5', 0.5), ('1', 1.0), ('1.', 1.0), ('1.0', 1.0), ('1.000', 1.0),
])
@pytest.mark.parametrize('param', ['q', 'Q'])
def test_languages_valid_weights(param, weight, quality):
    parsed = Languages.from_string(f'fr;{param}={weight}')
    assert parsed[0].quality == quality


@pytest.mark.parametrize('weight', [
    '', '.', '2', '1.1', '1.001', '0.1234', '1.0000', '-1', '01', 'abc',
])
def test_languages_invalid_weights(weight):
    with pytest.raises(ValueError):
        Languages.from_string(f'fr;q={weight}')


def test_languages_null_weight_is_an_exclusion():
    langs = Languages.from_string('en;q=0, fr;q=1')
    assert langs == ('fr', 'en')
    assert langs.quality_of('en') == 0
    assert langs.negotiate(('en', 'fr')) == 'fr'
    assert langs.negotiate(('en-US',)) is None

    langs = Languages.from_string('en;q=0, *')
    assert langs.negotiate(('en-US', 'de')) == 'de'
    assert langs.negotiate(('en',)) is None

    langs = Languages.from_string('en-GB;q=0, en')
    assert langs.negotiate(('en-GB', 'en-US')) == 'en-US'
    # Excluding a region does not exclude the language.
    assert langs.negotiate(('en-GB', 'en')) == 'en'

    # A valid header that accepts nothing.
    langs = Languages.from_string('*;q=0')
    assert langs.negotiate(('en',)) is None


def test_languages_negotiation_honors_the_region():
    langs = Languages.from_string('en-GB')
    assert langs.negotiate(('en-US', 'en-GB')) == 'en-GB'
    # The exact language is preferred over the generic one.
    assert langs.negotiate(('en', 'en-GB')) == 'en-GB'
    assert langs.negotiate(('en-US', 'en')) == 'en'
    # Another region is not a match...
    assert langs.negotiate(('en-US',)) is None
    # ...unless the generic language is accepted too.
    langs = Languages.from_string('en-GB, en;q=0.8')
    assert langs.negotiate(('en-US',)) == 'en-US'


def test_language_match_with_script():
    assert Language('zh-Hant').match('zh-Hant-TW')
    assert Language('zh-TW').match('zh-Hant-TW')
    assert not Language('zh-Hant').match('zh-Hans')
    assert not Language('zh-Hant-TW').match('zh-Hans-CN')


def test_language_match_wildcard_candidate():
    assert Language('*').match(Language('*'))
    assert not Language('en').match(Language('*'))


def test_language_covers():
    assert Language('en').covers(Language('en'))
    assert Language('en').covers(Language('en-GB'))
    assert not Language('en-GB').covers(Language('en'))
    assert not Language('en-GB').covers(Language('en-US'))
    assert not Language('en').covers(Language('fr'))
    assert Language('zh-TW').covers(Language('zh-Hant-TW'))

    assert Language('*').covers(Language('en'))
    assert Language('*').covers(Language('*'))
    assert not Language('en').covers(Language('*'))


def test_language_is_variant_of():
    assert Language('fr-CA').is_variant_of(Language('fr-FR'))
    assert Language('zh-TW').is_variant_of(Language('zh-Hant'))
    assert not Language('zh-TW').is_variant_of(Language('zh-CN'))
    assert not Language('fr-CA').is_variant_of(Language('en-CA'))
    assert not Language('fr').is_variant_of(Language('*'))
    assert not Language('*').is_variant_of(Language('fr'))


@pytest.mark.parametrize('header, supported, strict, lenient', [
    # Another region, only if not strict.
    ('fr-CA', ('fr-FR',), None, 'fr-FR'),
    ('fr-CA', ('en', 'fr-FR'), None, 'fr-FR'),
    ('fr-CA', ('en',), None, None),
    # A strict match always wins.
    ('fr-CA', ('fr-FR', 'fr-CA'), 'fr-CA', 'fr-CA'),
    ('fr-CA', ('fr-FR', 'fr'), 'fr', 'fr'),
    ('fr-CA, en;q=0.8', ('en', 'fr-FR'), 'en', 'en'),
    # A wildcard yields, unless its quality is higher.
    ('fr-CA, *;q=0.1', ('de', 'fr-FR'), 'de', 'fr-FR'),
    ('fr-CA, *', ('de', 'fr-FR'), 'de', 'fr-FR'),
    ('fr-CA;q=0.1, *', ('de', 'fr-FR'), 'de', 'de'),
    ('fr;q=0.5, *', ('fr', 'de'), 'de', 'de'),
    # Exclusions are honored.
    ('fr-CA, fr-FR;q=0', ('fr-FR',), None, None),
    ('fr-CA, fr-FR;q=0', ('fr-FR', 'fr-BE'), None, 'fr-BE'),
    ('fr-CA, *;q=0', ('fr-FR',), None, None),
    ('fr-CA;q=0', ('fr-FR',), None, None),
    # An explicit quality is not overridden by a variant.
    ('fr-CA, *, fr-FR;q=0.2', ('de', 'fr-FR'), 'de', 'de'),
    # The script matters.
    ('zh-TW', ('zh-CN',), None, None),
    ('zh-TW', ('zh-Hans', 'zh-Hant'), None, 'zh-Hant'),
])
def test_languages_negotiation_strictness(header, supported, strict, lenient):
    langs = Languages.from_string(header)
    assert langs.negotiate(supported) == strict
    assert langs.negotiate(supported, strict=False) == lenient

    # Language instances are returned unchanged.
    instances = tuple(Language(tag) for tag in supported)
    result = langs.negotiate(instances, strict=False)
    if lenient is None:
        assert result is None
    else:
        assert result is instances[supported.index(lenient)]


def test_languages_strict_is_keyword_only():
    with pytest.raises(TypeError):
        Languages.from_string('fr').negotiate(('fr',), False)


@pytest.mark.parametrize('value, tag, normalized', [
    ('fr', LanguageTag('fr'), 'fr'),
    ('EN_us', LanguageTag('en', None, 'US'), 'en-US'),
    ('zh-hant-tw', LanguageTag('zh', 'Hant', 'TW'), 'zh-Hant-TW'),
    ('es-419', LanguageTag('es', None, '419'), 'es-419'),
    ('en-GB-oxendict', LanguageTag('en', None, 'GB', ('oxendict',)),
     'en-GB-oxendict'),
    ('und-CH', LanguageTag(None, None, 'CH'), 'und-CH'),
    # Obsolete codes.
    ('iw', LanguageTag('he'), 'he'),
    ('sh', LanguageTag('sr', 'Latn'), 'sr-Latn'),
    ('zh-min-nan', LanguageTag('nan'), 'nan'),
    ('en-UK', LanguageTag('en', None, 'GB'), 'en-GB'),
])
def test_language_tag(value, tag, normalized):
    assert parse_language_tag(value) == tag
    assert tag.to_tag() == normalized
    assert str(Language(value)) == normalized


def test_language_tag_same_results_as_langcodes():
    """We rely on its internals: this detects any discrepancy."""
    tags = {*LANGUAGE_REPLACEMENTS, *LIKELY_SUBTAGS}
    for language in ('fr', 'en', 'zh', 'sr', 'uz', 'pa', 'ku', 'iw', 'sh'):
        for script in ('', '-Latn', '-Hant', '-Cyrl'):
            for region in ('', '-FR', '-UK', '-TW', '-RS', '-PK', '-419'):
                tags.add(language + script + region)

    for value in tags:
        tag = parse_language_tag(value)
        expected = langcodes.Language.get(value)
        assert (tag.language, tag.script, tag.territory) == (
            expected.language, expected.script, expected.territory), value
        if tag.likely_script is not None and tag.language is not None:
            assert tag.likely_script == expected.maximize().script, value


def test_languages_unknown_are_not_kept_in_memory():
    caches = (langcodes.Language._PARSE_CACHE, langcodes.Language._INSTANCES)
    before = [len(cache) for cache in caches]
    for i in range(2000):
        langs = Languages.from_string(f'en-x-a{i}, fr-CA')
        langs.negotiate(('de', 'fr-FR'), strict=False)
    assert [len(cache) for cache in caches] == before

    info = parse_language_tag.cache_info()
    assert info.currsize <= info.maxsize


@pytest.mark.parametrize('value, message', [
    ('', 'At least one language is expected.'),
    ('x!!y', 'Language tag is malformed.'),
    ('fr;q=2', 'Language quality is malformed.'),
])
def test_languages_malformed(value, message):
    with pytest.raises(ParsingException) as exc:
        Languages.from_string(value)
    assert str(exc.value) == message


@pytest.mark.parametrize('quality, header', [
    (1, 'fr'), (0, 'fr;q=0'), (0.5, 'fr;q=0.5'), (1/3, 'fr;q=0.333'),
])
def test_language_quality_as_header(quality, header):
    assert Language('fr', quality).as_header() == header
    assert Language.from_string(header).as_header() == header


def test_language_as_string():
    language = Language('fr_ca', 0.5)
    assert language.tag == 'fr-CA'
    assert str(language) == language.as_header() == 'fr-CA;q=0.5'
    assert language == 'fr-CA'


def test_language_caster():
    assert Language.caster('FR;q=0.5') == 'fr;q=0.5'
    assert Language.caster(Language('fr', 0.5)) == 'fr;q=0.5'


def test_languages_caster():
    assert Languages.caster('en_us;q=0.5, FR') == 'fr,en-US;q=0.5'
    assert Languages.caster(Languages.from_string('fr')) == 'fr'


def test_languages_as_key():
    assert {Language('fr-FR'): 1}[Language('fr_fr')] == 1
    assert {'fr-FR': 1}[Language('fr_fr')] == 1
    first = Languages.from_string('fr, en;q=0.5')
    second = Languages.from_string('en;q=0.5, fr')
    assert len({first, second}) == 1


def test_language_equality_with_quality():
    assert Language('fr', 0.5) == Language('fr', 0.5)
    assert Language('fr', 0.5) != Language('fr')
    assert Language('fr', 0.5) == 'fr'
    assert Languages.from_string('fr;q=0') != Languages.from_string('fr')


def test_languages_as_string():
    langs = Languages.from_string('fr, en;q=0.5')
    assert str(langs) == langs.as_header() == 'fr,en;q=0.5'
    assert repr(langs) == '(<Language: fr>, <Language: en;q=0.5>)'


def test_languages_invalid_candidate():
    # A ParsingException would be translated into a 400 response.
    langs = Languages.from_string('fr')
    for method in (langs.quality_of, lambda c: langs.negotiate([c])):
        with pytest.raises(ValueError) as exc:
            method('!!')
        assert not isinstance(exc.value, ParsingException)
        assert str(exc.value) == "Invalid language: '!!'."
