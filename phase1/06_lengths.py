"""STEP 9 - Sentence-length and word-length analysis with plots.

Sentence length = number of clean Kannada words in the sentence (also in aksharas).
Word length     = number of AKSHARAS (orthographic syllables), the unit a Kannada reader counts.
                  Unicode code points over-count: ಕ್ರಿ is ONE akshara but 4 code points (ಕ ್ ರ ಿ).
We report word length both per TOKEN (running text) and per TYPE (dictionary of distinct words),
and test Zipf's law of abbreviation (frequent words are shorter).

Outputs: phase1_output/figures/fig_sentence_length*.png, fig_word_length*.png, fig_abbreviation_law.png
         phase1_output/length_stats.json, tables/long_sentences_examples.txt, tables/longest_words.csv
"""

from __future__ import annotations

import csv
import json
import pickle
import random
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import regex  # noqa: E402

from common import CORPUS, FIG, OUT, SOURCE_NAMES, SOURCES, TAB, akshara_len, ensure_dirs  # noqa: E402
from plotstyle import setup_fonts  # noqa: E402

COLORS = {"ALL": "#1f3b73", "wiki": "#2a9d8f", "lit": "#e76f51", "web": "#8a5cf6"}
GRAPHEME = regex.compile(r"\X")


def describe(hist: Counter) -> dict:
    vals = np.array(sorted(hist.keys()), dtype=float)
    w = np.array([hist[int(v)] for v in vals], dtype=float)
    n = w.sum()
    mean = (vals * w).sum() / n
    sd = np.sqrt(((vals - mean) ** 2 * w).sum() / n)
    cum = np.cumsum(w) / n

    def q(p):
        return float(vals[np.searchsorted(cum, p)])
    return {"n": int(n), "mean": round(float(mean), 3), "median": q(0.5), "mode": int(vals[w.argmax()]),
            "sd": round(float(sd), 3), "min": int(vals[0]), "p5": q(.05), "p25": q(.25), "p75": q(.75),
            "p95": q(.95), "p99": q(.99), "max": int(vals[-1])}


def hist_plot(ax, hist: Counter, st: dict, clip: int, color: str, title: str, xlabel: str) -> None:
    xs = np.arange(0, clip + 1)
    ys = np.array([hist.get(int(x), 0) for x in xs], dtype=float)
    ys[-1] += sum(v for k, v in hist.items() if k > clip)
    ax.bar(xs, ys / ys.sum() * 100, width=0.9, color=color, alpha=.85)
    for key, ls in (("mean", "-"), ("median", "--"), ("p95", ":")):
        ax.axvline(min(st[key], clip), color="black", ls=ls, lw=1.2, label=f"{key} = {st[key]}")
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("% of items")
    ax.legend(fontsize=8)
    ax.grid(alpha=.25, axis="y")


def main() -> None:
    ensure_dirs()
    setup_fonts()
    rng = random.Random(3)
    # ---------------- sentence lengths
    sent_w = {s: Counter() for s in SOURCES}
    sent_a = {s: Counter() for s in SOURCES}
    long_ex, short_ex = [], []
    with (CORPUS / "sentences" / "sentences_with_source.tsv").open(encoding="utf-8") as f:
        for line in f:
            src, _, toks = line.rstrip("\n").partition("\t")
            words = toks.split()
            n = len(words)
            sent_w[src][n] += 1
            sent_a[src][sum(akshara_len(w) for w in words)] += 1
            if n > 80 and len(long_ex) < 400 and rng.random() < 0.05:
                long_ex.append((src, n, toks[:400]))
            if n == 2 and len(short_ex) < 100 and rng.random() < 0.002:
                short_ex.append((src, n, toks))
    all_w, all_a = Counter(), Counter()
    for s in SOURCES:
        all_w.update(sent_w[s])
        all_a.update(sent_a[s])
    st_sent = {"ALL_words": describe(all_w), "ALL_aksharas": describe(all_a),
               **{f"{s}_words": describe(sent_w[s]) for s in SOURCES}}
    st_sent["share_over_50_words_%"] = round(100 * sum(v for k, v in all_w.items() if k > 50) / sum(all_w.values()), 2)
    st_sent["share_over_100_words_%"] = round(100 * sum(v for k, v in all_w.items() if k > 100) / sum(all_w.values()), 3)

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    hist_plot(ax[0], all_w, st_sent["ALL_words"], 60, COLORS["ALL"],
              f"Sentence length in words (n = {st_sent['ALL_words']['n']:,} sentences)", "Words per sentence (last bar = 60+)")
    hist_plot(ax[1], all_a, st_sent["ALL_aksharas"], 250, "#457b9d",
              "Sentence length in aksharas", "Aksharas per sentence (last bar = 250+)")
    fig.tight_layout()
    fig.savefig(FIG / "fig_sentence_length.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.8))
    for s in SOURCES:
        xs = np.arange(1, 61)
        tot = sum(sent_w[s].values())
        ax.plot(xs, [100 * sent_w[s].get(int(x), 0) / tot for x in xs], color=COLORS[s], lw=2,
                label=f"{SOURCE_NAMES[s]} (mean {st_sent[s + '_words']['mean']:.1f}, median {st_sent[s + '_words']['median']:.0f})")
    ax.set_xlabel("Words per sentence")
    ax.set_ylabel("% of sentences")
    ax.set_title("Sentence-length distribution by source")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_sentence_length_by_source.png", dpi=160)
    plt.close(fig)

    # box plot by source (log scale)
    fig, ax = plt.subplots(figsize=(7, 4.2))
    data = []
    for s in SOURCES:
        arr = np.repeat(list(sent_w[s].keys()), list(sent_w[s].values()))
        data.append(rng.sample(list(arr), min(200000, len(arr))))
    ax.boxplot(data, showfliers=True, flierprops={"markersize": 1, "alpha": .2})
    ax.set_xticks(range(1, len(SOURCES) + 1))
    ax.set_xticklabels([SOURCE_NAMES[s] for s in SOURCES], fontsize=9)
    ax.set_yscale("log")
    ax.set_ylabel("Words per sentence (log)")
    ax.set_title("Sentence length by source (box = middle 50 %)")
    fig.tight_layout()
    fig.savefig(FIG / "fig_sentence_length_boxplot.png", dpi=160)
    plt.close(fig)

    with (TAB / "long_sentences_examples.txt").open("w", encoding="utf-8") as f:
        f.write("Random sample of 'sentences' longer than 80 words (to inspect what they really are)\n\n")
        for src, n, t in long_ex[:40]:
            f.write(f"[{src}] {n} words: {t} ...\n\n")
        f.write("\n\nRandom sample of 2-word sentences\n\n")
        for src, n, t in short_ex[:40]:
            f.write(f"[{src}] {t}\n")

    # ---------------- word lengths
    with (OUT / "_work" / "ALL_S8.pkl").open("rb") as fh:
        clean: Counter = pickle.load(fh)
    tok_len, type_len, tok_cp, tok_gr = Counter(), Counter(), Counter(), Counter()
    lens = {}
    for w, c in clean.items():
        a = akshara_len(w)
        lens[w] = a
        tok_len[a] += c
        type_len[a] += 1
        tok_cp[len(w)] += c
        tok_gr[len(GRAPHEME.findall(w))] += c
    st_word = {"token_aksharas": describe(tok_len), "type_aksharas": describe(type_len),
               "token_codepoints": describe(tok_cp), "token_graphemes": describe(tok_gr)}
    by_src = {}
    for s in SOURCES:
        with (OUT / "_work" / f"{s}_S8.pkl").open("rb") as fh:
            cs: Counter = pickle.load(fh)
        h = Counter()
        for w, c in cs.items():
            h[lens.get(w) or akshara_len(w)] += c
        by_src[s] = describe(h)
        del cs
    st_word["by_source_token_aksharas"] = by_src

    fig, ax = plt.subplots(1, 2, figsize=(13, 4.8))
    xs = np.arange(1, 16)
    t1 = sum(tok_len.values())
    t2 = sum(type_len.values())
    ax[0].bar(xs - 0.2, [100 * tok_len.get(int(x), 0) / t1 for x in xs], 0.4, color=COLORS["ALL"],
              label=f"tokens (running text) mean {st_word['token_aksharas']['mean']:.2f}")
    ax[0].bar(xs + 0.2, [100 * type_len.get(int(x), 0) / t2 for x in xs], 0.4, color="#f4a261",
              label=f"types (distinct words) mean {st_word['type_aksharas']['mean']:.2f}")
    ax[0].set_xticks(xs)
    ax[0].set_xlabel("Word length in aksharas")
    ax[0].set_ylabel("% of words")
    ax[0].set_title("Word length: tokens vs types")
    ax[0].legend(fontsize=8)
    ax[0].grid(alpha=.25, axis="y")
    xs2 = np.arange(1, 31)
    for h, lab, col in ((tok_len, "aksharas", COLORS["ALL"]), (tok_gr, "grapheme clusters", "#2a9d8f"),
                        (tok_cp, "Unicode code points", "#e76f51")):
        tot = sum(h.values())
        ax[1].plot(xs2, [100 * h.get(int(x), 0) / tot for x in xs2], lw=2, color=col,
                   label=f"{lab} (mean {describe(h)['mean']:.2f})")
    ax[1].set_xlabel("Word length (in the unit named in the legend)")
    ax[1].set_ylabel("% of tokens")
    ax[1].set_title("Same words, three ways of measuring length")
    ax[1].legend(fontsize=8)
    ax[1].grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(FIG / "fig_word_length.png", dpi=160)
    plt.close(fig)

    # law of abbreviation: mean length by frequency-rank band
    ranked = [w for w, _ in clean.most_common()]
    bands = [(1, 10), (11, 100), (101, 1000), (1001, 10000), (10001, 100000), (100001, 1000000), (1000001, len(ranked))]
    abbr_rows = []
    for lo, hi in bands:
        if lo > len(ranked):
            break
        ws = ranked[lo - 1:hi]
        abbr_rows.append({"rank_band": f"{lo:,}-{min(hi, len(ranked)):,}", "types": len(ws),
                          "mean_aksharas": round(float(np.mean([lens[w] for w in ws])), 2)})
    hap = [w for w, c in clean.items() if c == 1]
    st_word["abbreviation_law"] = abbr_rows
    st_word["mean_len_top100"] = abbr_rows[0]["mean_aksharas"] if abbr_rows else None
    st_word["mean_len_hapax"] = round(float(np.mean([lens[w] for w in hap])), 2)
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.bar(range(len(abbr_rows)), [r["mean_aksharas"] for r in abbr_rows], color=COLORS["ALL"])
    ax.set_xticks(range(len(abbr_rows)))
    ax.set_xticklabels([r["rank_band"] for r in abbr_rows], rotation=25, fontsize=8)
    for i, r in enumerate(abbr_rows):
        ax.text(i, r["mean_aksharas"] + .1, f"{r['mean_aksharas']:.2f}", ha="center", fontsize=8)
    ax.set_xlabel("Frequency rank band (1 = most frequent)")
    ax.set_ylabel("Mean word length (aksharas)")
    ax.set_title("Zipf's law of abbreviation: frequent words are shorter")
    fig.tight_layout()
    fig.savefig(FIG / "fig_abbreviation_law.png", dpi=160)
    plt.close(fig)

    longest = sorted((w for w, c in clean.items() if c >= 5), key=lambda w: -lens[w])[:40]
    with (TAB / "longest_words.csv").open("w", newline="", encoding="utf-8-sig") as f:
        wr = csv.writer(f)
        wr.writerow(["word", "aksharas", "codepoints", "frequency"])
        for w in longest:
            wr.writerow([w, lens[w], len(w), clean[w]])
    examples = {w: {"aksharas": lens.get(w) or akshara_len(w), "codepoints": len(w),
                    "graphemes": len(GRAPHEME.findall(w))} for w in ["ಕ್ರಿಕೆಟ್", "ಕನ್ನಡ", "ಮಾಡುತ್ತಿದ್ದರು", "ಸ್ತ್ರೀ", "ಮನೆಯಲ್ಲಿ"]}
    st_word["examples"] = examples

    out = {"sentence": st_sent, "word": st_word}
    (OUT / "length_stats.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), "utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
