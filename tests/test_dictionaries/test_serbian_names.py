import pytest

from scripts.dictionaries.build_names import serbian_cases, serbian_spellings
from scripts.dictionaries.fetch_serbian_names import words


@pytest.mark.parametrize(
    "name, forms",
    [
        ("Jelena", {"Jelene", "Jeleni", "Jelenu", "Jelenom"}),
        ("Marko", {"Marka", "Marku", "Markom"}),
        ("Petrović", {"Petrovića", "Petroviću", "Petrovićem"}),
        ("Petar", {"Petra", "Petru", "Petrom"}),
        ("Aleksandar", {"Aleksandra", "Aleksandru", "Aleksandrom"}),
        ("Zorski", {"Zorskog", "Zorskom", "Zorskim"}),
    ],
)
def test_case_forms(name, forms):
    assert forms | {name} <= serbian_cases(name)


def test_spellings():
    assert serbian_spellings("Đorđević") == {"Đorđević", "Ђорђевић", "Djordjevic", "Dordevic"}


def test_only_words_shared_by_two_people_are_kept():
    people = ["Петар Јовић", "Петар Ретковић (сликар)", "Ана Јовић", "Краљ и Петар"]
    assert words(people, ["Љиљана"]) == ["Jović", "Ljiljana", "Petar"]
