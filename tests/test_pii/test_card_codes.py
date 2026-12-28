"""PINs and card security codes behind their label. Every value is invented."""

from __future__ import annotations

import time

import pytest

from privaite.config.schema import PIIConfig
from privaite.pii.engine import PIIEngine
from privaite.pii.recognizer_labeled import SecretPhraseRecognizer

LANGUAGES = ["en", "ru", "fr", "de", "es", "pt"]
C3 = "73" + "1"
C4 = "73" + "15"
C6 = "7315" + "08"


def _found(text: str) -> set[tuple[str, str]]:
    rules = map(SecretPhraseRecognizer, LANGUAGES)
    return {(r.entity_type, text[r.start : r.end]) for x in rules for r in x.analyze(text, [])}


@pytest.mark.parametrize(
    "text, value",
    [
        (f"CVV: {C3}", C3),
        (f"CVV {C3}", C3),
        (f"cvv={C4}", C4),
        (f'{{"cvv": "{C3}"}}', C3),
        (f'"cvc":{C3}', C3),
        (f"<cvv>{C3}</cvv>", C3),
        (f"cardCvv: {C3}", C3),
        (f"card_cvv2 = {C3}", C3),
        (f"**CVV:** {C3}", C3),
        (f"CVV\n{C3}\n", C3),
        (f"Keep the CVV, {C3}, secure", C3),
        (f"The CVV provided, {C3}, is stored", C3),
        (f"The CVV for your credit card is {C3}.", C3),
        (f"Credit card security code of {C3}", C3),
        (f"card verification value {C3}", C3),
        (f"el CVV es {C3}", C3),
        (f"código de seguridad de la tarjeta de crédito: {C3}", C3),
        (f"CVV-код {C3}", C3),
        (f"CVV код карты: {C3}", C3),
    ],
)
def test_security_code_behind_its_label(text, value):
    assert _found(text) == {("CVV", value)}


@pytest.mark.parametrize(
    "text, value",
    [
        (f"PIN: {C4}", C4),
        (f"Your PIN, {C4}, is required", C4),
        (f"The current PIN is {C6}.", C6),
        (f"a pin of {C4} and", C4),
        (f"pin_code={C4}", C4),
        (f"cardPin: {C4}", C4),
        (f"account_pin: {C6}", C6),
        (f'{{"pin": "{C4}"}}', C4),
        (f"personal identification number is {C6}", C6),
        (f"PIN for my card is {C4}", C4),
        (f"| PIN            |  {C6}  |", C6),
        (f"NIP: {C4}", C4),
        (f"PIN de la tarjeta: {C4}", C4),
        (f"ПИН-код {C4}", C4),
        (f"пин от карты: {C4}", C4),
    ],
)
def test_pin_behind_its_label(text, value):
    assert _found(text) == {("SECRET", value)}


@pytest.mark.parametrize(
    "text",
    [
        f"pinned {C4}, mapping {C4}, spin {C4}, ping {C4}",
        f"pin {C4}.2",
        f"pin: {C4}-01",
        f"PIN {C4}:8080",
        "GPIO pin 13",
        "PIN must be 4 digits",
        f"Enter your PIN. {C4} people did",
        f"PIN for card {C4}",
        f"PIN\n{C4} rows",
        f"NIP {C4}567890",
        "CVV: 12",
        f"cvv VARCHAR({C3})",
        f"cvv check failed with {C3}",
        f"CVV\n{C3} Main Street",
        "CVV: 05/2027",
        f"card number {C4}",
        f"security code {C4}",
        f"опинии {C4}",
    ],
)
def test_other_digits_stay(text):
    assert _found(text) == set()


async def test_the_code_is_masked_for_good_and_the_pin_comes_back():
    presidio = {"nlp_engine": "blank", "languages": ["en"], "entities": ["SECRET"]}
    engine = PIIEngine(PIIConfig(preset=None, detectors={"presidio": presidio}))
    await engine.initialize()
    document = [f"CVV: {C3}, PIN: {C4}", f"port {C4}, line {C3}"]
    masked, mapping = await engine.scrub_document(document)
    pin = mapping.get_fake(C4)
    assert masked == [f"CVV: ***, PIN: {pin}", document[1]]
    assert mapping.get_fake(C3) is None
    assert engine.restore_document(masked, mapping) == [f"CVV: ***, PIN: {C4}", document[1]]


@pytest.mark.parametrize(
    "text",
    ["pin " * 60_000, "pin for the card a a " * 15_000, "CVV" + " " * 200_000, "PIN\n" * 60_000],
)
def test_hostile_text_stays_fast(text):
    start = time.perf_counter()
    _found(text)
    assert time.perf_counter() - start < 3
