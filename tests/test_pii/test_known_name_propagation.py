"""With propagate_names, a name found once is masked wherever the request repeats it."""

from __future__ import annotations

import json

import pytest

from privaite.config.schema import PIIConfig
from privaite.pii.detector_base import PIIDetector
from privaite.pii.engine import PIIEngine, _name_values
from privaite.pii.entity import PIIEntity

NAME = "Dragana Petrović"


class FirstMentionOnly(PIIDetector):
    """Finds the name only where it is introduced, like a model missing it later."""

    name = "fake"

    async def initialize(self) -> None:
        pass

    async def detect(self, text: str, language: str = "en") -> list[PIIEntity]:
        start = text.find("Contact: " + NAME)
        if start == -1:
            return []
        start += len("Contact: ")
        return [PIIEntity("PERSON", NAME, start, start + len(NAME), 0.9, "fake")]


def engine(propagate: bool) -> PIIEngine:
    e = PIIEngine(PIIConfig(preset=None, propagate_names=propagate))
    e.detectors = [FirstMentionOnly()]
    return e


MESSAGES = [
    {"role": "user", "content": f"Contact: {NAME}, she owns the contract."},
    {
        "role": "assistant",
        "content": f"I will write to {NAME}. Petrović signed it, Dragana agreed.",
    },
]


@pytest.mark.asyncio
async def test_a_name_found_once_is_masked_in_the_rest_of_the_request():
    out, mapping = await engine(True).process_request(MESSAGES)
    sent = json.dumps(out, ensure_ascii=False)
    assert "Petrović" not in sent and "Dragana" not in sent
    restored = mapping.get_all_fakes()
    assert NAME in restored.values() and "Petrović" in restored.values()


@pytest.mark.asyncio
async def test_off_by_default_nothing_is_propagated():
    out, _ = await engine(False).process_request(MESSAGES)
    assert "Petrović signed" in json.dumps(out, ensure_ascii=False)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Dragana Petrović", ["Dragana Petrović", "Dragana", "Petrović"]),
        ("Анна-Мария Ли", ["Анна-Мария Ли", "Анна-Мария"]),
        ("Ivan", ["Ivan"]),
        ("Al", []),
        ("mark", []),
        ("Room 42", ["Room 42", "Room"]),
    ],
)
def test_name_values(value, expected):
    assert _name_values(value) == expected
