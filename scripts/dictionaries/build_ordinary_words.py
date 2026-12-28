#!/usr/bin/env python3
"""Write the English and Spanish words that are written in lower case more often than not.

    python scripts/dictionaries/build_ordinary_words.py privaite/data/ordinary_words.txt

The dictionary detector takes an unknown capitalised word after a given name for a
surname, unless it is one of these ("Grace Period", "Elizabeth Street"). Source: the
word probabilities of spacy-lookups-data (MIT).
"""

import json
import sys
from urllib.request import urlopen

SOURCE = (
    "https://raw.githubusercontent.com/explosion/spacy-lookups-data/"
    "180c5da7bead0535aee0b493910f8520bac7d966/spacy_lookups_data/data/{}_lexeme_prob.json"
)
MIN_LOG_PROBABILITY = -14
MARGIN = 0.7
# Given names that are far more often a product or a place ("Claude Code", "Hong Kong").
PRODUCTS_AND_PLACES = "alexa asia china claude devin hong san terra".split()


def ordinary(probabilities):
    for word, value in probabilities.items():
        if len(word) > 1 and word.isalpha() and word.islower() and value >= MIN_LOG_PROBABILITY:
            if value >= probabilities.get(word.capitalize(), -99) - MARGIN:
                yield word


def main(out):
    words = set(PRODUCTS_AND_PLACES)
    for language in ("en", "es"):
        with urlopen(SOURCE.format(language), timeout=120) as response:
            words.update(ordinary(json.load(response)))
    with open(out, "w", encoding="utf-8", newline="\n") as sink:
        sink.writelines(f"{word}\n" for word in sorted(words))
    print(f"{len(words)} words")


if __name__ == "__main__":
    main(sys.argv[1])
