#!/usr/bin/env python3
"""Build an external TSV from a Wikidata JSON dump and OSM country extracts.

Install pyosmium separately: python -m pip install osmium
Inputs are local; this program makes no network requests. Wikidata dumps use
one JSON entity per line and may be uncompressed, gzip or bzip2 compressed.
"""

from __future__ import annotations

import argparse
import bz2
import gzip
import json
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

LANGUAGES = ("ru", "en", "de", "fr", "es")
NAME_TYPES = {"Q202444", "Q101352"}  # given name, family name
PLACES = {"city", "town", "village", "hamlet", "suburb", "quarter", "neighbourhood"}


def valid_value(value: object) -> bool:
    return (
        isinstance(value, str)
        and bool(value)
        and value == value.strip()
        and not any(c in value for c in "\t\r\n\x00")
    )


def osm_values(tags):
    """Select geographic values, never arbitrary OSM names or contact fields."""
    keys = ["addr:street", "addr:city"]
    if tags.get("place") in PLACES or tags.get("highway"):
        keys.extend(["name", *(f"name:{lang}" for lang in LANGUAGES)])
    for key in keys:
        value = tags.get(key)
        if valid_value(value):
            yield value


def wikidata_values(path: Path):
    """Read the standard line-oriented Wikidata entity JSON dump, not people."""
    opener = bz2.open if path.suffix == ".bz2" else gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as stream:
        if stream.readline().strip() != "[":
            raise ValueError("invalid Wikidata dump")
        previous_comma = True
        ended = False
        for line in stream:
            line = line.strip()
            if not line:
                continue
            if line == "]":
                if previous_comma:
                    raise ValueError("invalid Wikidata dump")
                ended = True
                break
            if not previous_comma:
                raise ValueError("invalid Wikidata dump")
            previous_comma = line.endswith(",")
            try:
                item = json.loads(line[:-1] if previous_comma else line)
            except (ValueError, TypeError) as exc:
                raise ValueError("invalid Wikidata dump") from exc
            if not isinstance(item, dict):
                raise ValueError("invalid Wikidata dump")
            if item.get("type") != "item":
                continue
            claims = item.get("claims", {}).get("P31", [])
            types = set()
            for claim in claims:
                snak = claim.get("mainsnak", {})
                value = snak.get("datavalue", {}).get("value", {})
                if snak.get("snaktype") == "value" and isinstance(value, dict):
                    types.add(value.get("id"))
                    if value.get("entity-type") == "item" and isinstance(
                        value.get("numeric-id"), int
                    ):
                        types.add(f"Q{value['numeric-id']}")
            if "Q5" in types or not types.intersection(NAME_TYPES):
                continue
            labels = item.get("labels", {})
            aliases = item.get("aliases", {})
            for lang in LANGUAGES:
                entries = [labels.get(lang, {}), *aliases.get(lang, [])]
                for entry in entries:
                    value = entry.get("value")
                    if valid_value(value):
                        yield value
        if not ended or any(line.strip() for line in stream):
            raise ValueError("invalid Wikidata dump")


def read_osm(path: Path, add):
    try:
        import osmium
    except ImportError as exc:
        raise RuntimeError("install pyosmium separately: python -m pip install osmium") from exc

    class Handler(osmium.SimpleHandler):
        def visit(self, obj):
            for value in osm_values(obj.tags):
                add("LOCATION", value)

        node = visit
        way = visit
        relation = visit

    Handler().apply_file(str(path))


def build(output: Path, wikidata: Path, osm_paths: list[Path], check: bool = False) -> bool:
    """Return whether output differs; check never writes any file."""
    output = Path(output)
    sources = [Path(wikidata), *map(Path, osm_paths)]
    if any(output.resolve() == path.resolve() for path in sources):
        raise ValueError("output must differ from inputs")
    # SQLite's unnamed temporary database spills to disk; check mode stays in memory.
    with sqlite3.connect(":memory:" if check else "") as db:
        if check:
            db.execute("PRAGMA temp_store=MEMORY")
        db.execute(
            "CREATE TABLE entries (kind TEXT NOT NULL, value TEXT NOT NULL,"
            " PRIMARY KEY(kind, value)) WITHOUT ROWID"
        )

        def add(kind, value):
            db.execute("INSERT OR IGNORE INTO entries VALUES (?, ?)", (kind, value))

        for value in wikidata_values(sources[0]):
            add("PERSON", value)
        if not db.execute("SELECT 1 FROM entries WHERE kind='PERSON' LIMIT 1").fetchone():
            raise ValueError("no names found")
        for path in sources[1:]:
            # A country entirely duplicated by earlier extracts is still valid.
            found = [False]

            def add_location(kind, value):
                found[0] = True
                add(kind, value)

            read_osm(path, add_location)
            if not found[0]:
                raise ValueError("no locations found in an OSM input")
        rows = db.execute("SELECT kind, value FROM entries ORDER BY kind, value")

        def lines():
            for kind, value in rows:
                yield f"{kind}\t{value}\n".encode()

        if check:
            try:
                with output.open("rb") as current:
                    for line in lines():
                        if current.readline() != line:
                            return True
                    return bool(current.read(1))
            except FileNotFoundError:
                return True

        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=output.parent, prefix=".dictionary-", delete=False
            ) as temp:
                temp_path = Path(temp.name)
                for line in lines():
                    temp.write(line)
                temp.flush()
                os.fsync(temp.fileno())
            changed = True
            try:
                with output.open("rb") as current, temp_path.open("rb") as new:
                    while True:
                        old_chunk, new_chunk = current.read(1024 * 1024), new.read(1024 * 1024)
                        if old_chunk != new_chunk:
                            break
                        if not old_chunk:
                            changed = False
                            break
            except FileNotFoundError:
                pass
            if changed:
                os.replace(temp_path, output)
                temp_path = None
            return changed
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--wikidata",
        required=True,
        type=Path,
        help="local Wikidata JSON dump (.json, .json.gz or .json.bz2)",
    )
    parser.add_argument(
        "--osm",
        required=True,
        action="append",
        type=Path,
        help="local country .osm.pbf; repeat for each country",
    )
    parser.add_argument("--output", required=True, type=Path, help="external UTF-8 TSV path")
    parser.add_argument(
        "--check", action="store_true", help="compare without writing; exit 1 if changed"
    )
    args = parser.parse_args()
    try:
        changed = build(args.output, args.wikidata, args.osm, args.check)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, EOFError, sqlite3.Error):
        print(
            "dictionary preparation failed; inputs or output are inaccessible or invalid",
            file=sys.stderr,
        )
        return 2
    print("changed" if changed else "unchanged")
    return 1 if args.check and changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
