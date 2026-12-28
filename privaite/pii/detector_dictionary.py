from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from itertools import dropwhile
from pathlib import Path

import ahocorasick

from privaite.config.schema import DictionaryDetectorConfig
from privaite.pii.detector_base import PIIDetector
from privaite.pii.entity import PIIEntity


def _word_character(char: str) -> bool:
    return (
        char.isalnum()
        or char == "_"
        or char in "-‐‑‒–—"
        or unicodedata.category(char).startswith("M")
    )


_GAP = re.compile(r"[ \t]{1,3}")
_NAME_GAP = re.compile(
    r"[ \t]{1,3}(?:(?:[A-Z]\.?[ \t]{1,3}){1,2}|(?:de la|de los|de las|del|de)[ \t]{1,3})?"
)
_WORD = re.compile(r"[^\W\d_]+(?:['’‑-][^\W\d_]+)*(?![\w'’‑-])")
_ORDINARY_WORDS = Path(__file__).resolve().parents[1] / "data" / "ordinary_words.txt"
_TYPES = frozenset({"PERSON", "GIVEN_NAME", "SURNAME", "LOCATION"})
# One character for one, so offsets survive. Latin only: й is not и.
_WITHOUT_ACCENT = {
    chr(code): base
    for code in range(0xC0, 0x180)
    if (base := unicodedata.normalize("NFD", chr(code))[0]).isascii()
}


def _fold(text: str) -> str:
    folded = text.casefold()
    if not folded.isascii():
        for char in _WITHOUT_ACCENT.keys() & set(folded):
            folded = folded.replace(char, _WITHOUT_ACCENT[char])
    return folded


def _span_order(entity: PIIEntity) -> tuple[int, int, str]:
    return entity.start, -entity.end, entity.entity_type


def _runs(text: str, people: Sequence[PIIEntity], gap: re.Pattern[str]) -> list[list[PIIEntity]]:
    runs: list[list[PIIEntity]] = []
    for e in people:
        if runs and e.start < runs[-1][-1].end:
            continue
        if runs and gap.fullmatch(text[runs[-1][-1].end : e.start]):
            runs[-1].append(e)
        else:
            runs.append([e])
    return runs


class DictionaryDetector(PIIDetector):
    def __init__(self, config: DictionaryDetectorConfig) -> None:
        self.config = config
        self._index = None
        self._ordinary: frozenset[str] = frozenset()

    @property
    def name(self) -> str:
        return "dictionary"

    async def initialize(self) -> None:
        index = ahocorasick.Automaton()
        try:
            if not self.config.path:
                raise ValueError
            with open(self.config.path, encoding="utf-8", newline="") as source:
                for line in source:
                    line = line.removesuffix("\n").removesuffix("\r")
                    fields = line.split("\t")
                    if len(fields) != 2 or fields[0] not in _TYPES:
                        raise ValueError
                    entity_type, value = fields
                    if not value.strip() or "\r" in value:
                        raise ValueError
                    value = _fold(value)
                    types = index.get(value, ())
                    item = (entity_type, len(value))
                    if item not in types:
                        index.add_word(value, (*types, item))
            if not len(index):
                raise ValueError
            index.make_automaton()
        except (OSError, UnicodeError, ValueError):
            raise ValueError("Dictionary detector: missing, empty or invalid UTF-8 TSV") from None
        self._ordinary = frozenset(_ORDINARY_WORDS.read_text(encoding="utf-8").split())
        self._index = index

    async def detect(self, text: str, language: str = "en") -> list[PIIEntity]:
        if self._index is None:
            raise RuntimeError("Dictionary detector is not initialized")
        folded = _fold(text)
        offsets = (
            [i for i, char in enumerate(text) for _ in char.casefold()]
            if len(folded) != len(text)
            else None
        )
        entities = []
        require_capital = self.config.require_capital
        for last, types in self._index.iter(folded):
            for entity_type, length in types:
                first = last + 1 - length
                if offsets is not None:
                    if (first and offsets[first - 1] == offsets[first]) or (
                        last + 1 < len(offsets) and offsets[last] == offsets[last + 1]
                    ):
                        continue
                    start, end = offsets[first], offsets[last] + 1
                else:
                    start, end = first, last + 1
                if require_capital and not text[start].isupper():
                    continue
                if (start and _word_character(text[start - 1])) or (
                    end < len(text) and _word_character(text[end])
                ):
                    continue
                entities.append(PIIEntity(entity_type, text[start:end], start, end, 1.0, self.name))
        people = sorted((e for e in entities if e.entity_type != "LOCATION"), key=_span_order)
        people = sorted(people + self._unknown_surnames(text, people), key=_span_order)
        others = [e for e in entities if e.entity_type == "LOCATION"]
        return sorted(others + self._person_runs(text, people), key=_span_order)

    def _unknown_surnames(self, text: str, people: list[PIIEntity]) -> list[PIIEntity]:
        """The capitalised word after a given name, when neither is an ordinary word."""
        found = []
        for e in people:
            if (
                e.entity_type != "GIVEN_NAME"
                or not e.text.istitle()
                or e.text.casefold() in self._ordinary
            ):
                continue
            gap = _NAME_GAP.match(text, e.end)
            word = _WORD.match(text, gap.end()) if gap else None
            if (
                word
                and len(word[0]) > 2
                and word[0].replace("’", "'").istitle()
                and word[0].casefold() not in self._ordinary
            ):
                found.append(PIIEntity("SURNAME", word[0], *word.span(), 1.0, self.name))
        return found

    def _person_runs(self, text: str, people: list[PIIEntity]) -> list[PIIEntity]:
        """Runs of plain name words, and runs that a given name opens: only those may
        hold a SURNAME word, an initial or a particle ("Name B. de la Surname")."""
        runs = _runs(text, [e for e in people if e.entity_type != "SURNAME"], _GAP)
        runs += [
            list(dropwhile(lambda e: e.entity_type != "GIVEN_NAME", run))
            for run in _runs(text, people, _NAME_GAP)
        ]
        spans: list[tuple[int, int]] = []
        for start, end in sorted(
            (run[0].start, run[-1].end)
            for run in runs
            if run and sum(len(e.text.split()) for e in run) >= self.config.person_min_words
        ):
            if spans and start < spans[-1][1]:
                spans[-1] = (spans[-1][0], max(end, spans[-1][1]))
            else:
                spans.append((start, end))
        return [PIIEntity("PERSON", text[a:b], a, b, 1.0, self.name) for a, b in spans]
