from __future__ import annotations

import pytest

from privaite.config.schema import DeanonymizationConfig
from privaite.pii.deanonymizer import DeAnonymizer
from privaite.pii.mapping import PIIMapping
from privaite.streaming.buffer import StreamingDeAnonymizer

LONG = "EMAIL_ADDRESS_" + "93647369053476363627298"
VALUE = "anna@example.test"


def _mapping(*tags: str, extra: bool = False) -> PIIMapping:
    mapping = PIIMapping()
    for i, tag in enumerate(tags):
        mapping.add(VALUE if i == 0 else f"value{i}", f"<{tag}>", "EMAIL_ADDRESS")
    if extra:
        mapping.add("Real Name", "Fake Name", "PERSON")
    return mapping


def _whole(text: str, mapping: PIIMapping, fuzzy: bool = False) -> str:
    return DeAnonymizer(DeanonymizationConfig(fuzzy_matching=fuzzy)).deanonymize(text, mapping)


def _stream(text: str, mapping: PIIMapping, size: int) -> str:
    restorer = StreamingDeAnonymizer(mapping)
    parts = [restorer.feed(text[i : i + size]) for i in range(0, len(text), size)]
    return "".join(parts) + restorer.flush()


@pytest.mark.parametrize("extra", [False, True])
@pytest.mark.parametrize("tag", [LONG, "EMAIL_ADDRESS_PVT_1"])
@pytest.mark.parametrize(
    "form", ["{}", "[{}]", "to {}, now", "<a href={}>", '{{"to":"{}"}}', "x\n{}"]
)
def test_tag_without_brackets_is_restored(tag, form, extra):
    mapping = _mapping(tag, extra=extra)
    expected = form.format(VALUE)
    assert _whole(form.format(tag), mapping) == expected
    for size in (1, 3, 200):
        assert _stream(form.format(tag), mapping, size) == expected


@pytest.mark.parametrize("extra", [False, True])
def test_other_numbers_and_plain_identifiers_are_untouched(extra):
    mapping = _mapping("EMAIL_ADDRESS_PVT_1", LONG, "PERSON_1", extra=extra)
    for text in (
        "EMAIL_ADDRESS_PVT_12",
        "<EMAIL_ADDRESS_PVT_12>",
        LONG + "7",
        "PERSON_1 = load()",
        "EMAIL_ADDRESS_1",
    ):
        assert _whole(text, mapping) == text
        for size in (1, 200):
            assert _stream(text, mapping, size) == text


def test_fuzzy_never_maps_an_unknown_bare_tag_to_a_known_one():
    mapping = _mapping("PERSON_PVT_1")
    assert _whole("ask PERSON_PVT_3 today", mapping, fuzzy=True) == "ask PERSON_PVT_3 today"


def test_short_tag_is_marked_and_skips_a_bare_literal_from_the_request():
    mapping = PIIMapping()
    mapping.reserve({"text": "keep PERSON_PVT_1 as is"})
    assert mapping.numbered_placeholder("PERSON") == "<PERSON_PVT_2>"
    assert mapping.numbered_placeholder("PERSON_PVT") == "<PERSON_PVT_2>"


def test_long_uppercase_text_stays_linear():
    text = "A_" * 200_000
    assert _whole(text, _mapping(LONG)) == text
