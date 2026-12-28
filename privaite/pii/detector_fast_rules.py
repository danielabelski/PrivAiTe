"""Opt-in Adaptive foreground: direct structured rules, no NLP artifacts."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Iterator, Sequence
from typing import Any

import phonenumbers
from presidio_analyzer.predefined_recognizers import (
    CreditCardRecognizer,
    EmailRecognizer,
    IbanRecognizer,
    IpRecognizer,
)

from privaite.config.schema import PresidioDetectorConfig
from privaite.pii.boundaries import refine_boundary
from privaite.pii.cache import DetectionCache
from privaite.pii.detector_base import PIIDetector
from privaite.pii.detector_presidio import (
    _use_bundled_suffix_list,
    build_recognizers,
    is_fraction,
    not_cards,
)
from privaite.pii.entity import PIIEntity
from privaite.pii.recognizer_fast_network import install_fast_network_gates
from privaite.pii.recognizer_vocab import LanguagePatterns

_LOCAL_PHONE = re.compile(r"\d(?<![\w+]\d)(?:[ .()-]{0,3}\d){8,9}(?![\w-])")
_US_GROUPING = re.compile(r"(?:\(\d{3}\) ?|(?<![.,/-])\d{3}-)\d{3}-\d{4}")
# Without that grouping a local number needs a word for a phone just before it.
_CUE_WINDOW = 40
_PHONE_CUES = LanguagePatterns(
    {
        "en": [
            r"\b(?:(?:tele|cell)?phone|mobile|cell|tel|whatsapp)[^\d\n]{0,20}$",
            r"\b(?:call|text) (?:me|us|him|her|them)\b[^\d\n]{0,20}$",
        ],
        "es": [
            r"\b(?:tel(?:[eé]fono)?|m[oó]vil|cel(?:ular)?|whatsapp)[^\d\n]{0,20}$",
            r"\bll[aá]m(?:a|e|ar)(?:me|nos|le|lo|la|les)?\b[^\d\n]{0,20}$",
        ],
    },
    flags=re.IGNORECASE,
)
_PHONE_REGIONS = {"en": ("US",), "es": ("MX", "ES", "US")}
_RUSSIAN_PHONE = re.compile(r"8(?<![\w+.,/-]8)[ (-]{0,3}[3489]\d\d(?:[ )-]{0,3}\d){7}(?![\w-])")
_INTERNATIONAL_PHONE = re.compile(r"(?<![\w+])\+[1-9](?:[ .()-]{0,3}[0-9]){7,14}(?![0-9])")
_LANGUAGES = frozenset({"en", "fr", "de", "es", "it", "pt", "nl", "ru"})


def _is_phone(value: str, region: str) -> bool:
    try:
        return phonenumbers.is_valid_number(phonenumbers.parse(value, region))
    except phonenumbers.NumberParseException:
        return False


class FastRulesDetector(PIIDetector):
    def __init__(
        self,
        config: PresidioDetectorConfig,
        custom_patterns: Sequence[Any] = (),
        *,
        secret_span_cache: DetectionCache | None = None,
    ) -> None:
        self.config = config
        self._custom_patterns = custom_patterns
        self._secret_span_cache = secret_span_cache
        self._recognizers: list[Any] = []
        self._ready = False

    @property
    def name(self) -> str:
        return "presidio"

    async def initialize(self) -> None:
        _use_bundled_suffix_list()
        languages = self.config.languages
        if not languages or set(languages) - _LANGUAGES:
            raise ValueError("Fast foreground requires supported name-rule languages")
        self._recognizers = [
            EmailRecognizer(),
            IpRecognizer(),
            IbanRecognizer(regex_flags=26),
            CreditCardRecognizer(),
        ]
        install_fast_network_gates(self._recognizers)
        # Only contextual names carry language vocabulary. Neutral credentials,
        # morphology and operator patterns run once, not once per language.
        for index, lang in enumerate(dict.fromkeys(languages)):
            for recognizer in build_recognizers(
                lang,
                self._custom_patterns if index == 0 else (),
                self.config.disabled_recognizers,
                self.config.russian_names and index == 0,
                self._secret_span_cache,
            ):
                if recognizer.name in {"ContextualLocationRecognizer", "FrenchDateRecognizer"}:
                    continue
                if index and recognizer.name not in {
                    "ContextualNameRecognizer",
                    "DeviceIdentifierRecognizer",
                    "LicensePlateRecognizer",
                    "PersonalDetailRecognizer",
                    "SecretPhraseRecognizer",
                    "StreetAddressRecognizer",
                }:
                    continue
                self._recognizers.append(recognizer)
        self._ready = True

    async def detect(self, text: str, language: str = "en") -> list[PIIEntity]:
        if not self._ready:
            raise RuntimeError("Fast rules detector not initialized")
        return await asyncio.to_thread(self._detect, text)

    def _phones(self, text: str) -> Iterator[tuple[tuple[int, int], tuple[str, ...]]]:
        languages = self.config.languages
        if "+" in text:
            yield from ((m.span(), ("RU",)) for m in _INTERNATIONAL_PHONE.finditer(text))
        if "ru" in languages:
            yield from ((m.span(), ("RU",)) for m in _RUSSIAN_PHONE.finditer(text))
        local = [language for language in _PHONE_REGIONS if language in languages]
        for m in _LOCAL_PHONE.finditer(text) if local else ():
            start = m.start() - (text[m.start() - 1 : m.start()] == "(")
            if "en" in local and _US_GROUPING.fullmatch(text, start, m.end()):
                yield (start, m.end()), ("US",)
                continue
            before = text[max(0, start - _CUE_WINDOW) : start]
            for language in local:
                if any(cue.search(before) for cue in _PHONE_CUES.for_language(language)):
                    yield (start, m.end()), _PHONE_REGIONS[language]

    def _detect(self, text: str) -> list[PIIEntity]:
        configured = set(self.config.entities or ())
        matches: list[tuple[str, Any]] = []
        results = []
        for recognizer in self._recognizers:
            types = recognizer.supported_entities
            own = recognizer.name in {
                "StructuredSecretRecognizer",
                "ContextualNameRecognizer",
                "RussianNameRecognizer",
                "DeviceIdentifierRecognizer",
                "LicensePlateRecognizer",
                "GovernmentIdRecognizer",
                "PersonalDetailRecognizer",
                "SecretPhraseRecognizer",
                "StreetAddressRecognizer",
                "CustomPatternRecognizer",
            }
            if not own and configured and not configured.intersection(types):
                continue
            if isinstance(recognizer, EmailRecognizer) and "@" not in text:
                continue
            for match in recognizer.analyze(text, types):
                if match.score < self.config.score_threshold and match.entity_type not in {
                    "SECRET",
                    "PERSON",
                }:
                    continue
                if recognizer.name == "CreditCardRecognizer" and is_fraction(
                    text, match.start, match.end
                ):
                    continue
                matches.append((recognizer.name, match))
        imeis = not_cards(text, matches, self._custom_patterns)
        for name, match in matches:
            entity = PIIEntity(
                "IMEI"
                if match.entity_type == "CREDIT_CARD" and (match.start, match.end) in imeis
                else match.entity_type,
                text[match.start : match.end],
                match.start,
                match.end,
                match.score,
                self.name,
            )
            results.append(
                entity if name == "CustomPatternRecognizer" else refine_boundary(text, entity)
            )
        if (not configured or "PHONE_NUMBER" in configured) and self.config.score_threshold <= 0.85:
            spans = {
                span
                for span, regions in self._phones(text)
                if any(_is_phone(text[slice(*span)], region) for region in regions)
            }
            results += [
                PIIEntity("PHONE_NUMBER", text[start:end], start, end, 0.85, self.name)
                for start, end in sorted(spans)
            ]
        return results
