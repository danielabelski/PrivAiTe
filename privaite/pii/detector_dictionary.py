from __future__ import annotations

import re
import unicodedata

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


_GAP = re.compile(r"[ 	]{1,3}")


def _span_order(entity: PIIEntity) -> tuple[int, int]:
    return entity.start, -entity.end


class DictionaryDetector(PIIDetector):
    def __init__(self, config: DictionaryDetectorConfig) -> None:
        self.config = config
        self._index = None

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
                    if len(fields) != 2 or fields[0] not in {"PERSON", "LOCATION"}:
                        raise ValueError
                    entity_type, value = fields
                    if not value.strip() or "\r" in value:
                        raise ValueError
                    value = value.casefold()
                    types = index.get(value, ())
                    item = (entity_type, len(value))
                    if item not in types:
                        index.add_word(value, (*types, item))
            if not len(index):
                raise ValueError
            index.make_automaton()
        except (OSError, UnicodeError, ValueError):
            raise ValueError("Dictionary detector: missing, empty or invalid UTF-8 TSV") from None
        self._index = index

    async def detect(self, text: str, language: str = "en") -> list[PIIEntity]:
        if self._index is None:
            raise RuntimeError("Dictionary detector is not initialized")
        folded = text.casefold()
        offsets = (
            [i for i, char in enumerate(text) for _ in char.casefold()]
            if len(folded) != len(text)
            else None
        )
        entities = []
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
                if (start and _word_character(text[start - 1])) or (
                    end < len(text) and _word_character(text[end])
                ):
                    continue
                if self.config.require_capital and not text[start].isupper():
                    continue
                entities.append(PIIEntity(entity_type, text[start:end], start, end, 1.0, self.name))
        people = sorted((e for e in entities if e.entity_type == "PERSON"), key=_span_order)
        others = [e for e in entities if e.entity_type != "PERSON"]
        return sorted(others + self._person_runs(text, people), key=_span_order)

    def _person_runs(self, text: str, people: list[PIIEntity]) -> list[PIIEntity]:
        kept: list[PIIEntity] = []
        for e in people:
            if not kept or e.start >= kept[-1].end:
                kept.append(e)
        runs: list[list[PIIEntity]] = []
        for e in kept:
            if runs and _GAP.fullmatch(text[runs[-1][-1].end : e.start]):
                runs[-1].append(e)
            else:
                runs.append([e])
        found = []
        for run in runs:
            if sum(len(e.text.split()) for e in run) >= self.config.person_min_words:
                start, end = run[0].start, run[-1].end
                found.append(PIIEntity("PERSON", text[start:end], start, end, 1.0, self.name))
        return found
