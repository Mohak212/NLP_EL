"""STEP 8 - Segment paragraphs into sentences, one sentence per line.

Why this is not trivial in Kannada: modern Kannada ends sentences with '.', '?' and '!' (the danda
'।' / '॥' appears mostly in older verse). But '.' is ALSO used for
  * abbreviations        ಡಾ. (Dr.)  ಶ್ರೀ. (Sri)  ಕಿ.ಮೀ. (km)  ಕ್ರಿ.ಶ. (AD)  ಪು. (page)  ಇತ್ಯಾದಿ.
  * initials in names    ಕೆ.ಎಸ್. ನರಸಿಂಹಸ್ವಾಮಿ, ಯು. ಆರ್. ಅನಂತಮೂರ್ತಿ, ಎಚ್.ಡಿ. ದೇವೇಗೌಡ
  * decimals / dates     3.5, ೧೩.೫೬, 01.11.1956
  * list numbering       "1. ಮೊದಲನೆಯದಾಗಿ ..."
  * quoted speech        "ಹೌದು." ಎಂದನು.  ('"Yes." he said.') - the quotative verb (ಎಂದು/ಎಂದನು/ಅಂತ)
                         that follows the quote belongs to the same sentence
A naive splitter (split at every . ? ! । followed by a space) cuts all of these wrongly, e.g. it
splits a person's name in two - exactly the entities Phase-2 NER has to find.

We implement and compare:
  naive : split at [.?!।॥]+ followed by white space
  rules : like naive, but a '.' is NOT a boundary when the word before it is a known abbreviation,
          a chain of initials (every dot-separated part <= 2 aksharas), a 1-2 letter Latin initial,
          or a list number at the start of the paragraph. Decimals/dates are protected because the
          '.' is not followed by a space. Closing quotes/brackets stay with their sentence.

Outputs (corpus/sentences/ and phase1_output/):
  corpus/sentences/sentences.txt            one sentence per line (original text, punctuation kept)
  corpus/sentences/sentences_tokenized.txt  same sentences, clean Kannada tokens only (Phase-2 input)
  corpus/sentences/fragments.txt            units without a sentence-final mark (headings, list items, verse lines)
  phase1_output/segmentation_examples.txt   places where naive and rule-based disagree, by reason
  phase1_output/segmentation_eval_sample.tsv  random boundaries for manual precision checking
  phase1_output/segmentation_stats.json
"""

from __future__ import annotations

import hashlib
import json
import random
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import regex

from common import (CORPUS, HAS_DIGIT, drop_number_suffixes, OUT, PUNCT_RUN, PURE_KANNADA, ROOT, SOURCES, akshara_len, ensure_dirs,
                    is_valid_orthography)

ABBR_FILE = ROOT / "config" / "abbreviations_kn.txt"
EXTRA_ABBR = ["ಪು.", "ಪುಟ.", "ಸಂ.", "ಕ್ರಿ.ಶ.", "ಕ್ರಿ.ಪೂ.", "ಕಿ.ಮೀ.", "ಮೀ.", "ಸೆಂ.ಮೀ.", "ಮಿ.ಮೀ.", "ಕಿ.ಗ್ರಾಂ.", "ಗ್ರಾಂ.",
              "ಡಾ.", "ಶ್ರೀ.", "ಶ್ರೀಮತಿ.", "ಪ್ರೊ.", "ಸ್ವ.", "ಲೆ.", "ಕ.", "ಜ.", "ಫೆ.", "ಮಾ.", "ಏ.", "ಆ.", "ಸೆ.", "ಅ.", "ನ.", "ಡಿ.",
              "ರೂ.", "ನಂ.", "ಉದಾ.", "ಇತ್ಯಾದಿ.", "ಅಂ.", "ಸು.", "ಜಿ.", "ತಾ.", "ಗ್ರಾ.", "ಹೋ.", "ವಿ.ವಿ.", "ಮು.", "ಪ.", "ಪೂ."]
END_MARK = regex.compile(r"(?:\.\.\.|…|[.?!।॥]+)[\"'”’»)\]]*(?=\s|$)")
NAIVE = regex.compile(r"[.?!।॥]+(?=\s|$)")
LATIN_INITIAL = regex.compile(r"^[A-Za-z]{1,2}\.$")
NUM_ITEM = regex.compile(r"^(?:\d{1,3}|[೦-೯]{1,3}|[a-zA-Z]|[ಅ-ಔ])\.$")
QUOTATIVE = regex.compile(r"^(?:ಎಂ|ಎನ್ನ|ಎನಿ|ಎನು|ಅಂತ|ಎಂಬ)")
FINAL_PUNCT =regex.compile(r"[.?!।॥…][\"'”’»)\]]*$")


def load_abbr() -> set[str]:
    s = set(EXTRA_ABBR)
    for ln in ABBR_FILE.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            s.add(ln)
    return s


ABBR = load_abbr()
ABBR_LOWER = {a.lower() for a in ABBR}


def word_before(text: str, pos: int) -> str:
    i = pos
    while i > 0 and not text[i - 1].isspace():
        i -= 1
    return text[i:pos]


def why_not_boundary(text: str, m: regex.Match) -> str | None:
    """Return the reason a candidate '.' is NOT a sentence boundary, or None if it is one."""
    mark = m.group()
    if m.end() >= len(text.rstrip()):
        return None  # end of paragraph is always a boundary
    # Quoted speech followed by a quotative verb belongs to ONE sentence:
    #   "ಹೌದು." ಎಂದನು.   /   "ಬನ್ನಿ!" ಎಂದು ಕರೆದರು.   /   ... ಅಂತ ಹೇಳಿದರು.
    if mark[-1] in "\"'”’»" and QUOTATIVE.match(text[m.end():].lstrip()):
        return "quotation+quotative_verb"
    if not mark.startswith(".") or mark.startswith("..."):
        return None
    tok = word_before(text, m.start()).lstrip("\"'“‘(«[") + "."
    if tok in ABBR or tok.lower() in ABBR_LOWER:
        return "abbreviation"
    parts = [p for p in tok.split(".") if p]
    if parts and all(akshara_len(p) <= 2 and not HAS_DIGIT.search(p) for p in parts) and regex.search(r"\p{Script=Kannada}", tok):
        if len(parts) >= 2 or akshara_len(parts[0]) == 1 or parts[0].endswith("್"):
            return "initials"
    if LATIN_INITIAL.match(tok):
        return "latin_initial"
    if NUM_ITEM.match(tok) and text[: m.start()].strip() == tok[:-1]:
        return "list_numbering"
    nxt = text[m.end():].lstrip()
    if nxt[:1].islower() and nxt[:1].isascii():
        return "next_word_lowercase_latin"
    return None


def split_rules(text: str) -> tuple[list[str], list[tuple[str, int]]]:
    out, start, rejected = [], 0, []
    for m in END_MARK.finditer(text):
        reason = why_not_boundary(text, m)
        if reason:
            rejected.append((reason, m.start()))
            continue
        seg = text[start:m.end()].strip()
        if seg:
            out.append(seg)
        start = m.end()
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out, rejected


def split_naive(text: str) -> list[str]:
    out, start = [], 0
    for m in NAIVE.finditer(text):
        seg = text[start:m.end()].strip()
        if seg:
            out.append(seg)
        start = m.end()
    if text[start:].strip():
        out.append(text[start:].strip())
    return out


def clean_tokens(sent: str) -> list[str]:
    """Exactly the token-level cleaning of 03_clean.py (stages S5-S8)."""
    toks, _ = drop_number_suffixes(PUNCT_RUN.sub(" ", sent).split())
    return [t for t in toks if PURE_KANNADA.match(t) and is_valid_orthography(t)]


def process(src: str) -> dict:
    rng = random.Random(hash(src) % 1000)
    out_dir = CORPUS / "sentences" / "parts"
    out_dir.mkdir(parents=True, exist_ok=True)
    n_naive = n_rules = n_par = 0
    reasons = Counter()
    examples: dict[str, list[str]] = {}
    eval_rows = []
    with (CORPUS / "clean" / f"{src}.txt").open(encoding="utf-8") as fin, \
            (out_dir / f"{src}.tsv").open("w", encoding="utf-8", newline="\n") as fo:
        for line in fin:
            p = line.strip()
            if not p:
                continue
            n_par += 1
            naive = split_naive(p)
            rules, rejected = split_rules(p)
            n_naive += len(naive)
            n_rules += len(rules)
            for reason, pos in rejected:
                reasons[reason] += 1
                ex = examples.setdefault(reason, [])
                if len(ex) < 60 and rng.random() < 0.05:
                    ex.append(f"{p[max(0, pos-45):pos+1]} ⟂ {p[pos+1:pos+45]}")
            for s in rules:
                fo.write(f"{s}\t{' '.join(clean_tokens(s))}\n")
            if len(rules) > 1 and rng.random() < 0.002:
                k = rng.randrange(len(rules) - 1)
                eval_rows.append(("rules_boundary", src, rules[k][-60:], rules[k + 1][:60]))
            if rejected and rng.random() < 0.01:
                reason, pos = rng.choice(rejected)
                eval_rows.append((f"naive_only({reason})", src, p[max(0, pos-60):pos+1], p[pos+1:pos+61]))
    return {"src": src, "paragraphs": n_par, "naive_units": n_naive, "rule_units": n_rules,
            "rejected_by_reason": dict(reasons), "examples": examples, "eval": eval_rows}


def main() -> None:
    ensure_dirs()
    with Pool(len(SOURCES)) as pool:
        res = pool.map(process, SOURCES)
    sdir = CORPUS / "sentences"
    seen: set[bytes] = set()
    stats = {"per_source": {}, "dropped": Counter()}
    rng = random.Random(1)
    eval_rows = []
    with (sdir / "sentences.txt").open("w", encoding="utf-8", newline="\n") as fs, \
            (sdir / "sentences_tokenized.txt").open("w", encoding="utf-8", newline="\n") as ft, \
            (sdir / "fragments.txt").open("w", encoding="utf-8", newline="\n") as ff, \
            (sdir / "sentences_with_source.tsv").open("w", encoding="utf-8", newline="\n") as fw:
        for r in res:
            src = r["src"]
            kept = frag = dup = short = 0
            with (sdir / "parts" / f"{src}.tsv").open(encoding="utf-8") as fin:
                for line in fin:
                    sent, _, toks = line.rstrip("\n").partition("\t")
                    ntok = len(toks.split())
                    if not FINAL_PUNCT.search(sent):
                        frag += 1
                        ff.write(sent + "\n")
                        continue
                    if ntok < 2:
                        short += 1
                        continue
                    h = hashlib.blake2b(toks.encode("utf-8"), digest_size=10).digest()
                    if h in seen:
                        dup += 1
                        continue
                    seen.add(h)
                    kept += 1
                    fs.write(sent + "\n")
                    ft.write(toks + "\n")
                    fw.write(f"{src}\t{toks}\n")
            stats["per_source"][src] = {"paragraphs": r["paragraphs"], "naive_units": r["naive_units"],
                                        "rule_units": r["rule_units"], "sentences_kept": kept,
                                        "fragments_no_final_mark": frag, "too_short(<2 words)": short,
                                        "duplicates_removed": dup, "naive_splits_rejected": r["rejected_by_reason"]}
            eval_rows += r["eval"]
    tot = Counter()
    for s in stats["per_source"].values():
        for k, v in s.items():
            if isinstance(v, int):
                tot[k] += v
        for k, v in s["naive_splits_rejected"].items():
            tot["rejected:" + k] += v
    stats["total"] = dict(tot)
    del stats["dropped"]
    (OUT / "segmentation_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False), "utf-8")

    with (OUT / "segmentation_examples.txt").open("w", encoding="utf-8") as f:
        f.write("Places where the NAIVE splitter would cut but the RULE-BASED splitter does not.\n"
                "⟂ marks the naive (wrong) cut position.\n")
        for reason in sorted({k for r in res for k in r["examples"]}):
            f.write(f"\n===== {reason} =====\n")
            for r in res:
                for ex in r["examples"].get(reason, [])[:15]:
                    f.write(f"[{r['src']}] {ex}\n")
    rng.shuffle(eval_rows)
    with (OUT / "segmentation_eval_sample.tsv").open("w", encoding="utf-8") as f:
        f.write("type\tsource\tleft_context\tright_context\tcorrect?(y/n)\n")
        for row in sorted(eval_rows[:400], key=lambda x: x[0]):
            f.write("\t".join(x.replace("\t", " ") for x in row) + "\t\n")
    print(json.dumps(stats, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
