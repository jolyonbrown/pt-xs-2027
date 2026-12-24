#!/usr/bin/env python3
"""Build the search agent's reading pack: Bauer's VIC-II article without its effects section.

Removed: section 3.14, its table-of-contents lines, and every paragraph elsewhere that refers to
it. Written to build/blind/ (not committed: it is someone else's text)."""
import os, re, sys, urllib.request
URL = "http://www.zimmers.net/cbmpics/cbm/c64/vic-ii.txt"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "build", "blind")
text = urllib.request.urlopen(URL, timeout=30).read().decode("latin-1").replace("\r", "")
starts = [m.start() for m in re.finditer(r"^3\.14\. ", text, re.M)]
ends = [m.start() for m in re.finditer(r"^4\. The addresses 0 and 1", text, re.M)]
assert len(starts) == len(ends) == 2, (starts, ends)      # contents list and body
for a, b in reversed(list(zip(starts, ends))):
    text = text[:a] + text[b:]
paras = text.split("\n\n")
kept = [p for p in paras if "3.14" not in p]
text = "\n\n".join(kept)
text = re.sub(r"the\s+sprite\s+collision\s+trick", "[reference removed]", text)
left = re.findall(r"(?i)hyperscreen|linecrunch|\bFLD\b|\bA?FLI\b|DMA delay|stretching|sprite collision trick", text)
os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "vic-ii-hardware.txt"), "w") as f:
    f.write(text)
print(f"{len(text)} characters, {len(paras) - len(kept)} referring paragraphs removed; trick names left: {left}")
sys.exit(1 if left else 0)
