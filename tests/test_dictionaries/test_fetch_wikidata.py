import pytest

from scripts.dictionaries import fetch_wikidata
from scripts.dictionaries.prepare import wikidata_values


def name(qid, value):
    return {
        "id": qid,
        "type": "item",
        "labels": {"en": {"language": "en", "value": value}},
        "aliases": {},
        "claims": {
            "P31": [{"mainsnak": {"snaktype": "value", "datavalue": {"value": {"id": "Q202444"}}}}]
        },
    }


def test_paginated_fetch_is_consumable_and_check_never_writes(tmp_path, monkeypatch):
    entities = {"Q1": name("Q1", "Anna"), "Q2": name("Q2", "Émile")}

    def request(url, params):
        if "sparql" in url:
            query = params["query"]
            ids = (
                ["Q1"]
                if '""' in query
                else ["Q2"]
                if '"http://www.wikidata.org/entity/Q1"' in query
                else []
            )
            return {
                "results": {
                    "bindings": [
                        {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/" + q}}
                        for q in ids
                    ]
                }
            }
        return {"entities": {q: entities[q] for q in params["ids"].split("|")}}

    monkeypatch.setattr(fetch_wikidata, "request_json", request)
    output = tmp_path / "names.json"
    assert fetch_wikidata.fetch(output, check=True, page_size=1)
    assert not output.exists()
    assert fetch_wikidata.fetch(output, page_size=1)
    assert set(wikidata_values(output)) == {"Anna", "Émile"}
    assert not fetch_wikidata.fetch(output, check=True, page_size=1)
    assert not fetch_wikidata.fetch(output, page_size=1)


def test_incomplete_entity_response_does_not_replace_existing_file(tmp_path, monkeypatch):
    def request(url, params):
        if "sparql" in url:
            return {
                "results": {
                    "bindings": [
                        {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q1"}}
                    ]
                }
            }
        return {"entities": {}}

    monkeypatch.setattr(fetch_wikidata, "request_json", request)
    output = tmp_path / "names.json"
    output.write_text("safe", encoding="utf-8")
    with pytest.raises(ValueError):
        fetch_wikidata.fetch(output, page_size=1)
    assert output.read_text(encoding="utf-8") == "safe"


def test_out_of_order_page_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(
        fetch_wikidata,
        "request_json",
        lambda url, params: {
            "results": {
                "bindings": [
                    {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q2"}},
                    {"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q1"}},
                ]
            }
        },
    )
    with pytest.raises(ValueError):
        fetch_wikidata.fetch(tmp_path / "names.json", page_size=2)


def test_api_empty_language_maps_are_accepted(tmp_path, monkeypatch):
    item = name("Q1", "Anna")
    item["aliases"] = []

    def request(url, params):
        if "sparql" in url:
            bindings = (
                []
                if '"http://www.wikidata.org/entity/Q1"' in params["query"]
                else [{"item": {"type": "uri", "value": "http://www.wikidata.org/entity/Q1"}}]
            )
            return {"results": {"bindings": bindings}}
        return {"entities": {"Q1": item}}

    monkeypatch.setattr(fetch_wikidata, "request_json", request)
    output = tmp_path / "names.json"
    fetch_wikidata.fetch(output)
    assert list(wikidata_values(output)) == ["Anna"]
