"""Russian personal names from morphology (opt-in: presidio.russian_names).

pymorphy3's OpenCorpora dictionary tags given names, surnames and patronymics
in every case form ("Ивановым", "Марии Петровны"), which a token classifier
trained mostly on English text misses. It reads only capitalised Cyrillic
words, so it carries no vocabulary that could reach a text in another
language: a Latin or Serbian-only word (ј, љ, ћ) is never a match.

A capitalised word is a name candidate when one of its dictionary readings is
a name; it is a strong candidate when name readings carry at least half the
probability and outweigh place-name readings ("Москва" is a place, "Вера" is
mostly the noun). A run of adjacent candidates with at least one strong word
is reported whole ("Вера Петрова"); a lone word only when it is strong.
A word in capitals needs four letters: shorter ones are mostly abbreviations.
"""

from __future__ import annotations

import re
from functools import lru_cache

from presidio_analyzer import EntityRecognizer, RecognizerResult
from presidio_analyzer.nlp_engine import NlpArtifacts

_WORD = re.compile(
    r"(?<![\w-])[А-ЯЁ](?:[а-яё]+(?:-[А-ЯЁ][а-яё]+)?|[А-ЯЁ]{3,}(?:-[А-ЯЁ]{3,})?)(?![\w-])"
)
_GAP = re.compile(r"[ \t]{1,3}")
_NAME_TAGS = ("Name", "Surn", "Patr")
_STRONG = 0.5


@lru_cache(maxsize=1)
def _analyzer():
    import pymorphy3

    return pymorphy3.MorphAnalyzer()


@lru_cache(maxsize=65536)
def _name_weight(word: str) -> tuple[float, float]:
    name = geo = 0.0
    for part in word.split("-"):
        parses = [p for p in _analyzer().parse(part) if p.is_known]
        name = max(name, sum(p.score for p in parses if any(t in p.tag for t in _NAME_TAGS)))
        geo = max(geo, sum(p.score for p in parses if "Geox" in p.tag))
    return name, geo


def _strength(word: str) -> int:
    name, geo = _name_weight(word)
    if name <= 0:
        return 0
    return 2 if name >= _STRONG and name > geo else 1


class RussianNameRecognizer(EntityRecognizer):
    def __init__(self, supported_language: str = "en") -> None:
        super().__init__(
            supported_entities=["PERSON"],
            supported_language=supported_language,
            name="RussianNameRecognizer",
        )

    def load(self) -> None:
        _analyzer()

    def analyze(
        self, text: str, entities: list[str], nlp_artifacts: NlpArtifacts | None = None
    ) -> list[RecognizerResult]:
        results: list[RecognizerResult] = []
        run: list[tuple[int, int, int]] = []

        def flush() -> None:
            if run and (len(run) > 1 or run[0][2] == 2) and any(s == 2 for *_, s in run):
                results.append(RecognizerResult("PERSON", run[0][0], run[-1][1], 0.85))
            run.clear()

        for match in _WORD.finditer(text):
            strength = _strength(match.group())
            if strength == 0:
                flush()
                continue
            if run and not _GAP.fullmatch(text[run[-1][1] : match.start()]):
                flush()
            run.append((match.start(), match.end(), strength))
        flush()
        return results
