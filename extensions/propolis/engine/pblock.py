"""propolis block: the coordinator block's bytes per language (the 600 B cap of C-13a), read as swarmer's generator does.

Navigation is opt-in only (PLAN_R4 §2): the coordinator block names no navigation command. The one navigation line
lives in its own block, PROPOLIS.md#navigation, and the coordinator adds it (to its own work and to briefs) only while
an owner U record (a crossroads decision of the user) enables it; `block --navigation` prints that one line."""
import re
import sys
from pathlib import Path
BLOCK = re.compile(r"<!-- ([a-z0-9-]+) -->\n(.*?)\n<!-- /\1 -->", re.S)
CAP = 600
NAV_WORDS = re.compile(r"\b(find|show|map|trova|mostra|mappa)\b")


def block(lang, ref="PROPOLIS.md#coordinator"):
    doc, _, b = ref.partition("#")
    t = (Path(__file__).resolve().parent.parent / "docs" / lang / doc).read_text(encoding="utf-8")
    return {m.group(1): m.group(2).strip() for m in BLOCK.finditer(t)}[b]


def navigation_lines(text):
    """the lines of a block that name a navigation command (find/show/map or their it aliases)"""
    return [l for l in text.split("\n") if NAV_WORDS.search(l)]


def cli(rest, state=None):
    lang = rest[rest.index("--lang") + 1] if "--lang" in rest and rest.index("--lang") + 1 < len(rest) else "en"
    if lang not in ("en", "it"):
        print("USAGE block --lang en|it", file=sys.stderr); return 2
    if "--navigation" in rest:
        print(block(lang, "PROPOLIS.md#navigation")); return 0
    n = len(block(lang).encode("utf-8"))
    print(f"coordinator block {lang}: {n} B (bytes are the unit; {n * 100 // 238} tokens at 2.38 B/token), cap {CAP} B: "
          f"{'OK' if n <= CAP else 'OVER'}")
    return 0 if n <= CAP else 1
