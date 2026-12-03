"""STEPS 4 & 5 - Type-token analysis, sorted frequency lists and coverage analysis.

Run on BOTH the raw first pass (S0, whitespace tokens) and the cleaned corpus (S8), so that the
effect of cleaning can be observed. Also: Zipf's law, Heaps' law (vocabulary growth), size-matched
comparison of the three sources, and a spelling-error estimate for the hapax legomena.

Outputs (phase1_output/):
  freq_clean.tsv                 EVERY clean type with frequency, sorted (the main deliverable of step 4)
  freq_raw_top20000.tsv          raw first-pass frequency list (top 20k)
  freq_clean_<src>.tsv           per-source clean frequency lists (top 20k)
  tables/typetoken_summary.csv, coverage_raw_vs_clean.csv, coverage_by_source.csv,
         top50_raw.csv, top50_clean.csv, heaps.csv, hapax_spelling_sample.tsv
  figures/fig_coverage.png, fig_zipf.png, fig_heaps.png, fig_freq_spectrum.png
"""

from __future__ import annotations

import csv
import json
import math
import pickle
import random
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from common import (CORPUS, FIG, OUT, SOURCE_NAMES, SOURCES, TAB, coverage_curve, coverage_table,  # noqa: E402
                    ensure_dirs, summary, write_freq)
from plotstyle import setup_fonts  # noqa: E402

WORK = OUT / "_work"
COLORS = {"ALL": "#1f3b73", "wiki": "#2a9d8f", "lit": "#e76f51", "web": "#8a5cf6", "raw": "#b0b0b0"}


def load(name: str) -> Counter:
    with (WORK / f"{name}.pkl").open("rb") as f:
        return pickle.load(f)


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def zipf_fit(counter: Counter, lo: int = 10, hi: int = 10000) -> tuple[float, float, float]:
    f = np.array(sorted(counter.values(), reverse=True), dtype=float)
    r = np.arange(1, len(f) + 1)
    sel = (r >= lo) & (r <= min(hi, len(f)))
    x, y = np.log10(r[sel]), np.log10(f[sel])
    slope, icpt = np.polyfit(x, y, 1)
    pred = slope * x + icpt
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return -slope, icpt, r2


def heaps_stream(src: str, step: int = 50_000):
    """Yield (tokens_seen, distinct_types) while reading the clean token file in document order."""
    seen, n = set(), 0
    out = []
    with (CORPUS / "clean" / f"{src}_tokens.txt").open(encoding="utf-8") as f:
        for line in f:
            for t in line.split():
                n += 1
                seen.add(t)
                if n % step == 0:
                    out.append((n, len(seen)))
    out.append((n, len(seen)))
    return out


def edits1_deletes(w: str) -> set[str]:
    return {w[:i] + w[i + 1:] for i in range(len(w))}


def main() -> None:
    ensure_dirs()
    setup_fonts()
    raw = load("ALL_S0")
    mid = load("ALL_S5")
    clean = load("ALL_S8")
    per_src = {s: load(f"{s}_S8") for s in SOURCES}
    per_src_raw = {s: load(f"{s}_S0") for s in SOURCES}

    # ---------------- type-token summary
    rows = []
    for label, c in [("RAW (whitespace, S0)", raw), ("after punctuation split (S5)", mid), ("CLEAN (S8)", clean)]:
        rows.append({"corpus": "ALL", "version": label, **summary(c)})
    for s in SOURCES:
        rows.append({"corpus": s, "version": "RAW (S0)", **summary(per_src_raw[s])})
        rows.append({"corpus": s, "version": "CLEAN (S8)", **summary(per_src[s])})
    write_csv(TAB / "typetoken_summary.csv", rows)

    # ---------------- sorted frequency lists
    write_freq(clean, OUT / "freq_clean.tsv")
    write_freq(raw, OUT / "freq_raw_top20000.tsv", limit=20000)
    for s in SOURCES:
        write_freq(per_src[s], OUT / f"freq_clean_{s}.tsv", limit=20000)
    n_raw, n_clean = sum(raw.values()), sum(clean.values())
    write_csv(TAB / "top50_raw.csv", [{"rank": i, "token": w, "freq": c, "pct": round(100 * c / n_raw, 3)}
                                      for i, (w, c) in enumerate(raw.most_common(50), 1)])
    write_csv(TAB / "top50_clean.csv", [{"rank": i, "word": w, "freq": c, "pct": round(100 * c / n_clean, 3)}
                                        for i, (w, c) in enumerate(clean.most_common(50), 1)])

    # ---------------- coverage
    cov_raw, cov_clean = coverage_table(raw), coverage_table(clean)
    write_csv(TAB / "coverage_raw_vs_clean.csv", [
        {"coverage_%": a["coverage_%"], "raw_types_needed": a["types_needed"], "raw_%_of_vocab": a["%_of_vocabulary"],
         "clean_types_needed": b["types_needed"], "clean_%_of_vocab": b["%_of_vocabulary"]}
        for a, b in zip(cov_raw, cov_clean)])
    cov_src = {s: coverage_table(per_src[s]) for s in SOURCES}
    write_csv(TAB / "coverage_by_source.csv", [
        {"coverage_%": cov_clean[i]["coverage_%"], "ALL": cov_clean[i]["types_needed"],
         **{s: cov_src[s][i]["types_needed"] for s in SOURCES}} for i in range(len(cov_clean))])

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for label, c, col, ls in [("Raw (whitespace tokens)", raw, COLORS["raw"], "--"), ("Clean", clean, COLORS["ALL"], "-")]:
        xs, ys = coverage_curve(c)
        axes[0].plot(xs, ys, ls, color=col, lw=2.2, label=label)
    for t in (10, 25, 50, 90, 95):
        k = next(r["types_needed"] for r in cov_clean if r["coverage_%"] == t)
        axes[0].plot([k], [t], "o", color=COLORS["ALL"])
        axes[0].annotate(f"{t}% → {k:,}", (k, t), textcoords="offset points", xytext=(6, -12), fontsize=9)
    axes[0].set_xscale("log")
    axes[0].set_xlabel("Number of most-frequent word types (log scale)")
    axes[0].set_ylabel("% of all tokens covered")
    axes[0].set_title("Coverage: raw vs clean corpus")
    axes[0].grid(alpha=.3, which="both")
    axes[0].legend(loc="lower right")
    for s in SOURCES:
        xs, ys = coverage_curve(per_src[s])
        axes[1].plot(xs, ys, color=COLORS[s], lw=2, label=SOURCE_NAMES[s])
    axes[1].set_xscale("log")
    axes[1].set_xlabel("Number of most-frequent word types (log scale)")
    axes[1].set_ylabel("% of tokens covered")
    axes[1].set_title("Coverage by source (clean)")
    axes[1].grid(alpha=.3, which="both")
    axes[1].legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "fig_coverage.png", dpi=160)
    plt.close(fig)

    # ---------------- Zipf
    zipf = {}
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for label, c, col in [("Raw", raw, COLORS["raw"]), ("Clean (all)", clean, COLORS["ALL"])] + \
            [(SOURCE_NAMES[s], per_src[s], COLORS[s]) for s in SOURCES]:
        f = np.array(sorted(c.values(), reverse=True))
        r = np.arange(1, len(f) + 1)
        idx = np.unique(np.logspace(0, math.log10(len(f)), 600).astype(int)) - 1
        ax.loglog(r[idx], f[idx], lw=1.8, color=col, label=label)
        s_, b_, r2 = zipf_fit(c)
        zipf[label] = {"s": round(s_, 4), "intercept": round(b_, 3), "R2": round(r2, 5)}
    f = np.array(sorted(clean.values(), reverse=True))
    r = np.arange(1, len(f) + 1)
    ax.loglog(r, f[0] / r, ":", color="black", lw=1, label="ideal Zipf  f ∝ 1/r")
    ax.set_xlabel("Rank (log)")
    ax.set_ylabel("Frequency (log)")
    ax.set_title(f"Zipf's law — clean corpus slope s = {zipf['Clean (all)']['s']:.3f} (R² = {zipf['Clean (all)']['R2']:.4f})")
    ax.grid(alpha=.3, which="both")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_zipf.png", dpi=160)
    plt.close(fig)

    # ---------------- frequency spectrum (how many types occur 1x, 2x, ...)
    spec = Counter(clean.values())
    spectrum = [{"frequency": k, "num_types": spec[k], "%_of_types": round(100 * spec[k] / len(clean), 2)}
                for k in range(1, 11)]
    spectrum.append({"frequency": ">10", "num_types": sum(v for k, v in spec.items() if k > 10),
                     "%_of_types": round(100 * sum(v for k, v in spec.items() if k > 10) / len(clean), 2)})
    write_csv(TAB / "frequency_spectrum.csv", spectrum)

    # ---------------- Heaps' law (vocabulary growth) + size-matched TTR
    heaps = {s: heaps_stream(s) for s in SOURCES}
    hrows, fits = [], {}
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for s in SOURCES:
        arr = np.array(heaps[s], dtype=float)
        ax.plot(arr[:, 0] / 1e6, arr[:, 1] / 1e3, color=COLORS[s], lw=2, label=SOURCE_NAMES[s])
        beta, logk = np.polyfit(np.log(arr[:, 0]), np.log(arr[:, 1]), 1)
        fits[s] = {"K": round(math.exp(logk), 3), "beta": round(beta, 4)}
        for n, v in heaps[s]:
            hrows.append({"source": s, "tokens": int(n), "types": int(v)})
    ax.set_xlabel("Tokens read (millions)")
    ax.set_ylabel("Distinct word types (thousands)")
    ax.set_title("Heaps' law: vocabulary keeps growing  V(n) = K·n^β")
    for s in SOURCES:
        ax.plot([], [], " ", label=f"{s}: β = {fits[s]['beta']}")
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "fig_heaps.png", dpi=160)
    plt.close(fig)
    write_csv(TAB / "heaps.csv", hrows)
    size_matched = {}
    for s in SOURCES:
        for target in (1_000_000, 5_000_000):
            v = next((vv for nn, vv in heaps[s] if nn >= target), None)
            if v:
                size_matched.setdefault(s, {})[f"types_in_first_{target//1_000_000}M_tokens"] = v
                size_matched[s][f"TTR_at_{target//1_000_000}M"] = round(v / target, 4)

    # ---------------- hapax: how many look like spelling errors?
    rng = random.Random(7)
    frequent = {w for w, c in clean.items() if c >= 20}
    del_index: dict[str, str] = {}
    for w in frequent:
        for d in edits1_deletes(w) | {w}:
            if d not in del_index or clean[w] > clean[del_index[d]]:
                del_index[d] = w
    hapax = [w for w, c in clean.items() if c == 1]
    sample = rng.sample(hapax, 3000)
    near = []
    for w in sample:
        best = None
        for d in edits1_deletes(w) | {w}:
            cand = del_index.get(d)
            if cand and cand != w and abs(len(cand) - len(w)) <= 1:
                if best is None or clean[cand] > clean[best]:
                    best = cand
        near.append((w, best, clean[best] if best else 0))
    n_near = sum(1 for _, b, _ in near if b)
    with (TAB / "hapax_spelling_sample.tsv").open("w", encoding="utf-8") as f:
        f.write("hapax_word\tclosest_frequent_word(1 edit)\tfreq_of_that_word\tmanual_verdict(typo/valid)\n")
        for w, b, c in near[:200]:
            f.write(f"{w}\t{b or ''}\t{c}\t\n")

    stats = {
        "summary_rows": rows,
        "coverage_raw": cov_raw, "coverage_clean": cov_clean,
        "coverage_by_source": {s: cov_src[s] for s in SOURCES},
        "zipf": zipf, "heaps": fits, "size_matched": size_matched,
        "frequency_spectrum": spectrum,
        "hapax_sample_size": len(sample), "hapax_with_1edit_frequent_neighbour": n_near,
        "hapax_with_1edit_frequent_neighbour_pct": round(100 * n_near / len(sample), 1),
        "top30_raw": raw.most_common(30), "top30_clean": clean.most_common(30),
        "top10_by_source": {s: per_src[s].most_common(10) for s in SOURCES},
    }
    (OUT / "analysis_stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False), "utf-8")
    print(json.dumps({k: stats[k] for k in ("zipf", "heaps", "size_matched", "hapax_with_1edit_frequent_neighbour_pct")},
                     indent=1, ensure_ascii=False))
    for r_ in rows:
        print(r_)
    print("coverage clean:", [(r_["coverage_%"], r_["types_needed"]) for r_ in cov_clean])
    print("coverage raw:  ", [(r_["coverage_%"], r_["types_needed"]) for r_ in cov_raw])


if __name__ == "__main__":
    main()
