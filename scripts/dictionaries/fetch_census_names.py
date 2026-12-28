#!/usr/bin/env python3
"""Write the frequent US surnames and first names published by the Census Bureau.

    python scripts/dictionaries/fetch_census_names.py dictionaries/us_surnames.txt \
        dictionaries/us_given_names.txt

Surnames (2010 census): the 20,000 most frequent, plus the ones borne 200 times or
more that are mostly Hispanic, which also covers Mexico and Spain. First names are
the 1990 census lists. Works of the US government are in the public domain.
"""

import csv
import io
import sys
import zipfile
from urllib.request import Request, urlopen

BASE = "https://www2.census.gov/topics/genealogy/"
TOP = 20_000
MIN_HISPANIC_SHARE = 40
MIN_HISPANIC_COUNT = 200
# Rare census names that are far more often a place, an institution or an article.
EXCLUDED = frozenset(
    "La Los Las Alta Corte Court Kong Latina League Asia Street Place Bay Temple Peak".split()
)


def fetch(path):
    request = Request(BASE + path, headers={"User-Agent": "dictionary-build/1.0"})
    with urlopen(request, timeout=60) as response:
        return response.read()


def surnames(rows):
    for row in rows:
        if not row["rank"].isdigit():
            continue
        share = row["pcthispanic"]
        hispanic = share != "(S)" and float(share) > MIN_HISPANIC_SHARE
        if int(row["rank"]) <= TOP or (hispanic and int(row["count"]) >= MIN_HISPANIC_COUNT):
            yield row["name"].capitalize()


def write(path, names):
    names = sorted(set(names) - EXCLUDED)
    with open(path, "w", encoding="utf-8", newline="\n") as sink:
        sink.writelines(f"{name}\n" for name in names)
    print(f"{path}: {len(names)} names")


def main(surnames_out, given_out):
    with zipfile.ZipFile(io.BytesIO(fetch("2010surnames/names.zip"))) as archive:
        table = archive.read("Names_2010Census.csv").decode("utf-8")
    write(surnames_out, surnames(csv.DictReader(io.StringIO(table))))
    write(
        given_out,
        (
            line.split()[0].capitalize()
            for sex in ("female", "male")
            for line in fetch(f"1990surnames/dist.{sex}.first").decode("ascii").splitlines()
            if line.strip()
        ),
    )


if __name__ == "__main__":
    main(*sys.argv[1:3])
