"""Keyword variants for intentional typo / near-match searches."""

from __future__ import annotations

import itertools

_QWERTY_NEIGHBORS: dict[str, tuple[str, ...]] = {
    "a": ("q", "w", "s", "z"),
    "b": ("v", "g", "h", "n"),
    "c": ("x", "d", "f", "v"),
    "d": ("s", "e", "r", "f", "c", "x"),
    "e": ("w", "s", "d", "r"),
    "f": ("d", "r", "t", "g", "v", "c"),
    "g": ("f", "t", "y", "h", "b", "v"),
    "h": ("g", "y", "u", "j", "n", "b"),
    "i": ("u", "j", "k", "o"),
    "j": ("h", "u", "i", "k", "n", "m"),
    "k": ("j", "i", "o", "l", "m"),
    "l": ("k", "o", "p"),
    "m": ("n", "j", "k"),
    "n": ("b", "h", "j", "m"),
    "o": ("i", "k", "l", "p"),
    "p": ("o", "l"),
    "q": ("w", "a"),
    "r": ("e", "d", "f", "t"),
    "s": ("a", "w", "e", "d", "x", "z"),
    "t": ("r", "f", "g", "y"),
    "u": ("y", "h", "j", "i"),
    "v": ("c", "f", "g", "b"),
    "w": ("q", "a", "s", "e"),
    "x": ("z", "s", "d", "c"),
    "y": ("t", "g", "h", "u"),
    "z": ("a", "s", "x"),
}


def _substitutions(word: str) -> set[str]:
    out: set[str] = set()
    for i, ch in enumerate(word.lower()):
        for rep in _QWERTY_NEIGHBORS.get(ch, ()):
            out.add(word[:i] + rep + word[i + 1 :])
    return out


def _deletions(word: str) -> set[str]:
    return {word[:i] + word[i + 1 :] for i in range(len(word))}


def _insertions(word: str) -> set[str]:
    out: set[str] = set()
    for i in range(len(word) + 1):
        for c in "aeiou":
            out.add(word[:i] + c + word[i:])
    return out


def _transpositions(word: str) -> set[str]:
    chars = list(word)
    out: set[str] = set()
    for i in range(len(chars) - 1):
        chars[i], chars[i + 1] = chars[i + 1], chars[i]
        out.add("".join(chars))
        chars[i], chars[i + 1] = chars[i + 1], chars[i]
    return out


def variants_for_token(token: str, max_variants: int = 12) -> list[str]:
    if len(token) < 3:
        return []
    pool: set[str] = set()
    pool |= _substitutions(token)
    pool |= _deletions(token)
    pool |= _transpositions(token)
    pool -= {token}
    cleaned = [v for v in pool if len(v) >= 2 and v.isalpha()]
    cleaned.sort(key=len)
    return cleaned[:max_variants]


def expand_keyword_variants(
    keyword: str,
    include_original: bool = True,
    max_total: int = 8,
) -> list[str]:
    """
    Produce a small set of search strings: original plus token-level typo variants.
    Caps total to avoid hammering the site.
    """
    kw = " ".join(keyword.split())
    if not kw:
        return []
    tokens = kw.split()
    if len(tokens) == 1:
        vars_single = variants_for_token(tokens[0])
        candidates = ([kw] if include_original else []) + vars_single
        return list(dict.fromkeys(candidates))[:max_total]

    per_token = [variants_for_token(t, max_variants=4) for t in tokens]
    combos: list[str] = []
    for choice in itertools.product(*[[t] + (v or []) for t, v in zip(tokens, per_token)]):
        combos.append(" ".join(choice))
    seen: set[str] = set()
    out: list[str] = []
    if include_original:
        for c in [kw] + combos:
            if c not in seen:
                seen.add(c)
                out.append(c)
                if len(out) >= max_total:
                    break
    else:
        for c in combos:
            if c not in seen and c != kw:
                seen.add(c)
                out.append(c)
                if len(out) >= max_total:
                    break
    return out[:max_total]
