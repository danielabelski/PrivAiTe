r"""Build names.tsv for the dictionary detector: first names and surnames.

Sources: Faker's person lists (MIT) for the EU/EEA, UK, Swiss, Russian,
Ukrainian, Belarusian and South Slavic locales, Serbian/Croatian/Bosnian names
transliterated to Serbian Cyrillic, PasteGuard's given_names.txt (CC BY 4.0), and
serbian_names.txt (Wikidata, CC0, see fetch_serbian_names.py) in every case form,
in Latin with and without diacritics and in Cyrillic.
The detector reports a run of 2+ adjacent dictionary words, so single entries
here never mask a lone word.

    python scripts/dictionaries/build_names.py dictionaries/given_names.txt \
        dictionaries/serbian_names.txt dictionaries/names.tsv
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


# Common English grammar, language and technical/code words present in Faker
# person lists across locales that produce false 2-word PERSON matches on code
# and technical documentation (e.g. "File List", "Read File", "An English").
EXCLUDED_WORDS = frozenset(
    w.casefold()
    for w in (
        "an",
        "each",
        "my",
        "per",
        "in",
        "on",
        "at",
        "to",
        "by",
        "or",
        "as",
        "is",
        "it",
        "no",
        "so",
        "up",
        "do",
        "go",
        "if",
        "of",
        "be",
        "he",
        "we",
        "me",
        "us",
        "the",
        "and",
        "for",
        "not",
        "all",
        "any",
        "new",
        "old",
        "one",
        "two",
        "english",
        "french",
        "german",
        "russian",
        "spanish",
        "italian",
        "dutch",
        "polish",
        "serbian",
        "file",
        "list",
        "key",
        "page",
        "link",
        "post",
        "read",
        "write",
        "branch",
        "merge",
        "commit",
        "push",
        "pull",
        "tag",
        "job",
        "task",
        "run",
        "log",
        "code",
        "fast",
        "main",
        "test",
        "user",
        "admin",
        "client",
        "server",
        "error",
        "string",
        "type",
        "data",
        "true",
        "false",
        "null",
        "none",
        "field",
        "handler",
        "comment",
        "put",
        "get",
        "head",
        "patch",
        "delete",
        "host",
        "port",
        "path",
        "base",
        "core",
        "view",
        "form",
        "node",
        "edge",
        "tree",
        "map",
        "set",
        "model",
        "config",
        "default",
        "token",
        "secret",
        "real",
        "small",
        "long",
        "short",
        "odd",
        "beta",
        "alpha",
        "delta",
        "cache",
        "queue",
        "store",
        "proxy",
        "router",
        "direct",
        "gateway",
        "docker",
        "podman",
        "linux",
        "windows",
        "python",
        "json",
        "yaml",
        "stock",
        "room",
        "valves",
    )
)


def cyrillic(word):
    for latin, cyr in DIGRAPHS.items():
        word = word.replace(latin, cyr)
    return "".join(LETTERS.get(c, c) for c in word)


def serbian_cases(word):
    stem = word[:-1]
    if word.endswith("ski"):
        forms = (word + "m", stem + "og", stem + "om")
    elif word.endswith("a"):
        forms = (stem + "e", stem + "i", stem + "u", stem + "om")
    elif word[-1] in "eo":
        forms = (stem + "a", stem + "u", stem + "om", stem + "em")
    elif word[-1] in "iu":
        forms = ()
    else:
        stems = [word, word[:-2] + "r"] if word.endswith(("dar", "tar")) else [word]
        forms = [s + end for s in stems for end in ("a", "u", "om", "em")]
    return {word, *forms}


def serbian_spellings(word):
    plain = word.translate(str.maketrans("čćšžČĆŠŽ", "ccszCCSZ"))
    return {
        word,
        cyrillic(word),
        plain.replace("đ", "dj").replace("Đ", "Dj"),
        plain.replace("đ", "d").replace("Đ", "D"),
    }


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
        and word.casefold() not in EXCLUDED_WORDS
    )


def main(given_names, serbian_names, out):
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
    with open(serbian_names, encoding="utf-8") as source:
        for word in source:
            for form in serbian_cases(word.strip()):
                entries |= {w for w in serbian_spellings(form) if valid(w)}
    with open(out, "w", encoding="utf-8", newline="\n") as sink:
        sink.writelines(f"PERSON\t{w}\n" for w in sorted(entries))
    print(f"{len(entries)} names")


if __name__ == "__main__":
    main(*sys.argv[1:4])
