"""A label left out of a configured label_mapping is no longer masked: say so at startup."""

from __future__ import annotations

import logging

import pytest

from privaite.config.schema import (
    BertNERDetectorConfig,
    GlinerDetectorConfig,
    MiniLMDetectorConfig,
    MLModelDetectorConfig,
    OnnxDetectorConfig,
    PIIConfig,
)
from privaite.pii.engine import PIIEngine

DETECTORS = {
    "minilm": MiniLMDetectorConfig,
    "onnx": OnnxDetectorConfig,
    "mlmodel": MLModelDetectorConfig,
    "bert_ner": BertNERDetectorConfig,
    "gliner": GlinerDetectorConfig,
}


def _warnings(caplog, preset=None, **detectors) -> list[str]:
    engine = PIIEngine(PIIConfig.model_validate({"preset": preset, "detectors": detectors}))
    with caplog.at_level(logging.WARNING, logger="privaite.pii.engine"):
        engine._warn_unmapped_labels()
    return [r.getMessage() for r in caplog.records if "label_mapping" in r.getMessage()]


@pytest.mark.parametrize("name", DETECTORS)
def test_defaults_are_silent(caplog, name):
    assert _warnings(caplog, **{name: {"enabled": True}}) == []
    full = DETECTORS[name]().label_mapping
    assert _warnings(caplog, **{name: {"enabled": True, "label_mapping": full}}) == []


@pytest.mark.parametrize("preset", ["light", "minilm", "onnx", "standard", "full", "max"])
def test_presets_are_silent(caplog, preset):
    assert _warnings(caplog, preset) == []


@pytest.mark.parametrize("name", DETECTORS)
def test_missing_label_is_named(caplog, name):
    mapping = dict(DETECTORS[name]().label_mapping)
    label = sorted(mapping)[0]
    del mapping[label]
    (message,) = _warnings(caplog, **{name: {"enabled": True, "label_mapping": mapping}})
    assert message.startswith(f"{name}.label_mapping") and label in message


def test_misspelled_label_is_named(caplog):
    mapping = dict(MiniLMDetectorConfig().label_mapping)
    mapping["ADRESS"] = mapping.pop("ADDRESS")
    (message,) = _warnings(caplog, minilm={"enabled": True, "label_mapping": mapping})
    assert "not masked: ADDRESS" in message and "unknown: ADRESS" in message


def test_disabled_detector_and_other_model_are_not_judged(caplog):
    mapping = {"PER": "PERSON"}
    other = {"enabled": True, "model_name": "someone/else", "label_mapping": mapping}
    assert _warnings(caplog, bert_ner=other) == []
    assert _warnings(caplog, bert_ner={"enabled": False, "label_mapping": mapping}) == []


async def test_startup_runs_the_check(monkeypatch):
    def stop(self):
        raise RuntimeError("checked")

    monkeypatch.setattr(PIIEngine, "_warn_unmapped_labels", stop)
    with pytest.raises(RuntimeError, match="checked"):
        await PIIEngine(PIIConfig()).initialize()
