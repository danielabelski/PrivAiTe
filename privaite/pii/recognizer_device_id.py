"""IMEI and ICCID: mobile device and SIM card identifiers, personal data.

Presidio's card pattern accepts 15 digits that start with 3 and pass Luhn, which
fits every IMEI starting with 35, so those were reported as CREDIT_CARD: the mask
was right but the type was not, and block_entities/redact for cards then rejected
or made unrestorable a phone or GPS tracker. These prefixes are the common IMEI
reporting bodies that no 15-digit payment card uses (that length is Amex 34/37,
UATP 1, Diners 30, retired JCB/enRoute); other prefixes are reported only behind
the word IMEI. ICCID is 19-20 digits starting with 89 (telecom).
"""

from __future__ import annotations

import re

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

from privaite.pii.recognizer_vocab import IS_WORDS, LanguagePatterns

NAME = "DeviceIdentifierRecognizer"

_IMEI_PREFIXES = ("01", "35", "86", "91", "98", "99")
_CARD_PREFIXES = ("1", "2", "34", "37")

_START = r"(?<![^\W_])(?<!\d\.)"
_END = r"(?![^\W_])(?!\.\d)"

_IMEI_SHAPES = (
    r"\d{15}|\d{2}[- ]\d{6}[- ]\d{6}[- ]\d|\d{6}[- ]\d{2}[- ]\d{6}[- ]\d"
    r"|\d{4}(?:[- ]\d{4}){2}[- ]\d{3}"
)
_ICCID_SHAPES = r"89\d{17,18}|89\d{2}(?:[- ]\d{4}){3}[- ]\d{3,4}"

_IMEI = re.compile(rf"{_START}(?:{_IMEI_SHAPES}){_END}")
_ICCID = re.compile(rf"{_START}(?:{_ICCID_SHAPES}){_END}")

_IMEI_NAME = r"(?:(?<![^\W_])(?i:imei)|(?<=[a-z])I(?:mei|MEI))(?i:sv|s)?"
_SIM_NAME = (
    r"(?:(?<![^\W_])(?i:iccid|sim[ _-]?card)|(?<=[a-z])I(?:ccid|CCID)|(?<![^\W_])SIM"
    r"|(?<![^\W_])sim(?=[\\\"'\]]*\s*[:=]))s?"
)
_FILLER = r"(?:[ _-]?[12](?!\d))?(?:[ _-]?(?i:numbers?|num|no\.?|nr\.?|code|n[º°]))?"
_GAP_CHAR = r"[^\S\n]|[\"'`“”„«»:=#(\[|>*\\]"
_GAP = rf"(?:{_GAP_CHAR}){{0,8}}(?:\n(?:{_GAP_CHAR}){{0,8}})?"
_NEXT = r"[\s,;|\"']{1,8}"
_IMEI_VALUE = rf"(?P<value>{_IMEI_SHAPES}|\d{{14}}|\d{{16}}){_END}"
_ICCID_VALUE = rf"(?P<value>{_ICCID_SHAPES}|89\d{{16}})[Ff]?{_END}"
_CUED = tuple(
    (
        LanguagePatterns(
            {
                lang: [rf"{name}{_FILLER}{_GAP}(?:(?i:{words}){_GAP})?{value}"]
                for lang, words in IS_WORDS.items()
            }
        ),
        re.compile(rf"{_NEXT}{value}"),
        entity_type,
    )
    for name, value, entity_type in (
        (_IMEI_NAME, _IMEI_VALUE, "IMEI"),
        (_SIM_NAME, _ICCID_VALUE, "ICCID"),
    )
)

_CANDIDATE = re.compile(r"\d(?:[- ]?\d){13}")


def _size(value: str) -> int:
    return sum(c.isdigit() for c in value)


def _luhn(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char)
        if index % 2:
            value = value * 2 - 9 if value > 4 else value * 2
        total += value
    return total % 10 == 0


def is_imei(value: str) -> bool:
    digits = re.sub(r"[- ]", "", value)
    return (
        len(digits) == 15
        and digits.isascii()
        and digits.isdigit()
        and digits.startswith(_IMEI_PREFIXES)
        and _luhn(digits)
    )


def is_iccid(value: str) -> bool:
    digits = re.sub(r"[- ]", "", value)
    return (
        len(digits) in (19, 20)
        and digits.isascii()
        and digits.isdigit()
        and digits.startswith("89")
        and _luhn(digits)
    )


def is_card_like(value: str) -> bool:
    digits = re.sub(r"[- ]", "", value)
    return len(digits) != 15 or digits.startswith(_CARD_PREFIXES)


class DeviceIdentifierRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=["IMEI", "ICCID"],
            supported_language=supported_language,
            name=NAME,
        )
        self._cued = [
            (pattern, following, entity_type)
            for patterns, following, entity_type in _CUED
            for pattern in patterns.for_language(supported_language)
        ]

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        if not _CANDIDATE.search(text):
            return []
        spans = {
            (*match.span(), entity_type)
            for pattern, check, entity_type in (
                (_IMEI, is_imei, "IMEI"),
                (_ICCID, is_iccid, "ICCID"),
            )
            for match in pattern.finditer(text)
            if check(match.group())
        }
        for pattern, following, entity_type in self._cued:
            for first in pattern.finditer(text):
                match: re.Match[str] | None = first
                size = _size(first["value"])
                while match and _size(match["value"]) in (size, 15):
                    spans.add((*match.span("value"), entity_type))
                    match = following.match(text, match.end())
        return [
            RecognizerResult(entity_type=entity_type, start=start, end=end, score=1.0)
            for start, end, entity_type in sorted(spans)
        ]
