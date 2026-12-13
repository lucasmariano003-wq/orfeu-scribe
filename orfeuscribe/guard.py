"""Guard against foreign text in the revision.

With short speech, or speech cut by the recognizer, a fast model can mistake
the supporting material for content and return something else: earlier
dictations sent as style references, or a list of vocabulary terms. The guard
only looks at what the revision ADDED and that came from that support;
reorganizing, shortening and fixing one or two names from the glossary stay free.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata

from .vocabulary import Vocabulary

# Below this, speech is too short to need style examples.
SHORT_WORDS = 12
SHINGLE = 6
EXAMPLE_SHINGLES = 2
VOCAB_TERMS = 3


@dataclass(frozen=True)
class Verdict:
    leaked: bool
    reason: str = ""


_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def words(text: str) -> list[str]:
    folded = text.lower()
    if not folded.isascii():
        folded = "".join(char for char in unicodedata.normalize("NFD", folded) if not unicodedata.combining(char))
    return [token for token in _NON_ALNUM.split(folded) if token]


def is_short(raw: str) -> bool:
    return len(words(raw)) < SHORT_WORDS


def _shingles(tokens: list[str]) -> set[str]:
    if len(tokens) < SHINGLE:
        return set()
    return {" ".join(tokens[i:i + SHINGLE]) for i in range(len(tokens) - SHINGLE + 1)}


def _prefixes(tokens: list[str]) -> set[str]:
    return {token[:size] for token in tokens for size in range(1, min(len(token), 4) + 1)}


def _phrase_in(phrase: list[str], token_set: set[str], joined: str) -> bool:
    if not phrase:
        return False
    if len(phrase) == 1:
        return phrase[0] in token_set
    return all(word in token_set for word in phrase) and f" {' '.join(phrase)} " in joined


def _heard_in_prefixes(term: list[str], prefixes: set[str]) -> bool:
    return all(word[:4] in prefixes for word in term)


def _heard(term: list[str], raw: list[str], raw_joined: str) -> bool:
    """The term is in the transcript, even if misspelled by the recognizer (4-letter prefix)."""
    if f" {' '.join(term)} " in raw_joined:
        return True
    return _heard_in_prefixes(term, _prefixes(raw))


def _corrections_by_right(vocab: Vocabulary) -> dict[str, tuple[str, ...]]:
    grouped: dict[str, list[str]] = {}
    for wrong, right in vocab.corrections:
        grouped.setdefault(right.casefold(), []).append(wrong)
    return {key: tuple(values) for key, values in grouped.items()}


def entries(vocab: Vocabulary) -> list[tuple[str, tuple[str, ...]]]:
    """(right spelling, known wrong spellings), one entry per term."""
    by_right = _corrections_by_right(vocab)
    return [(term, by_right.get(term.casefold(), ())) for term in vocab.terms]


def vocabulary_heard(raw: str, vocab: Vocabulary) -> Vocabulary:
    """Only the terms the speaker actually said (right, wrong or similar spelling)."""
    tokens = words(raw)
    if not tokens or not vocab.terms:
        return Vocabulary()
    token_set = set(tokens)
    prefixes = _prefixes(tokens)
    joined = f" {' '.join(tokens)} "
    by_right = _corrections_by_right(vocab)
    kept = set()
    for right in vocab.terms:
        key = right.casefold()
        right_words = words(right)
        if right_words and _heard_in_prefixes(right_words, prefixes):
            kept.add(key)
            continue
        for wrong in by_right.get(key, ()):
            if _phrase_in(words(wrong), token_set, joined):
                kept.add(key)
                break
    return Vocabulary(tuple(term for term in vocab.terms if term.casefold() in kept),
                      tuple(pair for pair in vocab.corrections if pair[1].casefold() in kept))


def check(raw: str, revised: str, examples=(), vocab: Vocabulary | None = None) -> Verdict:
    r, v = words(raw), words(revised)
    # 1. Six-word sequences the revision brought in that only exist in the support.
    added = _shingles(v) - _shingles(r)
    sources = [text for text in examples if text]
    if added and sources:
        from_examples = set().union(*(_shingles(words(text)) for text in sources))
        if sum(1 for item in added if item in from_examples) >= EXAMPLE_SHINGLES:
            return Verdict(True, "history example")
    # 2. A flood of vocabulary: three or more terms the speaker did not say.
    if vocab is not None and vocab.terms and v:
        revised_set = set(v)
        revised_joined = f" {' '.join(v)} "
        raw_set = None
        raw_prefixes = None
        raw_joined = None
        by_right = None
        novel = set()
        for right in vocab.terms:
            term = words(right)
            if not _phrase_in(term, revised_set, revised_joined):
                continue
            if raw_prefixes is None:
                raw_set = set(r)
                raw_prefixes = _prefixes(r)
                raw_joined = f" {' '.join(r)} "
                by_right = _corrections_by_right(vocab)
            if _heard_in_prefixes(term, raw_prefixes):
                continue
            if any(_phrase_in(words(wrong), raw_set, raw_joined) for wrong in by_right.get(right.casefold(), ())):
                continue
            novel.add(" ".join(term))
            if len(novel) >= VOCAB_TERMS:
                return Verdict(True, "vocabulary")
    # 3. Safety net: short speech that comes back inflated.
    if len(r) < SHORT_WORDS and len(v) > len(r) * 2 + 6:
        return Verdict(True, "short speech inflated")
    return Verdict(False)
