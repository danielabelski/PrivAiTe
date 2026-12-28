import pytest

from privaite.pii.recognizer_context import ContextualNameRecognizer


@pytest.mark.parametrize(
    "language, title, name, after",
    [
        ("en", "Mr", ("Zorvan", "Quillen"), " said"),
        ("en", "Dr.", ("A.", "B.", "Quillen"), ", MD"),
        ("en", "Ms", ("Zorva", "QUILLEN"), "."),
        ("en", "Mrs", ("Zorva", "van der", "Quillen"), " and"),
        ("es", "la Sra.", ("Zorva", "de la", "Quillen"), " y"),
        ("de", "Frau", ("Zorva", "Quillen"), " hat"),
        ("fr", "Mme", ("Zorva", "Quillen"), " est"),
        ("ru", "г-жа", ("Зорва", "Квиллен"), " пришла"),
    ],
)
def test_full_name_after_a_title(language, title, name, after):
    name = " ".join(name)
    text = f"{title} {name}{after}"
    found = ContextualNameRecognizer(language).analyze(text, ["PERSON"])
    assert [text[r.start : r.end] for r in found] == [name]


@pytest.mark.parametrize(
    "language, text",
    [
        ("en", "Mr " + "Quillen said"),
        ("en", "mr_foo Zorva " + "Quillen"),
        ("en", "ADr Zorva " + "Quillen"),
        ("en", "Mr zorva quillen"),
        ("en", "Sra. Zorva " + "Quillen"),
        ("en", "Dr.\nZorva " + "Quillen"),
    ],
)
def test_title_without_a_full_name_or_in_another_language(language, text):
    assert ContextualNameRecognizer(language).analyze(text, ["PERSON"]) == []
