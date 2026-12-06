import bz2
import json

import pytest

from scripts.dictionaries.prepare import build, osm_values, wikidata_values


def entity(qids, labels, aliases=None):
    return {
        "type": "item",
        "claims": {
            "P31": [
                {"mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": qid}}}}
                for qid in qids
            ]
        },
        "labels": {lang: {"language": lang, "value": value} for lang, value in labels.items()},
        "aliases": aliases or {},
    }


def dump(path, entities):
    with bz2.open(path, "wt", encoding="utf-8") as stream:
        stream.write(
            "[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in entities) + "\n]\n"
        )


def test_wikidata_filters_humans_and_languages(tmp_path):
    path = tmp_path / "wikidata.json.bz2"
    dump(
        path,
        [
            entity(
                ["Q202444"],
                {"ru": "Анна", "en": "Anna", "it": "Anna-it"},
                {"fr": [{"language": "fr", "value": "Anne"}]},
            ),
            entity(["Q101352"], {"es": "García"}),
            entity(["Q5", "Q202444"], {"en": "Private Person"}),
        ],
    )
    assert set(wikidata_values(path)) == {"Анна", "Anna", "Anne", "García"}


def test_osm_extracts_only_geographic_tags():
    assert set(
        osm_values(
            {
                "place": "city",
                "name": "Москва",
                "name:en": "Moscow",
                "addr:street": "Тверская",
                "addr:city": "Москва",
            }
        )
    ) == {"Москва", "Moscow", "Тверская"}
    assert set(osm_values({"highway": "residential", "name": "Rue de l'Église"})) == {
        "Rue de l'Église"
    }
    assert set(osm_values({"name": "A Person", "contact:name": "Someone"})) == set()
    assert set(osm_values({"place": "city", "name": "bad\tvalue"})) == set()


def test_atomic_check_dedup_and_error_preserve_output(tmp_path):
    path = tmp_path / "names.json.bz2"
    dump(path, [entity(["Q202444"], {"en": "Anna", "de": "Anna"})])
    output = tmp_path / "dictionary.tsv"
    output.write_text("old\n", encoding="utf-8")
    assert build(output, path, [], check=True) is True
    assert output.read_text(encoding="utf-8") == "old\n"
    assert build(output, path, []) is True
    assert output.read_text(encoding="utf-8") == "PERSON\tAnna\n"
    assert build(output, path, [], check=True) is False
    assert build(output, path, []) is False
    path.write_bytes(bz2.compress(b'[\n{"broken":\n'))
    with pytest.raises(ValueError):
        build(output, path, [])
    assert output.read_text(encoding="utf-8") == "PERSON\tAnna\n"


def test_missing_or_truncated_input_fails_without_replacement(tmp_path):
    output = tmp_path / "dictionary.tsv"
    output.write_text("safe\n", encoding="utf-8")
    path = tmp_path / "bad.json"
    path.write_text(
        "[\n" + json.dumps(entity(["Q101352"], {"fr": "Durand"})) + "\n", encoding="utf-8"
    )
    with pytest.raises(ValueError):
        build(output, path, [])
    assert output.read_text(encoding="utf-8") == "safe\n"
    with pytest.raises(OSError):
        build(output, tmp_path / "missing.json", [])
    assert output.read_text(encoding="utf-8") == "safe\n"


def test_real_osm_handler_reads_nodes_ways_and_relations(tmp_path):
    pytest.importorskip("osmium")
    path = tmp_path / "map.osm"
    path.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6">
  <node id="1" lat="1" lon="1"><tag k="place" v="city"/><tag k="name" v="Berlin"/></node>
  <way id="2"><nd ref="1"/><tag k="highway" v="residential"/><tag k="name" v="Straße"/></way>
  <relation id="3"><tag k="place" v="town"/><tag k="name" v="Madrid"/></relation>
</osm>""",
        encoding="utf-8",
    )
    names = tmp_path / "names.json.bz2"
    dump(names, [entity(["Q202444"], {"en": "Anna"})])
    output = tmp_path / "dictionary.tsv"
    assert build(output, names, [path]) is True
    assert output.read_text(encoding="utf-8") == (
        "LOCATION\tBerlin\nLOCATION\tMadrid\nLOCATION\tStraße\nPERSON\tAnna\n"
    )


def test_invalid_osm_preserves_existing_output(tmp_path):
    pytest.importorskip("osmium")
    names = tmp_path / "names.json.bz2"
    dump(names, [entity(["Q202444"], {"en": "Anna"})])
    path = tmp_path / "empty.osm"
    path.write_text('<osm version="0.6"></osm>', encoding="utf-8")
    output = tmp_path / "dictionary.tsv"
    output.write_text("safe\n", encoding="utf-8")
    with pytest.raises(ValueError):
        build(output, names, [path])
    assert output.read_text(encoding="utf-8") == "safe\n"


def test_wikidata_numeric_id_claims_are_accepted(tmp_path):
    item = entity(["Q202444"], {"en": "Anna"})
    item["claims"]["P31"][0]["mainsnak"]["datavalue"]["value"] = {
        "entity-type": "item",
        "numeric-id": 202444,
    }
    path = tmp_path / "names.json.bz2"
    dump(path, [item])
    assert list(wikidata_values(path)) == ["Anna"]
