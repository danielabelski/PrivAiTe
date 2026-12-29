from __future__ import annotations

import bisect
import json
import re

from privaite.pii.mapping import (
    BARE_PLACEHOLDER,
    PLACEHOLDER_LITERAL,
    PIIMapping,
    bare_placeholder,
    is_placeholder,
    restore_placeholders,
)


def json_escape(value: str) -> str:
    """The JSON string-literal encoding of value, without the surrounding
    quotes: what a restored original must look like when spliced into streamed
    JSON fragments (tool-call arguments arrive as JSON source text, so a raw
    quote, backslash or newline would break the client's parse)."""
    return json.dumps(value, ensure_ascii=False)[1:-1]


class JsonSourceMapping(PIIMapping):
    """What json_escaped_mapping returns. A buffer built on one also recognises a
    fake whose characters the provider wrote as JSON escapes."""


def json_escaped_mapping(mapping: PIIMapping) -> PIIMapping:
    """A derived mapping whose originals are JSON-string-escaped, for holdback
    buffers restoring inside JSON source text. The fakes are left as-is: the
    buffer reads through the escapes a provider may write them with (a fake
    holding a quote, a backslash or a control character never matches)."""
    escaped = JsonSourceMapping()
    for fake, original in mapping.get_all_fakes().items():
        escaped.add(json_escape(original), fake, mapping.get_entity_type(original) or "")
    return escaped


# One character of JSON source: an escape by code, one cut by the end of the
# fragment, any other escape, or a plain character.
_JSON_UNIT = re.compile(r"\\u([0-9a-fA-F]{4})|(\\(?:u[0-9a-fA-F]{0,3})?\Z)|\\(.)|[^\\]", re.DOTALL)
# Stands for an escape the string cannot do without: it is in no fake.
_REQUIRED_ESCAPE = "\0"


def _read_json_source(text: str) -> tuple[str, list[str], str]:
    """The characters `text` means, how each one was written, and the unfinished
    escape at its end. Go encoders (Ollama) write `<` as `\\u003c`, so a fake is
    matched on the meaning; what is not restored keeps the provider's spelling."""
    if "\\" not in text:
        return text, list(text), ""
    meant: list[str] = []
    written: list[str] = []
    for unit in _JSON_UNIT.finditer(text):
        code, unfinished, escaped = unit.groups()
        if unfinished:
            return "".join(meant), written, unfinished
        char = unit.group(0)
        if code:
            char = chr(int(code, 16))
            if char < " " or char in '"\\' or "\ud800" <= char <= "\udfff":
                char = _REQUIRED_ESCAPE
        elif escaped:
            char = "/" if escaped == "/" else _REQUIRED_ESCAPE
        meant.append(char)
        written.append(unit.group(0))
    return "".join(meant), written, ""


class _TrieNode:
    __slots__ = ("children", "value")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.value: str | None = None


class StreamingDeAnonymizer:
    def __init__(self, mapping: PIIMapping) -> None:
        self.mapping = mapping
        self.buffer: str = ""
        # JSON source only: the spelling of each character in `buffer`, and an
        # escape cut by a fragment boundary.
        self._json_source = isinstance(mapping, JsonSourceMapping)
        self._written: list[str] = []
        self._escape = ""
        self._root = _TrieNode()
        self._max_fake_length = 0
        # A numbered placeholder is found by its shape and resolved in a dict, its
        # prefixes by bisect: a trie over every fake of a long shared session cost
        # far more per stream than the stream itself. Other fakes keep the trie.
        self._shaped: dict[str, str] = {}

        for fake, original in mapping.get_all_fakes().items():
            if is_placeholder(fake):
                self._shaped[fake] = original
                bare = bare_placeholder(fake)
                if bare is not None:
                    self._shaped[bare] = original
            else:
                self._insert_trie(fake, original)
            if len(fake) > self._max_fake_length:
                self._max_fake_length = len(fake)
        self._sorted = sorted(self._shaped)

    def _insert_trie(self, key: str, value: str) -> None:
        node = self._root
        for char in key:
            if char not in node.children:
                node.children[char] = _TrieNode()
            node = node.children[char]
        node.value = value

    def _trie_lookup(self, text: str) -> tuple[str | None, int]:
        node = self._root
        last_match_value: str | None = None
        last_match_len = 0

        for i, char in enumerate(text):
            if char not in node.children:
                break
            node = node.children[char]
            if node.value is not None:
                last_match_value = node.value
                last_match_len = i + 1

        match = PLACEHOLDER_LITERAL.match(text)
        if match and match.end() > last_match_len and match.group(0) in self._shaped:
            return self._shaped[match.group(0)], match.end()
        match = BARE_PLACEHOLDER.match(text)
        # At the end of the buffer the next fragment may still extend the number.
        if match and last_match_len < match.end() < len(text) and match.group(0) in self._shaped:
            return self._shaped[match.group(0)], match.end()
        return last_match_value, last_match_len

    def _has_prefix(self, text: str) -> bool:
        i = bisect.bisect_left(self._sorted, text)
        if i < len(self._sorted) and self._sorted[i].startswith(text):
            return True
        node = self._root
        for char in text:
            if char not in node.children:
                return False
            node = node.children[char]
        return True

    def feed(self, token: str) -> str:
        if self._json_source:
            token, written, self._escape = _read_json_source(self._escape + token)
            self._written += written
        self.buffer += token
        output: list[str] = []
        done = 0

        while self.buffer:
            match_value, match_len = self._trie_lookup(self.buffer)

            if match_value is not None:
                output.append(match_value)
                self.buffer = self.buffer[match_len:]
                done += match_len
                continue

            if len(self.buffer) <= self._max_fake_length and self._has_prefix(self.buffer):
                break

            output.append(self._written[done] if self._json_source else self.buffer[0])
            self.buffer = self.buffer[1:]
            done += 1

        del self._written[:done]
        return "".join(output)

    def flush(self) -> str:
        remaining = restore_placeholders(self.buffer, self._shaped)
        if self._json_source and remaining == self.buffer:
            remaining = "".join(self._written)
        remaining += self._escape
        self.buffer = self._escape = ""
        self._written = []
        return remaining
