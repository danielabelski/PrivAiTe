import pytest

from privaite.config.schema import PIIConfig, PresidioDetectorConfig
from privaite.pii.detector_fast_rules import FastRulesDetector


def test_default_languages():
    assert PIIConfig().detectors.presidio.languages == ["en", "ru", "fr", "de", "es", "pt"]


def test_russian_names_auto_on_for_ru():
    assert PresidioDetectorConfig().russian_names is True
    assert PresidioDetectorConfig(languages=["en"]).russian_names is False
    assert PresidioDetectorConfig(languages=["ru"], russian_names=False).russian_names is False


async def test_fast_foreground_six_languages_no_spacy_models():
    d = FastRulesDetector(
        PresidioDetectorConfig(languages=["en", "ru", "fr", "de", "es", "pt"], nlp_engine="blank")
    )
    await d.initialize()
    try:
        ents = await d.detect("Меня зовут Иван Петров")
        assert any(e.entity_type == "PERSON" for e in ents)
    finally:
        await d.shutdown()


async def test_missing_spacy_model_fails_fast_without_network(monkeypatch):
    import spacy.util

    from privaite.pii.detector_presidio import PresidioDetector

    monkeypatch.setattr(spacy.util, "is_package", lambda name: False)
    d = PresidioDetector(PresidioDetectorConfig(languages=["de"], nlp_engine="spacy"))
    with pytest.raises(ValueError, match="not installed"):
        await d.initialize()
