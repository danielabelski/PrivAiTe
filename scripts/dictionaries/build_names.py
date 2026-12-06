"""Build names.tsv for the dictionary detector: first names and surnames.

Sources: Faker's person lists (MIT) for the EU/EEA, UK, Swiss, Russian,
Ukrainian, Belarusian and South Slavic locales, Serbian/Croatian/Bosnian names
transliterated to Serbian Cyrillic, and PasteGuard's given_names.txt (CC BY 4.0).
The detector reports a run of 2+ adjacent dictionary words, so single entries
here never mask a lone word.

    python scripts/dictionaries/build_names.py dictionaries/given_names.txt dictionaries/names.tsv
"""

import sys

from faker import Faker
from faker.config import AVAILABLE_LOCALES

COUNTRIES = {
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "GR",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
    "IS",
    "LI",
    "NO",
    "GB",
    "CH",
    "RU",
    "UA",
    "BY",
    "KZ",
    "RS",
    "BA",
    "ME",
    "MK",
    "US",
}
SOUTH_SLAVIC_LATIN = ("hr_HR", "bs_BA", "sl_SI")
FIELDS = (
    "first_names",
    "first_names_male",
    "first_names_female",
    "last_names",
    "last_names_male",
    "last_names_female",
    "middle_names",
    "middle_names_male",
    "middle_names_female",
)
DIGRAPHS = {
    "Lj": "Љ",
    "Nj": "Њ",
    "Dž": "Џ",
    "LJ": "Љ",
    "NJ": "Њ",
    "DŽ": "Џ",
    "lj": "љ",
    "nj": "њ",
    "dž": "џ",
}
LETTERS = dict(
    zip(
        "abcčćdđefghijklmnoprsštuvzžABCČĆDĐEFGHIJKLMNOPRSŠTUVZŽ",
        "абцчћдђефгхијклмнопрсштувзжАБЦЧЋДЂЕФГХИЈКЛМНОПРСШТУВЗЖ",
    )
)


def cyrillic(word):
    for latin, cyr in DIGRAPHS.items():
        word = word.replace(latin, cyr)
    return "".join(LETTERS.get(c, c) for c in word)


def names(locale):
    provider = Faker(locale)._factory_map[locale].provider("faker.providers.person")
    for field in FIELDS:
        values = getattr(provider, field, ())
        yield from (values.keys() if isinstance(values, dict) else values)


def valid(word):
    return (
        2 <= len(word) <= 40
        and word[0].isupper()
        and word.replace("-", "").replace("'", "").isalpha()
    )


def main(given_names, out):
    entries = set()
    for locale in AVAILABLE_LOCALES:
        if locale.split("_")[-1] not in COUNTRIES:
            continue
        try:
            words = {w.strip() for w in names(locale)}
        except Exception:
            continue
        entries |= {w for w in words if valid(w)}
        if locale in SOUTH_SLAVIC_LATIN:
            entries |= {cyrillic(w) for w in words if valid(w)}
    with open(given_names, encoding="utf-8") as source:
        entries |= {w.strip() for w in source if valid(w.strip())}
    with open(out, "w", encoding="utf-8", newline="\n") as sink:
        sink.writelines(f"PERSON\t{w}\n" for w in sorted(entries))
    print(f"{len(entries)} names")


if __name__ == "__main__":
    main(*sys.argv[1:3])
