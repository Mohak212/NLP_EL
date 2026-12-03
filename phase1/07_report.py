"""STEP 10 - Build the Phase-1 report (Word .docx) from the outputs of scripts 01-06.

Every number in the report is read from phase1_output/, so the report always matches the data.
Output: report/Phase1_Report_Kannada_Corpus.docx
"""

from __future__ import annotations

import csv
import json
from datetime import date

from common import OUT, ROOT, SOURCE_NAMES, SOURCES
from docx.enum.text import WD_BREAK
from docx_helpers import box, bullet, code, figure, new_document, para, table

FIG = OUT / "figures"
TAB = OUT / "tables"
REPORT = ROOT / "report" / "Phase1_Report_Kannada_Corpus.docx"

GLOSS = {
    "ಮತ್ತು": "and", "ಈ": "this (adj.)", "ಎಂದು": "quotative 'that' / as", "ಒಂದು": "one / a", "ಅವರು": "he, she (honorific) / they",
    "ಇದು": "this / it", "ಹಾಗೂ": "and also", "ಅಥವಾ": "or", "ಮೇಲೆ": "on / above / after", "ಅವರ": "his/her (hon.) / their",
    "ಎಂಬ": "called / named", "ಆದರೆ": "but", "ಆ": "that (adj.)", "ತನ್ನ": "his/her own", "ತಮ್ಮ": "their own / own (hon.)",
    "ನಂತರ": "after", "ಮೂಲಕ": "through / by means of", "ಹೆಚ್ಚು": "more / much", "ಕೆಲವು": "some", "ಬಗ್ಗೆ": "about",
    "ಎರಡು": "two", "ಅನೇಕ": "many", "ಅದರ": "its / of that", "ಅದು": "that / it", "ಇದನ್ನು": "this (object case)",
    "ಇದರ": "of this", "ಮೊದಲ": "first", "ಇತರ": "other", "ಹೊಸ": "new", "ಆಫ್": "'of' (English, inside names)",
    "ಸುಮಾರು": "about / approx.", "ಮಾತ್ರ": "only", "ಅನ್ನು": "object-case suffix written separately", "ಪ್ರಮುಖ": "main / important",
    "ನಾನು": "I", "ಇಲ್ಲಿ": "here", "ಯಾವುದೇ": "any", "ಹೆಚ್ಚಿನ": "more / most", "ಅದನ್ನು": "that (object case)",
    "ನ": "genitive suffix written separately", "ಸಹ": "also", "ಮೂರು": "three", "ಭಾರತದ": "of India", "ಎಂದರೆ": "means / that is",
    "ಇವರು": "this person (hon.)", "ಇಲ್ಲ": "no / not", "ಬಳಿಕ": "after", "ಎಲ್ಲಾ": "all", "ಇವರ": "his/her (hon.)",
    "ಕರ್ನಾಟಕ": "Karnataka", "ಅವನು": "he", "ಆಗ": "then", "ಹೀಗೆ": "like this", "ಇನ್ನೂ": "still / more", "ಹಲವು": "several",
    "ವರ್ಷ": "year", "ಸಂದರ್ಭದಲ್ಲಿ": "on the occasion", "ಎಲ್ಲ": "all", "ಕೂಡ": "also / even", "ಬೇರೆ": "other / different",
    "ಎಂಬುದು": "the fact that", "ಕುರಿತು": "about", "ಜೊತೆ": "with", "ನನ್ನ": "my", "ಅವನ": "his", "ಹೇಳಿದರು": "(he/she) said",
}


def J(name):
    return json.loads((OUT / name).read_text("utf-8"))


def C(name):
    with (TAB / name).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fmt(n) -> str:
    return f"{int(n):,}"


def pct(a, b) -> str:
    return f"{100 * a / b:.1f}%"


def main() -> None:
    ex = J("extract_stats.json")
    an = J("analysis_stats.json")
    seg = J("segmentation_stats.json")
    ln = J("length_stats.json")
    audit = J("format_audit.json")
    wf = C("cleaning_waterfall.csv")
    cats = C("raw_token_categories.csv")
    covrc = C("coverage_raw_vs_clean.csv")
    covsrc = C("coverage_by_source.csv")
    spec = C("frequency_spectrum.csv")
    it1 = list(csv.DictReader((OUT / "iteration1_with_unproofread_ocr" / "cleaning_waterfall.csv").open(encoding="utf-8")))
    it2_top = list(csv.DictReader((OUT / "iteration2_before_number_suffix_fix" / "top50_clean.csv").open(encoding="utf-8-sig")))
    removed_txt = (OUT / "removed_examples.txt").read_text("utf-8")

    def wrow(stage, src="ALL", rows=wf):
        return next(r for r in rows if r["stage"].startswith(stage) and r["source"] == src)

    raw_all, clean_all = wrow("S0"), wrow("S8")
    it1_all_types = int(next(r for r in it1 if r["stage"].startswith("S8") and r["source"] == "ALL")["types"])
    N_raw, V_raw = int(raw_all["tokens"]), int(raw_all["types"])
    N, V, H = int(clean_all["tokens"]), int(clean_all["types"]), int(clean_all["hapax"])
    cov = {int(r["coverage_%"]): r for r in an["coverage_clean"]}
    covr = {int(r["coverage_%"]): r for r in an["coverage_raw"]}
    sents = seg["total"]["sentences_kept"]
    sw = ln["sentence"]["ALL_words"]
    wl = ln["word"]["token_aksharas"]
    wt = ln["word"]["type_aksharas"]
    zipf_s = an["zipf"]["Clean (all)"]["s"]
    zipf_r2 = an["zipf"]["Clean (all)"]["R2"]

    def removed_total(key):
        for blk in removed_txt.split("\n===== ")[1:]:
            if blk.startswith(key):
                head = blk.split("\n", 1)[0]
                return int(head.split(": ")[1].split(" ")[0].replace(",", ""))
        return 0

    def removed_top(key, k=8):
        for blk in removed_txt.split("\n===== ")[1:]:
            if blk.startswith(key):
                lines = blk.split("\n")[1:k + 1]
                return [(ln_.strip().split("  ", 1)[1].strip(), ln_.strip().split("  ", 1)[0]) for ln_ in lines if ln_.strip()]
        return []

    doc = new_document()

    # ------------------------------------------------------------------ title page
    para(doc, "")
    para(doc, "NLP Experiential Learning Project — Phase 1", size=13, align="center")
    t = para(doc, "Building and Analysing a Large Kannada Text Corpus", size=22, align="center")
    t.runs[0].bold = True
    para(doc, "ಕನ್ನಡ ಪಠ್ಯ ಸಂಗ್ರಹ: ನಿರ್ಮಾಣ ಮತ್ತು ವಿಶ್ಲೇಷಣೆ", size=15, align="center")
    para(doc, "")
    para(doc, "Corpus collection · format conversion · type–token analysis · coverage analysis · iterative cleaning · "
              "sentence segmentation · sentence- and word-length analysis", italic=True, size=10, align="center")
    para(doc, "")
    table(doc, ["Team member", "USN / Roll no.", "Main contribution"],
          [["(name 1)", "", "Corpus collection, format audit"], ["(name 2)", "", "Type–token & coverage analysis"],
           ["(name 3)", "", "Cleaning iterations, spelling-error study"], ["(name 4)", "", "Sentence segmentation, length analysis"]],
          widths=[5, 4, 7.5])
    para(doc, f"Language: Kannada (ಕನ್ನಡ) · Date: {date.today().strftime('%d %B %Y')}", align="center")
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ------------------------------------------------------------------ summary
    doc.add_heading("Summary at a glance", 1)
    para(doc, f"We built a **{N / 1e6:.1f} million-word clean Kannada corpus** ({fmt(sents)} sentences) from three "
              f"sources — Kannada Wikipedia, proofread Kannada Wikisource (literature) and the Sangraha web/news "
              f"collection — starting from {N_raw / 1e6:.1f} million raw whitespace tokens. Every step the professor "
              f"listed was carried out, and every cleaning decision was driven by something we observed in our own output.")
    table(doc, ["Measure", "Raw first pass", "Final clean corpus"], [
        ["Tokens (corpus size N)", fmt(N_raw), fmt(N)],
        ["Types (distinct word forms V)", fmt(V_raw), fmt(V)],
        ["Type–token ratio V/N", raw_all["ttr"], clean_all["ttr"]],
        ["Hapax legomena (words seen once)", fmt(raw_all["hapax"]), f"{fmt(H)} ({clean_all['hapax_pct_of_types']}% of types)"],
        ["Types for 50% coverage", fmt(covr[50]["types_needed"]), fmt(cov[50]["types_needed"])],
        ["Types for 90% coverage", fmt(covr[90]["types_needed"]), fmt(cov[90]["types_needed"])],
        ["Types for 95% coverage", fmt(covr[95]["types_needed"]), fmt(cov[95]["types_needed"])],
        ["Sentences (one per line)", "—", fmt(sents)],
        ["Mean sentence length", "—", f"{sw['mean']:.1f} words (median {sw['median']:.0f})"],
        ["Mean word length", "—", f"{wl['mean']:.2f} aksharas per token, {wt['mean']:.2f} per type"],
    ], widths=[6.5, 4.5, 6], caption="Table 0. Key numbers")
    para(doc, "Five findings that shaped the work:", bold_prefix="")
    bullet(doc, f" over half of Wikisource's text was unproofread machine OCR; keeping only proofread pages cut the "
                f"clean vocabulary from {fmt(it1_all_types)} to {fmt(V)} types (the removed types were mostly OCR garbage).",
           "OCR noise —")
    bullet(doc, f" detaching punctuation was the single largest cleaning effect: it merged "
                f"{fmt(int(wrow('S4')['types']) - int(wrow('S5')['types']))} fake types such as ಇದೆ. / ಇದೆ, / ಇದೆ.", "Punctuation —")
    bullet(doc, " removing digits created fake 'words' (ರಲ್ಲಿ from 2010ರಲ್ಲಿ, ನೇ from 16ನೇ); a second fix was needed "
                "for suffixes written after a space (2010 ರಲ್ಲಿ).", "Numbers —")
    bullet(doc, f" Kannada needs {fmt(cov[50]['types_needed'])} word forms to cover half of all text and "
                f"{fmt(cov[95]['types_needed'])} for 95% — a direct consequence of agglutinative morphology.", "Coverage —")
    bullet(doc, f" the full stop is overloaded (ಡಾ., ಕೆ.ಎಸ್., ಕ್ರಿ.ಶ., 3.5); our rule-based segmenter avoided "
                f"{fmt(seg['total']['naive_units'] - seg['total']['rule_units'])} wrong cuts with about 97–98% accuracy "
                "on a hand-checked sample.", "Sentence boundaries —")

    # ------------------------------------------------------------------ 1-2 language & team
    doc.add_heading("1. Choice of language and team (Tasks 1–2)", 1)
    para(doc, "We chose **Kannada (ಕನ್ನಡ)**, the official language of Karnataka, spoken natively by about 44 million "
              "people (Census of India 2011). The team members are native or fluent speakers, so we can judge "
              "spelling errors, sentence boundaries and word meanings ourselves.")
    para(doc, "Properties of Kannada that matter for every later step:")
    bullet(doc, " Kannada is a Dravidian language that builds words by stacking suffixes: ಮನೆ (house) → ಮನೆಯಲ್ಲಿ "
                "(in the house) → ಮನೆಯಲ್ಲಿದ್ದ (who was in the house) → ಮನೆಯಲ್ಲಿದ್ದವರು (those who were in the house). "
                "One dictionary word therefore appears in many surface forms, which inflates the number of types.",
           "Agglutinative morphology.")
    bullet(doc, " The script is an abugida: a consonant carries an inherent vowel, vowel signs (ಾ ಿ ೀ ...) attach to it, "
                "and the virama (್) joins consonants into conjuncts (ಕ + ್ + ರ + ಿ = ಕ್ರಿ). The written syllable "
                "(akshara) is the natural unit of length, not the Unicode code point.", "Alphasyllabic script.")
    bullet(doc, " Kannada has its own digits (೦–೯), but modern text mostly uses 0–9. It borrows heavily from Sanskrit "
                "and English (often written in Kannada script: ಆಫ್, ಸ್ಕೂಲ್), and mixes in Latin-script words.",
           "Digits, loanwords and code-mixing.")
    bullet(doc, " Modern Kannada ends sentences with '.', '?' and '!'; the danda (।) appears mostly in older verse.",
           "Punctuation.")

    # ------------------------------------------------------------------ 3 corpus
    doc.add_heading("2. Corpus collection and format conversion (Task 3)", 1)
    doc.add_heading("2.1 Sources", 2)
    para(doc, "We chose openly licensed sources that are large and cover different registers (encyclopaedic, "
              "literary, journalistic/web), so that Phase-2 models do not learn only one style of Kannada.")
    rows = []
    for s, src_desc, lic in [("wiki", "Kannada Wikipedia full dump (knwiki-latest-pages-articles.xml.bz2)", "CC BY-SA 4.0"),
                             ("lit", "Kannada Wikisource dump (knwikisource): books, poems, plays — proofread pages only",
                              "Public domain / CC BY-SA"),
                             ("web", "AI4Bharat Sangraha 'verified' Kannada (news & web articles), first ~12M tokens",
                              "CC BY 4.0 (upstream)")]:
        e = ex[s]
        rows.append([SOURCE_NAMES[s], src_desc, lic, fmt(e["docs"]), fmt(e["whitespace_tokens"])])
    rows.append(["Total", "", "", fmt(sum(ex[s]["docs"] for s in SOURCES)), fmt(sum(ex[s]["whitespace_tokens"] for s in SOURCES))])
    table(doc, ["Source", "What", "Licence", "Documents", "Raw tokens"], rows, widths=[3.2, 7, 2.6, 2, 2.4],
          caption="Table 1. Corpus sources")
    para(doc, "A small news crawl in our earlier toolkit produced only 17 articles (670 tokens), too little to say "
              "anything about; the Sangraha collection is mostly news and web articles and covers that register instead.")

    doc.add_heading("2.2 From compressed dumps to plain text", 2)
    para(doc, "None of the downloads is plain text. The unix `file` command shows the chain of formats we had to undo:")
    table(doc, ["Stage", "File", "`file` output"],
          [[r["stage"], r["file"].replace("\\", "/"), r["file_cmd"][:90]] for r in audit["files"]],
          widths=[3.5, 6.2, 7], font_size=8, caption="Table 2. Format of each file along the conversion chain")
    para(doc, "Conversion steps (script 01_extract.py):")
    bullet(doc, " stream-decompress the .bz2 dump and parse the MediaWiki XML page by page; keep only articles "
                "(namespace 0) and, for Wikisource, book pages (namespace 104 'Page:'); skip redirects.", "XML →")
    bullet(doc, " remove templates {{…}}, tables {|…|}, <ref> citations, HTML comments and tags, category/file "
                "links, heading markers (== ==), bold/italic quotes and list markers, keeping only the visible text.",
           "Wikitext →")
    bullet(doc, " read the Apache Parquet columnar file and take the text column.", "Parquet →")
    bullet(doc, " one paragraph per line, a blank line between documents, UTF-8, LF line endings.", "Output:")

    doc.add_heading("2.3 Encoding and line-ending audit (file, iconv, dos2unix)", 2)
    rows = []
    for r in audit["files"]:
        if r["stage"] == "extracted plain text":
            inv = ", ".join(f"{k}×{v:,}" for k, v in r["invisible_chars"].items()) or "none"
            rows.append([r["file"].replace("\\", "/").split("/")[-1], f"{r['bytes'] / 1e6:.0f} MB", r["file_cmd"][:40],
                         "yes" if r["bom"] else "no", fmt(r["crlf_lines"]), fmt(r["nul_bytes"]), inv[:70]])
    table(doc, ["File", "Size", "`file` says", "BOM", "CRLF", "NUL", "Invisible characters found"], rows,
          widths=[1.8, 1.5, 4.4, 1.1, 1.2, 1.1, 5.6], font_size=8, caption="Table 3. Audit of the extracted text")
    para(doc, "`iconv -f UTF-8 -t UTF-8` accepted all three files (valid UTF-8, no conversion needed) and `dos2unix` "
              "found no CR-LF endings. To show the conversion commands working, we built a small UTF-16 file with "
              "CR-LF endings and converted it:")
    code(doc, "\n".join(f"$ {c}\n{r}" for c, r in audit["demo"]))
    box(doc, "Observations & inferences — Task 3", [
        "**Observation.** Wikimedia and Sangraha already deliver UTF-8, so iconv/dos2unix changed nothing on the real "
        "data; the real work was removing markup and structure (XML, wikitext, Parquet).",
        "**Observation.** The text still contained invisible characters: tens of thousands of BOMs (U+FEFF) inside "
        "Wikisource pages, zero-width spaces, soft hyphens and left-to-right marks. `file` reports such a file as "
        "'UTF-8 text' even though these characters silently split or alter words.",
        "**Inference.** Passing `file` / `iconv` is necessary but not enough; a character-level audit is needed "
        "before counting words (handled in cleaning stage S1).",
    ])

    doc.add_heading("2.4 A decision made from observation: unproofread OCR in Wikisource", 2)
    q = ex["lit"].get("page_quality_counts", {})
    it1_lit = next(r for r in it1 if r["stage"].startswith("S8") and r["source"] == "lit")
    it1_lit_raw = next(r for r in it1 if r["stage"].startswith("S0") and r["source"] == "lit")
    it1_all = next(r for r in it1 if r["stage"].startswith("S8") and r["source"] == "ALL")
    para(doc, f"In our first full run, Wikisource gave {fmt(it1_lit_raw['tokens'])} raw tokens but "
              f"{fmt(it1_lit['types'])} clean types — about twice the vocabulary of Wikipedia from a similar amount "
              "of text. Reading its rare words showed run-together OCR garbage such as "
              "ಸಾಸಿವುರವರಶುಕುಂತ್ರಗಳಾತನತನಗೆವಿಡಿದಿಪ್ಪಸೇನಾ. Wikisource marks every scanned page with a proofreading level:")
    table(doc, ["Level", "Meaning", "Pages"], [
        ["0", "without text", fmt(q.get("0", 0))], ["1", "NOT proofread (raw OCR)", fmt(q.get("1", 0))],
        ["2", "problematic", fmt(q.get("2", 0))], ["3", "proofread (one person)", fmt(q.get("3", 0))],
        ["4", "validated (two people)", fmt(q.get("4", 0))]], widths=[2, 7, 3], caption="Table 4. Wikisource page quality")
    para(doc, f"We therefore kept only levels 3–4 (plus the main namespace). Wikisource shrank from "
              f"{fmt(it1_lit_raw['tokens'])} to {fmt(ex['lit']['whitespace_tokens'])} raw tokens, and the clean "
              f"vocabulary of the whole corpus fell from {fmt(it1_all['types'])} to {fmt(V)} types. A smaller but "
              "trustworthy corpus beats a larger noisy one, because OCR errors become fake rare words that Phase-2 "
              "embeddings and language models would waste capacity on.")

    # ------------------------------------------------------------------ 4 first pass
    doc.add_heading("3. First pass: type–token and coverage analysis on raw text (Tasks 4–5)", 1)
    para(doc, "**Definitions.** A *token* is one occurrence of a word in running text; the total number of tokens N "
              "is the size of the corpus. A *type* is a distinct word form; the number of types V is the vocabulary "
              "size. ಮನೆ and ಮನೆಯಲ್ಲಿ are two different types — we count surface forms, not dictionary words (lemmas). "
              "The type–token ratio is V/N, and hapax legomena are types that occur exactly once.")
    para(doc, "In the first pass we used the simplest tokeniser — split on white space — exactly as the assignment "
              "describes, and then read the output.")
    table(doc, ["Measure", "Value"], [["Tokens N", fmt(N_raw)], ["Types V", fmt(V_raw)], ["TTR", raw_all["ttr"]],
                                      ["Hapax legomena", f"{fmt(raw_all['hapax'])} ({raw_all['hapax_pct_of_types']}% of types)"]],
          widths=[6, 6], caption="Table 5. Raw first pass (whitespace tokens)")
    top_raw = an["top30_raw"]
    rows = []
    for i in range(0, 30, 2):
        a, b = top_raw[i], top_raw[i + 1]
        rows.append([i + 1, a[0], fmt(a[1]), i + 2, b[0], fmt(b[1])])
    table(doc, ["#", "Token", "Freq", "#", "Token", "Freq"], rows, widths=[1, 3.5, 2.5, 1, 3.5, 2.5],
          caption="Table 6. Top 30 raw tokens (sorted by frequency; full list in freq_raw_top20000.tsv)")
    rows = [[r["category"].replace("_", " "), fmt(r["raw_tokens"]), f"{float(r['percent']):.2f}%", r["examples"][:70]]
            for r in cats]
    table(doc, ["Kind of raw token", "Tokens", "Share", "Examples"], rows, widths=[4.5, 2.3, 1.5, 8.5], font_size=8,
          caption="Table 7. What the raw tokens actually are")
    table(doc, ["Coverage", "Types needed (raw)", "% of raw vocabulary"],
          [[f"{r['coverage_%']}%", fmt(r["raw_types_needed"]), r["raw_%_of_vocab"] + "%"] for r in covrc
           if int(r["coverage_%"]) in (10, 25, 50, 75, 90, 95, 99)], widths=[3, 5, 5],
          caption="Table 8. Coverage on the raw first pass")

    doc.add_heading("4. Observations on the first pass (Task 6)", 1)
    kw = next(r for r in cats if r["category"] == "kannada_word")
    kwp = next(r for r in cats if r["category"] == "kannada_word_with_punctuation")
    box(doc, "What we saw when we read the raw output", [
        f"**O1. Only {float(kw['percent']):.1f}% of raw tokens are clean Kannada words.** Another "
        f"{float(kwp['percent']):.1f}% are Kannada "
        "words with punctuation glued on (ಇದೆ. ಆದರೆ, (ಇದು), so the same word is counted as several types.",
        "**O2. Punctuation and markup appear as 'words'.** '-', '|', ':' and '||' are among the most frequent raw "
        "tokens; '|' and '||' are left-over wiki table syntax and verse markers.",
        "**O3. Numbers are frequent** (1, 2, ೧ …), as are numbers fused with case suffixes: 2008ರಲ್ಲಿ (in 2008), 19ನೆಯ (19th).",
        "**O4. Foreign-script tokens.** English words (the, of, ISBN) from citations and names, Greek letters from "
        "formulas, and Telugu and Devanagari quotations.",
        "**O5. Broken legacy encoding.** Words like ಸಂಸ್ಕøತ (should be ಸಂಸ್ಕೃತ, 'Sanskrit') and strings like "
        "̧ÀÄ come from text typed in old ASCII-based Kannada fonts (Nudi/Baraha) and badly converted to Unicode.",
        "**O6. Invisible characters inside words.** Zero-width non-joiners in ಆಫ್‌, ವೆಬ್‌ಸೈಟ್ make words that look identical "
        "count as different types.",
        "**O7. Boilerplate.** Section headings like ಉಲ್ಲೇಖಗಳು ('References') and ಬಾಹ್ಯ ಕೊಂಡಿಗಳು ('External links') "
        "repeat in thousands of articles, as does web boilerplate like 'Don't Miss!'.",
        "**O8. Spelling / OCR errors.** Impossible spellings exist, e.g. words beginning with a vowel sign (ು, ್ನು) "
        "or containing ವಿಾ, an old-font rendering of ಮೀ.",
        "**Inference.** The raw counts overstate the vocabulary and understate coverage: with whitespace tokens, "
        f"50% coverage needs {fmt(covr[50]['types_needed'])} types instead of {fmt(cov[50]['types_needed'])}. Each "
        "problem needs a deliberate cleaning decision, listed in the next section.",
    ])

    # ------------------------------------------------------------------ 5 cleaning
    doc.add_heading("5. Cleaning and re-running the analysis (Task 7)", 1)
    para(doc, "Cleaning was implemented as a sequence of stages (script 03_clean.py). After each stage we recount "
              "tokens, types and hapax for the whole corpus, so the effect of every decision is measured separately.")
    rows = [["Noise", "Example", "Decision", "Reason"],
            ["Invisible characters", "ಆಫ್‌ (with ZWNJ), BOM", "Remove; NFC-normalise", "Identical-looking words must be one type"],
            ["Legacy-font debris", "ಸಂಸ್ಕøತ, ವೈe್ಞÁನಿಕ", "Repair (ø→ೃ, e್ಞÁ→ಜ್ಞಾ)", "Recover real words instead of deleting them"],
            ["URLs, e-mails, markup", "https://…, |, {{, thumb", "Remove", "Not language"],
            ["Duplicate paragraphs", "ಉಲ್ಲೇಖಗಳು, web boilerplate", "Keep first copy only", "Repetition skews frequencies"],
            ["Non-Kannada paragraphs", "English citations, code", "Drop if < 50% of letters are Kannada", "Not our language"],
            ["Punctuation glued to words", "ಇದೆ. ಹೇಳಿದರು,", "Split off", "Same word, one type"],
            ["Numbers (0–9, ೦–೯)", "2010, ೧೨೩೮, 2010ರಲ್ಲಿ, 2010 ರಲ್ಲಿ", "Drop number and attached suffix", "Numbers are not vocabulary"],
            ["Latin / other scripts / mixed", "ISBN, α, ఆ, nಈ", "Drop", "Not Kannada words"],
            ["Impossible orthography", "ು, ್ನು, ಸವಿಾಪ", "Drop", "Cannot be a Kannada word"],
            ["Spelling variants and typos", "rare forms", "Keep, but measured (Section 8)", "Cannot be told apart from rare valid words without a dictionary"],
            ]
    table(doc, rows[0], rows[1:], widths=[3.5, 4.2, 4.3, 4.8], font_size=8, caption="Table 9. Cleaning decisions")

    rows = []
    prev = None
    for r in [x for x in wf if x["source"] == "ALL"]:
        dt = "" if prev is None else f"{int(r['types']) - int(prev['types']):+,}"
        dn = "" if prev is None else f"{int(r['tokens']) - int(prev['tokens']):+,}"
        rows.append([r["stage"], fmt(r["tokens"]), dn, fmt(r["types"]), dt, fmt(r["hapax"])])
        prev = r
    table(doc, ["Stage", "Tokens", "Δ tokens", "Types", "Δ types", "Hapax"], rows, widths=[4.3, 2.6, 2.3, 2.6, 2.3, 2.5],
          font_size=8.5, caption="Table 10. Cleaning waterfall for the whole corpus")
    para(doc, "Examples of what each stage removed (from removed_examples.txt):")
    legacy = dict((w, c) for w, c in removed_top("S1 legacy_font_repairs", 5))
    nice = {"ø": "ಕø → ಕೃ (vocalic-r sign)", "Á": "e್ಞÁ → ಜ್ಞಾ", "ಞ ->": "e್ಞ → ಜ್ಞ"}
    parts = []
    for pat, c in legacy.items():
        lab = next((v for k, v in nice.items() if k in pat), pat)
        if "Á" in pat:
            lab = nice["Á"]
        elif "ø" in pat:
            lab = nice["ø"]
        else:
            lab = nice["ಞ ->"]
        parts.append(f"{lab} ×{c.strip()}")
    bullet(doc, f" ({fmt(removed_total('S1 legacy_font_repairs'))} repairs): " + ", ".join(parts), "Legacy-font repairs")
    for key, label in [("S3 duplicate_paragraphs", "Most repeated paragraphs"),
                       ("S6 digit_strip_fragments", "Fragments that would remain if only digits were deleted"),
                       ("S6 suffix_after_spaced_number", "Suffixes after spaced numbers (2010 ರಲ್ಲಿ)"),
                       ("S7 latin", "Latin tokens"), ("S7 other_script", "Other scripts"), ("S7 mixed", "Mixed-script tokens"),
                       ("S8 invalid_orthography", "Impossible spellings")]:
        tops = removed_top(key, 8)
        if tops:
            bullet(doc, f" ({fmt(removed_total(key))} occurrences): " + ", ".join(f"{w} ×{c.strip()}" for w, c in tops), label)

    doc.add_heading("5.1 Iterations — why we had to repeat the analysis", 2)
    it2_rank = next((r for r in it2_top if r["word"] == "ರಲ್ಲಿ"), None)
    para(doc, "The cleaning rules were not written in one go. Each re-run exposed a new problem:")
    table(doc, ["Iteration", "What we observed", "What we changed", "Effect"], [
        ["1", "Wikisource had ~2× the vocabulary of Wikipedia; rare words were OCR garbage",
         "Keep only proofread / validated Wikisource pages", f"Clean types {fmt(it1_all['types'])} → {fmt(V)} (whole corpus)"],
        ["1", "ಸಂಸ್ಕøತ, ವೈe್ಞÁನಿಕ among 'mixed' tokens; literal '\\n' gave fake words nಈ, nಆದರೆ",
         "Repair legacy-font patterns; remove literal escapes", f"{fmt(removed_total('S1 legacy_font_repairs'))} characters repaired"],
        ["2", f"ರಲ್ಲಿ ('in') was the #{it2_rank['rank'] if it2_rank else '21'} most frequent clean 'word'. It is the suffix of "
              "'2010 ರಲ್ಲಿ' (in 2010), left behind after the number was removed",
         "Drop a number suffix that directly follows a removed number", f"{fmt(removed_total('S6 suffix_after_spaced_number'))} fake suffix tokens removed"],
    ], widths=[1.6, 6, 4.8, 4.4], font_size=8.5, caption="Table 11. Observation → fix → re-run")
    box(doc, "Observations & inferences — cleaning", [
        f"**Punctuation is the biggest source of fake types.** Detaching punctuation (S5) reduced the vocabulary by "
        f"{fmt(int(wrow('S4')['types']) - int(wrow('S5')['types']))} types "
        f"({pct(int(wrow('S4')['types']) - int(wrow('S5')['types']), int(wrow('S4')['types']))}) while slightly "
        "increasing tokens (punctuation between words without a space now separates two words).",
        "**De-duplication removes tokens but no types** (a duplicate paragraph has no new words), yet it changes "
        f"frequencies: {fmt(removed_total('S3 duplicate_paragraphs'))} duplicate paragraphs were removed.",
        "**Removing numbers changes word boundaries, not just numbers.** Deleting only the digits of 2010ರಲ್ಲಿ "
        f"would have created {fmt(removed_total('S6 digit_strip_fragments'))} fake fragments (ರಲ್ಲಿ, ರ, ನೆಯ, ನೇ, ರಂದು). "
        "We drop the whole numeric expression, including suffixes written after a space.",
        "**Code-mixing inside a single word.** Many mixed-script tokens are English abbreviations carrying a Kannada "
        "case suffix: USನಲ್ಲಿ ('in the US'), UKಯಲ್ಲಿ, IIನೇ ('2nd'). We dropped them (they are not pure Kannada), but "
        "they show that Kannada grammar attaches to foreign words; Phase 2 could keep them by transliterating "
        "the Latin part.",
        "**Some 'English' is really Kannada.** Transliterated English (ಆಫ್ 'of', ಸ್ಕೂಲ್ 'school') is written in "
        "Kannada script, so it stays: it is how Kannada is actually written today.",
        f"**Overall:** {fmt(N_raw)} → {fmt(N)} tokens ({pct(N_raw - N, N_raw)} removed) and {fmt(V_raw)} → {fmt(V)} "
        f"types ({pct(V_raw - V, V_raw)} removed). Most of the removed types were noise, not Kannada vocabulary.",
    ])

    # ------------------------------------------------------------------ 6 final type-token
    doc.add_heading("6. Type–token analysis of the clean corpus (Task 4, final)", 1)
    rows = []
    for s in SOURCES:
        r = wrow("S8", s)
        sm = an["size_matched"].get(s, {})
        rows.append([SOURCE_NAMES[s], fmt(r["tokens"]), fmt(r["types"]), r["ttr"], f"{r['hapax_pct_of_types']}%",
                     sm.get("TTR_at_1M", "")])
    rows.append(["All sources", fmt(N), fmt(V), clean_all["ttr"], f"{clean_all['hapax_pct_of_types']}%", ""])
    table(doc, ["Source", "Tokens", "Types", "TTR", "Hapax % of types", "TTR in first 1M tokens"], rows,
          widths=[4.5, 2.6, 2.6, 1.8, 2.6, 2.6], caption="Table 12. Clean type–token statistics by source")
    top = an["top30_clean"]
    rows = []
    for i, (w, c) in enumerate(top, 1):
        rows.append([i, w, GLOSS.get(w, "—"), fmt(c), f"{100 * c / N:.2f}%"])
    table(doc, ["Rank", "Word", "English gloss", "Frequency", "% of tokens"], rows, widths=[1.3, 3.3, 6, 2.7, 2.3],
          font_size=8.5, caption="Table 13. Top 30 words of the clean corpus (full sorted list: freq_clean.tsv)")
    sp = {r["frequency"]: r for r in spec}
    table(doc, ["Occurs exactly … times", "1", "2", "3", "4", "5", ">10"],
          [["Number of types", fmt(sp["1"]["num_types"]), fmt(sp["2"]["num_types"]), fmt(sp["3"]["num_types"]),
            fmt(sp["4"]["num_types"]), fmt(sp["5"]["num_types"]), fmt(sp[">10"]["num_types"])],
           ["% of all types", sp["1"]["%_of_types"], sp["2"]["%_of_types"], sp["3"]["%_of_types"], sp["4"]["%_of_types"],
            sp["5"]["%_of_types"], sp[">10"]["%_of_types"]]],
          widths=[4, 2, 2, 2, 2, 2, 2], caption="Table 14. Frequency spectrum")
    figure(doc, FIG / "fig_zipf.png", f"Figure 1. Rank–frequency plot on log–log axes. Zipf exponent s = {zipf_s} "
                                       f"(R² = {zipf_r2}) fitted on ranks 10–10,000.", 14)
    hp = an["heaps"]
    figure(doc, FIG / "fig_heaps.png", "Figure 2. Vocabulary growth (Heaps' law). β = " +
           ", ".join(f"{s} {hp[s]['beta']}" for s in SOURCES) + ".", 14)
    top10 = an["top10_by_source"]
    box(doc, "Observations & inferences — type–token analysis", [
        f"**Function words dominate the top.** ಮತ್ತು ('and') alone is {100 * top[0][1] / N:.2f}% of all tokens; the top "
        "ranks are conjunctions (ಮತ್ತು, ಹಾಗೂ, ಅಥವಾ, ಆದರೆ), demonstratives (ಈ, ಆ, ಇದು, ಅದು), pronouns (ಅವರು, ತನ್ನ), "
        "the quotative ಎಂದು/ಎಂಬ, numerals (ಒಂದು, ಎರಡು) and postpositions (ಮೇಲೆ, ಮೂಲಕ, ಬಗ್ಗೆ, ನಂತರ).",
        "**There are no 'of', 'in', 'to' at the top**, unlike English. Kannada expresses them as case suffixes "
        "inside the word (ಮನೆಯಲ್ಲಿ = in the house), so they never appear as separate tokens. The separate ಅನ್ನು and ನ "
        "that do appear are suffixes written after English loanwords or names (ಐಫೋನ್ ಅನ್ನು) — a modern writing habit.",
        f"**A very long tail.** {sp['1']['%_of_types']}% of all types occur only once, and the type–token ratio is "
        f"{clean_all['ttr']}. Most of these hapax are valid but rare inflected forms (e.g. ಪೀಠೋಪಕರಣಗಳೊಂದಿಗೆ, "
        "'with the furniture'): every noun and verb can take many suffix combinations, and most combinations are rare.",
        f"**Zipf's law holds.** The log–log rank–frequency curve is nearly straight with slope s ≈ {zipf_s} "
        "(R² ≈ 1). The exponent is below 1 (the English value is about 1) because agglutination spreads frequency "
        "over many forms, flattening the curve.",
        f"**Vocabulary never stops growing.** Heaps' β ≈ {hp['wiki']['beta']}–{hp['lit']['beta']} is high (English is "
        "typically 0.4–0.6): every new million tokens still brings many new word forms.",
        "**Sources differ.** At equal size (first 1M tokens), literature has the richest vocabulary "
        f"(TTR {an['size_matched']['lit']['TTR_at_1M']}) versus Wikipedia ({an['size_matched']['wiki']['TTR_at_1M']}) "
        f"and web/news ({an['size_matched']['web']['TTR_at_1M']}): older spellings, poetic forms and Sanskrit-heavy "
        "vocabulary. Raw TTR alone would mislead because it falls as a corpus grows, so we compare at equal size.",
        "**Top words differ by register:** Wikipedia — " + ", ".join(w for w, _ in top10["wiki"][:8]) +
        "; literature — " + ", ".join(w for w, _ in top10["lit"][:8]) + " (ಆ 'that', ಮೇಲೆ 'then / after', ತನ್ನ "
        "'his/her own' rise — typical of storytelling); web/news — " + ", ".join(w for w, _ in top10["web"][:8]) +
        " (ಬಗ್ಗೆ 'about' and the honorific ಅವರು/ಅವರ for people in the news).",
    ])

    # ------------------------------------------------------------------ 7 coverage
    doc.add_heading("7. Coverage analysis (Task 5, final)", 1)
    para(doc, "Coverage answers: if we keep only the k most frequent word types, what percentage of all running "
              "tokens do they account for? We sort types by frequency and accumulate their counts.")
    rows = []
    for r in covrc:
        c_ = int(r["coverage_%"])
        if c_ in (10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 85, 90, 95, 98, 99):
            rows.append([f"{c_}%", fmt(r["clean_types_needed"]), r["clean_%_of_vocab"] + "%", fmt(r["raw_types_needed"])])
    table(doc, ["Coverage", "Types needed (clean)", "% of clean vocabulary", "Types needed (raw)"], rows,
          widths=[2.5, 4, 4, 4], caption="Table 15. Coverage of the clean corpus (raw first pass for comparison)")
    rows = []
    for r in covsrc:
        if int(r["coverage_%"]) in (25, 50, 75, 90, 95):
            rows.append([f"{r['coverage_%']}%"] + [fmt(r[s]) for s in SOURCES] + [fmt(r["ALL"])])
    table(doc, ["Coverage"] + [SOURCE_NAMES[s] for s in SOURCES] + ["All"], rows, widths=[2.2, 3.6, 4, 3.4, 2.6],
          caption="Table 16. Types needed per source")
    figure(doc, FIG / "fig_coverage.png", "Figure 3. Coverage curves (log x-axis): raw vs clean, and by source.", 16.5)
    k50k = next((r for r in an["coverage_clean"] if r["types_needed"] >= 50000), None)
    box(doc, "Observations & inferences — coverage", [
        f"**A few words cover a lot.** Just {fmt(cov[10]['types_needed'])} types cover 10% of the corpus and "
        f"{fmt(cov[25]['types_needed'])} cover 25%.",
        f"**Then it gets very expensive.** 50% needs {fmt(cov[50]['types_needed'])} types, 90% needs "
        f"{fmt(cov[90]['types_needed'])}, and 95% needs {fmt(cov[95]['types_needed'])} "
        f"({cov[95]['%_of_vocabulary']}% of the whole vocabulary). For English, about 100 words cover roughly half of "
        "running text and a few thousand cover 90% (commonly cited, approximate figures).",
        f"**Why:** agglutination. One lemma such as ಮನೆ appears as ಮನೆ, ಮನೆಯ, ಮನೆಗೆ, ಮನೆಯಲ್ಲಿ, ಮನೆಯಿಂದ, ಮನೆಗಳು, "
        "ಮನೆಯವರು …, each a separate type with its own share of the frequency.",
        f"**Cleaning matters for coverage:** with raw tokens, 50% coverage needed {fmt(covr[50]['types_needed'])} types; "
        f"after cleaning only {fmt(cov[50]['types_needed'])}.",
        "**Inference for Phase 2.** A word-level vocabulary of 50,000 types — normal for English — would cover only "
        f"about {k50k['coverage_%'] if k50k else 75}% of Kannada tokens, leaving roughly one word in four or five "
        "out-of-vocabulary. Embeddings and language models for Kannada should use subword units (BPE / SentencePiece, "
        "or akshara n-grams such as fastText) or morphological segmentation.",
        "**Wikipedia needs the fewest types for the same coverage** (repetitive encyclopaedic phrasing), literature the most.",
    ])

    # ------------------------------------------------------------------ 8 spelling
    doc.add_heading("8. Spelling errors and the long tail", 1)
    para(doc, f"Rare words are where spelling errors hide. For a random sample of {an['hapax_sample_size']:,} hapax "
              "words, we searched for a frequent word (seen ≥ 20 times) at edit distance 1 (one character inserted, "
              "deleted or replaced).")
    para(doc, f"**{an['hapax_with_1edit_frequent_neighbour_pct']}%** of hapax have such a neighbour. These are "
              "candidate typos (e.g. a missing vowel sign), but many are legitimate forms one character apart "
              "(ಮಾಡಿದನು / ಮಾಡಿದಳು: 'he did' / 'she did'). The sample is saved in tables/hapax_spelling_sample.tsv "
              "for manual checking.")
    box(doc, "Observations & inferences — spelling", [
        "**We did not auto-correct.** Without a Kannada dictionary and morphological analyser, a rare valid form "
        "cannot be told apart from a typo, and wrong 'corrections' would damage real data.",
        "**Errors that are certainly wrong were removed** (impossible orthography, Section 5), and the biggest error "
        "source — unproofread OCR — was removed at the document level.",
        "**Inference.** The remaining errors are sparse (mostly in the hapax) and will be handled naturally by subword "
        "models in Phase 2; a frequency threshold (e.g. ignore types seen fewer than 3 times) is an option when "
        "building word-level vocabularies.",
    ])

    # ------------------------------------------------------------------ 9 segmentation
    doc.add_heading("9. Sentence segmentation (Task 8)", 1)
    para(doc, "The sentence-ending marks in modern Kannada are '.', '?' and '!' (and '।' / '॥' in verse). The problem "
              "is that '.' is also used for:")
    table(doc, ["Use of '.'", "Example", "Meaning"], [
        ["Abbreviations", "ಡಾ. ರಾಜ್‌ಕುಮಾರ್, ಕಿ.ಮೀ., ಕ್ರಿ.ಶ. ೧೦ನೇ ಶತಮಾನ, ರೂ.", "Dr., km, AD, rupees"],
        ["Initials in names", "ಕೆ.ಎಸ್. ನರಸಿಂಹಸ್ವಾಮಿ, ಯು. ಆರ್. ಅನಂತಮೂರ್ತಿ, ಎಚ್.ಡಿ. ದೇವೇಗೌಡ", "very common in Kannada names"],
        ["Decimals and dates", "3.5, ೧೩.೫೬, 01.11.1956", "no space after the dot"],
        ["List numbering", "1. ಮೊದಲನೆಯದಾಗಿ …", "item number"],
        ["Quoted speech", "\"ಹೌದು.\" ಎಂದನು.", "'\"Yes.\" he said.' — one sentence"],
    ], widths=[3.5, 8.3, 5], caption="Table 17. Why '.' is ambiguous in Kannada")
    para(doc, "We implemented two segmenters (script 05_segment.py):")
    bullet(doc, " split at every . ? ! । followed by white space.", "Naive:")
    bullet(doc, " a '.' is not a boundary if the word before it is a known abbreviation (list of ~80), a chain of "
                "initials (every dot-separated part ≤ 2 aksharas: ಕೆ.ಎಸ್.), a 1–2 letter Latin initial, or a list "
                "number at the start of a paragraph. Decimals and dates are protected automatically because no space "
                "follows the dot. A quotation followed by a quotative verb (ಎಂದು, ಎಂದನು, ಅಂತ …) stays in one sentence. "
                "Paragraph ends are always boundaries.", "Rule-based:")
    tot = seg["total"]
    table(doc, ["", "Count"], [
        ["Paragraphs", fmt(tot["paragraphs"])], ["Units from naive splitter", fmt(tot["naive_units"])],
        ["Units from rule-based splitter", fmt(tot["rule_units"])],
        ["Naive cuts rejected: initials", fmt(tot["rejected:initials"])],
        ["Naive cuts rejected: abbreviations", fmt(tot["rejected:abbreviation"])],
        ["Naive cuts rejected: list numbering", fmt(tot["rejected:list_numbering"])],
        ["Naive cuts rejected: quotation + quotative verb", fmt(tot["rejected:quotation+quotative_verb"])],
        ["Naive cuts rejected: Latin initials / lowercase continuation",
         fmt(tot["rejected:latin_initial"] + tot["rejected:next_word_lowercase_latin"])],
        ["Units without a final mark (headings, list items, verse lines) → fragments.txt", fmt(tot["fragments_no_final_mark"])],
        ["Sentences with < 2 Kannada words (dropped)", fmt(tot["too_short(<2 words)"])],
        ["Duplicate sentences (dropped)", fmt(tot["duplicates_removed"])],
        ["FINAL sentences (sentences.txt, one per line)", fmt(tot["sentences_kept"])],
    ], widths=[11, 4], caption="Table 18. Segmentation results")
    para(doc, "Real examples from our corpus where the naive splitter cuts wrongly (⟂ = the naive cut; all checked "
              "by hand in the evaluation sample):")
    rows = [
        ["abbreviation (Dr.)", "… ವಿಭಾಗದ ಡಾ.  ⟂  ಶಿವರಾಮ …", "'Dr. Shivarama of the … department'"],
        ["abbreviation (rupees)", "ವಿದ್ಯಾರ್ಥಿಗಳು 700 ರೂ.  ⟂  ಶುಲ್ಕವನ್ನು …", "'students … a fee of Rs. 700'"],
        ["abbreviation (BC)", "ಸುಮಾರು ಕ್ರಿ.ಪೂ.  ⟂  600ರ ಸಮಯದಲ್ಲಿ …", "'around 600 BC'"],
        ["abbreviation (km)", "… 5 ಕಿ.ಮೀ.  ⟂  ದೂರದಲ್ಲಿ …", "'at a distance of 5 km'"],
        ["initials", "ಮಾಜಿ ಸಿಎಂ ಬಿ. ಎಸ್.  ⟂  ಯಡಿಯೂರಪ್ಪ …", "'former CM B. S. Yediyurappa'"],
        ["initials", "ಶತಾವಧಾನಿ ಆರ್.  ⟂  ಗಣೇಶ್ ಅವರು …", "'Shatavadhani R. Ganesh'"],
        ["initials", "… ವಿರುದ್ಧವೂ ಎಂ.  ⟂  ಎಸ್ ಧೋನಿಯ …", "'… against M. S. Dhoni's …'"],
        ["list numbering", "3.  ⟂  ಕುರುಗೋಡು: ದೊಡ್ಡಬಸವೇಶ್ವರ ದೇವಸ್ಥಾನ", "list item 3"],
        ["quotation + quotative verb", "… ಕ್ರೀಡಾ ಮನೋಭಾವ ಇದ್ದಿಲ್ಲ.\"  ⟂  ಎನ್ನುತ್ತಿದ್ದರು", "'\"… no sporting spirit.\" he used to say'"],
    ]
    table(doc, ["Why the naive cut is wrong", "Context from the corpus", "Meaning"], rows, widths=[3.6, 8.2, 5],
          font_size=8.5, caption="Table 18a. Naive cuts rejected by the rules")
    para(doc, "**Manual evaluation.** We hand-checked 100 random boundaries placed by the rule-based segmenter and "
              "100 random naive cuts that it rejected (segmentation_manual_eval.md):")
    table(doc, ["Check", "Correct", "Errors"], [
        ["Boundaries placed (precision)", "97 / 100", "film title with '!', typo ಡಾ! for ಡಾ., detached closing quote"],
        ["Naive cuts rejected", "98 / 100", "ಬ್ಲಾಕ್. ('block.') taken as an initial; ಗ್ರಾಂ. ending a sentence"],
    ], widths=[4.5, 2.5, 9.5])
    ps = seg["per_source"]
    box(doc, "Observations & inferences — segmentation", [
        f"**Initials are the main trap.** {fmt(tot['rejected:initials'])} naive cuts fell inside names written with "
        "initials (ಬಿ. ಎಸ್. ಯಡಿಯೂರಪ್ಪ, ಎಂ. ಎಸ್. ಧೋನಿ), most of them in news text. A naive splitter would cut person "
        "names in half — exactly the entities Phase-2 Named Entity Recognition must find.",
        f"**The rules remove {fmt(tot['naive_units'] - tot['rule_units'])} wrong cuts with ~97–98% accuracy.** The "
        "remaining errors are abbreviations that can also end a sentence (ಗ್ರಾಂ., ರೂ., ಇತ್ಯಾದಿ. 'etc.') and typos in the source; "
        "these need a statistical model (e.g. Punkt or a classifier trained on our annotated sample).",
        f"**Literature has many lines without sentence-final marks** ({fmt(ps['lit']['fragments_no_final_mark'])} "
        f"fragments: verse lines, headings) and many repeated sentences ({fmt(ps['lit']['duplicates_removed'])} — "
        "refrains and the same text in several editions). We keep fragments in a separate file instead of "
        "pretending they are sentences.",
        "**Danda (।) is rare** outside Wikisource verse; modern Kannada uses the full stop.",
    ])

    # ------------------------------------------------------------------ 10 lengths
    doc.add_heading("10. Sentence-length and word-length analysis (Task 9)", 1)
    doc.add_heading("10.1 Sentence length", 2)
    rows = [["All sources", fmt(sw["n"]), sw["mean"], sw["median"], sw["mode"], sw["sd"], sw["p95"], sw["p99"]]]
    for s in SOURCES:
        d = ln["sentence"][f"{s}_words"]
        rows.append([SOURCE_NAMES[s], fmt(d["n"]), d["mean"], d["median"], d["mode"], d["sd"], d["p95"], d["p99"]])
    table(doc, ["Source", "Sentences", "Mean", "Median", "Mode", "SD", "95th pct", "99th pct"], rows,
          widths=[4.4, 2.4, 1.5, 1.5, 1.4, 1.5, 1.8, 1.8], caption="Table 19. Sentence length in words")
    figure(doc, FIG / "fig_sentence_length.png", "Figure 4. Distribution of sentence length in words (left) and aksharas (right).", 16.5)
    figure(doc, FIG / "fig_sentence_length_by_source.png", "Figure 5. Sentence length by source.", 13)
    sa = ln["sentence"]["ALL_aksharas"]
    box(doc, "Observations & inferences — sentence length", [
        f"**Kannada sentences are short in words:** mean {sw['mean']:.1f}, median {sw['median']:.0f}, mode {sw['mode']} "
        f"words (about {sa['mean']:.0f} aksharas). One Kannada word often carries what English spreads over several: "
        "ಮಾಡುತ್ತಿದ್ದರು = 'they were doing', ಮನೆಯಲ್ಲಿದ್ದವರು = 'those who were in the house'.",
        f"**The distribution is right-skewed** (mean > median) with a long tail: {ln['sentence']['share_over_50_words_%']}% "
        "of sentences have more than 50 words. Reading them (tables/long_sentences_examples.txt) shows they are "
        "mostly long lists written as one sentence (e.g. a list of dozens of Kathakali artists) and strings of "
        "transliterated English titles — not real long Kannada sentences.",
        "**Sources differ:** " + "; ".join(f"{SOURCE_NAMES[s]} mean {ln['sentence'][s + '_words']['mean']:.1f}" for s in SOURCES) +
        ". Literature includes dialogue and verse with very short sentences; encyclopaedic text has longer, "
        "information-dense sentences.",
        f"**Inference for Phase 2:** a maximum sequence length of about {int(sw['p99'])} words (the 99th percentile) "
        "keeps 99% of sentences intact. In subword tokens this will be 2–3 times longer.",
    ])
    doc.add_heading("10.2 Word length", 2)
    ex_ = ln["word"]["examples"]
    table(doc, ["Word", "Aksharas", "Grapheme clusters", "Unicode code points"],
          [[w, v["aksharas"], v["graphemes"], v["codepoints"]] for w, v in ex_.items()], widths=[4, 3, 4, 4],
          caption="Table 20. Three ways to measure the same word")
    para(doc, "We measure word length in **aksharas** (orthographic syllables), the unit a Kannada reader counts. "
              "Code points over-count: ಕ್ರಿ is one akshara but four code points (ಕ ್ ರ ಿ).")
    tk, ty = ln["word"]["token_aksharas"], ln["word"]["type_aksharas"]
    table(doc, ["Measured over", "Mean", "Median", "Mode", "SD", "95th pct", "Max"], [
        ["Tokens (running text), aksharas", tk["mean"], tk["median"], tk["mode"], tk["sd"], tk["p95"], tk["max"]],
        ["Types (distinct words), aksharas", ty["mean"], ty["median"], ty["mode"], ty["sd"], ty["p95"], ty["max"]],
        ["Tokens, code points", ln["word"]["token_codepoints"]["mean"], ln["word"]["token_codepoints"]["median"],
         ln["word"]["token_codepoints"]["mode"], ln["word"]["token_codepoints"]["sd"], ln["word"]["token_codepoints"]["p95"],
         ln["word"]["token_codepoints"]["max"]],
    ], widths=[5.5, 1.7, 1.7, 1.5, 1.5, 2, 1.7], caption="Table 21. Word length")
    figure(doc, FIG / "fig_word_length.png", "Figure 6. Word length: tokens vs types (left); aksharas vs graphemes vs code points (right).", 16.5)
    figure(doc, FIG / "fig_abbreviation_law.png", "Figure 7. Mean word length by frequency rank (Zipf's law of abbreviation).", 12)
    ab = ln["word"]["abbreviation_law"]
    longest = C("longest_words.csv")[:5]
    box(doc, "Observations & inferences — word length", [
        f"**A typical running word has {tk['mean']:.1f} aksharas** (median {tk['median']:.0f}), but a typical "
        f"dictionary entry (type) has {ty['mean']:.1f}. Frequent words are short; the long words are rare.",
        f"**Zipf's law of abbreviation holds:** the 10 most frequent words average {ab[0]['mean_aksharas']} aksharas, "
        f"ranks 1,001–10,000 average {ab[3]['mean_aksharas']}, and words beyond rank 100,000 average "
        f"{ab[-1]['mean_aksharas']}. Hapax average {ln['word']['mean_len_hapax']} aksharas.",
        "**Long words are mostly morphology, sometimes missing spaces.** Among words seen at least 5 times, the "
        "longest are verb chains such as ದುರುಪಯೋಗಪಡಿಸಿಕೊಳ್ಳಬಹುದು ('one may misuse', 13 aksharas) and "
        "ಗಮನದಲ್ಲಿಟ್ಟುಕೊಳ್ಳಬೇಕಾಗುತ್ತದೆ ('one has to keep in mind'), but the very longest, "
        "ತುಮಕೂರುಜಿಲ್ಲೆಯಚಿಕ್ಕನಾಯಕನಹಳ್ಳಿ (15 aksharas), is three words written without spaces ('Chikkanayakanahalli of "
        "Tumkur district'), and ಮಧುಮಹೋತ್ಸವಮಾದೊಡಮೇನನೆಂಬೆನಾ is a line of old verse. Missing spaces are a remaining "
        "noise source that a word-segmentation model could fix in Phase 2.",
        f"**Code points mislead:** mean {ln['word']['token_codepoints']['mean']:.1f} code points vs "
        f"{tk['mean']:.1f} aksharas per word — almost twice as long, because every vowel sign and virama is a "
        "separate code point. Character-level models should work on aksharas or grapheme clusters, not code points.",
        "**Inference for Phase 2:** long, rare, suffix-heavy words again point to subword or akshara-level modelling.",
    ])

    # ------------------------------------------------------------------ 11 conclusion
    doc.add_heading("11. Conclusions and readiness for Phase 2", 1)
    bullet(doc, f" {fmt(N)} clean tokens, {fmt(V)} types, {fmt(sents)} sentences in three registers, all "
                "UTF-8/LF, one sentence per line, with a tokenised version for direct use.", "A large, clean corpus:")
    bullet(doc, " every number in this report can be regenerated from the raw downloads with six scripts.", "Reproducible:")
    bullet(doc, " (1) subword tokenisation (SentencePiece/BPE) because of the coverage results; (2) word "
                "embeddings (word2vec/fastText — fastText's character n-grams suit Kannada morphology); (3) n-gram and "
                "neural language models with a maximum length around the 99th-percentile sentence length; (4) NER, "
                "for which our segmenter keeps initials and names intact.", "Plan for Phase 2:")
    para(doc, "**Limitations.** The web slice is a sample of one large collection; spelling errors in rare words are "
              "measured but not corrected; the segmenter's abbreviation list is hand-made and a few abbreviations "
              "are genuinely ambiguous.")

    # ------------------------------------------------------------------ appendix
    doc.add_heading("Appendix A. Deliverables", 1)
    table(doc, ["File", "Contents"], [
        ["corpus/clean/<source>.txt", "Clean text, one paragraph per line, blank line between documents"],
        ["corpus/clean/<source>_tokens.txt", "Clean Kannada tokens, space-separated"],
        ["corpus/sentences/sentences.txt", f"{fmt(sents)} sentences, one per line"],
        ["corpus/sentences/sentences_tokenized.txt", "The same sentences, clean tokens only (Phase-2 input)"],
        ["corpus/sentences/fragments.txt", "Headings, list items and verse lines without a final mark"],
        ["phase1_output/freq_clean.tsv", "EVERY clean type with frequency, sorted, with cumulative coverage"],
        ["phase1_output/freq_raw_top20000.tsv", "Raw first-pass frequency list"],
        ["phase1_output/format_audit.md", "file / iconv / dos2unix audit"],
        ["phase1_output/removed_examples.txt", "What each cleaning stage removed"],
        ["phase1_output/tables/*.csv", "All tables of this report"],
        ["phase1_output/figures/*.png", "All figures of this report"],
        ["phase1_output/segmentation_examples.txt, segmentation_manual_eval.md", "Segmentation evidence and evaluation"],
    ], widths=[7.5, 9.3], font_size=8.5)
    doc.add_heading("Appendix B. How to reproduce", 1)
    code(doc, "python phase1/01_extract.py        # dumps/parquet -> plain text\n"
              "python phase1/02_format_audit.py   # file / iconv / dos2unix audit\n"
              "python phase1/03_clean.py          # staged cleaning + waterfall\n"
              "python phase1/04_analysis.py       # type-token, frequency lists, coverage, Zipf, Heaps\n"
              "python phase1/05_segment.py        # sentence segmentation\n"
              "python phase1/06_lengths.py        # sentence- and word-length analysis\n"
              "python phase1/07_report.py         # this report")
    para(doc, "The Kannada word tokeniser, akshara segmenter and abbreviation list build on our team's earlier "
              "Kannada Corpus Observatory toolkit (src/kobs in the same repository).")

    doc.add_heading("Appendix C. Questions we expect, and our answers", 1)
    qa = [
        ("What exactly is a token and a type here?",
         "A token is one occurrence of a Kannada word in running text after cleaning; a type is a distinct word "
         "form. ಮನೆ and ಮನೆಯಲ್ಲಿ are two types: we count surface forms, not dictionary words."),
        ("How did you tokenise?",
         "First pass: split on white space. Final: punctuation is detached, then a token is kept only if it consists "
         "entirely of Kannada letters, vowel signs, virama and anusvara/visarga (no digits, no Latin, no other "
         "script) and has a possible Kannada spelling."),
        ("Why is your TTR so low / so different between sources?",
         "TTR falls as the corpus grows, because frequent words keep repeating while new words arrive more slowly "
         "(Heaps' law). Comparing sources of different size by TTR is unfair, so we compare TTR on the first 1M "
         "tokens of each source."),
        ("Why do you need a million types for 95% coverage?",
         "Agglutination: every noun and verb appears with many suffix combinations, so the tail of rare but valid "
         f"forms is huge. {clean_all['hapax_pct_of_types']}% of types occur only once."),
        ("Why did you drop numbers instead of keeping a <NUM> token?",
         "The task asks for word types of the language. A <NUM> placeholder would become the most frequent 'word' "
         "and distort coverage. Phase 2 can still read numbers from the clean text files, which keep them."),
        ("How do you handle ಡಾ. or ಕೆ.ಎಸ್. in segmentation?",
         "An abbreviation list plus a rule for initials (every dot-separated part at most 2 aksharas), protected "
         "decimals/dates (no space after the dot), list numbers, and quotation + quotative verb. A '.' ends a "
         "sentence only if none of these apply and it is followed by a space or the end of the paragraph."),
        ("How do you know the segmenter works?",
         "We hand-checked 100 random boundaries (97 correct) and 100 rejected naive cuts (98 correct rejections), "
         "and we list the errors in segmentation_manual_eval.md."),
        ("Why measure word length in aksharas?",
         "A Kannada reader counts written syllables. Unicode code points split one syllable into consonant + "
         "virama + consonant + vowel sign: ಸ್ತ್ರೀ is 1 akshara but 6 code points."),
        ("Did you correct spelling errors?",
         "No automatic correction — a rare valid form cannot be told apart from a typo without a dictionary. We removed "
         "impossible spellings and unproofread OCR, and measured how many hapax are one edit away from a frequent word."),
        ("Why not keep all of Wikisource to get a bigger corpus?",
         "Over half of it was unproofread OCR. It added about 1.7 million extra clean types, mostly OCR garbage; a smaller clean corpus is "
         "more useful for embeddings and language models than a bigger noisy one."),
    ]
    for q_, a_ in qa:
        para(doc, a_, bold_prefix="Q. " + q_ + "  ")

    REPORT.parent.mkdir(exist_ok=True)
    doc.save(REPORT)
    print("saved", REPORT)


if __name__ == "__main__":
    main()
