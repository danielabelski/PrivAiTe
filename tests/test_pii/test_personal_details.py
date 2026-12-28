"""Documents and birth dates behind their label. Every value here is invented."""

from __future__ import annotations

import time

import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.engine import PIIEngine
from privaite.pii.recognizer_gov_id import GovernmentIdRecognizer
from privaite.pii.recognizer_labeled import PersonalDetailRecognizer

PRODUCTION_LANGUAGES = ["en", "ru", "fr", "de", "es", "pt"]


def _found(text: str) -> list[tuple[str, str]]:
    rules = [GovernmentIdRecognizer(), *map(PersonalDetailRecognizer, PRODUCTION_LANGUAGES)]
    return sorted(
        {(r.entity_type, text[r.start : r.end]) for x in rules for r in x.analyze(text, [])}
    )


@pytest.mark.parametrize(
    "text, kind, value",
    [
        ("Passport number 546382190", "GOV_ID", "546382190"),
        ("My passport is A12345678.", "GOV_ID", "A12345678"),
        ('{"passport_number": "546382190"}', "GOV_ID", "546382190"),
        ("Passport No.\n546382190", "GOV_ID", "546382190"),
        ("Pasaporte PAB123456", "GOV_ID", "PAB123456"),
        ("<passport_no>a12345678</passport_no>", "GOV_ID", "a12345678"),
        ("National ID: X12345678", "GOV_ID", "X12345678"),
        ("driving__license: w12345678901", "GOV_ID", "w12345678901"),
        ("tax_id=912784321", "GOV_ID", "912784321"),
        ("Taxpayer identification number 912-78-4321", "GOV_ID", "912-78-4321"),
        ("número de pasaporte: G12345678", "GOV_ID", "G12345678"),
        ("загранпаспорт 73 №1234567", "GOV_ID", "73 №1234567"),
        ("Driver's license: D1234567", "GOV_ID", "D1234567"),
        ("driver_license=D123-4567-8901", "GOV_ID", "D123-4567-8901"),
        ("Licencia de conducir núm. 123456789", "GOV_ID", "123456789"),
        ("водительское удостоверение 99 12 345678", "GOV_ID", "99 12 345678"),
        ("Social Security number 536482917", "US_SSN", "536482917"),
        ("Número de la Seguridad Social 28/12345678/40", "GOV_ID", "28/12345678/40"),
        ("Clave de elector HRGRGD56042730M400", "GOV_ID", "HRGRGD56042730M400"),
        ("INE HRGRGD56042730M400", "GOV_ID", "HRGRGD56042730M400"),
        ("RFC: HEGG5604278Y7", "GOV_ID", "HEGG5604278Y7"),
        ("rfc=HEGG-560427-8Y7", "GOV_ID", "HEGG-560427-8Y7"),
        ("NSS: 12345678903", "GOV_ID", "12345678903"),
        ('"nss": "12345678903"', "GOV_ID", "12345678903"),
        ("ITIN 912-78-4321", "GOV_ID", "912-78-4321"),
        ("Date of birth: 03/14/1987", "DATE_OF_BIRTH", "03/14/1987"),
        ("Date of birth (MM/DD/YYYY): 03/14/1987", "DATE_OF_BIRTH", "03/14/1987"),
        ("Date of Birth\nMarch 14, 1987", "DATE_OF_BIRTH", "March 14, 1987"),
        ("DOB 14 Mar 1987", "DATE_OF_BIRTH", "14 Mar 1987"),
        ('{"date_of_birth": "1987-03-14T00:00:00Z"}', "DATE_OF_BIRTH", "1987-03-14"),
        ("birthDate: 1987-03-14", "DATE_OF_BIRTH", "1987-03-14"),
        ("Fecha de nacimiento: 14 de marzo de 1987", "DATE_OF_BIRTH", "14 de marzo de 1987"),
        ("fecha_nacimiento=14/03/1987", "DATE_OF_BIRTH", "14/03/1987"),
        ("Дата рождения: 14.03.1987", "DATE_OF_BIRTH", "14.03.1987"),
        ("дата рождения 14 марта 1987 г.", "DATE_OF_BIRTH", "14 марта 1987"),
    ],
)
def test_value_behind_its_label(text, kind, value):
    assert _found(text) == [(kind, value)]


@pytest.mark.parametrize(
    "text",
    [
        "Meeting on 03/14/2027, invoice of March 14, 2027",
        "Born in Boston. Released 2026-05-01",
        "The birthday party is on 05/01/2027",
        "Date of birth unknown, letter sent 03/14/2027",
        "date of birth changed on 03/14/2027",
        "Дата оплаты: 14.03.2027",
        "Fecha de entrega: 14/03/2027",
        "RFC 7231, RFC 3339 and rfc6749",
        "RFC: ABC560427XY1",
        "passport.authenticate('jwt', 123456789)[0]",
        "passport-jwt 4.0.1",
        "Your passport expires 2031-03-14",
        "Driver license required by 2031-03-14",
        "driver version 550.54.14",
        "DL: 1234567",
        "NSS 3.101.2",
        "nss 12345678903",
        "machine INE 560427",
        "order 546382190",
        "Tax ID 12-3456789",
        "syntax id 546382190",
        "international id 546382190",
        "national idea 546382190",
        "PAB123456",
    ],
)
def test_other_values_stay(text):
    assert _found(text) == []


async def test_labels_of_every_configured_language_work_in_the_fast_path():
    rules = FastRulesDetector(
        PresidioDetectorConfig(languages=PRODUCTION_LANGUAGES, entities=["EMAIL_ADDRESS"])
    )
    await rules.initialize()
    text = "Passport A12345678, pasaporte PAB123456, дата рождения 14.03.1987"
    found = {(e.entity_type, e.text) for e in await rules.detect(text)}
    assert found == {
        ("GOV_ID", "A12345678"),
        ("GOV_ID", "PAB123456"),
        ("DATE_OF_BIRTH", "14.03.1987"),
    }


async def test_a_later_copy_of_the_document_is_masked_and_of_the_date_is_not():
    presidio = {"nlp_engine": "blank", "languages": ["en", "es"], "entities": ["SECRET"]}
    engine = PIIEngine(PIIConfig(preset=None, detectors={"presidio": presidio}))
    await engine.initialize()
    document = ["pasaporte PAB123456, DOB 03/14/1987", {"id": "PAB123456"}, "due 03/14/1987"]
    masked, mapping = await engine.scrub_document(document)
    passport, born = mapping.get_fake("PAB123456"), mapping.get_fake("03/14/1987")
    assert masked == [f"pasaporte {passport}, DOB {born}", {"id": passport}, "due 03/14/1987"]
    assert engine.restore_document(masked, mapping) == document


@pytest.mark.parametrize(
    "text",
    [
        "passport " * 30_000,
        "passport 1-" * 20_000,
        "date of birth " * 20_000,
        "dob dob" * 30_000,
        "nacimiento" + " " * 200_000,
        "driver license " + "1 " * 100_000,
        "ine " * 50_000,
        "RFC " * 50_000,
        "NSS 1-" * 30_000,
    ],
)
def test_hostile_text_stays_fast(text):
    start = time.perf_counter()
    _found(text)
    assert time.perf_counter() - start < 2
