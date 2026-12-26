"""Vehicle licence plates, by national format or behind a word that names one.

A plate has no check digit. Formats that did not collide with code, logs or
prose in a 315 M character sample are reported anywhere; the others ("2036 GMT"
reads like a Spanish plate, "SYS-4120" like a Brazilian one) need the word near
them. A custom plate has no format, so it has to follow the word directly.
"""

from __future__ import annotations

import re

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

from privaite.pii.recognizer_vocab import IS_WORDS, LanguagePatterns

NAME = "LicensePlateRecognizer"

_START = r"(?<![\w./\\@#$%&=+-])"
_END = r"(?![\w/\\@=+-]|\.\w)"
_CUED_START = r"(?<![\w-])"
_CUED_END = r"(?![\w-])"

_FR = "[A-HJ-NP-TV-Z]"
_RU = "АВЕКМНОРСТУХ"
_RU_LATIN = "ABEKMHOPCTYX"
_UA = "АВСЕНІКМОРТХ"
_UA_LATIN = "ABCEHIKMOPTX"
_NOT_UK = (
    r"(?:USD|EUR|GBP|CHF|CAD|AUD|NZD|JPY|CNY|JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC"
    r"|UTC|GMT|EST|EDT|PST|PDT|CET|MAX|AND|THE|FOR)"
)
_UK = (
    r"(?!FY)[A-HJ-PR-Y]{2}(?:0[2-9]|[12]\d|5[1-9]|[67]\d) ?"
    rf"(?!{_NOT_UK})[A-HJ-PR-Z]{{3}}"
)

_DISTINCTIVE = (
    rf"{_FR}{{2}}-\d{{3}}-{_FR}{{2}}",  # France, Italy
    rf"{_FR}{{2}} \d{{3}} (?![KMGTP]B){_FR}{{2}}",
    rf"(?i:[{_RU}] ?\d{{3}} ?[{_RU}]{{2}} ?\d{{2,3}})",  # Russia
    rf"[{_RU_LATIN}] ?\d{{3}} ?[{_RU_LATIN}]{{2}} ?\d{{2,3}}",
    rf"(?i:[{_UA}]{{2}} ?\d{{4}} ?[{_UA}]{{2}})",  # Ukraine
    rf"[{_UA_LATIN}]{{2}} ?\d{{4}} ?[{_UA_LATIN}]{{2}}",
    r"\d{4} ?[ABEIKMHOPCTX]{2}-[0-8]",  # Belarus
    r"\d{3} ?[A-Z]{3} ?(?:0[1-9]|1\d|20)",  # Kazakhstan
    r"[A-ZÄÖÜ]{1,3}-[A-ZÄÖÜ]{1,2} \d{1,4}[EH]?",  # Germany
    r"[A-Z]{2}-\d{2}-[A-Z]{2}",  # Portugal
    r"(?!CYP)[A-Z]{3}\d[A-J]\d{2}",  # Brazil
    _UK,
    r"[A-ZČĆŠĐŽ]{2}(?: \d{3,4}|-\d{4,5})-[A-ZČĆŠĐŽ]{2}",  # Serbia
)
_AMBIGUOUS = (
    rf"{_FR}{{2}}\d{{3}}{_FR}{{2}}",  # France, Italy
    rf"(?i:[{_RU}] ?\d{{3}} ?[{_RU}]{{2}})",  # Russia, region left out
    r"[A-ZÄÖÜ]{1,3}[ -][A-ZÄÖÜ]{1,2}[ -]?\d{1,4}[EH]?",  # Germany
    r"\d{4}[ -]?[B-DF-HJ-NPR-TV-Z]{3}",  # Spain
    r"\d{2}-[A-Z]{2}-\d{2}|\d{2}-\d{2}-[A-Z]{2}|[A-Z]{2}-\d{2}-\d{2}",  # Portugal
    r"[A-Z]{3}[ -]?\d{4}",  # Brazil
    r"\d{2}-[A-Z]{3}-\d|\d-[A-Z]{3}-\d{2}|[A-Z]{2}-\d{3}-[A-Z]"  # Netherlands
    r"|[A-Z]-\d{3}-[A-Z]{2}|[A-Z]{3}-\d{2}-[A-Z]",
)

_BARE = re.compile(rf"{_START}(?:{'|'.join(_DISTINCTIVE)}){_END}")
_NEAR = re.compile(rf"{_CUED_START}(?:{'|'.join(_DISTINCTIVE + _AMBIGUOUS)}){_CUED_END}")
_WINDOW = 60

_S = r"[\s-]{1,3}"
_VEHICLE = {
    "es": r"(?:veh[íi]culo|cami[óo]n|camioneta|coche|carro|auto|moto|furgoneta|remolque)s?",
    "pt": r"(?:ve[íi]culo|caminh[ãa]o|carro|carrinha|carreta|moto)s?",
}
_RU_VEHICLE = r"(?:машин\w{0,3}|авто(?:мобил\w{1,3})?|грузовик\w{0,2}|прицеп\w{0,2}|тс)\b"

# Words that name a plate. Spanish and Portuguese "placa" is also a circuit
# board and "matrícula" an enrolment, so there a vehicle or a colon is needed.
_CUES = {
    "de": r"(?:kfz-?|auto)?kennzeichen|nummernschild(?:er)?",
    "es": rf"(?:placa|matr[íi]cula)s?{_S}(?:del?{_S})?{_VEHICLE['es']}"
    rf"|{_VEHICLE['es']}{_S}(?:(?:con|de){_S})?(?:placa|matr[íi]cula)s?"
    r"|(?:placa|matr[íi]cula)s?(?=[\"']?\s?[:=])",
    "fr": rf"plaques?{_S}(?:d['’]\s?immatriculation|min[ée]ralogiques?)"
    r"|immatriculations?|immatricul[ée]e?s?",
    "it": r"targa(?!\s+\d)|targhe|targat[oaie]",
    "nl": r"kenteken(?:s|nummers?|plaat|platen)?|nummerpla(?:at|ten)",
    "pt": rf"(?:placa|matr[íi]cula)s?{_S}(?:d[eo]s?{_S})?{_VEHICLE['pt']}"
    rf"|{_VEHICLE['pt']}{_S}(?:(?:com|de){_S})?(?:placa|matr[íi]cula)s?"
    r"|(?:placa|matr[íi]cula)s?(?=[\"']?\s?[:=])",
    "ru": r"гос\w{0,12}\.?\s?(?:рег\w{0,14}\.?\s?)?(?:номер|знак)\w{0,3}|автономер\w{0,3}"
    r"|(?:номерн|регистрационн)\w{2,3}\s(?:номер|знак)\w{0,3}"
    rf"|номер\w{{0,3}}\s{_RU_VEHICLE}|{_RU_VEHICLE}\s(?:с\s)?номер\w{{0,3}}",
}
# English words and field names in code apply next to every language.
_ENGLISH = (
    rf"(?:licen[cs]e|number|registration|reg\.?|vehicle|car){_S}plates?(?:{_S}(?:numbers?|no\.?))?"
    rf"|plates?{_S}(?:numbers?|no\.?)"
    rf"|(?:vehicle|car|truck|van|trailer){_S}reg(?:istration)?\.?(?:{_S}(?:numbers?|no\.?|mark))?"
    r"|licen[cs]e_?plate(?:_?(?:number|no))?|(?:reg_?plate|plate_?(?:number|no))"
)


def _cue(words: str) -> str:
    return rf"(?:(?<![^\W_])|(?<=[a-z])(?=[A-Z]))(?i:{words})(?![^\W_])"


CUES = LanguagePatterns(
    {lang: [_cue(words)] for lang, words in _CUES.items()}, neutral=[_cue(_ENGLISH)]
)

_GROUP = r"[A-ZÄÖÜА-ЯЁ0-9]{1,8}"
_NEXT_GROUP = r"(?:[A-ZÄÖÜА-ЯЁ]{1,3}|(?=[A-ZÄÖÜА-ЯЁ]{0,3}\d)[A-ZÄÖÜА-ЯЁ0-9]{1,4})(?![^\W_])"
_CUSTOM = (
    rf"(?P<plain>{_GROUP}(?![^\W_])(?:[ .·-]{_NEXT_GROUP}){{0,3}}"
    r"|(?=[a-z]*\d)(?=\d*[a-z])[a-z0-9]{4,8})"
    rf"(?![\w(-])|[«“„](?P<quoted>[^«»“”„\n]{{2,20}})[»”“]"
)
_GAP = r"[ \t\"'`*|>\\]{0,6}"
_NOT_A_PLATE = re.compile(
    r"(?:RCS|SIREN|SIRET|TVA|VAT|HRA|HRB|IP\d\d|Q[1-4]|(?:19|20)\d\d Q[1-4]|\d+ ?[CM]M)\b"
    r"|(?i:u?int|float|utf|varchar|char|text|string|null|none|true|false|unknown|empty|n\W?a\b"
    r"|tbd|missing|required|optional|нет\b|неизвест)"
)


def _custom_after(cue: re.Match[str], follow: re.Pattern[str]) -> tuple[int, int] | None:
    match = follow.match(cue.string, cue.end())
    if match is None:
        return None
    if match["quoted"]:
        return match.span("quoted")
    value = match["plain"]
    if _NOT_A_PLATE.match(value):
        return None
    size = sum(c.isalnum() for c in value)
    digit = any(c.isdigit() for c in value)
    letter = any(c.isalpha() for c in value)
    # Without a colon or "is" the next words may just continue the sentence.
    enough = (digit and size >= 4) or (letter and size >= 3) if match["sep"] else digit and letter
    if not enough or size < 3 or (not match["sep"] and re.match(r"[^\W\d]{4}", value)):
        return None
    return match.span("plain")


class LicensePlateRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=["LICENSE_PLATE"],
            supported_language=supported_language,
            name=NAME,
        )
        self._cues = CUES.for_language(supported_language)
        words = "|".join({IS_WORDS["en"], IS_WORDS.get(supported_language, IS_WORDS["en"])})
        self._follow = re.compile(
            rf"{_GAP}(?P<sep>[:=#—–]|(?i:{words})\b)?{_GAP}\n?{_GAP}(?:{_CUSTOM})"
        )

    def load(self) -> None:
        pass

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        scores = {match.span(): 0.85 for match in _BARE.finditer(text)}
        for pattern in self._cues:
            for cue in pattern.finditer(text):
                left, right = max(0, cue.start() - _WINDOW), cue.end() + _WINDOW
                near = [m.span() for m in _NEAR.finditer(text, left, right)]
                custom = _custom_after(cue, self._follow)
                if custom and not any(a < custom[1] and custom[0] < b for a, b in near):
                    near.append(custom)
                scores.update(dict.fromkeys(near, 1.0))
        return [
            RecognizerResult(entity_type="LICENSE_PLATE", start=start, end=end, score=score)
            for (start, end), score in sorted(scores.items())
        ]
