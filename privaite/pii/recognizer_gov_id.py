"""Russian INN and SNILS, and JMBG (Serbia and the other ex-Yugoslav states).

Next to its acronym a number of the right length is reported even when its check
digit is wrong: people mistype and invent them. Without the acronym only a JMBG
(a birth date plus a check digit) and a punctuated SNILS are distinctive enough.
A bare INN is not: one 10-digit number in 11, Unix timestamps included, passes
its check. A JMBG that also reads as a millisecond timestamp within a year of now
needs the acronym too. The acronyms are identifiers of these numbers, not vocabulary, so
they apply to every language.
"""

from __future__ import annotations

import re
import time
from datetime import date

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

NAME = "GovernmentIdRecognizer"

_FIRST = r"\d(?<![^\W_]\d)(?<!\d[.,-]\d)"
_END = r"(?![^\W_])(?![.,-]\d)"
_GAP = r"(?![^\W_])[^\d\n]{0,40}?(?:\n[^\w\n]{0,8})?"
_S = r"[^\w\n]"
_CUED = {
    ("инн", "inn"): re.compile(
        rf"(?<![^\W_])(?:(?:ИНН(?:а|у|е|ом)?|Инн|инн){_GAP}"
        rf"|(?i:inn)[\"'\]\\]{{0,4}}\s?[:=]\s?[\"'\\]{{0,2}})"
        rf"(?P<value>\d(?:{_S}?\d){{11}}|\d(?:{_S}?\d){{9}}){_END}"
    ),
    ("снилс", "snils"): re.compile(
        rf"(?<![^\W_])(?i:снилс(?:а|у|е|ом)?|snils){_GAP}"
        rf"(?P<value>\d{{3}}(?:{_S}{{0,3}}\d{{3}}){{2}}{_S}{{0,3}}\d{{2}}){_END}"
    ),
    ("jmbg", "јмбг"): re.compile(rf"(?<![^\W_])(?i:jmbg|јмбг){_GAP}(?P<value>\d{{13}}){_END}"),
}
_BARE = re.compile(rf"{_FIRST}(?:\d{{12}}|\d\d-\d{{3}}-\d{{3}}[ -]\d{{2}}){_END}")
_CANDIDATE = re.compile(r"\d(?:[^\w\n]{0,3}\d){9}")


def _is_jmbg(digits: str) -> bool:
    if abs(int(digits) / 1000 - time.time()) < 366 * 86400:
        return False
    day, month, year = int(digits[:2]), int(digits[2:4]), int(digits[4:7])
    if 100 <= year < 900:
        return False
    try:
        born = date(year + (1000 if year >= 900 else 2000), month, day)
    except ValueError:
        return False
    check = 11 - sum((7 - i % 6) * int(d) for i, d in enumerate(digits[:12])) % 11
    return born <= date.today() and int(digits[12]) == (0 if check > 9 else check)


def _is_snils(digits: str) -> bool:
    return sum((9 - i) * int(d) for i, d in enumerate(digits[:9])) % 101 % 100 == int(digits[9:])


def is_distinctive_id(value: str) -> bool:
    """Whether the number is reported without its acronym."""
    if not _BARE.fullmatch(value) or not value.isascii():
        return False
    digits = re.sub(r"\D", "", value)
    return _is_jmbg(digits) if len(digits) == 13 else _is_snils(digits)


class GovernmentIdRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=["GOV_ID"], supported_language=supported_language, name=NAME
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        if not _CANDIDATE.search(text):
            return []
        spans = {m.span() for m in _BARE.finditer(text) if is_distinctive_id(m.group())}
        folded = text.lower()
        for acronyms, pattern in _CUED.items():
            if any(acronym in folded for acronym in acronyms):
                spans |= {m.span("value") for m in pattern.finditer(text)}
        return [RecognizerResult("GOV_ID", start, end, 1.0) for start, end in sorted(spans)]
