import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector
from privaite.pii.detector_presidio import not_cards
from privaite.pii.engine import PIIEngine
from privaite.pii.recognizer_device_id import is_card_like, is_iccid, is_imei


def luhn_complete(prefix: str, length: int) -> str:
    body = prefix + "0" * (length - len(prefix) - 1)
    total = 0
    for i, ch in enumerate(reversed(body)):
        d = int(ch)
        if i % 2 == 0:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return body + str((10 - total % 10) % 10)


IMEI = luhn_complete("35693803564380", 15)
ICCID = luhn_complete("890123456789012345", 19)
AMEX = luhn_complete("37123456789012", 15)
VISA = luhn_complete("411111111111111", 16)


@pytest.fixture
async def detector():
    d = FastRulesDetector(PresidioDetectorConfig(languages=["en"], nlp_engine="blank"))
    await d.initialize()
    yield d
    await d.shutdown()


async def test_imei_is_not_a_card(detector):
    assert is_imei(IMEI)
    ents = await detector.detect(f"Device IMEI {IMEI} reported")
    types = {e.entity_type for e in ents}
    assert "IMEI" in types
    assert "CREDIT_CARD" not in types


async def test_iccid(detector):
    assert is_iccid(ICCID)
    ents = await detector.detect(f"SIM ICCID {ICCID}")
    assert "ICCID" in {e.entity_type for e in ents}


async def test_real_cards_stay_cards(detector):
    for card in (AMEX, VISA):
        assert is_card_like(card)
        ents = await detector.detect(f"Card {card} ok")
        assert "CREDIT_CARD" in {e.entity_type for e in ents}
        assert "IMEI" not in {e.entity_type for e in ents}


async def test_decimal_is_not_a_card(detector):
    for text in (f'"Top": 0.{VISA},', f"[9.5, 12.{VISA}]", f"x = -3.{VISA}"):
        assert "CREDIT_CARD" not in {e.entity_type for e in await detector.detect(text)}
    for text in (f"1.{VISA}", f"cards:\n 12.{VISA}", f"Card.{VISA}", f"0.{VISA[:4]} {VISA}"):
        assert "CREDIT_CARD" in {e.entity_type for e in await detector.detect(text)}


async def test_imei_other_prefix_behind_cue(detector):
    value = luhn_complete("30123456789012", 15)
    ents = await detector.detect(f"IMEI {value}")
    assert "IMEI" in {e.entity_type for e in ents}


async def test_candidate_gate_skips_short_numbers(detector):
    ents = await detector.detect("order 12345 and 35693803")
    assert not any(e.entity_type in ("IMEI", "ICCID") for e in ents)


async def test_blocking_cards_does_not_reject_imei():
    cfg = PIIConfig(preset=None, block_entities=["CREDIT_CARD"])
    engine = PIIEngine(cfg)
    d = FastRulesDetector(PresidioDetectorConfig(languages=["en"], nlp_engine="blank"))
    await d.initialize()
    engine.detectors = [d]
    engine._ready = True
    try:
        messages, _ = await engine.process_request(
            [{"role": "user", "content": f"tracker IMEI {IMEI}"}]
        )
        assert IMEI not in messages[0]["content"]
    finally:
        await d.shutdown()


def test_not_cards_keeps_operator_card_pattern():
    from types import SimpleNamespace

    from privaite.config.schema import CustomPatternConfig

    text = f"card {IMEI}"
    start = text.index(IMEI)
    span = (start, start + len(IMEI))
    device = SimpleNamespace(start=start, end=start + len(IMEI), entity_type="IMEI")
    card = SimpleNamespace(start=start, end=start + len(IMEI), entity_type="CREDIT_CARD")
    results = [("DeviceIdentifierRecognizer", device), ("CreditCardRecognizer", card)]
    own = [CustomPatternConfig(entity_type="CREDIT_CARD", pattern=r"\d{15}")]
    assert not_cards(text, results, own) == set()
    assert not_cards(text, results, []) == {span}
