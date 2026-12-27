#!/usr/bin/env python3
"""Write the Serbian first names and surnames listed in Wikidata, one per line.

    python scripts/dictionaries/fetch_serbian_names.py dictionaries/serbian_names.txt

Words come from two places: name entities in Serbian, Croatian or Bosnian, and
the labels of citizens of Serbia, Yugoslavia, Montenegro and Bosnia. A label is
split into words and only a word shared by two or more people is kept, so the
file holds names, not people. Wikidata structured data is CC0.
"""

import csv
import io
import re
import sys
from collections import Counter
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CITIZENS = """SELECT ?label WHERE {
  VALUES ?country { wd:Q403 wd:Q36704 wd:Q236 wd:Q225 }
  ?person wdt:P27 ?country ; wdt:P31 wd:Q5 ; rdfs:label ?label .
  FILTER(LANG(?label) = "sr")
}"""
NAMES = """SELECT ?label WHERE {
  VALUES ?type { wd:Q101352 wd:Q202444 wd:Q12308941 wd:Q11879590 }
  VALUES ?language { wd:Q9299 wd:Q9301 wd:Q6654 }
  ?name wdt:P31 ?type ; wdt:P407 ?language ; rdfs:label ?label .
  FILTER(LANG(?label) IN ("sr", "sr-el", "hr", "bs"))
}"""
LATIN = dict(zip("абвгдђежзијклмнопрстћуфхцчш", "abvgdđežzijklmnoprstćufhcčš"))
LATIN |= {"љ": "lj", "њ": "nj", "џ": "dž"}
WORD = re.compile(r"[A-ZČĆĐŠŽ][a-zčćđšž]{2,}")


def latin(word):
    return "".join(LATIN.get(c, c) for c in word.lower()).capitalize()


def labels(query):
    request = Request(
        "https://query.wikidata.org/sparql?" + urlencode({"query": query}),
        headers={"Accept": "text/csv", "User-Agent": "dictionary-build/1.0"},
    )
    with urlopen(request, timeout=75) as response:
        rows = list(csv.DictReader(io.TextIOWrapper(response, encoding="utf-8")))
    if not rows:
        raise ValueError("empty Wikidata result")
    return [row["label"] for row in rows]


def words(citizens, names):
    counts = Counter(
        word
        for label in set(citizens)
        for word in {latin(w) for w in re.split(r"[\s-]+", label.split("(")[0]) if w.istitle()}
    )
    found = {word for word, count in counts.items() if count > 1}
    found |= {latin(label) for label in names}
    return sorted(word for word in found if WORD.fullmatch(word))


if __name__ == "__main__":
    result = words(labels(CITIZENS), labels(NAMES))
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as sink:
        sink.writelines(f"{word}\n" for word in result)
    print(f"{len(result)} names")
