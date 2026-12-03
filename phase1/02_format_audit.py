"""STEP 3b - Format audit and conversion (file / iconv / dos2unix), as asked by the professor.

For every file along the conversion chain we record what the unix `file` command says, then we
  * verify / convert the encoding to UTF-8 with `iconv`   (UTF-16 -> UTF-8 when needed),
  * convert CR-LF line endings to LF with `dos2unix`,
  * check for a byte-order mark (BOM), NUL bytes, invalid UTF-8 and invisible control characters.
A small UTF-16 / CRLF file is also created to demonstrate that the conversion commands work.

Output: phase1_output/format_audit.md and phase1_output/format_audit.json
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from common import CORPUS, OUT, ROOT, SOURCES, ensure_dirs

BASH = shutil.which("bash") or r"C:\Program Files\Git\bin\bash.exe"


def sh(cmd: str) -> str:
    r = subprocess.run([BASH, "-lc", cmd], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return (r.stdout + r.stderr).strip()


def posix(p: Path) -> str:
    s = str(p.resolve()).replace("\\", "/")
    return "/" + s[0].lower() + s[2:] if s[1] == ":" else s


def byte_checks(path: Path) -> dict:
    data = path.read_bytes()
    invisible = Counter()
    text = data.decode("utf-8", errors="replace")
    for ch in text:
        if ch in "\u200b\ufeff\u00ad\u200e\u200f\u2028\u2029" or (ord(ch) < 32 and ch not in "\n\t"):
            invisible[f"U+{ord(ch):04X}"] += 1
    return {
        "bytes": len(data),
        "bom": data.startswith(b"\xef\xbb\xbf") or data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"),
        "crlf_lines": data.count(b"\r\n"),
        "nul_bytes": data.count(b"\x00"),
        "invalid_utf8_chars": text.count("\ufffd"),
        "invisible_chars": dict(invisible.most_common()),
    }


def main() -> None:
    ensure_dirs()
    rows = []
    # 1. original downloaded containers
    for p in sorted((ROOT / "data/raw/dumps").glob("*.bz2")) + sorted((ROOT / "data/raw/web").glob("*.parquet")):
        rows.append({"stage": "downloaded", "file": str(p.relative_to(ROOT)), "file_cmd": sh(f"file -b '{posix(p)}'")})
    # 2. what is inside the bz2: XML
    for p in sorted((ROOT / "data/raw/dumps").glob("*.bz2")):
        rows.append({"stage": "decompressed (bzcat | head)", "file": str(p.relative_to(ROOT)) + " -> xml",
                     "file_cmd": sh(f"bzcat '{posix(p)}' 2>/dev/null | head -c 200000 | file -b -")})
    # 3. extracted text: iconv validation + dos2unix
    for s in SOURCES:
        p = CORPUS / "extracted" / f"{s}.txt"
        before = sh(f"file -b '{posix(p)}'")
        checks = byte_checks(p)
        iconv = sh(f"iconv -f UTF-8 -t UTF-8 '{posix(p)}' > /dev/null && echo 'iconv: valid UTF-8, no conversion needed'")
        d2u = sh(f"dos2unix '{posix(p)}' 2>&1")
        after = sh(f"file -b '{posix(p)}'")
        rows.append({"stage": "extracted plain text", "file": str(p.relative_to(ROOT)), "file_cmd": before,
                     "after_dos2unix": after, "iconv": iconv, "dos2unix": d2u, **checks})

    # 4. demonstration on a deliberately badly-formatted file (UTF-16 + CRLF)
    demo = OUT / "format_demo"
    demo.mkdir(exist_ok=True)
    sample = "ಕನ್ನಡ ಒಂದು ದ್ರಾವಿಡ ಭಾಷೆ.\r\nಇದು ಕರ್ನಾಟಕದ ಅಧಿಕೃತ ಭಾಷೆ.\r\n"
    bad = demo / "sample_utf16_crlf.txt"
    bad.write_bytes(sample.encode("utf-16"))
    good = demo / "sample_utf8_lf.txt"
    demo_log = [
        ("file sample_utf16_crlf.txt", sh(f"file -b '{posix(bad)}'")),
        ("iconv -f UTF-16 -t UTF-8 sample_utf16_crlf.txt > sample_utf8_lf.txt",
         sh(f"iconv -f UTF-16 -t UTF-8 '{posix(bad)}' > '{posix(good)}' && echo ok")),
        ("file sample_utf8_lf.txt", sh(f"file -b '{posix(good)}'")),
        ("dos2unix sample_utf8_lf.txt", sh(f"dos2unix '{posix(good)}' 2>&1")),
        ("file sample_utf8_lf.txt", sh(f"file -b '{posix(good)}'")),
    ]

    (OUT / "format_audit.json").write_text(json.dumps({"files": rows, "demo": demo_log}, indent=2, ensure_ascii=False), "utf-8")
    md = ["# Format audit (Step 3)\n", "| Stage | File | `file` says |", "|---|---|---|"]
    for r in rows:
        md.append(f"| {r['stage']} | `{r['file']}` | {r['file_cmd']} |")
    md.append("\n## Checks on extracted text\n")
    md.append("| File | Size (MB) | BOM | CRLF lines | NUL | U+FFFD replacement chars (already in source) | invisible chars | iconv | after dos2unix |")
    md.append("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if r["stage"] == "extracted plain text":
            md.append(f"| `{r['file']}` | {r['bytes']/1e6:.1f} | {r['bom']} | {r['crlf_lines']} | {r['nul_bytes']} | "
                      f"{r['invalid_utf8_chars']} | {r['invisible_chars'] or 'none'} | {r['iconv']} | {r['after_dos2unix']} |")
    md.append("\n## Conversion demonstration (UTF-16 + CRLF -> UTF-8 + LF)\n```")
    for cmd, res in demo_log:
        md.append(f"$ {cmd}\n{res}")
    md.append("```")
    (OUT / "format_audit.md").write_text("\n".join(md), "utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
