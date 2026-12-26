"""Licence plates by national format or behind a word that names one. All invented."""

from __future__ import annotations

import time

import pytest

from privaite.config.schema import PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.detector_presidio import PresidioDetector
from privaite.pii.recognizer_license_plate import CUES, LicensePlateRecognizer
from privaite.pii.recognizer_vocab import SUPPORTED_LANGUAGES


def _found(text: str, lang: str = "en") -> list[str]:
    results = LicensePlateRecognizer(lang).analyze(text, ["LICENSE_PLATE"], None)
    return [text[r.start : r.end] for r in results]


@pytest.mark.parametrize(
    "plate",
    ["AB-123-CD", "AB 123 CD", "А123ВС77", "а123вс 777", "А 123 ВС 77", "A123BC77"]
    + ["АА1234ВС", "AA 1234 BC", "1234 AB-7", "123 ABC 02", "B-XY 4821", "MÜ-X 12E"]
    + ["AA-12-BB", "ABC1D23", "AB12 CDE", "AB12CDE", "BG 1234-AB", "BG-1234-AB"],
)
@pytest.mark.parametrize("lang", ["en", "ru"])
def test_national_format_needs_no_word(plate, lang):
    assert _found(f"The van {plate}, parked.", lang) == [plate]


@pytest.mark.parametrize(
    "plate", ["1234 BCD", "ABC-1234", "AB123CD", "12-AB-34", "12-ABC-3", "B XY 4821", "А123ВС"]
)
def test_ambiguous_format_needs_the_word_near(plate):
    assert _found(f"The van {plate} is parked.") == []
    assert _found(f"The license plate of the van is {plate}.") == [plate]
    assert _found(f"{plate} is the license plate.") == [plate]


@pytest.mark.parametrize(
    "lang, text",
    [
        ("de", "Das Kfz-Kennzeichen lautet {}"),
        ("de", "Nummernschild: {}"),
        ("es", "camión con placa {}"),
        ("es", "Matrícula: {}"),
        ("fr", "plaque d'immatriculation {}"),
        ("fr", "véhicule immatriculé {}"),
        ("it", "targa {}"),
        ("nl", "kenteken {}"),
        ("pt", "placa do carro {}"),
        ("ru", "госномер {}"),
        ("ru", "гос. номер: {}"),
        ("ru", "государственный регистрационный знак {}"),
        ("ru", "номер машины {}"),
        ("ru", "машина с номером {}"),
        ("ru", "license plate {}"),
        ("de", "number plate: {}"),
        ("en", "vehicle registration number {}"),
        ("fr", '{{"license_plate": "{}"}}'),
        ("en", "licensePlate={}"),
        ("en", "vehiclePlateNumber: '{}'"),
    ],
)
def test_custom_plate_behind_the_word(lang, text):
    assert _found(text.format("K1NG 77"), lang) == ["K1NG 77"]


def test_custom_plate_of_letters_needs_a_separator_or_quotes():
    assert _found("license plate: BOSS") == ["BOSS"]
    assert _found("license plate BOSS") == []
    assert _found("номер машины «я у мамы молодец»", "ru") == ["я у мамы молодец"]


def test_words_after_a_custom_plate_are_not_part_of_it():
    assert _found("license plate K1NG STOPPED TODAY") == ["K1NG"]


def test_word_belongs_to_its_language_and_english():
    assert set(CUES.languages) | {"en"} == SUPPORTED_LANGUAGES
    assert _found("targa K1NG 77", "de") == []


@pytest.mark.parametrize(
    "lang, text",
    [
        ("en", "Budget FY24 USD, AB12 USD, SYS-4120, 2036 GMT, 1000 RPM, DB 118 MB"),
        ("en", "UTF-8, ISO-9001, US-101-CA, CYP2C19, BGE-M3, 1-FOR-10, EURO 6"),
        ("en", "The license plate is missing. license plate recognition, license plate 7"),
        ("en", "LICENSE PLATE LIGHT 12V, number plates 520 MM"),
        ("en", "license_plate: int64, plate_number = utf8mb4, LICENSE_PLATE: VARCHAR(20)"),
        ("en", 'license_plate: null, "license_plate": "UNKNOWN", TEMPLATE_NUMBER: "T1234X"'),
        ("en", "/srv/AB-123-CD/x, id=AB-123-CD-9, x_AB12CDE"),
        ("de", "Kennzeichen IP67"),
        ("fr", "immatriculation RCS 123 456 789"),
        ("it", "Porsche 911 Targa 4 GTS"),
        ("es", "la placa ESP8266 no arranca"),
        ("pt", "a placa ESP8266 queimou"),
        ("ru", "номер заказа 4521АВ, номер автобуса 47А"),
    ],
)
def test_other_text_is_left_alone(lang, text):
    assert _found(text, lang) == []


@pytest.mark.parametrize("detector_class", [PresidioDetector, FastRulesDetector])
async def test_both_foregrounds_use_every_configured_language(detector_class):
    detector = detector_class(
        PresidioDetectorConfig(
            enabled=True, languages=["en", "ru"], nlp_engine="blank", entities=["CREDIT_CARD"]
        )
    )
    await detector.initialize()
    for text in ("license plate K1NG 77", "госномер K1NG 77"):
        found = {(e.entity_type, e.text) for e in await detector.detect(text, "en")}
        assert found == {("LICENSE_PLATE", "K1NG 77")}


@pytest.mark.parametrize(
    "text",
    ["license plate " * 15_000, "license" + " " * 200_000 + "plate", "A1 " * 70_000]
    + ["license plate: AB12 CDE, " * 8_000, "номер машины " * 15_000, "9" * 200_000]
    + ["гос" * 70_000, "placa de " * 22_000],
    ids=["cues", "spaces", "groups", "list", "russian", "digits", "stem", "spanish"],
)
@pytest.mark.parametrize("lang", ["en", "es", "ru"])
def test_long_text_is_read_in_linear_time(lang, text):
    started = time.perf_counter()
    _found(text, lang)
    assert time.perf_counter() - started < 2
