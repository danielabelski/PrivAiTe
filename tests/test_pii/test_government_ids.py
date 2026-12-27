"""INN, SNILS and JMBG by rule. Every number here is invented."""

from __future__ import annotations

import time

import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.detector_presidio import PresidioDetector
from privaite.pii.engine import PIIEngine
from privaite.pii.recognizer_gov_id import GovernmentIdRecognizer, is_distinctive_id

JMBG = "0101990710008"
SNILS = "112-233-445 95"


def _found(text: str) -> list[str]:
    results = GovernmentIdRecognizer().analyze(text, ["GOV_ID"], None)
    return [text[r.start : r.end] for r in results]


@pytest.mark.parametrize(
    "text, value",
    [
        ("Мой ИНН 500100732259.", "500100732259"),
        ("ИНН: 7707083893, КПП 770701001", "7707083893"),
        ("ИНН/КПП 7707083893/770701001", "7707083893"),
        ("ИНН 50 01 00 73 22 59", "50 01 00 73 22 59"),
        ("ИНН 7707083893 12.05.2026", "7707083893"),
        ("ИНН организации - 1234567890", "1234567890"),
        ('{"inn": "1234567890"}', "1234567890"),
        ("client_inn=1234567890", "1234567890"),
        ("СНИЛС 12345678901", "12345678901"),
        ("снилсом 123 - 456 - 789 01", "123 - 456 - 789 01"),
        ("ИНН\n7707083893", "7707083893"),
        ("Указан ИННом 7707083893", "7707083893"),
        ("snils: 123.456.789.01", "123.456.789.01"),
        ("JMBG: 1234567890123", "1234567890123"),
        ("ЈМБГ 1234567890123", "1234567890123"),
    ],
)
def test_number_next_to_its_acronym_needs_no_check_digit(text, value):
    assert _found(text) == [value]


@pytest.mark.parametrize("value", [JMBG, SNILS])
def test_distinctive_number_needs_no_acronym(value):
    assert is_distinctive_id(value)
    assert _found(f"Rođen sam, {value}, hvala.") == [value]


@pytest.mark.parametrize(
    "text",
    [
        "0101990710009",
        "3113990710008",
        "0101500710008",
        "1766840000000",
        "112-233-445 96",
        "11223344595",
        "7707083893 and 500100732259",
        "Holiday Inn 1234567890",
        "ДЛИННЫЙ 1234567890",
        "Инна 1234567890",
        "Передай Инне, что заказ 1234567890 готов",
        "ИНН не указан\nЗаказ 1234567890",
        "ИНН 123456789",
        "ИНН 12345678901234",
        f"id{JMBG}",
        f"3.{JMBG}",
    ],
)
def test_other_numbers_stay(text):
    assert _found(text) == []


def test_jmbg_that_reads_as_a_current_timestamp_needs_the_acronym(monkeypatch):
    stamp = "1801000000007"
    monkeypatch.setattr("privaite.pii.recognizer_gov_id.time.time", lambda: 1_900_000_000)
    assert _found(stamp) == [stamp]
    monkeypatch.setattr("privaite.pii.recognizer_gov_id.time.time", lambda: 1_800_000_000)
    assert _found(stamp) == []
    assert _found(f"JMBG {stamp}") == [stamp]


@pytest.mark.parametrize("detector", [FastRulesDetector, PresidioDetector])
async def test_both_detectors_report_it_whatever_the_allowlist(detector):
    config = PresidioDetectorConfig(
        languages=["en", "ru"], nlp_engine="blank", entities=["EMAIL_ADDRESS"]
    )
    rules = detector(config)
    await rules.initialize()
    text = f"ИНН 500100732259, JMBG {JMBG}"
    found = {(e.entity_type, e.text) for e in await rules.detect(text, "en")}
    assert found == {("GOV_ID", "500100732259"), ("GOV_ID", JMBG)}


@pytest.mark.parametrize("disabled", [[], ["GovernmentIdRecognizer"]])
async def test_later_copy_without_the_acronym_is_masked(disabled):
    presidio = {"nlp_engine": "blank", "languages": ["en"], "disabled_recognizers": disabled}
    engine = PIIEngine(PIIConfig(preset=None, detectors={"presidio": presidio}))
    await engine.initialize()
    document = ["ИНН 500100732259", {"inn": "500100732259"}, "order 1500100732259"]
    masked, mapping = await engine.scrub_document(document)
    if disabled:
        assert masked == document
        return
    fake = mapping.get_fake("500100732259")
    assert masked == [f"ИНН {fake}", {"inn": fake}, "order 1500100732259"]
    assert engine.restore_document(masked, mapping) == document


@pytest.mark.parametrize("text", ["ИНН " * 50_000, "1-" * 100_000, "СНИЛС 123 " * 20_000])
def test_hostile_text_stays_fast(text):
    start = time.perf_counter()
    _found(text)
    assert time.perf_counter() - start < 2
