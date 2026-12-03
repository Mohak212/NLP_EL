"""STEP 3a - Extract plain text from the downloaded sources.

Input formats (all compressed / structured, NOT plain text):
  * Kannada Wikipedia dump   : data/raw/dumps/knwiki.xml.bz2        (bzip2 -> MediaWiki XML -> wikitext markup)
  * Kannada Wikisource dump  : data/raw/dumps/knwikisource.xml.bz2  (bzip2 -> MediaWiki XML -> wikitext markup)
  * Sangraha web text        : data/raw/web/sangraha_kan_*.parquet  (Apache Parquet columnar binary)

Output (one file per source, UTF-8, LF):
  corpus/extracted/<source>.txt   one paragraph per line, a blank line between documents

What is removed here: XML structure, wiki templates {{...}}, tables {|...|}, <ref> citations,
HTML tags/comments, category/file links, headings markup (== ==), bold/italic quotes, redirects,
non-article namespaces (talk, user, category, template ...).
Deeper cleaning (punctuation, numbers, foreign script ...) is done later in 03_clean.py so that
we can measure the effect of every cleaning step separately.

Usage:  python phase1/01_extract.py
"""

from __future__ import annotations

import bz2
import json
import multiprocessing as mp
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import mwparserfromhell
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
DUMPS = ROOT / "data" / "raw" / "dumps"
WEB = ROOT / "data" / "raw" / "web"
OUT = ROOT / "corpus" / "extracted"

WEB_TOKEN_BUDGET = 12_000_000  # whitespace tokens taken from the web shards (keeps sources balanced)

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_REF = re.compile(r"<ref[^>]*?/>|<ref[^>]*>.*?</ref>", re.S | re.I)
_TABLE = re.compile(r"\{\|.*?\|\}", re.S)
_FILE_CAT = re.compile(r"\[\[(?:Category|ವರ್ಗ|File|ಚಿತ್ರ|Image|ಸಂಪು|Media|ಕಡತ)\s*:[^\[\]]*(?:\[\[[^\]]*\]\][^\[\]]*)*\]\]", re.I)
_TAGS_DROP = re.compile(r"<(gallery|math|score|syntaxhighlight|source|timeline|hiero|imagemap|graph|mapframe)[^>]*>.*?</\1>", re.S | re.I)
_HEADING = re.compile(r"^\s*=+\s*(.*?)\s*=+\s*$", re.M)
_HTML_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_MULTISPACE = re.compile(r"[ \t ]+")


def strip_markup(wikitext: str) -> list[str]:
    """Wikitext -> list of plain-text paragraphs."""
    t = _COMMENT.sub(" ", wikitext)
    t = _TAGS_DROP.sub(" ", t)
    t = _REF.sub(" ", t)
    t = _TABLE.sub("\n", t)
    t = _FILE_CAT.sub(" ", t)
    try:
        code = mwparserfromhell.parse(t)
        for tpl in code.filter_templates(recursive=False):
            try:
                code.remove(tpl)
            except ValueError:
                pass
        t = code.strip_code(normalize=True, collapse=True)
    except Exception:  # malformed markup: fall back to regex
        t = re.sub(r"\{\{[^{}]*\}\}", " ", t)
        t = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", t)
        t = t.replace("'''", "").replace("''", "")
    t = _HEADING.sub(r"\1", t)
    t = _HTML_TAG.sub(" ", t)
    paras = []
    for line in t.split("\n"):
        line = _MULTISPACE.sub(" ", line).strip()
        line = line.lstrip("*#:;").strip()  # list / indent markers
        if line:
            paras.append(line)
    return paras


def iter_pages(bz2_path: Path, namespaces: set[str]):
    """Stream (title, wikitext) for non-redirect pages in the wanted namespaces."""
    with bz2.open(bz2_path, "rb") as fh:
        for _ev, el in ET.iterparse(fh, events=("end",)):
            if not el.tag.endswith("}page"):
                continue
            ns = el.findtext("./{*}ns") or ""
            if ns in namespaces and el.find("./{*}redirect") is None:
                title = el.findtext("./{*}title") or ""
                text = el.findtext("./{*}revision/{*}text") or ""
                yield title, text
            el.clear()


_QUALITY = re.compile(r'pagequality level="(\d)"')
# Wikisource ProofreadPage levels: 0 = no text, 1 = NOT proofread (raw OCR), 2 = problematic,
# 3 = proofread by one person, 4 = validated by two people.
MIN_PAGE_QUALITY = 3


def _work(item):
    title, text = item
    m = _QUALITY.search(text)
    quality = m.group(1) if m else None
    if quality is not None and int(quality) < MIN_PAGE_QUALITY:
        return title, quality, []
    return title, quality, strip_markup(text)


def extract_dump(name: str, bz2_path: Path, namespaces: set[str]) -> dict:
    out = OUT / f"{name}.txt"
    docs = paras = toks = 0
    quality_seen: dict[str, int] = {}
    t0 = time.time()
    with out.open("w", encoding="utf-8", newline="\n") as fo, mp.Pool(max(2, mp.cpu_count() - 2)) as pool:
        for _title, quality, plist in pool.imap(_work, iter_pages(bz2_path, namespaces), chunksize=64):
            if quality is not None:
                quality_seen[quality] = quality_seen.get(quality, 0) + 1
            body = [p for p in plist if len(p) >= 2]
            if sum(len(p) for p in body) < 80:  # stubs / empty transclusion pages
                continue
            fo.write("\n".join(body) + "\n\n")
            docs += 1
            paras += len(body)
            toks += sum(len(p.split()) for p in body)
            if docs % 5000 == 0:
                print(f"  {name}: {docs:,} docs, {toks:,} tokens ({time.time()-t0:.0f}s)", flush=True)
    res = {"docs": docs, "paragraphs": paras, "whitespace_tokens": toks, "file": str(out.relative_to(ROOT))}
    if quality_seen:
        res["page_quality_counts"] = dict(sorted(quality_seen.items()))
        res["kept_page_quality_levels"] = f">= {MIN_PAGE_QUALITY}"
    return res


def extract_web() -> dict:
    out = OUT / "web.txt"
    docs = paras = toks = 0
    shards = sorted(WEB.glob("sangraha_kan_*.parquet"))
    with out.open("w", encoding="utf-8", newline="\n") as fo:
        for shard in shards:
            pf = pq.ParquetFile(shard)
            for batch in pf.iter_batches(batch_size=2000, columns=["text"]):
                for text in batch.column("text").to_pylist():
                    if not text:
                        continue
                    body = [_MULTISPACE.sub(" ", ln).strip() for ln in text.replace("\r\n", "\n").split("\n")]
                    body = [b for b in body if b]
                    if sum(len(p) for p in body) < 80:
                        continue
                    fo.write("\n".join(body) + "\n\n")
                    docs += 1
                    paras += len(body)
                    toks += sum(len(p.split()) for p in body)
                    if toks >= WEB_TOKEN_BUDGET:
                        return {"docs": docs, "paragraphs": paras, "whitespace_tokens": toks,
                                "file": str(out.relative_to(ROOT)), "shards_used": [s.name for s in shards]}
    return {"docs": docs, "paragraphs": paras, "whitespace_tokens": toks, "file": str(out.relative_to(ROOT)),
            "shards_used": [s.name for s in shards]}


def wikisource_namespaces(bz2_path: Path) -> set[str]:
    """Main namespace (0) plus the ProofreadPage 'Page:' namespace where Wikisource keeps book text."""
    keys = {"0"}
    with bz2.open(bz2_path, "rt", encoding="utf-8") as fh:
        head = "".join(next(fh) for _ in range(200))
    for key, name in re.findall(r'<namespace key="(-?\d+)"[^>]*>([^<]*)</namespace>', head):
        if name in ("Page", "ಪುಟ"):
            keys.add(key)
    return keys


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    which = sys.argv[1:] or ["wiki", "lit", "web"]
    stats_path = ROOT / "phase1_output" / "extract_stats.json"
    stats_path.parent.mkdir(parents=True, exist_ok=True)
    stats = json.loads(stats_path.read_text("utf-8")) if stats_path.exists() else {}
    if "wiki" in which:
        print("Extracting Kannada Wikipedia ...")
        stats["wiki"] = extract_dump("wiki", DUMPS / "knwiki.xml.bz2", {"0"})
    if "lit" in which:
        ns = wikisource_namespaces(DUMPS / "knwikisource.xml.bz2")
        print(f"Extracting Kannada Wikisource (namespaces {sorted(ns)}) ...")
        stats["lit"] = extract_dump("lit", DUMPS / "knwikisource.xml.bz2", ns)
        stats["lit"]["namespaces"] = sorted(ns)
    if "web" in which:
        print("Extracting Sangraha web text ...")
        stats["web"] = extract_web()
    stats_path.write_text(json.dumps(stats, indent=2, ensure_ascii=False), "utf-8")
    print(json.dumps(stats, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
