"""Russian names from morphology: every case form, never ordinary words or places."""

from __future__ import annotations

import pytest

from privaite.pii.recognizer_ru_names import RussianNameRecognizer


def names(text: str) -> list[str]:
    return [text[r.start : r.end] for r in RussianNameRecognizer().analyze(text, ["PERSON"])]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Передай документы Ивановой Марии Петровне.", ["Ивановой Марии Петровне"]),
        ("Договор подписал Петров.", ["Петров"]),
        ("Позвоните Ольге завтра.", ["Ольге"]),
        ("Встреча с Сергеем Кузнецовым в 10:00.", ["Сергеем Кузнецовым"]),
        ("Вера Сидорова согласовала.", ["Вера Сидорова"]),
        ("Анна-Мария Смирнова пришла.", ["Анна-Мария Смирнова"]),
        ("Ответ: И. Петров", ["Петров"]),
    ],
)
def test_names_in_any_case_form_are_found(text, expected):
    assert names(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Вера в успех помогает.",
        "Роман издан в Москве.",
        "Офис в Казани закрыт.",
        "Звонить после обеда.",
        "Docker и Kubernetes работают.",
        "Зовем се Јовановић.",
        "Отчёт готов, Сервер перезапущен.",
    ],
)
def test_ordinary_words_places_and_other_scripts_are_left_alone(text):
    assert names(text) == []


def test_names_in_capitals_are_found_and_headings_are_not():
    name = " ".join(("Анна", "Петрова"))
    assert names(f"Получатель: {name.upper()}, счёт") == [name.upper()]
    for text in ("ИТОГО СУММА ДОГОВОР", "РОМАН О ВОЙНЕ", "НДС ИНН ТЭО ГОСТ США"):
        assert names(text) == []


def test_a_serbian_given_name_shared_with_russian_is_masked_too():
    assert names("Зовем се Марко Јовановић.") == ["Марко"]


def test_off_by_default_and_on_with_the_flag():
    from privaite.pii.detector_presidio import build_recognizers

    assert "RussianNameRecognizer" not in {r.name for r in build_recognizers("en")}
    on = build_recognizers("en", russian_names=True)
    assert "RussianNameRecognizer" in {r.name for r in on}
