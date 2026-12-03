"""Shared helpers for the Phase-1 scripts: tokenisation, akshara counting, statistics.

Kannada script facts used throughout (Unicode block U+0C80-U+0CFF):
  independent vowels  U+0C85-U+0C94, U+0CE0-U+0CE1   (ಅ ಆ ಇ ...)
  consonants          U+0C95-U+0CB9, U+0CDE          (ಕ ಖ ಗ ...)
  vowel signs (matra) U+0CBE-U+0CCC, U+0CD5-U+0CD6, U+0CE2-U+0CE3
  virama (halant)     U+0CCD                          (joins consonants: ಕ + ್ + ರ = ಕ್ರ)
  anusvara/visarga    U+0C82, U+0C83
  Kannada digits      U+0CE6-U+0CEF                   (೦ ೧ ೨ ...)
"""

from __future__ import annotations

import math
from collections import Counter
from pathlib import Path

import regex

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "phase1_output"
FIG = OUT / "figures"
TAB = OUT / "tables"
CORPUS = ROOT / "corpus"
SOURCES = ["wiki", "lit", "web"]
SOURCE_NAMES = {"wiki": "Kannada Wikipedia", "lit": "Kannada Wikisource (literature)", "web": "Sangraha web text"}

# ---------------------------------------------------------------- tokenisation
# A Kannada word = a run of Kannada letters / vowel signs / virama / anusvara (NOT Kannada digits),
# optionally containing the zero-width joiners. Everything else is a word boundary.
KANNADA_WORD = regex.compile(r"(?V1)[[\p{Script=Kannada}--\p{Nd}]‌‍]+")
PUNCT_RUN = regex.compile(r"[\p{P}\p{S}।॥]+")
HAS_DIGIT = regex.compile(r"\p{Nd}")
HAS_KANNADA_LETTER = regex.compile(r"[ಅ-ಹೞೠೡ]")
LATIN = regex.compile(r"\p{Script=Latin}")
OTHER_SCRIPT = regex.compile(r"(?V1)[\p{L}\p{M}--\p{Script=Kannada}--\p{Script=Latin}]")
PURE_KANNADA = regex.compile(r"(?V1)^[[\p{Script=Kannada}--\p{Nd}]‌‍]+$")

# Orthographically impossible Kannada words: a word cannot START with a dependent sign
# (vowel sign, virama, anusvara, visarga), and two vowel signs / two viramas cannot be adjacent.
BAD_START = regex.compile(r"^[ಁ-ಃ಼ಾ-ೖೢೣ‌‍]")
BAD_SEQ = regex.compile(r"[ಾ-ೌ][ಾ-ೌ]|್್|್[ಾ-ೌ]|[ಂಃ][ಾ-್]|(.)\1\1\1")


# Case/ordinal suffixes that attach to numbers. Writers often leave a space ("2010 ರಲ್ಲಿ" = "in 2010",
# "16 ನೇ" = "16th"); once the number is removed the suffix would survive as a fake word.
NUM_SUFFIXES = {"ರಲ್ಲಿ", "ರ", "ರಂದು", "ರಿಂದ", "ರವರೆಗೆ", "ರವರೆಗೂ", "ರಷ್ಟು", "ರಷ್ಟಿದೆ", "ನೇ", "ನೆಯ", "ನೆಯದು", "ನೆ",
                "ರಲ್ಲೇ", "ರಲ್ಲೂ", "ರಿಂದಲೂ", "ರಿಂದಲೇ", "ರೊಳಗೆ", "ಕ್ಕೆ", "ಕ್ಕೂ", "ಕ್ಕಿಂತ", "ರಂತೆ", "ರಲ್ಲಿನ", "ರವರೆಗಿನ",
                "ರಿಂದಾಗಿ", "ರಷ್ಟಿತ್ತು", "ರಷ್ಟಾಗಿದೆ", "ರಲ್ಲಿದ್ದ", "ಗಂಟೆಗೆ", "ರಂದೇ", "ನೇಯ", "ರೊಂದಿಗೆ", "ರಿ", "ರಿಗೆ"}


def drop_number_suffixes(tokens: list[str]) -> tuple[list[str], list[str]]:
    """Remove digit tokens AND a number-suffix token directly following a digit token.
    Returns (kept, removed_suffixes)."""
    kept, dropped = [], []
    prev_digit = False
    for t in tokens:
        if HAS_DIGIT.search(t):
            prev_digit = True
            continue
        if prev_digit and t in NUM_SUFFIXES:
            dropped.append(t)
            prev_digit = False
            continue
        prev_digit = False
        kept.append(t)
    return kept, dropped


def whitespace_tokens(text: str) -> list[str]:
    """The most naive tokeniser: split on white space (used for the RAW first pass)."""
    return text.split()


def kannada_tokens(text: str) -> list[str]:
    """Final tokeniser: maximal runs of Kannada letters; punctuation/digits/Latin act as boundaries."""
    return KANNADA_WORD.findall(text)


def is_valid_orthography(w: str) -> bool:
    return not (BAD_START.search(w) or BAD_SEQ.search(w))


# ---------------------------------------------------------------- akshara (orthographic syllable)
_C = r"[ಕ-ಹೞ]"
_V = r"[ಅ-ಔೠೡ]"
_M = r"[ಾ-ೌೢೣ][ೕೖ]?"
_MOD = r"[ಁ-ಃ]"
AKSHARA = regex.compile(
    rf"{_C}಼?(?:್[‌‍]?{_C}಼?)*(?:್[‌‍]?|{_M})?{_MOD}*|{_V}{_MOD}*|\X",
    regex.DOTALL,
)


def aksharas(word: str) -> list[str]:
    """Split a word into aksharas: ಕ್ರಿಕೆಟ್ -> ['ಕ್ರಿ', 'ಕೆ', 'ಟ್']."""
    return AKSHARA.findall(word)


def akshara_len(word: str) -> int:
    return len(AKSHARA.findall(word))


# ---------------------------------------------------------------- statistics
def summary(counter: Counter) -> dict:
    n = sum(counter.values())
    v = len(counter)
    hapax = sum(1 for c in counter.values() if c == 1)
    return {
        "tokens": n,
        "types": v,
        "ttr": round(v / n, 6) if n else 0,
        "hapax": hapax,
        "hapax_pct_of_types": round(100 * hapax / v, 2) if v else 0,
        "guiraud_R": round(v / math.sqrt(n), 2) if n else 0,
    }


COVERAGE_TARGETS = [10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 85, 90, 95, 98, 99, 100]


def coverage_table(counter: Counter) -> list[dict]:
    """How many of the most frequent types are needed to cover X% of all tokens."""
    freqs = sorted(counter.values(), reverse=True)
    n = sum(freqs)
    v = len(freqs)
    rows, cum, i = [], 0, 0
    for target in COVERAGE_TARGETS:
        need = n * target / 100
        while i < v and cum < need - 1e-9:
            cum += freqs[i]
            i += 1
        rows.append({
            "coverage_%": target,
            "types_needed": i,
            "%_of_vocabulary": round(100 * i / v, 3),
            "actual_coverage_%": round(100 * cum / n, 3),
        })
    return rows


def coverage_curve(counter: Counter, points: int = 400) -> tuple[list[int], list[float]]:
    freqs = sorted(counter.values(), reverse=True)
    n = sum(freqs)
    ranks = sorted({int(round(10 ** (k * math.log10(len(freqs)) / points))) for k in range(points + 1)})
    xs, ys, cum, j = [], [], 0, 0
    for r in ranks:
        while j < r:
            cum += freqs[j]
            j += 1
        xs.append(r)
        ys.append(100 * cum / n)
    return xs, ys


def write_freq(counter: Counter, path: Path, limit: int | None = None) -> None:
    n = sum(counter.values())
    cum = 0
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write("rank\tword\tfrequency\trelative_freq_%\tcumulative_coverage_%\n")
        for rank, (w, c) in enumerate(counter.most_common(limit), 1):
            cum += c
            f.write(f"{rank}\t{w}\t{c}\t{100*c/n:.5f}\t{100*cum/n:.4f}\n")


def ensure_dirs() -> None:
    for d in (OUT, FIG, TAB):
        d.mkdir(parents=True, exist_ok=True)
