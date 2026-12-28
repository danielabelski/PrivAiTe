"""Both integrations start on the two-path preset, with the learner they start."""

import importlib.util
from pathlib import Path

import pytest

from privaite.config.loader import load_config
from privaite.pii import learner_process
from privaite.pii.learning_queue import DiskLearningQueue
from privaite.pii.signatures import SignatureStore

ROOT = Path(__file__).resolve().parents[2] / "integrations"


def _module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _filter():
    return _module(ROOT / "openwebui" / "privaite_filter.py").Filter()


def _guardrail():
    module = _module(ROOT / "litellm" / "privaite_guardrail.py")
    return module.PrivaiteGuardrail(guardrail_name="privaite")


@pytest.mark.parametrize("build", [_filter, _guardrail])
async def test_the_default_is_adaptive_with_its_own_learner(build, monkeypatch, tmp_path):
    monkeypatch.setenv("PRIVAITE_STATE_DIR", str(tmp_path / "state"))
    events = []

    def start(self):
        policy = load_config(self._config_path).pii
        assert policy.preset == "adaptive"
        assert policy.detectors.minilm.label_mapping["ADDRESS"] == "LOCATION"
        self._key_file.write_bytes(b"k" * 32)
        SignatureStore(str(self._database), b"k" * 32).close()
        DiskLearningQueue(DiskLearningQueue.path_for(str(self._database)), b"k" * 32).close()
        events.append("start")

    monkeypatch.setattr(learner_process.LearnerProcess, "start", start)
    monkeypatch.setattr(learner_process.LearnerProcess, "stop", lambda self: events.append("stop"))
    host = build()
    languages = host._languages()
    assert languages == ["en", "ru", "fr", "de", "es", "pt"]
    engine = await host._engine_for(languages)
    assert await host._engine_for(languages) is engine
    assert events == ["start"]
    assert engine.config.adaptive.external_learner
    messages = [{"role": "user", "content": "Ship it to 742 Evergreen Terrace, Springfield."}]
    scrubbed, _ = await engine.process_request(messages, {})
    assert "Evergreen" not in scrubbed[0]["content"]
    await engine.shutdown()


async def test_blocking_with_the_default_names_the_way_out(monkeypatch, tmp_path):
    monkeypatch.setenv("PRIVAITE_STATE_DIR", str(tmp_path))
    host = _filter()
    host.valves.block_entities = "US_SSN"
    with pytest.raises(ValueError, match="preset: onnx"):
        await host._engine_for(host._languages())
