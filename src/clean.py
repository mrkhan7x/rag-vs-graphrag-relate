"""Clean the raw CS607 handout text extracted with pdftotext.

Removes Virtual University ad blocks, page headers/footers and excess
blank lines. Keeps section headings (e.g. '4.8 Semantic networks') intact
because graph_build.py uses them as concept anchors.

Run:  python src/clean.py
In:   data/corpus_kr_raw.txt
Out:  data/corpus_kr.txt
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
raw = (ROOT / "data" / "corpus_kr_raw.txt").read_text(encoding="utf-8", errors="ignore")

DROP_PATTERNS = [
    r"All VU books are available.*",
    r"Order Your VU Books.*",
    r"vubookshoppk\.com.*",
    r"Website: vubookshop.*",
    r"WhatsApp: 0326.*",
    r"^CS607$",
    r"^VU$",
    r"^vu$",
    r"^\.co$",
    r"^m$",
    r"^op$",
    r"^pk$",
    r"^\d{1,3}$",          # bare page numbers
]

lines = []
for line in raw.splitlines():
    s = line.strip()
    if any(re.match(p, s) for p in DROP_PATTERNS):
        continue
    lines.append(line.rstrip())

text = "\n".join(lines)
text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
out = ROOT / "data" / "corpus_kr.txt"
out.write_text(text, encoding="utf-8")
print(f"cleaned: {len(raw.split())} -> {len(text.split())} words -> {out}")
