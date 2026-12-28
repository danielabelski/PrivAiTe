"""Personal numbers, birth dates and passwords behind the words that name them.

A passport or driver's licence number has no check digit and a date is just a date,
so nothing here is reported without its label. A date behind any other word stays:
only a birth date says who a person is. Acronyms (SSN, RFC, NSS) are in
`recognizer_gov_id.py`; these labels are words, so they follow the language.

The name of the group that matched is the entity type.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

from privaite.pii.recognizer_base import match_at_words
from privaite.pii.recognizer_vocab import IS_WORDS, LanguagePatterns

_GLUE = r"(?:[^\w\n]{1,8}|[^\w\n]{0,8}\n[^\w\n]{0,8})"
_GAP = rf"\w{{0,16}}(?:[^\w\n]{{1,8}}\w{{1,12}}){{0,3}}?{_GLUE}"
_END = r"(?![^\W_])(?![.,-]\d)"

_PASSPORT = (
    r"(?P<GOV_ID>\d{9}|\d\d ?(?:№ ?)?\d{7}|[A-Z]\d{7,8}|[A-Z]{2,3}\d{6,7}[A-Z]?"
    rf"|\d\d[A-Z]{{2}}\d{{5}}){_END}"
)
_LICENCE = (
    r"(?P<GOV_ID>(?!(?:19|20)\d\d-?\d\d-?\d\d(?!\d)|\d\d-\d\d-\d{4}(?!\d))"
    rf"[A-Z]{{0,2}}\d(?:[ -]?\d){{6,13}}){_END}"
)
_TAX = rf"(?P<GOV_ID>\d{{3}}(?:-\d\d-|\d\d)\d{{4}}){_END}"
_INSURANCE = rf"(?P<GOV_ID>\d(?:[ /-]?\d){{10,11}}){_END}"
_SSN = rf"(?P<US_SSN>\d{{3}}(?:-\d\d-| \d\d |\d\d)\d{{4}}){_END}"
_ELECTOR = rf"(?P<GOV_ID>[A-Z]{{6}}\d{{8}}[HM]\d{{3}}){_END}"

_L = r"[^\W\d_]"
_SEP = r" ?[./-] ?"
_DATE = (
    rf"(?P<DATE_OF_BIRTH>\d{{1,2}}{_SEP}\d{{1,2}}{_SEP}(?:\d{{4}}|\d\d)"
    rf"|\d{{4}}{_SEP}\d{{1,2}}{_SEP}\d{{1,2}}"
    rf"|\d{{1,2}}(?:st|nd|rd|th)?[ -](?:de )?{_L}{{3,10}}\.?,?[ -](?:del? )?\d{{4}}"
    rf"|{_L}{{3,10}}\.? \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}})(?!\d)"
)


def _birth(language: str) -> str:
    aside = (
        rf"(?:{IS_WORDS[language]}|dob|del? {_L}{{1,12}}"
        r"|[dmya]{2,4}(?:[./-][dmya]{2,4}){2})"
    )
    return rf"(?:[^\w\n]{{0,8}}{aside}(?!\w))?{_GLUE}{_DATE}"


# One entry per pattern below: the texts its label can start with.
_WORDS = {
    "en": (("passport", "national"), ("driv",), ("social",), ("tax",), ("birth", "dob")),
    "es": (("pasaporte",), ("licencia", "permiso"), ("seguridad",), ("clave",), ("nacimiento",)),
    "ru": (("паспорт",), ("водительск",), ("рождения",)),
}
_PATTERNS = LanguagePatterns(
    {
        "en": [
            r"(?:passport(?!\.\w)|(?<![^\W_])national[ _-]{0,2}id(?:entity|(?!e)))"
            rf"{_GAP}{_PASSPORT}",
            rf"driv(?:er['’]?s?|ing)[ _-]{{0,2}}licen[cs]e{_GAP}{_LICENCE}",
            rf"social[ _]?security{_GAP}{_SSN}",
            r"(?<![^\W_])tax(?:payer)?[ _-]{0,2}id(?:entification)?(?:[ _-]{0,2}number)?"
            rf"(?![^\W_]){_GAP}{_TAX}",
            r"(?:birth(?:(?<=date[ _-]of[ _-]birth)|(?<=dateofbirth)|[ _-]?date)|(?<![^\W_])dob)"
            rf"(?![^\W_]){_birth('en')}",
        ],
        "es": [
            rf"pasaporte{_GAP}{_PASSPORT}",
            rf"(?:licencia|permiso)[ _]de[ _](?:conducir|conductor|manejo){_GAP}{_LICENCE}",
            rf"seguridad[ _]social{_GAP}{_INSURANCE}",
            rf"clave[ _]de[ _]elector{_GAP}{_ELECTOR}",
            r"nacimiento(?:(?<=fecha[ _]de[ _]nacimiento)|(?<=fecha[ _]nacimiento)"
            rf"|(?<=fechanacimiento)|(?<=fechadenacimiento))(?![^\W_]){_birth('es')}",
        ],
        "ru": [
            rf"паспорт{_GAP}{_PASSPORT}",
            rf"водительск\w{{2,3}} (?:удостоверени|прав)\w{{0,3}}{_GAP}{_LICENCE}",
            rf"рождения(?<=дат[аыуе] рождения){_birth('ru')}",
        ],
    },
    flags=re.IGNORECASE,
)


# A quote inside a password is part of it; before a space or punctuation it closes it.
_C = r"(?:[^\s\"'`«»“”<>|]|[\"'`](?=[^\s\"'`.,;:)\]}]))"
_NOT_VALUE = rf"(?![/~.$]|[a-z]:\\|{_C}{{0,80}}?(?:\(\{{|\}}\)|\}}=|=>|://|@[\w-]+\.\w)|(?:sha|md|utf|base|argon)-?\d)"
_TAIL = rf"{_C}{{5,127}}(?<![.,;:)\]}}])"
_SYMBOL = rf"(?={_C}{{0,80}}?[!#$%^&*@]{_C})"
_DIGIT = rf"(?={_C}{{0,80}}?\d)"
_LETTER = rf"(?={_C}{{0,80}}?{_L})"
_OPEN = r"[\"'`«“]?"
# Behind "is" or a colon: a letter and a digit, or a letter and a symbol.
_LIKELY = rf"{_OPEN}{_NOT_VALUE}{_LETTER}(?:{_DIGIT}|{_SYMBOL})(?P<SECRET>{_TAIL})"
_MIXED = rf"(?-i:(?={_C}{{0,80}}?[a-z])(?={_C}{{0,80}}?[A-Z]))"
# Right behind the word, where the next word is usually prose.
_STRONG = (
    rf"{_OPEN}{_NOT_VALUE}{_LETTER}(?:{_DIGIT}(?:{_MIXED}|{_SYMBOL})|{_MIXED}{_SYMBOL})"
    rf"(?P<SECRET>{_TAIL})"
)
_STRONGER = rf"{_OPEN}{_NOT_VALUE}{_LETTER}{_DIGIT}{_SYMBOL}(?P<SECRET>{_TAIL})"
_KEY = (
    rf"{_OPEN}(?P<SECRET>{_DIGIT}{_MIXED}[A-Za-z0-9_+=~-][A-Za-z0-9_+/=.~-]{{19,}}"
    r"(?<![.])|(?-i:[0-9a-f]{32,}))(?![\w/])"
)
_NOT_KEY = (
    r"(?<![\w.$])(?<!cache[ -])(?<!page[ -])(?<!public[ -])(?<!foreign[ -])(?<!primary[ -])"
    r"(?<!sort[ -])(?<!partition[ -])"
)


def _about(words: str) -> str:
    return rf"(?:\s(?:{words})(?:\s[\w.@:/-]{{1,64}}){{1,4}}?)?"


# A security code or a PIN is a few digits, so only a separator or "is" may stand between
# it and its label, and on the next line it has to be alone.
_LABEL_START = r"(?:(?<![^\W_])|(?-i:(?<=[a-z])(?=[A-Z])))"
_PAUSE = r"[^\w\n.?!$€£]"
_CVV = r"(?P<CVV>\d{3,4})(?![^\W_])(?![.,:/-]\d)"
_PIN = r"(?P<SECRET>\d{4,6})(?![^\W_])(?![.,:/-]\d)"


def _code(label: str, about: str, verbs: str, value: str) -> str:
    return (
        rf"{_LABEL_START}{label}(?:\s(?:{about})(?=\s(?:{verbs})\s|\s?[:=,]))?"
        rf"(?:{_PAUSE}{{1,4}}(?:{verbs})(?!\w))?"
        rf"(?:{_PAUSE}{{1,20}}|{_PAUSE}{{0,8}}\n{_PAUSE}{{0,8}}(?=\d+[^\S\n]*(?:\n|\Z))){value}"
    )


_EN_CARD = r"(?:for|of|on) (?:the|this|your|my)(?: \w{1,10}){0,2} (?:card|account)|provided"
_ES_CARD = r"de (?:(?:la|su|tu|mi|esta) )?(?:tarjeta|cuenta)(?: de \w{1,10})?"
_RU_CARD = r"(?:от |для )?(?:\w{1,10} )?карт[ыеу]"

_SECRET_WORDS = {
    "en": (
        ("pass",),
        ("pass", "pwd"),
        ("pass",),
        ("key", "token", "secret"),
        ("cvv", "cvc", "card"),
        ("pin", "personal"),
    ),
    "es": (
        ("contrase", "clave"),
        ("contrase", "clave"),
        ("token", "clave", "llave"),
        ("cvv", "cvc", "código", "codigo"),
        ("pin", "nip"),
    ),
    "ru": (("парол",), ("парол",), ("токен", "ключ"), ("cvv", "cvc"), ("пин",)),
}
_EN_ABOUT, _ES_ABOUT, _RU_ABOUT = (
    _about("for|to|of|on|at"),
    _about("del?|para|en"),
    _about("от|для|к|на|в"),
)
_ES_PASSWORD = r"(?:contrase[ñn]as?|clave de acceso)"
_SECRET_PATTERNS = LanguagePatterns(
    {
        "en": [
            rf"pass(?:word|phrase|code){_EN_ABOUT}\s(?:is|was|being|will be)"
            rf"(?:\s(?:now|still))?:?\s{_LIKELY}",
            rf"(?<![\w.$-])(?:pass(?:word|phrase|code)?|pwd){_EN_ABOUT}"
            rf"\s?\*{{0,2}}[:=—–]\*{{0,2}}\s{{0,2}}{_STRONG}",
            rf"pass(?:word|phrase|code)(?:{_EN_ABOUT}\sto)?\s{_STRONGER}",
            rf"{_NOT_KEY}(?:key|token|secret)(?:{_EN_ABOUT}(?:\sprovided)?\s(?:is|was)|\*{{0,2}}:\*{{0,2}})?\s{_KEY}",
            _code(
                r"(?:cv[vc]2?|card[ _-]?(?:security|verification)(?=[ _-]?(?:code|value|number)))"
                r"(?:[ _-]?(?:code|value|number))?",
                _EN_CARD,
                "is|was|of",
                _CVV,
            ),
            _code(
                r"(?:pin(?:[ _-]?(?:code|number))?|personal identification number)",
                _EN_CARD,
                "is|was|of",
                _PIN,
            ),
        ],
        "es": [
            rf"{_ES_PASSWORD}{_ES_ABOUT}\s?(?:\s(?:es|era)\s|\*{{0,2}}[:=—–]\*{{0,2}}\s{{0,2}}){_LIKELY}",
            rf"{_ES_PASSWORD}{_ES_ABOUT}\s{_STRONG}",
            rf"{_NOT_KEY}(?:token|clave|llave)(?:\s(?:del?|api|secreta|acceso)){{0,3}}"
            rf"(?:\s(?:es|era)|:)?\s{_KEY}",
            _code(
                r"(?:cv[vc]2?|c[oó]digo de seguridad(?= de (?:\w{1,4} )?tarjeta))",
                _ES_CARD,
                "es|era",
                _CVV,
            ),
            _code(r"(?:pin|nip)", _ES_CARD, "es|era", _PIN),
        ],
        "ru": [
            rf"парол\w{{1,3}}{_RU_ABOUT}\s?(?:это\s|\*{{0,2}}[:=—–-]\*{{0,2}}\s{{0,2}}){_LIKELY}",
            rf"парол\w{{1,3}}{_RU_ABOUT}\s{_STRONG}",
            rf"(?:токен|ключ)\w{{0,3}}(?:\s(?:api|апи|доступа|от|для|\w{{1,20}})){{0,3}}?"
            rf"\s?(?:это|[:=—–-])?\s{{0,2}}{_KEY}",
            _code(r"cv[vc]2?(?:[ -]?код)?", _RU_CARD, "это", _CVV),
            _code(r"пин(?:[ -]?код)?", _RU_CARD, "это", _PIN),
        ],
    },
    flags=re.IGNORECASE,
)


class LabeledValueRecognizer(EntityRecognizer):
    """Reports the named group of each pattern, tried only where its label starts."""

    def __init__(
        self,
        name: str,
        types: list[str],
        words: Mapping[str, Sequence[Sequence[str]]],
        patterns: LanguagePatterns,
        language: str,
    ) -> None:
        super().__init__(supported_entities=types, supported_language=language, name=name)
        self._rules = [
            (word, pattern)
            for group, pattern in zip(
                words.get(language, ()), patterns.for_language(language), strict=True
            )
            for word in group
        ]

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        if not self._rules:
            return []
        found = {
            m.span(m.lastgroup): m.lastgroup
            for m in match_at_words(text, self._rules)
            if m.lastgroup
        }
        return [RecognizerResult(kind, *span, 1.0) for span, kind in sorted(found.items())]


class PersonalDetailRecognizer(LabeledValueRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        types = ["DATE_OF_BIRTH", "GOV_ID", "US_SSN"]
        super().__init__("PersonalDetailRecognizer", types, _WORDS, _PATTERNS, supported_language)


class SecretPhraseRecognizer(LabeledValueRecognizer):
    """Passwords, keys, PINs and card security codes named in a sentence; fields and commands are in
    `recognizer_secret.py`."""

    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            "SecretPhraseRecognizer",
            ["CVV", "SECRET"],
            _SECRET_WORDS,
            _SECRET_PATTERNS,
            supported_language,
        )
