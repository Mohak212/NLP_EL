# NLP EL Phase 1: Kannada corpus

**The report:** [report/Phase1_Report_Kannada_Corpus.docx](report/Phase1_Report_Kannada_Corpus.docx). It covers every task in the professor's brief, with observations and inferences for each step.

## Key results
| | Raw first pass | Clean corpus |
|---|---|---|
| Tokens | 43.5 M | 40.1 M |
| Types | 4.71 M | 2.96 M |
| Types for 50 % / 90 % / 95 % coverage | 7,599 / 991,499 / 2,531,757 | 4,738 / 366,404 / 1,078,848 |
| Sentences (one per line) | | 3.12 M |

Sources: Kannada Wikipedia, proofread Kannada Wikisource and AI4Bharat Sangraha (web/news).

## Pipeline (`phase1/`)
| Script | Task | What it does |
|---|---|---|
| `01_extract.py` | 3 | Converts bz2 → XML → wikitext → plain text, and Parquet → text. Keeps only proofread Wikisource pages |
| `02_format_audit.py` | 3 | Runs the `file`, `iconv` and `dos2unix` audit, plus a UTF-16/CRLF conversion demo |
| `03_clean.py` | 6–7 | Cleans in 9 stages and measures tokens/types/hapax after each one |
| `04_analysis.py` | 4–5 | Type-token analysis, sorted frequency lists, coverage, Zipf, Heaps, spelling estimate |
| `05_segment.py` | 8 | Naive vs rule-based sentence segmentation, one sentence per line |
| `06_lengths.py` | 9 | Sentence-length and word-length analysis with plots |
| `07_report.py` | 10 | Builds the Word report from all outputs |

Run them in order with `python phase1/0X_*.py`. The raw downloads go in `data/raw/dumps/` (Wikimedia dumps) and `data/raw/web/` (Sangraha Parquet shards 0–1).

## Outputs
- `corpus/sentences/sentences.txt` holds one sentence per line. `sentences_tokenized.txt` has the same sentences as clean tokens (this is the Phase-2 input).
- `corpus/clean/*.txt` holds the clean text and clean tokens for each source.
- `phase1_output/freq_clean.tsv` lists every clean type sorted by frequency, with cumulative coverage.
- `phase1_output/tables/` and `phase1_output/figures/` hold every table and figure in the report.
- `phase1_output/iteration1_*` and `iteration2_*` hold the results of the earlier cleaning iterations, kept as evidence.

Large corpus files are git-ignored. Regenerate them with the scripts.
