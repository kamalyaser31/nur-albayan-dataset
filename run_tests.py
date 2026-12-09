"""Manual checks of the dataset and its edit tool: python run_tests.py"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import compare  # noqa: E402
import edit_card  # noqa: E402
import export_items  # noqa: E402

CARDS = 2262


def load_pages() -> list[dict]:
    return [
        json.loads(p.read_text(encoding="utf-8-sig"))
        for p in sorted((ROOT / "pages").glob("*.json"))
    ]


def all_cards(pages):
    return [c for p in pages for s in p["sections"] for c in s["cards"]]


def test_card_count_and_ids(pages):
    cards = all_cards(pages)
    ids = [c["id"] for c in cards]
    assert len(cards) == CARDS, len(cards)
    assert len(set(ids)) == len(ids), "duplicate card ids"


def test_colours_match_text(pages):
    """Every colour entry points at a character of its kind, in the palette."""
    style = json.loads((ROOT / "fonts" / "fonts.json").read_text("utf-8-sig"))
    palette = set(style["colours"])
    for c in all_cards(pages):
        for n, kind, col in c["colours"]:
            assert 0 <= n < len(c["text"]), (c["id"], n)
            is_mark = unicodedata.category(c["text"][n]) == "Mn"
            assert is_mark == (kind == "mark"), (c["id"], n, kind)
            assert col in palette, (c["id"], n, col)


def test_forms_cells_inside_text(pages):
    for c in all_cards(pages):
        size = len(c["text"])
        for f in c.get("forms", []):
            assert 0 <= f["start"] < f["end"] <= size, (c["id"], f)
        for a, b in c.get("cells", []):
            assert 0 <= a <= b <= size, (c["id"], a, b)
        for m in c.get("lone_marks", []):
            assert 0 <= m["index"] <= size, (c["id"], m)


def test_drop_keeps_letters():
    """Dropping a dagger alef shifts the later colours and forms (p061 «عَلَى»)."""
    card = {
        "id": "t",
        "text": "عَلَىٰ بِ",
        "colours": [[i, "base", "ink"] for i in range(9)],
        "forms": [{"start": 7, "end": 9, "form": "initial"}],
    }
    card["colours"][8][2] = "red"
    edit_card.set_text(card, "عَلَى بِ")
    assert card["text"] == "عَلَى بِ"
    assert card["colours"][-1] == [7, "base", "red"], card["colours"][-1]
    assert card["forms"][0]["start"] == 6
    try:
        edit_card.set_text(card, "xyz")
    except ValueError:
        pass
    else:
        raise AssertionError("an unrelated shorter text was accepted")


def test_colour_span():
    card = {"id": "t", "colours": [[0, "base", "ink"], [1, "mark", "ink"]]}
    assert edit_card.set_colour(card, "0-1", "red") == 2
    assert all(e[2] == "red" for e in card["colours"])


def test_export_runs():
    runs = export_items.colour_runs(
        [[0, "base", "red"], [1, "base", "red"], [2, "mark", "red"]]
    )
    assert runs == "0-1:base:red 2-2:mark:red", runs


def test_html_alignment():
    """Cards in another order on the site still pair; strangers stay apart."""
    book = ["ابتث", "جحخد", "ذرزس", "شصضط"]
    html = ["ابتث", "ذرزس", "جحخد", "ظعغف"]
    assert compare.align(book, html) == [0, 2, 1, None]


# Every code point the 1.0 data may hold beyond the Arabic letters U+0621-064A:
# spaces and the book's signs, harakat and Qur'anic marks, Arabic-Indic digits.
ALLOWED = (
    set(' "().-:=،←ﷺٰٱۖۚ۝۟۠' "ۡۢۥۦࣰࣱࣲۭۧ")
    | {chr(c) for c in range(0x0621, 0x065D)}
    | {chr(c) for c in range(0x0660, 0x066A)}
)


def test_allowed_characters(pages):
    bad = {
        (c["id"], f"U+{ord(ch):04X}")
        for c in all_cards(pages)
        for ch in c["text"]
        if ch not in ALLOWED
    }
    assert not bad, sorted(bad)[:5]


# Code points by number: these marks are invisible or reorder in an editor.
TATWEEL = chr(0x0640)
HARAKAT = f"{chr(0x064B)}-{chr(0x0652)}{chr(0x08F0)}-{chr(0x08F2)}"
HAMZA_SEAT = re.compile(f"{TATWEEL}[{HARAKAT}]*[{chr(0x0654)}{chr(0x06E7)}]")
LONE_TATWEEL = re.compile(rf"(?<!\S){TATWEEL}(?!\S)")


def test_no_tatweel_or_repeated_mark(pages):
    """Joining forms live in forms, not as a tatweel; no mark twice on a letter.

    normalization.md keeps three tatweels: the seat of a hamza above or of a
    small yeh (مَـَٔارِبُ، إِبۡرَٰهِـۧمَ) and a lone one between spaces, a
    printed dash (تدريب ـ أمثلة).
    """
    bad = []
    for c in all_cards(pages):
        kept = HAMZA_SEAT.sub("", c["text"])
        kept = LONE_TATWEEL.sub("", kept)
        if TATWEEL in kept:
            bad.append(c["id"])
        marks = []
        for ch in c["text"] + " ":
            if unicodedata.combining(ch):
                if ch in marks:
                    bad.append(c["id"])
                marks.append(ch)
            else:
                marks = []
    assert not bad, bad[:5]


def test_card_ids_frozen(pages):
    """Card ids are fixed from 1.0: card-ids.txt must change only on purpose."""
    frozen = (ROOT / "card-ids.txt").read_text(encoding="utf-8").split()
    assert [c["id"] for c in all_cards(pages)] == frozen, "card ids changed"


def test_package_matches_data():
    """nur-bayan/ carries the current pages, and checksums.txt holds for it."""
    import hashlib

    pkg = ROOT / "nur-bayan"
    for page in (ROOT / "pages").glob("*.json"):
        assert (pkg / "pages" / page.name).read_bytes() == page.read_bytes(), page.name
    for line in (pkg / "checksums.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        assert hashlib.sha256((pkg / name).read_bytes()).hexdigest() == digest, name


def main() -> int:
    pages = load_pages()
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn(pages) if fn.__code__.co_argcount else fn()
                print(f"ok   {name}")
            except AssertionError as exc:
                failed += 1
                print(f"FAIL {name}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
