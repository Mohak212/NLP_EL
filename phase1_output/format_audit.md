# Format audit (Step 3)

| Stage | File | `file` says |
|---|---|---|
| downloaded | `data\raw\dumps\knwiki.xml.bz2` | bzip2 compressed data, block size = 900k |
| downloaded | `data\raw\dumps\knwikisource.xml.bz2` | bzip2 compressed data, block size = 900k |
| downloaded | `data\raw\web\sangraha_kan_0.parquet` | Apache Parquet |
| downloaded | `data\raw\web\sangraha_kan_1.parquet` | Apache Parquet |
| decompressed (bzcat | head) | `data\raw\dumps\knwiki.xml.bz2 -> xml` | HTML document, Unicode text, UTF-8 text, with very long lines (377) |
| decompressed (bzcat | head) | `data\raw\dumps\knwikisource.xml.bz2 -> xml` | HTML document, Unicode text, UTF-8 text |
| extracted plain text | `corpus\extracted\wiki.txt` | Unicode text, UTF-8 text, with very long lines (805) |
| extracted plain text | `corpus\extracted\lit.txt` | Unicode text, UTF-8 text |
| extracted plain text | `corpus\extracted\web.txt` | Unicode text, UTF-8 text, with very long lines (531) |

## Checks on extracted text

| File | Size (MB) | BOM | CRLF lines | NUL | U+FFFD replacement chars (already in source) | invisible chars | iconv | after dos2unix |
|---|---|---|---|---|---|---|---|---|
| `corpus\extracted\wiki.txt` | 470.9 | False | 0 | 0 | 11 | {'U+200B': 1073, 'U+00AD': 923, 'U+200E': 85, 'U+FEFF': 74, 'U+200F': 6, 'U+2028': 1} | iconv: valid UTF-8, no conversion needed | Unicode text, UTF-8 text, with very long lines (805) |
| `corpus\extracted\lit.txt` | 246.6 | False | 0 | 0 | 5 | {'U+FEFF': 1618, 'U+200E': 53, 'U+200B': 15, 'U+00AD': 8} | iconv: valid UTF-8, no conversion needed | Unicode text, UTF-8 text |
| `corpus\extracted\web.txt` | 255.5 | False | 0 | 0 | 30 | {'U+200E': 10} | iconv: valid UTF-8, no conversion needed | Unicode text, UTF-8 text, with very long lines (531) |

## Conversion demonstration (UTF-16 + CRLF -> UTF-8 + LF)
```
$ file sample_utf16_crlf.txt
Unicode text, UTF-16, little-endian text, with CRLF line terminators
$ iconv -f UTF-16 -t UTF-8 sample_utf16_crlf.txt > sample_utf8_lf.txt
ok
$ file sample_utf8_lf.txt
Unicode text, UTF-8 text, with CRLF line terminators
$ dos2unix sample_utf8_lf.txt
dos2unix: converting file /c/Users/mohak/Documents/NLP_EL_Phase1/phase1_output/format_demo/sample_utf8_lf.txt to Unix format...
$ file sample_utf8_lf.txt
Unicode text, UTF-8 text
```