"""Correct a card in pages/*.json in place; pages/ is the dataset's source.

    edit_card.py colour ID INDEX[-END] COLOUR   letters/marks INDEX..END
    edit_card.py text ID NEW                    same length, or drop letters
    edit_card.py set ID FIELD VALUE             script, number, pill; - removes
    edit_card.py section PAGE N OPTION VALUE    a section option; - removes

Indexes count code points of the card's text. A shorter text may only drop
characters; colour, form, cell and lone-mark indexes then shift so each keeps
its letter. Then run: python scripts/export_items.py; python scripts/build_viewer.py
"""

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ROOT / "pages"
CARD_FIELDS = {"script", "number", "pill", "picture", "type"}


def compact_json(data) -> str:
    """Indented JSON with each innermost list on one line (the pages' layout)."""
    text = json.dumps(data, ensure_ascii=False, indent=1)
    return re.sub(
        r"\[\s+([^\[\]{}]*?)\s+\]",
        lambda m: "[" + re.sub(r",\s+", ", ", m.group(1)) + "]",
        text,
    )


def page_path(page: int) -> Path:
    return PAGES / f"{page:03d}.json"


def load(page: int) -> dict:
    return json.loads(page_path(page).read_text(encoding="utf-8-sig"))


def save(data: dict) -> None:
    page_path(data["page"]).write_text(
        compact_json(data) + "\n", encoding="utf-8", newline="\n"
    )


def find(card_id: str) -> tuple[dict, dict]:
    m = re.fullmatch(r"p(\d{3})-r\d+-i\d+", card_id)
    if not m:
        raise ValueError(f"not a card id: {card_id}")
    data = load(int(m.group(1)))
    for sec in data["sections"]:
        for card in sec["cards"]:
            if card["id"] == card_id:
                return data, card
    raise ValueError(f"no such card: {card_id}")


def dropped_indexes(old: str, new: str) -> list[int] | None:
    """Indexes of old that new leaves out, or None if new is not old minus some."""
    gone, j = [], 0
    for i, ch in enumerate(old):
        if j < len(new) and new[j] == ch:
            j += 1
        else:
            gone.append(i)
    return gone if j == len(new) else None


def drop_from_card(card: dict, gone: list[int]) -> None:
    """Shift every index of a card past the dropped characters."""

    def shift(i: int) -> int:
        return i - sum(g < i for g in gone)

    card["colours"] = [
        [shift(n), k, col] for n, k, col in card["colours"] if n not in gone
    ]
    for f in card.get("forms", []):
        f["start"], f["end"] = shift(f["start"]), shift(f["end"])
    if "cells" in card:
        card["cells"] = [[shift(a), shift(b)] for a, b in card["cells"]]
    for m in card.get("lone_marks", []):
        m["index"] = shift(m["index"])


def set_colour(card: dict, span: str, colour: str) -> int:
    first, _, last = span.partition("-")
    lo, hi = int(first), int(last or first)
    hit = 0
    for entry in card["colours"]:
        if lo <= entry[0] <= hi:
            entry[2] = colour
            hit += 1
    if not hit:
        raise ValueError(f"no coloured character in {span} of {card['id']}")
    return hit


def set_text(card: dict, new: str) -> None:
    old = card["text"]
    if len(new) == len(old):
        card["text"] = new
    elif (gone := dropped_indexes(old, new)) is None:
        raise ValueError("a shorter text may only drop characters")
    else:
        card["text"] = new
        drop_from_card(card, gone)


def main() -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="\n".join(__doc__.splitlines()[2:]),
    )
    ap.add_argument("action", choices=["colour", "text", "set", "section"])
    ap.add_argument("args", nargs="+")
    a = ap.parse_args()
    try:
        if a.action == "section":
            page, n, option, value = a.args
            data = load(int(page))
            options = data["sections"][int(n) - 1]["options"]
            if value == "-":
                options.pop(option, None)
            else:
                options[option] = value
            save(data)
            print(f"p{int(page):03d} s{n}: {option} = {value}")
            return 0
        data, card = find(a.args[0])
        if a.action == "colour":
            _, span, colour = a.args
            hit = set_colour(card, span, colour)
            print(f"{card['id']}: {hit} characters now {colour}")
        elif a.action == "text":
            set_text(card, a.args[1])
            print(f"{card['id']}: {card['text']}")
        else:
            _, field, value = a.args
            if field not in CARD_FIELDS:
                raise ValueError(f"field must be one of {sorted(CARD_FIELDS)}")
            if value == "-":
                card.pop(field, None)
            else:
                card[field] = value
            print(f"{card['id']}: {field} = {value}")
        save(data)
    except (ValueError, OSError, IndexError) as err:
        print(f"edit_card: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
