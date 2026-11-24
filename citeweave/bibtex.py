"""A small, dependency-free BibTeX reader.

It handles the subset CiteWeave needs: entry types, brace- and quote-delimited
values, nested braces, ``and``-separated authors, comma-separated keywords and a
custom ``cites`` field. It intentionally ignores ``@string``, ``@preamble`` and
``@comment`` blocks.
"""

from __future__ import annotations

import re
from pathlib import Path

_ENTRY_RE = re.compile(r"@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)


def _read_braced(text: str, start: int) -> tuple[str, int]:
    depth = 0
    i = start
    while i < len(text):
        char = text[i]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        i += 1
    raise ValueError("unbalanced braces in BibTeX value")


def _read_quoted(text: str, start: int) -> tuple[str, int]:
    i = start + 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == '"':
            return text[start + 1 : i], i + 1
        i += 1
    raise ValueError("unterminated quoted BibTeX value")


def _read_value(text: str, start: int) -> tuple[str, int]:
    i = start
    while i < len(text) and text[i].isspace():
        i += 1
    parts: list[str] = []
    while i < len(text):
        char = text[i]
        if char == "{":
            value, i = _read_braced(text, i)
            parts.append(value)
        elif char == '"':
            value, i = _read_quoted(text, i)
            parts.append(value)
        else:
            end = i
            while end < len(text) and text[end] not in ",}":
                end += 1
            parts.append(text[i:end].strip())
            i = end
        while i < len(text) and text[i].isspace():
            i += 1
        if i < len(text) and text[i] == "#":
            i += 1
            while i < len(text) and text[i].isspace():
                i += 1
            continue
        break
    return "".join(parts).strip(), i


def _split_authors(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"\s+and\s+", value) if part.strip()]


def _split_list(value: str) -> list[str]:
    return [part.strip() for part in re.split(r"[,;]", value) if part.strip()]


def parse_bibtex(text: str) -> list[dict]:
    entries: list[dict] = []
    position = 0
    while True:
        match = _ENTRY_RE.search(text, position)
        if not match:
            break
        entry_type = match.group(1).lower()
        key = match.group(2).strip()
        if entry_type in {"comment", "preamble", "string"}:
            position = match.end()
            continue
        fields: dict[str, str] = {}
        i = match.end()
        while i < len(text):
            while i < len(text) and text[i].isspace():
                i += 1
            if i >= len(text) or text[i] == "}":
                i += 1
                break
            if text[i] == ",":
                i += 1
                continue
            name_start = i
            while i < len(text) and (text[i].isalnum() or text[i] in "_-:"):
                i += 1
            name = text[name_start:i].strip().lower()
            while i < len(text) and text[i].isspace():
                i += 1
            if i >= len(text) or text[i] != "=":
                break
            i += 1
            value, i = _read_value(text, i)
            if name:
                fields[name] = value
            while i < len(text) and text[i].isspace():
                i += 1
            if i < len(text) and text[i] == ",":
                i += 1
                continue
            if i < len(text) and text[i] == "}":
                i += 1
                break
        position = i
        entries.append(
            {
                "key": key,
                "type": entry_type,
                "title": fields.get("title", "").strip(),
                "year": _parse_year(fields.get("year")),
                "doi": fields.get("doi", "").strip() or None,
                "abstract": fields.get("abstract", "").strip(),
                "authors": _split_authors(fields.get("author", "")),
                "keywords": _split_list(fields.get("keywords", "")),
                "venue": fields.get("booktitle", "").strip()
                or fields.get("journal", "").strip()
                or fields.get("publisher", "").strip(),
                "cites": _split_cites(fields.get("cites", "")),
            }
        )
    return entries


def _parse_year(value: str | None) -> int | None:
    if not value:
        return None
    match = re.search(r"\d{4}", value)
    return int(match.group(0)) if match else None


def _split_cites(value: str) -> list[str]:
    if not value:
        return []
    return [part for part in re.split(r"[,;\s]+", value) if part]


def parse_file(path: str | Path) -> list[dict]:
    return parse_bibtex(Path(path).read_text(encoding="utf-8"))
