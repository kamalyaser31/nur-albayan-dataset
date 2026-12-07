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


def card_runs(card: dict) -> str:
    """The card's text as colour runs: «text»colour, marks shown on their letter."""
    text, runs = card["text"], []
    for i, _kind, colour in card["colours"]:
        if runs and runs[-1][1] == colour:
            runs[-1][0] += text[i]
        else:
            runs.append([text[i], colour])
    return " ".join(f"«{t}»{c}" for t, c in runs)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pages", default="8-52", help="range such as 8-52")
    ap.add_argument("--cards", nargs="*", help="print these card ids as colour runs")
    args = ap.parse_args()
    if args.cards:
        wanted = set(args.cards)
        for path in sorted((ROOT / "pages").glob("*.json")):
            page = json.loads(path.read_text(encoding="utf-8"))
            for s, sec in enumerate(page["sections"], 1):
                for card in sec["cards"]:
                    if card["id"] in wanted:
                        print(card["id"], f"s{s}", card_runs(card))
        return
    first, last = map(int, args.pages.split("-"))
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
