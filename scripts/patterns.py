"""Print each section's colour pattern in one line, to check it against the page image.

python scripts/patterns.py [--pages 8-52]
"""

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def section_pattern(sec: dict) -> str:
    letters, marks_on_ink = Counter(), Counter()
    colours = {}
    for card in sec["cards"]:
        for i, kind, colour in card["colours"]:
            colours[i] = (kind, colour)
        base = "ink"
        for i, kind, colour in card["colours"]:
            if kind == "base":
                base = colour
                letters[colour] += 1
            elif base == "ink":
                marks_on_ink[colour] += 1
    opts = " ".join(f"{k}={v}" for k, v in sec.get("options", {}).items())
    letter_part = ",".join(f"{c}:{n}" for c, n in letters.most_common())
    mark_part = ",".join(f"{c}:{n}" for c, n in marks_on_ink.most_common()) or "-"
    return f"{sec['kind']} [{opts}] letters {letter_part} | marks on ink {mark_part}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", default="8-52", help="range such as 8-52")
    first, last = map(int, ap.parse_args().pages.split("-"))
    for n in range(first, last + 1):
        path = ROOT / "pages" / f"{n:03d}.json"
        try:
            page = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        for s, sec in enumerate(page["sections"], 1):
            print(f"p{n} s{s} {section_pattern(sec)}")


if __name__ == "__main__":
    main()
