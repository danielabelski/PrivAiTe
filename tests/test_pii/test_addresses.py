import time

import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.engine import PIIEngine
from privaite.pii.entity import PIIEntity
from privaite.pii.learning_queue import DiskLearningQueue
from privaite.pii.recognizer_address import StreetAddressRecognizer
from privaite.pii.signatures import (
    SignatureStore,
    is_learnable_signature,
    join_split_spans,
    street_addresses,
)

LANGUAGES = ("en", "ru", "fr", "de", "es", "pt")


def found(text, languages=LANGUAGES):
    spans = {
        (r.start, r.end)
        for language in languages
        for r in StreetAddressRecognizer(language).analyze(text, ["LOCATION"])
    }
    outer = [s for s in spans if not any(o != s and o[0] <= s[0] and o[1] >= s[1] for o in spans)]
    return [text[start:end] for start, end in sorted(outer)]


@pytest.mark.parametrize(
    "before, address, after",
    [
        ("Ship it to ", "742 Evergreen Terrace, Springfield", "."),
        ("Office: ", "350 5th Ave, New York, NY 10118", ""),
        ("Office at ", "350 5th Ave Suite 21", " is open"),
        ("At ", "1600 Pennsylvania Avenue NW, Washington, DC 20500", " today"),
        ("Label:\n", "12 N Main St\nSpringfield, IL 62704", "\nUSA"),
        ("Go to ", "10 Downing Street, London SW1A 2AA", "."),
        ("He left ", "340 Rootwing Dr", " in May"),
        ("Send mail to ", "PO Box 4471", "."),
        ("My address is ", "12 juniper hollow", "."),
        ("Oficina en ", "Av. Insurgentes Sur 1602, Col. Crédito Constructor, 03940 CDMX", ""),
        ("Vive en la ", "Calle de Alcalá 45, 28014 Madrid", "."),
        ("Nos vemos en ", "calle 5 de Mayo #12", "."),
        ("Está en ", "avenida juárez no. 120", " hoy"),
        ("Mi dirección es ", "Gorrión 1078", "."),
        ("Офис: ", "ул. Тверская, д. 7, кв. 12", ""),
        ("Живёт на ", "Невский проспект, 28", " давно"),
        ("Мой адрес: ", "Белореченская, 7", "."),
        ("Büro: ", "Hauptstraße 12a, 10115 Berlin", "."),
        ("Bureau au ", "12 rue de la Paix, 75002 Paris", "."),
        ("Fica na ", "Rua das Flores, 123", "."),
    ],
)
def test_a_street_with_a_house_number_is_found_whole(before, address, after):
    assert found(before + address + after) == [address]


@pytest.mark.parametrize(
    "text",
    [
        "She moved from Madrid to New York in 2019.",
        "Meet me on Main Street.",
        "Run 5 Test Drive builds, then step 2 Next Way.",
        "Copy 120 GB Hard Drive images to 200 Google Drive folders.",
        "A 3 way handshake and a 2 way street.",
        "address: 16 octets",
        "The residents in 2011 and residents on May 23",
        "Vive en el club hasta 2009.",
        "На улице было 25 градусов.",
        "path C:/Users 12 and http://host/St 5",
        "const Place = 5; Court(7); Way 3",
        "2026-12-28 12:00:01 INFO worker 42 processed 1500 rows",
    ],
)
def test_places_and_code_stay_readable(text):
    assert found(text) == []


def test_street_words_stay_in_their_language():
    assert found("Fica na Rua das Flores, 123.", ("en", "ru", "de")) == []


def test_a_long_line_of_near_matches_stays_fast():
    text = "Street 12 " + "1 A B C D E F Way St " * 5000 + "Calle A de B " * 5000
    started = time.perf_counter()
    found(text)
    assert time.perf_counter() - started < 5


async def test_the_synchronous_path_masks_an_address_with_the_default_preset():
    detector = FastRulesDetector(PIIConfig(preset="adaptive").detectors.presidio)
    await detector.initialize()
    text = "Ship it to 742 Evergreen Terrace, Springfield."
    assert ("LOCATION", "742 Evergreen Terrace, Springfield") in {
        (e.entity_type, e.text) for e in await detector.detect(text)
    }


async def test_the_rule_can_be_switched_off():
    detector = FastRulesDetector(
        PresidioDetectorConfig(languages=["en"], disabled_recognizers=["StreetAddressRecognizer"])
    )
    await detector.initialize()
    assert await detector.detect("Ship it to 742 Evergreen Terrace.") == []


def _place(text, value, score=0.95):
    start = text.index(value)
    return PIIEntity("LOCATION", value, start, start + len(value), score, "minilm")


@pytest.mark.parametrize(
    "text, spans, learned",
    [
        ("At 12 Juniper Hollow, Dayton now", ["12 Juniper Hollow, Dayton"], ["12 Juniper Hollow"]),
        ("At 12 Juniper Hollow now", ["12", "Juniper Hollow"], ["12 Juniper Hollow"]),
        ("En Isla Curazao 2721 hoy", ["Isla Curazao", "2721"], ["Isla Curazao 2721"]),
        ("From Madrid to New York", ["Madrid", "New York"], []),
        ("Ask in Suite 112 today", ["Suite 112"], []),
        ("In Oslo 2026 again", ["Oslo 2026"], []),
    ],
)
def test_only_a_street_with_its_number_is_learned(tmp_path, text, spans, learned):
    entities = street_addresses(text, join_split_spans(text, [_place(text, s) for s in spans]))
    assert [e.text for e in entities if is_learnable_signature(text, e)] == learned
    with SignatureStore(str(tmp_path / "s.db"), b"k" * 32) as store:
        assert store.learn_gaps(text, entities) == (len(learned), 0)


def test_the_background_model_teaches_addresses():
    mapping = PIIConfig(preset="adaptive").detectors.minilm.label_mapping
    assert mapping["ADDRESS"] == "LOCATION"
    assert "LOCATION" not in mapping


async def test_a_city_an_older_database_holds_stays_readable(tmp_path):
    key, database = tmp_path / "s.key", tmp_path / "s.db"
    key.write_bytes(b"k" * 32)
    text = "From Dayton to Isla Curazao 2721"
    with SignatureStore(str(database), b"k" * 32) as store:
        store.learn(text, [_place(text, "Dayton"), _place(text, "Isla Curazao 2721")])
        DiskLearningQueue(DiskLearningQueue.path_for(database), b"k" * 32).close()
        config = PIIConfig(
            preset="adaptive", adaptive={"database": str(database), "key_file": str(key)}
        )
        engine = PIIEngine(config)
        await engine.initialize()
        try:
            masked, _ = await engine.scrub_document(text)
        finally:
            await engine.shutdown()
    assert "Dayton" in masked and "Curazao" not in masked
