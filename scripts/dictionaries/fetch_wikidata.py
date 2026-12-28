#!/usr/bin/env python3
"""Download a bounded-language Wikidata name-entity sample for prepare.py.

    python scripts/dictionaries/fetch_wikidata.py --output /data/names.json
    python scripts/dictionaries/fetch_wikidata.py --output /data/names.json --check

WDQS finds direct P31 given-name/family-name entities in keyset pages; the
Wikidata API returns labels, aliases and claims in batches of at most 50.
No humans are requested by design except misclassified entities; prepare.py
rejects entities also explicitly classified as human. Requests can time out or
be throttled; any failed or incomplete page aborts without replacing output.
The public WDQS has a 60-second query limit and can lag or change mid-run:
this is a reproducible method, not a complete or point-in-time snapshot.
Wikidata structured data is CC0. Use a dated local dump for a fixed snapshot.
"""

from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SPARQL = "https://query.wikidata.org/sparql"
API = "https://www.wikidata.org/w/api.php"
ENTITY = "http://www.wikidata.org/entity/"


def request_json(url, params):
    request = Request(
        url + "?" + urlencode(params),
        headers={
            "Accept": "application/json",
            "User-Agent": "PrivAiTe-dictionary-preparation/1.0 (https://github.com/danielabelski/PrivAiTe)",
        },
    )
    with urlopen(request, timeout=90) as response:
        data = json.load(response)
    if not isinstance(data, dict) or "error" in data:
        raise ValueError("Wikidata API error")
    return data


def entities(page_size):
    cursor = ""
    count = 0
    while True:
        query = f'''SELECT DISTINCT ?item WHERE {{
  VALUES ?nameType {{ wd:Q202444 wd:Q101352 }}
  ?item wdt:P31 ?nameType .
  FILTER NOT EXISTS {{ ?item wdt:P31 wd:Q5 }}
  FILTER(STR(?item) > "{cursor}")
}} ORDER BY STR(?item) LIMIT {page_size}'''
        result = request_json(SPARQL, {"query": query, "format": "json"})
        bindings = result["results"]["bindings"]
        if not isinstance(bindings, list) or len(bindings) > page_size:
            raise ValueError("invalid WDQS page")
        if not bindings:
            if not count:
                raise ValueError("empty WDQS result")
            return
        ids = []
        for binding in bindings:
            item = binding["item"]
            uri = item["value"]
            if (
                item.get("type") != "uri"
                or not isinstance(uri, str)
                or not uri.startswith(ENTITY)
                or not re.fullmatch(r"Q[1-9][0-9]*", uri[len(ENTITY) :])
                or uri <= cursor
            ):
                raise ValueError("invalid or unordered WDQS page")
            cursor = uri
            ids.append(uri[len(ENTITY) :])
        data = request_json(
            API,
            {
                "action": "wbgetentities",
                "ids": "|".join(ids),
                "props": "labels|aliases|claims",
                "languages": "ru|en|de|fr|es",
                "format": "json",
            },
        )
        page = data["entities"]
        if not isinstance(page, dict) or set(page) != set(ids):
            raise ValueError("incomplete Wikidata entity response")
        for qid in ids:
            item = page[qid]
            if isinstance(item, dict):
                for field in ("labels", "aliases"):
                    if item.get(field) == []:
                        item[field] = {}
            if (
                not isinstance(item, dict)
                or item.get("id") != qid
                or item.get("type") != "item"
                or not isinstance(item.get("claims"), dict)
                or not isinstance(item.get("labels"), dict)
                or not isinstance(item.get("aliases"), dict)
            ):
                raise ValueError("invalid Wikidata entity response")
            count += 1
            yield item


def lines(page_size):
    yield b"[\n"
    previous = None
    for item in entities(page_size):
        encoded = json.dumps(
            item, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
        if previous is not None:
            yield previous + b",\n"
        previous = encoded
    yield previous + b"\n]\n"


def fetch(output: Path, check: bool = False, page_size: int = 50) -> bool:
    if not 1 <= page_size <= 50:
        raise ValueError("page size must be between 1 and 50")
    output = Path(output)
    if check:
        try:
            current = output.open("rb")
        except FileNotFoundError:
            current = None
        changed = current is None
        try:
            for line in lines(page_size):
                if current is not None and current.read(len(line)) != line:
                    changed = True
            if current is not None and current.read(1):
                changed = True
            return changed
        finally:
            if current is not None:
                current.close()
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=output.parent, prefix=".wikidata-", delete=False
        ) as temp:
            temp_path = Path(temp.name)
            for line in lines(page_size):
                temp.write(line)
            temp.flush()
            os.fsync(temp.fileno())
        changed = not output.exists() or not filecmp.cmp(output, temp_path, shallow=False)
        if changed:
            os.replace(temp_path, output)
            temp_path = None
        return changed
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--check", action="store_true", help="compare without writing; exit 1 if changed"
    )
    parser.add_argument(
        "--page-size", type=int, default=50, help="WDQS page size, 1-50 (default 50)"
    )
    args = parser.parse_args()
    try:
        changed = fetch(args.output, check=args.check, page_size=args.page_size)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError):
        print(
            "Wikidata download failed: request, response, or output invalid;"
            " existing file preserved",
            file=sys.stderr,
        )
        return 2
    print("changed" if changed else "unchanged")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
