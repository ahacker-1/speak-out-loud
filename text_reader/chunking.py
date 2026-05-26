from __future__ import annotations

import re
from collections.abc import Iterator


def normalize_text(text: str) -> str:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return ""

    paragraphs = []
    for paragraph in re.split(r"\n\s*\n+", normalized):
        clean = re.sub(r"\s+", " ", paragraph).strip()
        if clean:
            paragraphs.append(clean)
    return "\n\n".join(paragraphs)


def chunk_text(text: str, max_chars: int = 2400) -> Iterator[str]:
    if max_chars <= 0:
        raise ValueError("max_chars must be greater than zero")

    normalized = normalize_text(text)
    if not normalized:
        return

    current = ""
    for word in normalized.split():
        if len(word) > max_chars:
            if current:
                yield current
                current = ""
            for index in range(0, len(word), max_chars):
                yield word[index : index + max_chars]
            continue

        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            yield current
            current = word

    if current:
        yield current
