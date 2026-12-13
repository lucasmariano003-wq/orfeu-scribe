"""Preferred spellings, terms for speech recognition and explicit corrections.

The vocabulary starts empty. One term per line; ``wrong => right`` fixes a
recurring misspelling; lines starting with ``#`` are comments.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import re
from pathlib import Path

from .config import CONFIG_DIR

FILENAME = "vocabulary.txt"


@dataclass(frozen=True)
class Vocabulary:
    terms: tuple[str, ...] = ()
    corrections: tuple[tuple[str, str], ...] = ()
    _compiled: tuple[dict[str, str], re.Pattern[str] | None] | None = field(
        default=None, init=False, repr=False, compare=False, hash=False
    )

    def _matcher(self):
        compiled = self._compiled
        if compiled is None:
            mapping = {wrong.casefold(): right for wrong, right in self.corrections}
            if mapping:
                alternatives = "|".join(re.escape(s) for s in sorted(mapping, key=len, reverse=True))
                compiled = (mapping, re.compile(r"(?<!\w)(?:" + alternatives + r")(?!\w)", re.I))
            else:
                compiled = (mapping, None)
            object.__setattr__(self, "_compiled", compiled)
        return compiled

    def correct(self, text: str) -> str:
        # A single pass, so rules cannot chain into each other and change the meaning.
        mapping, pattern = self._matcher()
        if pattern is None:
            return text
        return pattern.sub(lambda m: mapping[m.group().casefold()], text)

    def glossary(self) -> str:
        return "\n".join([*self.terms, *(f"{a} => {b}" for a, b in self.corrections)])


def parse_vocabulary(text: str) -> Vocabulary:
    terms, corrections, seen = [], [], set()
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=>" in line:
            wrong, right = (s.strip() for s in line.split("=>", 1))
            if not wrong or not right:
                continue
            corrections.append((wrong, right))
            line = right
        key = line.casefold()
        if key not in seen:
            seen.add(key)
            terms.append(line)
    return Vocabulary(tuple(terms), tuple(corrections))


def load_vocabulary(path: Path = CONFIG_DIR / FILENAME) -> Vocabulary:
    try:
        return parse_vocabulary(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Vocabulary()
