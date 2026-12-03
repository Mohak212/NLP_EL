"""STEPS 4-7 (iterative cleaning) - Clean the corpus stage by stage and measure each stage.

The professor asks us to (a) run the type-token analysis on the raw text, (b) observe the
problems (punctuation, numbers, foreign words, spelling errors ...), (c) fix them and (d) re-run.
This script applies the fixes as a sequence of stages and records tokens / types / hapax after
EVERY stage, so the effect of each decision is visible ("cleaning waterfall").

  S0 raw                 whitespace tokens of the extracted text (the naive first pass)
  S1 unicode_normalise   NFC normalisation; remove invisible chars (ZWSP, BOM, soft hyphen, LRM/RLM,
                         ZWJ/ZWNJ, control chars); unify white space; repair legacy-font debris (ø -> ೃ)
  S2 markup_urls         remove URLs, e-mails, HTML entities and left-over wiki/HTML debris
  S3 dedup_paragraphs    drop exact-duplicate paragraphs (boilerplate, repeated headings, copied text)
  S4 language_filter     drop paragraphs whose letters are < 50 % Kannada (English blocks, tables)
                         -> text at this point (punctuation intact) is the CLEAN TEXT used for sentences
  S5 punctuation_split   detach punctuation from words  ("ಇದೆ." "ಇದೆ," "(ಇದೆ" -> "ಇದೆ")
  S6 numbers             drop every token containing a digit (ASCII or Kannada), incl. 2010ರಲ್ಲಿ, and a
                         number suffix written after a space ("2010 ರಲ್ಲಿ", "16 ನೇ")
  S7 foreign_script      drop Latin, Devanagari/other-script and mixed-script tokens
  S8 invalid_orthography drop impossible Kannada spellings (word starting with a vowel sign, ಾಾ, ್್ ...)
                         -> CLEAN TOKENS used for the final type-token / coverage analysis

Outputs
  corpus/clean/<src>.txt            clean text, one paragraph per line, blank line between documents
  corpus/clean/<src>_tokens.txt     clean Kannada tokens, one paragraph per line, space separated
  phase1_output/_work/*.pkl         frequency counters per stage (used by 04_analysis.py)
  phase1_output/tables/cleaning_waterfall.csv, raw_token_categories.csv, removed_examples.txt
"""

from __future__ import annotations

import csv
import hashlib
import json
import pickle
import random
import time
import unicodedata
from collections import Counter
from multiprocessing import Pool

import regex

from common import (CORPUS, HAS_DIGIT, drop_number_suffixes, HAS_KANNADA_LETTER, LATIN, OTHER_SCRIPT, OUT, PUNCT_RUN, PURE_KANNADA,
                    SOURCES, TAB, ensure_dirs, is_valid_orthography, summary)

STAGES = ["S0 raw", "S1 unicode_normalise", "S2 markup_urls", "S3 dedup_paragraphs", "S4 language_filter",
          "S5 punctuation_split", "S6 numbers", "S7 foreign_script", "S8 invalid_orthography"]
WORK = OUT / "_work"

INVISIBLE = regex.compile(r"[​‌‍﻿­‎‏⁠‪-‮\x00-\x08\x0b-\x1f\x7f]")
SPACES = regex.compile(r"[\s  - 　]+")
URL = regex.compile(r"(?:https?://|ftp://|www\.)\S+|\S+@\S+\.\w+|\b\S+\.(?:com|org|in|net|html?|php)\b\S*", regex.I)
ENTITY = regex.compile(r"&(?:[a-z]+|#\d+);", regex.I)
DEBRIS = regex.compile(r"\b(?:thumb|px|right|left|center|upright|frameless|alt=)\b|\|+|\{\{|\}\}|\[\[|\]\]|__[A-Z]+__", regex.I)
LETTER = regex.compile(r"\p{L}")
# Text typed in old ASCII-based Kannada fonts (Nudi/Baraha) and badly converted to Unicode leaves
# Latin look-alikes inside Kannada words: ಸಂಸ್ಕøತ (= ಸಂಸ್ಕೃತ), ವೈe್ಞÁನಿಕ (= ವೈಜ್ಞಾನಿಕ).
# We REPAIR the two systematic patterns instead of throwing the words away.
LEGACY_FIXES = [
    (regex.compile(r"e್ಞÁ"), "ಜ್ಞಾ"),   # e್ಞÁ -> ಜ್ಞಾ
    (regex.compile(r"e್ಞ"), "ಜ್ಞ"),          # e್ಞ  -> ಜ್ಞ
    (regex.compile(r"(?<=[ಕ-ಹ])ø"), "ೃ"),              # ಕø  -> ಕೃ (vocalic-r sign)
]
LITERAL_ESCAPES = regex.compile(r"\\[nrt]")


def categorise_raw(tok: str) -> str:
    """Classify a RAW whitespace token -> what kind of noise (or not) it is."""
    if URL.fullmatch(tok):
        return "url_or_email"
    core = PUNCT_RUN.sub("", tok)
    if not core:
        return "punctuation_only"
    has_digit = bool(HAS_DIGIT.search(core))
    has_kn = bool(HAS_KANNADA_LETTER.search(core))
    if has_digit and not LETTER.search(core):
        return "number" if core == tok else "number_with_punctuation"
    if has_digit and has_kn:
        return "number_plus_kannada_suffix"
    if PURE_KANNADA.match(core):
        if INVISIBLE.search(core):
            return "kannada_with_invisible_char"
        return "kannada_word" if core == tok else "kannada_word_with_punctuation"
    if LATIN.search(core) and has_kn:
        return "mixed_kannada_latin"
    if LATIN.search(core) and not OTHER_SCRIPT.search(core):
        return "latin_english"
    if OTHER_SCRIPT.search(core) and not has_kn:
        return "other_script (Devanagari etc.)"
    return "other_mixed"


def kannada_ratio(text: str) -> float:
    letters = LETTER.findall(text)
    if not letters:
        return 0.0
    kn = sum(1 for ch in letters if "ಀ" <= ch <= "೿")
    return kn / len(letters)


def process_source(src: str) -> dict:
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    (CORPUS / "clean").mkdir(parents=True, exist_ok=True)
    counters = [Counter() for _ in STAGES]
    paras_kept = [0] * len(STAGES)
    docs_kept = 0
    raw_cat = Counter()
    raw_cat_examples: dict[str, Counter] = {}
    removed = {k: Counter() for k in ["S1 invisible_chars", "S1 legacy_font_repairs","S2 urls_markup", "S3 duplicate_paragraphs",
                                      "S4 non_kannada_paragraphs", "S5 punctuation", "S6 numbers",
                                      "S6 digit_strip_fragments", "S6 suffix_after_spaced_number","S7 latin", "S7 other_script", "S7 mixed",
                                      "S8 invalid_orthography"]}
    seen: set[bytes] = set()
    rng = random.Random(42)

    src_path = CORPUS / "extracted" / f"{src}.txt"
    f_text = (CORPUS / "clean" / f"{src}.txt").open("w", encoding="utf-8", newline="\n")
    f_tok = (CORPUS / "clean" / f"{src}_tokens.txt").open("w", encoding="utf-8", newline="\n")

    doc: list[str] = []

    def flush_doc() -> None:
        nonlocal docs_kept
        if doc:
            docs_kept += 1
            f_text.write("\n".join(p for p, _ in doc) + "\n\n")
            f_tok.write("\n".join(t for _, t in doc) + "\n\n")
            doc.clear()

    with src_path.open(encoding="utf-8") as fin:
        for line in fin:
            p0 = line.rstrip("\n")
            if not p0.strip():
                flush_doc()
                continue
            # S0 raw
            toks0 = p0.split()
            counters[0].update(toks0)
            paras_kept[0] += 1
            for t in toks0:
                c = categorise_raw(t)
                raw_cat[c] += 1
                if rng.random() < 0.02:
                    raw_cat_examples.setdefault(c, Counter())[t] += 1
            # S1 unicode normalisation + invisible chars
            p1 = unicodedata.normalize("NFC", p0)
            for m in INVISIBLE.findall(p1):
                removed["S1 invisible_chars"][f"U+{ord(m):04X} {unicodedata.name(m, 'CONTROL')}"] += 1
            for pat, rep in LEGACY_FIXES:
                p1, k = pat.subn(rep, p1)
                if k:
                    removed["S1 legacy_font_repairs"][f"{pat.pattern} -> {rep}"] += k
            p1 = SPACES.sub(" ", INVISIBLE.sub("", p1)).strip()
            counters[1].update(p1.split())
            # S2 urls / markup debris
            for m in URL.findall(p1):
                removed["S2 urls_markup"][m[:60]] += 1
            for m in LITERAL_ESCAPES.findall(p1):
                removed["S2 urls_markup"]["literal " + m] += 1
            p2 = URL.sub(" ", LITERAL_ESCAPES.sub(" ", p1))
            for m in ENTITY.findall(p2) + DEBRIS.findall(p2):
                removed["S2 urls_markup"][m] += 1
            p2 = SPACES.sub(" ", DEBRIS.sub(" ", ENTITY.sub(" ", p2))).strip()
            if not p2:
                continue
            counters[2].update(p2.split())
            paras_kept[2] += 1
            # S3 exact duplicate paragraphs (within this source)
            h = hashlib.blake2b(p2.encode("utf-8"), digest_size=10).digest()
            if h in seen:
                removed["S3 duplicate_paragraphs"][p2[:80]] += 1
                continue
            seen.add(h)
            counters[3].update(p2.split())
            paras_kept[3] += 1
            # S4 paragraph language filter
            if kannada_ratio(p2) < 0.5:
                removed["S4 non_kannada_paragraphs"][p2[:80]] += 1
                continue
            counters[4].update(p2.split())
            paras_kept[4] += 1
            # S5 punctuation split
            toks5 = PUNCT_RUN.sub(" ", p2).split()
            for m in PUNCT_RUN.findall(p2):
                removed["S5 punctuation"][m] += 1
            counters[5].update(toks5)
            # S6 numbers
            for t in toks5:
                if HAS_DIGIT.search(t):
                    removed["S6 numbers"][t] += 1
                    frag = regex.sub(r"\p{Nd}+", "", t)
                    if frag:
                        removed["S6 digit_strip_fragments"][frag] += 1
            toks6, sfx = drop_number_suffixes(toks5)
            for t in sfx:
                removed["S6 suffix_after_spaced_number"][t] += 1
            counters[6].update(toks6)
            # S7 foreign script
            toks7 = []
            for t in toks6:
                if PURE_KANNADA.match(t):
                    toks7.append(t)
                elif HAS_KANNADA_LETTER.search(t):
                    removed["S7 mixed"][t] += 1
                elif LATIN.search(t) and not OTHER_SCRIPT.search(t):
                    removed["S7 latin"][t] += 1
                else:
                    removed["S7 other_script"][t] += 1
            counters[7].update(toks7)
            # S8 invalid orthography
            toks8 = []
            for t in toks7:
                if is_valid_orthography(t):
                    toks8.append(t)
                else:
                    removed["S8 invalid_orthography"][t] += 1
            counters[8].update(toks8)
            if toks8:
                paras_kept[8] += 1
            doc.append((p2, " ".join(toks8)))
        flush_doc()
    f_text.close()
    f_tok.close()

    for i, c in enumerate(counters):
        with (WORK / f"{src}_S{i}.pkl").open("wb") as f:
            pickle.dump(c, f, protocol=pickle.HIGHEST_PROTOCOL)
    with (WORK / f"{src}_removed.pkl").open("wb") as f:
        pickle.dump({"removed": removed, "raw_cat": raw_cat, "raw_cat_examples": raw_cat_examples}, f)
    return {"src": src, "docs_kept": docs_kept, "paragraphs": paras_kept,
            "stage_summary": [summary(c) for c in counters], "seconds": round(time.time() - t0)}


def main() -> None:
    ensure_dirs()
    with Pool(len(SOURCES)) as pool:
        results = pool.map(process_source, SOURCES)
    meta = {r["src"]: r for r in results}
    for r in results:
        print(r["src"], "done in", r["seconds"], "s")

    # ---- whole-corpus waterfall (merge per stage, one stage at a time to save memory)
    rows = []
    for i, st in enumerate(STAGES):
        merged = Counter()
        for s in SOURCES:
            with (WORK / f"{s}_S{i}.pkl").open("rb") as f:
                merged.update(pickle.load(f))
        sm = summary(merged)
        rows.append({"stage": st, "source": "ALL", **sm})
        for s in SOURCES:
            rows.append({"stage": st, "source": s, **meta[s]["stage_summary"][i]})
        if i in (0, 5, 8):
            with (WORK / f"ALL_S{i}.pkl").open("wb") as f:
                pickle.dump(merged, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"{st:<26} tokens={sm['tokens']:>12,} types={sm['types']:>10,} hapax={sm['hapax']:>10,}")
        del merged
    with (TAB / "cleaning_waterfall.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    # ---- raw token categories + removed examples
    raw_cat = Counter()
    raw_ex: dict[str, Counter] = {}
    removed: dict[str, Counter] = {}
    for s in SOURCES:
        with (WORK / f"{s}_removed.pkl").open("rb") as f:
            d = pickle.load(f)
        raw_cat.update(d["raw_cat"])
        for k, c in d["raw_cat_examples"].items():
            raw_ex.setdefault(k, Counter()).update(c)
        for k, c in d["removed"].items():
            removed.setdefault(k, Counter()).update(c)
    total = sum(raw_cat.values())
    with (TAB / "raw_token_categories.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["category", "raw_tokens", "percent", "examples"])
        for k, v in raw_cat.most_common():
            ex = " | ".join(t for t, _ in raw_ex.get(k, Counter()).most_common(8))
            w.writerow([k, v, round(100 * v / total, 3), ex])
    with (OUT / "removed_examples.txt").open("w", encoding="utf-8") as f:
        for k, c in removed.items():
            f.write(f"\n===== {k}: {sum(c.values()):,} occurrences, {len(c):,} distinct =====\n")
            for t, n in c.most_common(40):
                f.write(f"{n:>9,}  {t}\n")
    with (WORK / "removed_all.pkl").open("wb") as f:
        pickle.dump({k: Counter(dict(c.most_common(5000))) for k, c in removed.items()}, f)
    json.dump({s: {k: v for k, v in meta[s].items() if k != "stage_summary"} for s in SOURCES},
              (OUT / "clean_meta.json").open("w", encoding="utf-8"), indent=2)


if __name__ == "__main__":
    main()
