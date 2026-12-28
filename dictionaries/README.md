# Name dictionaries

Ready-made input for the dictionary detector (`pii.detectors.dictionary`, see
[configuration](../docs/configuration.md#dictionary-detector)). No real person
is listed on purpose: these are common first names and surnames, not people.

| File | Rows | Content | Source | License |
|---|---|---|---|---|
| [`names.tsv`](../privaite/data/names.tsv) | 90,166 | `PERSON`, `GIVEN_NAME` or `SURNAME`, a tab and the value: first names and surnames of the EU/EEA, UK, Switzerland, Russia, Ukraine, Belarus, Kazakhstan, Serbia, Bosnia, Montenegro, North Macedonia and the US, Serbian names also in Cyrillic, plus `given_names.txt` and every case form of `serbian_names.txt`, and the two US Census lists | [Faker](https://github.com/joke2k/faker) person providers, `given_names.txt` | MIT (Faker), CC BY 4.0 (`given_names.txt`), CC0 (`serbian_names.txt`), public domain (US Census) |
| `given_names.txt` | 4,781 | one European given name per line, attested in 3 or more countries | European given name lists | CC BY 4.0 |
| `serbian_names.txt` | 2,812 | one Serbian first name or surname per line: a name entity, or a word shared by two or more people | [Wikidata](https://www.wikidata.org), by `scripts/dictionaries/fetch_serbian_names.py` | CC0 |
| `us_surnames.txt` | 24,857 | the 20,000 most frequent US surnames, and the mostly Hispanic ones borne 200 times or more, without accents | [2010 census](https://www.census.gov/topics/population/genealogy/data/2010_surnames.html), by `scripts/dictionaries/fetch_census_names.py` | public domain |
| `us_given_names.txt` | 5,159 | frequent US first names | 1990 census, by the same script | public domain |
| [`ordinary_words.txt`](../privaite/data/ordinary_words.txt) | 47,263 | English and Spanish words written in lower case more often than not: an unknown word after a given name is a surname unless it is listed here | [spacy-lookups-data](https://github.com/explosion/spacy-lookups-data), by `scripts/dictionaries/build_ordinary_words.py` | MIT |

Rebuild `names.tsv` with `python scripts/dictionaries/build_names.py
dictionaries/given_names.txt dictionaries/serbian_names.txt
dictionaries/us_given_names.txt dictionaries/us_surnames.txt privaite/data/names.tsv` (needs Faker, a
dependency of PrivAiTe).

The detector reports a name only as a run of two or more capitalised
dictionary words, so a common word that is also a name ("Mark", "Grant") is
not masked alone. A `SURNAME` counts only in a run that a `GIVEN_NAME` opens: many
census surnames are ordinary words ("Bay", "Temple"). Keep names of real people you must always hide out of these
files: put them in a separate private list with `person_min_words: 1`.
