from pathlib import Path

import pytest

from privaite.config.loader import load_config
from privaite.config.schema import PIIConfig
from privaite.pii.entity import PIIEntity
from privaite.pii.signatures import is_learnable_signature, join_split_spans

ROOT = Path(__file__).parents[2]


def test_preset_turns_on_the_whole_scheme(monkeypatch, tmp_path):
    monkeypatch.setenv("PRIVAITE_STATE_DIR", str(tmp_path))
    config = PIIConfig(preset="adaptive")
    adaptive = config.adaptive
    assert adaptive.enabled and adaptive.external_learner and adaptive.learning
    assert adaptive.start_learner and adaptive.database_read_only
    assert adaptive.foreground_profile == "fast"
    assert Path(adaptive.database).parent == tmp_path
    assert Path(adaptive.key_file).parent == tmp_path
    assert config.detectors.minilm.enabled and config.detectors.minilm.backend == "onnx_int8"
    assert config.detectors.dictionary.enabled
    assert config.detection_cache.enabled
    assert config.on_error == "block"


def test_an_explicit_value_wins_over_the_preset(tmp_path):
    config = PIIConfig.model_validate(
        {
            "preset": "adaptive",
            "adaptive": {"start_learner": False, "database": str(tmp_path / "own.db")},
        }
    )
    assert config.adaptive.start_learner is False
    assert config.adaptive.database == str(tmp_path / "own.db")


def test_the_in_process_default_starts_no_learner():
    config = PIIConfig()
    assert config.preset == "onnx"
    assert not config.adaptive.enabled and not config.adaptive.start_learner


def test_start_learner_needs_an_external_learner():
    with pytest.raises(ValueError, match="start_learner"):
        PIIConfig.model_validate({"adaptive": {"start_learner": True}})


@pytest.mark.parametrize("name", ["privaite.openai.yaml", "privaite.example.yaml"])
def test_shipped_configs_use_the_adaptive_scheme(name, monkeypatch, tmp_path):
    monkeypatch.setenv("PRIVAITE_STATE_DIR", str(tmp_path))
    for key in ("PRIVAITE_API_KEYS", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "MISTRAL_API_KEY"):
        monkeypatch.setenv(key, "test")
    pii = load_config(str(ROOT / "config" / name)).pii
    assert pii.preset == "adaptive"
    assert pii.adaptive.start_learner and pii.detection_cache.enabled
    assert pii.detectors.presidio.languages == ["en", "ru", "fr", "de", "es", "pt"]


def _load(tmp_path, monkeypatch, text):
    monkeypatch.setenv("PRIVAITE_STATE_DIR", str(tmp_path / "state"))
    path = tmp_path / "c.yaml"
    path.write_text(text, encoding="utf-8")
    return load_config(str(path))


@pytest.mark.parametrize("text", ["", "gateway:\n  enabled: true\n", "pii:\n  enabled: true\n"])
def test_a_server_config_without_a_preset_runs_the_two_paths(tmp_path, monkeypatch, text):
    config = _load(tmp_path, monkeypatch, text)
    assert config.pii.preset == "adaptive"
    assert config.pii.adaptive.start_learner
    assert config.gateway.scrub_system is True


def test_the_agent_prompt_option_can_be_set_either_way(tmp_path, monkeypatch):
    off = _load(tmp_path, monkeypatch, "gateway:\n  scrub_system: false\n")
    assert off.gateway.scrub_system is False
    other = _load(tmp_path, monkeypatch, "pii:\n  preset: onnx\n")
    assert other.gateway.scrub_system is False


@pytest.mark.parametrize(
    "pii", ["  block_entities: [US_SSN]\n", "  detectors:\n    onnx:\n      enabled: true\n"]
)
def test_what_the_default_cannot_do_is_refused_with_the_way_out(tmp_path, monkeypatch, pii):
    with pytest.raises(ValueError, match="preset: onnx"):
        _load(tmp_path, monkeypatch, "pii:\n" + pii)


def _entity(text, value, entity_type="PERSON"):
    start = text.index(value)
    return PIIEntity(
        entity_type=entity_type,
        text=value,
        start=start,
        end=start + len(value),
        score=0.9,
        source="minilm",
    )


def test_a_name_reported_as_two_spans_becomes_learnable():
    text = "Ask Zorvath Quillbrook about it"
    given, surname = _entity(text, "Zorvath"), _entity(text, "Quillbrook")
    assert not is_learnable_signature(text, given)
    [joined] = join_split_spans(text, [surname, given])
    assert joined.text == text[joined.start : joined.end] == "Zorvath Quillbrook"
    assert is_learnable_signature(text, joined)


def test_names_apart_and_other_types_are_not_joined():
    text = "Zorvath, Quillbrook token"
    parts = [_entity(text, "Zorvath"), _entity(text, "Quillbrook")]
    assert join_split_spans(text, parts) == parts
    full = "Zorvath Quillbrook Tamsin Oakhollow"
    people = [_entity(full, "Zorvath Quillbrook"), _entity(full, "Tamsin Oakhollow")]
    assert join_split_spans(full, people) == people
    mixed = [_entity(text, "Quillbrook"), _entity(text, "token", "SECRET")]
    assert join_split_spans(text, mixed) == mixed
