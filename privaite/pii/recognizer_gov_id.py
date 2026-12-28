"""Russian INN and SNILS, JMBG (Serbia and the other ex-Yugoslav states), US SSN and
ITIN, Mexican CURP, RFC, NSS and INE elector key, Spanish DNI, NIE and NSS.

Next to its acronym a number of the right length is reported even when its check
digit is wrong: people mistype and invent them. The 12-character RFC of
a company is not. Without the acronym only a JMBG (a birth date plus a check digit), a
punctuated SNILS, a dashed SSN and a CURP, DNI or NIE with the right check character
are distinctive enough.
A bare INN is not: one 10-digit number in 11, Unix timestamps included, passes
its check. A JMBG that also reads as a millisecond timestamp within a year of now
needs the acronym too. The acronyms are identifiers of these numbers, not
vocabulary, so they apply to every language; "dni" and "nif" in lower case count only
as a field name, because "dni" is also Polish for "days".
"""

from __future__ import annotations

import re
import time
from datetime import date

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

NAME = "GovernmentIdRecognizer"
ID_TYPES = frozenset({"GOV_ID", "US_SSN"})

_FIRST = r"\d(?<![^\W_]\d)(?<!\d[.,-]\d)"
_END = r"(?![^\W_])(?![.,-]\d)"
_GAP = r"(?![^\W_])[^\d\n]{0,40}?(?:\n[^\w\n]{0,8})?"
_S = r"[^\w\n]"
_CODE_GAP = r"[^\w\n]{1,8}(?:\w{1,12}[^\w\n]{1,8}){0,3}?"
_DOTTED = r"\d\d\.\d{3}\.\d{3}"
_NIE = r"[XYZ][ -]?\d{7}[ -]?[A-Z]"
_CURP = (
    r"[A-Z][AEIOUX][A-Z]{2}\d\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[HMX][A-Z]{2}"
    r"[B-DF-HJ-NP-TV-Z]{3}[A-Z\d]\d"
)
_RFC = r"[A-ZÑ&]{4}[ -]?\d\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])[ -]?[A-Z\d]{3}"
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
    ("ssn",): re.compile(rf"(?<![^\W_])(?i:ssn){_GAP}(?P<value>\d{{3}}([ -]?)\d\d\2\d{{4}}){_END}"),
    ("itin",): re.compile(rf"(?<![^\W_])(?i:itin){_GAP}(?P<value>9\d\d([ -]?)\d\d\2\d{{4}}){_END}"),
    ("rfc",): re.compile(rf"(?<![^\W_])(?i:rfc){_CODE_GAP}(?P<value>(?i:{_RFC})){_END}"),
    ("nss", "nuss"): re.compile(
        rf"(?<![^\W_])(?:(?:NSS|NUSS){_GAP}|(?i:nu?ss)[\"'\]\\]{{0,4}}\s?[:=]\s?[\"'\\]{{0,2}})"
        rf"(?P<value>\d(?:[ /-]?\d){{10,11}}){_END}"
    ),
    ("ine",): re.compile(
        rf"(?<![^\W_])INE{_CODE_GAP}(?P<value>[A-Z]{{6}}\d{{8}}[HM]\d{{3}}){_END}"
    ),
    ("curp",): re.compile(rf"(?<![^\W_])(?i:curp){_CODE_GAP}(?P<value>(?i:{_CURP})){_END}"),
    ("dni", "nif"): re.compile(
        rf"(?<![^\W_])(?:(?:DNI|NIF){_GAP}|(?i:dni|nif)[\"'\]\\]{{0,4}}\s?[:=]\s?[\"'\\]{{0,2}})"
        rf"(?P<value>(?:\d{{8}}|{_DOTTED})(?:[ -]?[A-Za-z](?!\w))?){_END}"
    ),
    ("nie", "dni", "nif"): re.compile(
        rf"(?<![^\W_])(?i:nie|dni|nif){_CODE_GAP}(?P<value>(?i:{_NIE})){_END}"
    ),
    ("jmbg", "јмбг"): re.compile(rf"(?<![^\W_])(?i:jmbg|јмбг){_GAP}(?P<value>\d{{13}}){_END}"),
}
_BARE = re.compile(rf"{_FIRST}(?:\d{{12}}|\d\d-\d{{3}}-\d{{3}}[ -]\d{{2}}){_END}")
_BARE_CURP = re.compile(rf"{_CURP}(?<!\w[A-Z\d]{{18}})(?!\w)")
_BARE_DNI = re.compile(
    r"(?:\d(?<![\w.,-]\d)(?:\d{7}|\d\.\d{3}\.\d{3})|[XYZ](?<![\w.,-][XYZ])-?\d{7})"
    r"-?[A-Z](?![\w-])"
)
_BARE_SSN = re.compile(
    r"\d{3}(?<![\w.,-]\d{3})(?<!000)(?<!666)(?<!9\d\d)-(?!00)\d\d-(?!0000)\d{4}(?![\w-])"
)
_SSN = re.compile(r"(?!9)\d{3}[ -]?\d\d[ -]?\d{4}")
_CANDIDATE = re.compile(r"\d(?:[^\w\n]{0,3}\d){5}")
_DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"
_CURP_DIGITS = "0123456789ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"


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


def _is_dni(value: str) -> bool:
    number = re.sub(r"[.-]", "", value[:-1]).translate(str.maketrans("XYZ", "012"))
    return _DNI_LETTERS[int(number) % 23] == value[-1]


def _is_curp(value: str) -> bool:
    total = sum((18 - i) * _CURP_DIGITS.index(c) for i, c in enumerate(value[:17]))
    return int(value[17]) == -total % 10


def is_distinctive_id(value: str) -> bool:
    """Whether the number is reported without its acronym."""
    if _BARE_SSN.fullmatch(value):
        return True
    if _BARE_CURP.fullmatch(value):
        return _is_curp(value)
    if _BARE_DNI.fullmatch(value):
        return _is_dni(value)
    if not _BARE.fullmatch(value) or not value.isascii():
        return False
    digits = re.sub(r"\D", "", value)
    return _is_jmbg(digits) if len(digits) == 13 else _is_snils(digits)


class GovernmentIdRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=sorted(ID_TYPES), supported_language=supported_language, name=NAME
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        if not _CANDIDATE.search(text):
            return []
        spans = {
            m.span()
            for pattern in (_BARE, _BARE_SSN, _BARE_CURP, _BARE_DNI)
            for m in pattern.finditer(text)
            if is_distinctive_id(m.group())
        }
        folded = text.replace("İ", "i").lower()
        for acronyms, pattern in _CUED.items():
            for acronym in acronyms:
                at = folded.find(acronym)
                while at != -1:
                    if m := pattern.match(text, at):
                        spans.add(m.span("value"))
                    at = folded.find(acronym, at + 1)
        return [
            RecognizerResult(
                "US_SSN" if _SSN.fullmatch(text, start, end) else "GOV_ID", start, end, 1.0
            )
            for start, end in sorted(spans)
        ]
