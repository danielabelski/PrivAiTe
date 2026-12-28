import pytest

from privaite.config.schema import (
    DetectionCacheConfig,
    DetectorsConfig,
    DictionaryDetectorConfig,
    PIIConfig,
    PresidioDetectorConfig,
)
from privaite.pii.detector_dictionary import DictionaryDetector
from privaite.pii.engine import PIIEngine

# The original single-word, any-case semantics these tests were written for.
ANY_CASE = {"require_capital": False, "person_min_words": 1}


def config(path, *, cache=False):
    return PIIConfig(
        preset=None,
        detectors=DetectorsConfig(
            presidio=PresidioDetectorConfig(enabled=False),
            dictionary=DictionaryDetectorConfig(enabled=True, path=str(path), **ANY_CASE),
        ),
        detection_cache=DetectionCacheConfig(enabled=cache),
    )


async def test_unicode_offsets_boundaries_and_languages(tmp_path):
    path = tmp_path / "dictionary.tsv"
    path.write_text(
        "PERSON\tАнна\nPERSON\tАнна\nPERSON\tÉlodie\n"
        "PERSON\tМарии\nLOCATION\tNew York\nLOCATION\tMünchen\n"
        "LOCATION\tMadrid\nLOCATION\tParis\n",
        encoding="utf-8",
    )
    detector = DictionaryDetector(
        DictionaryDetectorConfig(enabled=True, path=str(path), **ANY_CASE)
    )
    await detector.initialize()
    text = (
        "😀 Анна, Élodie; Марии"
        " — New York, München, Madrid, Paris. Аннабель xАнна Анна-Мария Élodie\u0301"
    )
    for language in ("en", "fr", "de", "es", "ru"):
        found = await detector.detect(text, language)
        assert [(e.entity_type, e.text) for e in found] == [
            ("PERSON", "Анна"),
            ("PERSON", "Élodie"),
            ("PERSON", "Марии"),
            ("LOCATION", "New York"),
            ("LOCATION", "München"),
            ("LOCATION", "Madrid"),
            ("LOCATION", "Paris"),
        ]
        assert all(text[e.start : e.end] == e.text for e in found)


async def test_casefold_expansions_keep_original_offsets_and_whole_characters(tmp_path):
    path = tmp_path / "dictionary.tsv"
    path.write_text("PERSON\tStraße\nPERSON\tS\nLOCATION\tМОСКВА\n", encoding="utf-8")
    detector = DictionaryDetector(
        DictionaryDetectorConfig(enabled=True, path=str(path), **ANY_CASE)
    )
    await detector.initialize()
    text = "😀 STRASSE, straße, москва, ß"
    found = await detector.detect(text)
    assert [(e.entity_type, e.text) for e in found] == [
        ("PERSON", "STRASSE"),
        ("PERSON", "straße"),
        ("LOCATION", "москва"),
    ]
    assert all(text[e.start : e.end] == e.text for e in found)


async def test_same_value_can_have_both_types(tmp_path):
    path = tmp_path / "dictionary.tsv"
    path.write_text("PERSON\tParis\nLOCATION\tParis\n", encoding="utf-8")
    detector = DictionaryDetector(
        DictionaryDetectorConfig(enabled=True, path=str(path), **ANY_CASE)
    )
    await detector.initialize()
    assert {e.entity_type for e in await detector.detect("Paris")} == {"PERSON", "LOCATION"}


async def test_disabled_dictionary_does_not_read_path(tmp_path):
    settings = config(tmp_path / "missing.tsv")
    settings.detectors.dictionary.enabled = False
    engine = PIIEngine(settings)
    with pytest.raises(ValueError, match="no detector"):
        await engine.initialize()


@pytest.mark.parametrize(
    "data", [b"", b"PERSON\t\n", b"OTHER\tsecret\n", b"PERSON\tvalue\textra\n", b"\xff", b"\n"]
)
async def test_invalid_dictionary_fails_without_echoing_values(tmp_path, data):
    path = tmp_path / "dictionary.tsv"
    path.write_bytes(data)
    engine = PIIEngine(config(path))
    with pytest.raises(ValueError) as error:
        await engine.initialize()
    assert "secret" not in str(error.value)
    assert "value" not in str(error.value)


async def test_missing_dictionary_fails_without_path(tmp_path):
    engine = PIIEngine(config(tmp_path / "private-name.tsv"))
    with pytest.raises(ValueError) as error:
        await engine.initialize()
    assert "private-name" not in str(error.value)


async def test_engine_overlap_restore_and_cached_restart(tmp_path):
    path = tmp_path / "dictionary.tsv"
    path.write_text("PERSON\tАнна\nLOCATION\tNew York\nLOCATION\tYork\n", encoding="utf-8")
    engine = PIIEngine(config(path, cache=True))
    await engine.initialize()
    text = "Анна in New York"
    scrubbed, mapping = await engine.scrub_document(text)
    assert "Анна" not in scrubbed and "New York" not in scrubbed
    assert engine.restore_document(scrubbed, mapping) == text
    assert (await engine.scrub_document(text))[0] == scrubbed
    path.write_text("PERSON\tBob\n", encoding="utf-8")
    assert (await engine.scrub_document(text))[0] == scrubbed
    await engine.shutdown()
    restarted = PIIEngine(config(path, cache=True))
    await restarted.initialize()
    assert (await restarted.scrub_document(text))[0] == text
    assert (await restarted.scrub_document("Bob"))[0] != "Bob"

    await engine.initialize()
    assert (await engine.scrub_document(text))[0] == text
    assert (await engine.scrub_document("Bob"))[0] != "Bob"
    await engine.shutdown()


async def test_existing_secret_detector_is_not_suppressed(tmp_path):
    from privaite.pii.entity import PIIEntity

    path = tmp_path / "dictionary.tsv"
    path.write_text("PERSON\tAlice\n", encoding="utf-8")
    engine = PIIEngine(config(path))
    await engine.initialize()

    class SecretDetector:
        async def detect(self, text, language):
            start = text.index("abc123secret")
            return [PIIEntity("SECRET", "abc123secret", start, start + 12, 1.0, "secret")]

    engine.detectors.append(SecretDetector())
    result, _ = await engine.scrub_document("Alice abc123secret")
    assert "Alice" not in result and "abc123secret" not in result


async def test_defaults_report_capitalised_name_runs_only(tmp_path):
    entries = [
        ("PERSON", "Vera"),
        ("PERSON", "Mark"),
        ("PERSON", "Petrović"),
        ("PERSON", "Ivanova"),
        ("PERSON", "Jovan"),
        ("PERSON", "Anna Maria"),
        ("LOCATION", "Niš"),
    ]
    path = tmp_path / "dictionary.tsv"
    path.write_text("".join(f"{t}\t{v}\n" for t, v in entries), encoding="utf-8")
    detector = DictionaryDetector(DictionaryDetectorConfig(enabled=True, path=str(path)))
    await detector.initialize()
    text = (
        "Mark the task done, vera is faith. Vera Ivanova called, then "
        "Jovan Petrović; Anna Maria in Niš, not niš. Vera alone."
    )
    found = [(e.entity_type, e.text) for e in await detector.detect(text)]
    assert found == [
        ("PERSON", "Vera Ivanova"),
        ("PERSON", "Jovan Petrović"),
        ("PERSON", "Anna Maria"),
        ("LOCATION", "Niš"),
    ]


NAMES = (
    "PERSON\tVoss\nPERSON\tMejía\nPERSON\tNora\nGIVEN_NAME\tJosé\nGIVEN_NAME\tAda\nSURNAME\tQuill\n"
)


@pytest.mark.parametrize(
    "text, found",
    [
        ("Ask Ada Quill today", ["Ada Quill"]),
        ("Ask Ada B. Quill today", ["Ada B. Quill"]),
        ("Ask Ada B Quill today", ["Ada B Quill"]),
        ("Ask Ada B. C. Voss today", ["Ada B. C. Voss"]),
        ("José de la Mejía", ["José de la Mejía"]),
        ("Jose Mejia", ["Jose Mejia"]),
        ("JOSÉ MEJÍA", ["JOSÉ MEJÍA"]),
        ("José Mejía Quill", ["José Mejía Quill"]),
        ("Voss Ada Quill", ["Voss Ada Quill"]),
        ("Nora Voss Quill", ["Nora Voss"]),
        ("Nora Quill", []),
        ("Quill Quill", []),
        ("Quill Voss", []),
        ("Nora de Voss", []),
        ("Ada, Quill", []),
        ("Ada", []),
    ],
)
async def test_surnames_initials_and_particles_need_a_leading_given_name(tmp_path, text, found):
    path = tmp_path / "dictionary.tsv"
    path.write_text(NAMES, encoding="utf-8")
    detector = DictionaryDetector(DictionaryDetectorConfig(enabled=True, path=str(path)))
    await detector.initialize()
    result = await detector.detect(text)
    assert [e.text for e in result] == found
    assert all(e.entity_type == "PERSON" and text[e.start : e.end] == e.text for e in result)


@pytest.mark.parametrize(
    "words, found",
    [
        (("Ask", "Ada", "Zorvathi", "today"), "Ada Zorvathi"),
        (("Ada", "B.", "Zorvathi"), "Ada B. Zorvathi"),
        (("José", "de", "la", "Quintrevan"), "José de la Quintrevan"),
        (("Ada", "O'Zorvath"), "Ada O'Zorvath"),
        (("Ada", "Street"), None),
        (("Ada", "DevOps"), None),
        (("Ada", "ZORVATHI"), None),
        (("Ada", "zorvathi"), None),
        (("Ada", "Zorvathi_x"), None),
        (("Grace", "Zorvathi"), None),
        (("Claude", "Zorvathi"), None),
        (("Voss", "Zorvathi"), None),
    ],
)
async def test_unknown_surname_after_a_given_name(tmp_path, words, found):
    path = tmp_path / "dictionary.tsv"
    path.write_text(NAMES + "GIVEN_NAME\tGrace\nGIVEN_NAME\tClaude\n", encoding="utf-8")
    detector = DictionaryDetector(DictionaryDetectorConfig(enabled=True, path=str(path)))
    await detector.initialize()
    assert [e.text for e in await detector.detect(" ".join(words))] == ([found] if found else [])
