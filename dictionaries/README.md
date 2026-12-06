# Name dictionaries

Ready-made input for the dictionary detector (`pii.detectors.dictionary`, see
[configuration](../docs/configuration.md#dictionary-detector)). No real person
is listed on purpose: these are common first names and surnames, not people.

| File | Rows | Content | Source | License |
|---|---|---|---|---|
| `names.tsv` | 34,304 | `PERSON<tab>value`: first names and surnames of the EU/EEA, UK, Switzerland, Russia, Ukraine, Belarus, Kazakhstan, Serbia, Bosnia, Montenegro, North Macedonia and the US, Serbian names also in Cyrillic, plus `given_names.txt` | [Faker](https://github.com/joke2k/faker) person providers, `given_names.txt` | MIT (Faker), CC BY 4.0 (`given_names.txt`) |
| `given_names.txt` | 4,781 | one European given name per line, attested in 3 or more countries | European given name lists | CC BY 4.0 |

Rebuild `names.tsv` with `python scripts/dictionaries/build_names.py
dictionaries/given_names.txt dictionaries/names.tsv` (needs Faker, a
dependency of PrivAiTe).

The detector reports a name only as a run of two or more capitalised
dictionary words, so a common word that is also a name ("Mark", "Grant") is
not masked alone. Keep names of real people you must always hide out of these
files: put them in a separate private list with `person_min_words: 1`.
