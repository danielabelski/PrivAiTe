"""A device number that a rule finds only next to its cue still has to be learned."""

from __future__ import annotations

import pytest

from privaite.config.schema import PIIConfig
from privaite.pii.adaptive import AdaptiveQueueProducer
from privaite.pii.engine import PIIEngine
from privaite.pii.entity import PIIEntity
from privaite.pii.learning_queue import DiskLearningQueue
from privaite.pii.recognizer_device_id import is_imei

IMEI = next(v for v in (f"35209900000001{d}" for d in range(10)) if is_imei(v))
CUED_IMEI = "35209900000001"
CUED_ICCID = "893407690000000000"


@pytest.fixture
def fake_model(monkeypatch):
    class Model:
        name = "minilm"
        value = ""

        def __init__(self, *args, **kwargs):
            pass

        async def initialize(self):
            pass

        async def shutdown(self):
            pass

        async def detect(self, text, language="en"):
            start = text.find(self.value)
            if start < 0 or " is " not in text:
                return []
            end = start + len(self.value)
            return [PIIEntity("RECORD_ID", self.value, start, end, 0.99, "minilm")]

    monkeypatch.setattr("privaite.pii.detector_minilm.MiniLMDetector", Model)
    return Model


@pytest.mark.parametrize("profile", ["fast", "standard"])
@pytest.mark.parametrize(
    "cue, value, learned",
    [("IMEI", CUED_IMEI, 1), ("ICCID", CUED_ICCID, 1), ("IMEI", IMEI, 0), ("ИНН", "1234567890", 1)],
)
async def test_later_mention_without_the_cue_is_masked(
    tmp_path, fake_model, profile, cue, value, learned
):
    (tmp_path / "key").write_bytes(b"k" * 32)
    fake_model.value = value
    engine = PIIEngine(
        PIIConfig.model_validate(
            {
                "preset": "minilm",
                "detectors": {"presidio": {"languages": ["en"], "nlp_engine": "blank"}},
                "adaptive": {
                    "enabled": True,
                    "pre_scan": False,
                    "foreground_profile": profile,
                    "database": str(tmp_path / "signatures.db"),
                    "key_file": str(tmp_path / "key"),
                },
            }
        )
    )
    await engine.initialize()
    try:
        first, _ = await engine.scrub_document(f"The {cue} is {value}.")
        assert value not in first
        await engine._learner.drain()
        assert engine._learner.learned == learned
        later, _ = await engine.scrub_document(f"Call the driver of {value} today.")
        assert value not in later
    finally:
        await engine.shutdown()


async def test_licence_plate_is_never_learned(tmp_path, fake_model):
    (tmp_path / "key").write_bytes(b"k" * 32)
    fake_model.value = "K1NG 77"
    engine = PIIEngine(
        PIIConfig.model_validate(
            {
                "preset": "minilm",
                "detectors": {"presidio": {"languages": ["en"], "nlp_engine": "blank"}},
                "adaptive": {
                    "enabled": True,
                    "pre_scan": False,
                    "database": str(tmp_path / "signatures.db"),
                    "key_file": str(tmp_path / "key"),
                },
            }
        )
    )
    await engine.initialize()
    try:
        masked, _ = await engine.scrub_document("The license plate is K1NG 77.")
        assert "K1NG 77" not in masked
        await engine._learner.drain()
        assert engine._learner.learned == 0
    finally:
        await engine.shutdown()


async def test_queue_producer_leaves_cue_only_values_uncovered(tmp_path):
    text = f"IMEI {CUED_IMEI}, IMEI {IMEI}"
    spans = [
        PIIEntity("IMEI", value, start, start + len(value), 1.0, "presidio")
        for value, start in ((CUED_IMEI, 5), (IMEI, text.rindex(IMEI)))
    ]
    path = tmp_path / "queue"
    consumer = DiskLearningQueue(path, b"k" * 32)
    producer = AdaptiveQueueProducer(
        DiskLearningQueue(path, b"k" * 32, producer_only=True), lambda: True, lambda: b"s"
    )
    try:
        await producer.submit_async(text, "en", spans)
        assert await producer.flush()
        assert consumer.get()[2] == ((spans[1].start, spans[1].end),)
    finally:
        await producer.close()
