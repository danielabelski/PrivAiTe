"""Street addresses: a street word next to a house number.

A city, a region or a street alone does not point at a person, so a house number
is required. Street words that also mean something else ("5 Test Drive", "2 Next
Way") need three digits, a city after them or an address word before them. A
street without a street word ("Juarez 120") needs the address word.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

from privaite.pii.recognizer_vocab import LanguagePatterns

NAME = "StreetAddressRecognizer"

_DIGIT = re.compile(r"\d")
_S = r"[ \t]+"
_START = r"(?<![\w./\\@#$%&=+:-])"
_CAP = r"[^\W\d_a-zß-öø-ÿа-яё]"
_WORD = rf"{_CAP}[\w'’-]*\.?"
_END = r"(?![\w@=]|[/\\-]\w)"
_CITY = rf"{_WORD}(?:[ \t-]{_WORD}){{0,2}}"
_CITY_END = r"(?=[,.;)\"'\]]|\s*$|\s*\n)"

_ORDINAL = r"\d{1,3}(?:st|nd|rd|th)"
_EN_NAME = rf"(?:(?:{_WORD}|{_ORDINAL}){_S}){{1,4}}?"
_EN_NUMBER = r"\d{1,6}[A-Za-z]?(?:-\d{1,4})?"
_EN_SIDE = r"(?:(?:[NSEW]|[NS][EW]|North|South|East|West)\.?[ \t]+)?"
_EN_STREET = (
    r"(?:Street|Avenue|Road|Boulevard|Lane|Terrace|Highway|Parkway|Crescent|Alley"
    r"|(?:St|Ave|Rd|Blvd|Ln|Hwy|Pkwy|Ter)\b\.?)"
)
_EN_WEAK = (
    r"(?:Drive|Way|Place|Court|Square|Circle|Close|Trail|Loop|Walk|Grove|Gardens"
    r"|(?:Dr|Ct|Pl|Cir|Sq)\b\.?)"
)
_NOT_A_STREET = (
    r"(?!(?:[\w.]+[ \t]+){0,4}?(?:Google|Test|Hard|Disk|Flash|USB|Shared|Next|One|Two|Free|GB|TB|MB"
    r"|Half|Only|Any|This|That|Best|Right|Wrong|Same|Tape|Pen|Thumb)\b)"
)
_EN_UNIT = (
    r"(?:,?[ \t]+(?:(?:Apt|Apartment|Suite|Ste|Unit|Floor|Fl|Room|Rm)\b\.?|\#)[ \t]*\#?\w{1,6})?"
)
_US_TAIL = r"[A-Z]{2}(?:[ \t]+\d{5}(?:-\d{4})?)?"
_UK_CODE = r"[A-Z]{1,2}\d[A-Z\d]?[ \t]?\d[A-Z]{2}"
_EN_PLACE = (
    rf"(?:,?\s{{1,2}}{_CITY},?[ \t]+(?:{_US_TAIL}|{_UK_CODE}|\d{{5}})\b|,[ \t]+{_CITY}{_CITY_END})"
)
_EN_AFTER = r"(?:[ \t]+(?:[NSEW]|[NS][EW])\b\.?)?"

_ES_STREET = (
    r"(?:[Cc]alle|C/|[Aa]venida|[Aa]vda?\b\.?|[Aa]v\b\.?|[Pp]aseo|[Pp]laza|[Cc]arretera|[Cc]amino"
    r"|[Cc]alzada|[Bb]lvd\b\.?|[Bb]oulevard|[Bb]ulevar|[Pp]rivada|[Cc]errada|[Cc]allej[oó]n|[Rr]onda"
    r"|[Tt]raves[ií]a|[Gg]lorieta|[Pp]rolongaci[oó]n|[Aa]ndador)"
)
_ES_SMALL = r"(?:de|del|la|las|los|el|y|e|a)"
_ES_NAME = (
    rf"(?:\d{{1,2}}{_S}de{_S})?(?:{_ES_SMALL}{_S}){{0,3}}{_WORD}"
    rf"(?:{_S}(?:{_ES_SMALL}{_S}){{0,2}}{_WORD}){{0,4}}"
)
_ES_MARK = r"(?:n\.?[ºo°]\.?|N\.?[ºo°]\.?|n[uú]m(?:ero)?\b\.?|N[uú]m(?:ero)?\b\.?|\#)"
_ES_NUMBER = rf"(?:{_ES_MARK}[ \t]*)?\d{{1,5}}(?:[ \t]?-?[A-Z]\b)?"
_ES_TAIL = (
    r"(?:,?[ \t]+(?:[Ii]nt|[Dd]epto|[Dd]pto|[Pp]iso|[Pp]uerta|[Pp]ta|[Ee]sc)\b\.?[ \t]*\w{1,4})?"
    rf"(?:,?[ \t]+[Cc]ol(?:onia|\.)[ \t]+(?:{_ES_SMALL}{_S})?{_CITY})?"
    rf"(?:,?[ \t]+(?:C\.?P\.?[ \t]*)?\d{{5}}\b(?:[ \t]+{_CITY})?)?"
)

_RU_CAP = r"[А-ЯЁ0-9][\w-]*\.?"
_RU_NAME = rf"{_RU_CAP}(?:{_S}[А-ЯЁа-яё][\w-]*\.?){{0,3}}?"
_RU_PRE = (
    r"(?:[Уу]л\.|[Уу]лиц[аыеу]|[Пп]р-к?т|[Пп]р\.|[Пп]росп\.|[Пп]роспект[еау]?|[Пп]ер\."
    r"|[Пп]ереул(?:ок|ке)|[Шш]оссе|[Нн]аб\.|[Нн]абережн(?:ая|ой)|[Бб]ульвар[еа]?"
    r"|[Бб]-р|[Пп]л\.|[Пп]лощад[ьи]|[Пп]роезд[еа]?)"
)
_RU_POST = (
    r"(?:ул\.|улиц[аыеу]|пр-к?т|просп\.|проспект[еау]?|пер\.|переул(?:ок|ке)|ш\.|шоссе|наб\."
    r"|набережн(?:ая|ой)|бульвар[еа]?|б-р|пл\.|площад[ьи]|проезд[еа]?)"
)
_RU_HOUSE = r"(?:(?:д\.|дом[аеу]?)[ \t]*)?\d{1,4}(?:[ \t]?[а-яА-Я]\b)?(?:/\d{1,4}[а-яА-Я]?)?"
_RU_TAIL = (
    r"(?:,?[ \t]*(?:к\.|корп\.|корпус|стр\.|строение|с)[ \t]?\d{1,3})*"
    r"(?:,?[ \t]*(?:кв\.|квартира|оф\.|офис)[ \t]*\d{1,5})?"
)

_DE_STREET = (
    rf"(?:{_CAP}[\w-]*(?:straße|strasse|str\.|weg|platz|gasse|allee|damm)"
    rf"|(?:{_WORD}{_S}){{1,2}}(?:Straße|Strasse|Str\.|Weg|Platz|Allee|Damm))"
)
_FR_STREET = (
    r"(?:rue|avenue|av\.|boulevard|bd|impasse|all[ée]e|chemin|quai"
    r"|(?:place|route|cours|square)(?=[ \t]+d))"
)
_FR_SMALL = r"(?:de|du|des|la|le|les|aux?|et|sur)"
_PT_STREET = (
    r"(?:[Rr]ua|[Aa]venida|[Aa]v\b\.?|[Tt]ravessa|[Pp]ra[çc]a|[Aa]lameda|[Rr]odovia|[Ee]strada)"
)
_PT_SMALL = r"(?:de|do|da|dos|das|e)"

_FORMS = {
    "en": [
        rf"{_START}{_EN_NUMBER}{_S}{_EN_SIDE}{_EN_NAME}{_EN_STREET}{_EN_AFTER}{_EN_UNIT}{_EN_PLACE}?{_END}",
        rf"{_START}{_NOT_A_STREET}\d{{3,6}}[A-Za-z]?{_S}{_EN_SIDE}{_EN_NAME}{_EN_WEAK}{_EN_AFTER}{_EN_UNIT}"
        rf"{_EN_PLACE}?{_END}",
        rf"{_START}{_NOT_A_STREET}\d{{1,2}}[A-Za-z]?{_S}{_EN_SIDE}{_EN_NAME}{_EN_WEAK}{_EN_AFTER}{_EN_UNIT}"
        rf"{_EN_PLACE}{_END}",
        r"\bP\.?[ \t]?O\.?[ \t]Box[ \t]+\d{1,6}\b",
    ],
    "es": [
        rf"{_START}{_ES_STREET}[ \t]*{_ES_NAME},?[ \t]+{_ES_NUMBER}{_ES_TAIL}{_END}",
        rf"{_START}{_ES_STREET}[ \t]+(?:[^\W\d_]+[ \t]+){{1,5}}{_ES_MARK}[ \t]*\d{{1,5}}{_END}",
    ],
    "ru": [
        rf"{_START}{_RU_PRE}[ \t]*{_RU_NAME},?[ \t]*(?<=[\s,]){_RU_HOUSE}{_RU_TAIL}{_END}",
        rf"{_START}{_RU_CAP}(?:{_S}{_RU_CAP}){{0,2}}{_S}{_RU_POST},?[ \t]*"
        rf"{_RU_HOUSE}{_RU_TAIL}{_END}",
        rf"{_START}(?:[Уу]л\.|[Уу]лиц[аыеу])[ \t]*[а-яё-]+(?:{_S}[а-яё-]+)?,?[ \t]+"
        rf"(?:д\.|дом)[ \t]*\d{{1,4}}{_RU_TAIL}{_END}",
    ],
    "de": [
        rf"{_START}{_DE_STREET}{_S}\d{{1,4}}(?:[ \t]?[a-z]\b)?"
        rf"(?:,?[ \t]+\d{{5}}[ \t]+{_CITY})?{_END}",
    ],
    "fr": [
        rf"{_START}\d{{1,4}}(?:[ \t]?(?:bis|ter))?,?{_S}{_FR_STREET}{_S}"
        rf"(?:{_FR_SMALL}{_S}){{0,3}}(?:[dl]['’])?{_WORD}"
        rf"(?:{_S}(?:{_FR_SMALL}{_S}){{0,2}}{_WORD}){{0,3}}"
        rf"(?:,?[ \t]+\d{{5}}[ \t]+{_CITY})?{_END}",
    ],
    "pt": [
        rf"{_START}{_PT_STREET}{_S}(?:{_PT_SMALL}{_S}){{0,2}}{_WORD}(?:{_S}(?:{_PT_SMALL}{_S})?{_WORD}){{0,4}}"
        rf",?[ \t]+(?:n\.?[ºo°]\.?[ \t]*)?\d{{1,5}}{_END}",
    ],
}

# Behind an address word the street needs no street word and no capitals.
_CUES = {
    "en": (
        r"(?:(?:home|street|mailing|shipping|billing|postal|delivery)[ \t_]address"
        r"|address(?:[ \t]is\b|(?=:))|ship[ \t]to|deliver[ \t]to|lives?[ \t]at|living[ \t]at"
        r"|resid(?:es|ing)[ \t]at)"
    ),
    "es": (
        r"(?:direcci[oó]n|domicilio|viv[eo][ \t]en|domiciliad[oa][ \t]en|env[ií](?:ar|o)[ \t]a"
        r"|entregar[ \t]en)"
    ),
    "ru": (
        r"(?:адрес(?:у|е|ом)?|прожива(?:ет|ю|ющ\w{2,3})|живу|живет|живёт|прописан\w?"
        r"|доставить|доставка)"
    ),
    "de": r"(?:adresse|anschrift|wohnhaft|wohne?t?[ \t]in)",
    "fr": r"(?:adresse|domicili[ée]e?|habite)",
    "pt": r"(?:endere[çc]o|mor[ao][ \t]n[ao]|reside[ \t]n[ao])",
}
_LINK = (
    r"(?:[ \t]+(?:is|es|est|ist|é|на|по|в|en|à|au)[ \t]+"
    r"|[ \t]*[\"']?[ \t]*[:=-]?[ \t]*[\"']?)(?:(?:la|el|the|der|die)[ \t]+)?"
)
_ANY = r"[^\W\d_][\w'’.-]*"
_NUMBER_FIRST = (
    rf"\d{{1,6}}[A-Za-z]?{_S}"
    rf"(?:(?:{_ORDINAL}{_S})?{_ANY}(?:{_S}{_ANY}){{1,4}}|{_CAP}[\w'’-]+)"
)
_NUMBER_LAST = (
    rf"(?:\d{{1,2}}{_S})?{_ANY}(?:{_S}{_ANY}){{0,5}},?[ \t]*(?<=[\s,])"
    r"(?:\#|д\.|дом|n\.?[ºo°]|no\.)?[ \t]*(?!(?:19|20)\d\d\b|0)\d{1,5}[\w/]{0,4}"
)
_NUMBER_FIRST_LANGUAGES = ("en", "fr")

# The patterns run only around these words: a substring search costs almost
# nothing, a regex over every number of a log does not. A stem has to be in every
# match of its language's patterns.
_STREET_STEMS = {
    "en": (
        *(
            " St",
            " Ave",
            " Road",
            " Rd",
            " Boulevard",
        ),
        *(" Blvd", " Lane", " Ln", " Ter", " Highway", " Hwy", " Parkway", " Pkwy"),
        *(" Crescent", " Alley", " Dr", " Way", " Pl", " Court", " Ct"),
        *(" Sq", " Cir", " Close", " Trail", " Loop", " Walk", " Grove"),
        *(" Gardens", "Box"),
    ),
    "es": (
        *("alle ", "alle\t", "C/", "venida", "vda", "v.", "v ", "aseo", "laza", "arretera"),
        *("amino", "alzada", "lvd", "oulevard", "ulevar", "rivada", "errada", "allej", "onda"),
        *("traves", "Traves", "lorieta", "rolongaci", "ndador"),
    ),
    "ru": (
        *("л.", "лиц", "р-", "р.", "росп", "ер.", "ереул", "оссе", "аб.", "абереж", "ульвар"),
        *("-р", "лощад", "роезд", "ш."),
    ),
    "de": ("traße", "trasse", "tr.", "eg ", "latz", "gasse", "llee", "amm"),
    "fr": (
        "rue",
        "avenue",
        "av.",
        "boul",
        "bd",
        "impasse",
        "all",
        "chemin",
        "quai",
        "place",
        "route",
        "cours",
        "square",
    ),
    "pt": ("ua ", "venida", "v.", "v ", "ravessa", "raça", "raca", "lameda", "odovia", "strada"),
}
_CUE_STEMS = {
    "en": ("address", "ship", "deliver", "live", "living", "resid"),
    "es": ("direcci", "domicili", "vive", "vivo", "env", "entregar"),
    "ru": ("адрес", "прожива", "жив", "прописан", "достав"),
    "de": ("adresse", "anschrift", "wohn"),
    "fr": ("adresse", "domicili", "habite"),
    "pt": ("endere", "mora", "moro", "reside"),
}
_WINDOW = 160


def _around(text: str, stems: Iterable[str]) -> Iterator[tuple[int, int]]:
    """Merged windows around the stems that have a digit in them."""
    hits = []
    for stem in stems:
        at = text.find(stem)
        while at >= 0:
            hits.append(at)
            at = text.find(stem, at + _WINDOW // 2)
    start = end = -1
    for at in sorted(hits):
        if at - _WINDOW > end:
            if end > 0 and _DIGIT.search(text, start, end):
                yield start, end
            start = max(0, at - _WINDOW)
        end = at + 2 * _WINDOW
    if end > 0 and _DIGIT.search(text, start, end):
        yield start, end


STREET_PATTERNS = LanguagePatterns(_FORMS)
CUED_PATTERNS = LanguagePatterns(
    {
        language: [
            rf"(?i:\b{cue}\b{_LINK})(?P<street>"
            + (_NUMBER_FIRST if language in _NUMBER_FIRST_LANGUAGES else _NUMBER_LAST)
            + rf"){_END}"
        ]
        for language, cue in _CUES.items()
    }
)


class StreetAddressRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=["LOCATION"], supported_language=supported_language, name=NAME
        )
        self._streets = STREET_PATTERNS.for_language(supported_language)
        self._stems = _STREET_STEMS.get(supported_language, ())
        self._cue_stems = _CUE_STEMS.get(supported_language, ())
        self._cued = CUED_PATTERNS.for_language(supported_language)

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        spans = {
            match.span()
            for window in _around(text, self._stems)
            for pattern in self._streets
            for match in pattern.finditer(text, *window)
        }
        lowered = text.lower()
        spans |= {
            match.span("street")
            for window in _around(lowered, self._cue_stems)
            for pattern in self._cued
            for match in pattern.finditer(text, *window)
        }
        return [
            RecognizerResult("LOCATION", start, _trimmed(text, start, end), 0.9)
            for start, end in sorted(spans)
        ]


def _trimmed(text: str, start: int, end: int) -> int:
    return start + len(text[start:end].rstrip(" \t.,'’-"))
