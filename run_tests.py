"""Manual checks of the converter's real logic: python run_tests.py [--src DIR]."""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))

import compare  # noqa: E402
import convert  # noqa: E402

TATWEEL = "ـ"


def source_item_count(src: Path) -> int:
    """Count items straight from the DSL, independently of the converter."""
    total = 0
    for path in sorted(src.glob("*.txt")):
        if int(path.stem) < convert.FIRST_PAGE:
            continue
        in_body = False
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if line.startswith("## "):
                in_body = True
            elif in_body and line and not line.startswith("//"):
                total += len(line.split(" ; "))
    return total


def all_cards(pages):
    for page in pages:
        for sec in page["sections"]:
            yield from sec["cards"]


def parse_one(item: str, options: str = "") -> dict:
    """Run one DSL item through the converter as an Uthmani page would."""
    _, cfg = convert.parse_options(f"## sentences {options}".strip())
    section = {"kind": "sentences", "options": cfg, "cards": []}
    stats = dict.fromkeys(convert.STAT_KEYS, 0)
    problems: list[str] = []
    card = convert.parse_item(item, "uthmani", section, 1, 0, stats, problems, "t")
    assert not problems, problems
    return card


def test_card_count(pages, src):
    got = sum(1 for _ in all_cards(pages))
    want = source_item_count(src)
    assert got == want, f"{got} cards, source has {want} items"


def test_ids_stable(pages, src):
    ids = [c["id"] for c in all_cards(pages)]
    assert len(ids) == len(set(ids)), "duplicate card ids"
    assert all(re.fullmatch(r"p\d{3}-r\d{2,}-i\d+", i) for i in ids)
    again, _, _ = convert.convert(src, ROOT)
    assert ids == [c["id"] for c in all_cards(again)], "ids changed between runs"


def test_tatweel_left(pages, src):
    """Only a carrier in Uthmani text or a spaced dash may keep its tatweel."""
    for card in all_cards(pages):
        text = card["text"]
        for m in re.finditer(TATWEEL, text):
            i = m.start()
            after = text[i + 1 : i + 4]
            carrier = card["script"] == "uthmani" and re.match("[ً-ࣰٟ-ࣲٰ]*[ٔۧ]", after)
            dash = text[i - 1 : i] == " " and text[i + 1 : i + 2] == " "
            assert carrier or dash, f"{card['id']}: {text}"
            assert not text[i + 1 :].startswith("ٰ"), card["id"]


def test_dagger_alef(pages, src):
    """p88: ءَآلۡـَٔـٰنَ keeps the hamza carrier and loses the one before U+0670."""
    # As typed on p88: madd alif as U+0627 U+0653, hamza before fatha (step 4).
    want = "ءَآلۡـَٰٔنَ"
    p88 = [c["text"] for c in all_cards(pages) if c["id"].startswith("p088")]
    assert any(want in t for t in p88), "p88 aan not converted as expected"
    yabunayya = "يَٰبُنَىَّ"
    p87 = [c["text"] for c in all_cards(pages) if c["id"].startswith("p087")]
    assert any(yabunayya in t for t in p87), "p87 yabunayya keeps its tatweel"


def test_forms_and_number(pages, src):
    card = parse_one("بَـ/ـبَـ/ـبَ/[بَـ]يت")
    assert card["text"] == "بَ بَ بَ بَيت", card["text"]
    assert [f["form"] for f in card["forms"]] == ["initial", "medial", "final"]
    card = parse_one("~١ـ السكون~")
    assert (card["number"], card["text"]) == ("١", "السكون"), card
    card = parse_one("~( ـۡ )~")
    assert card["text"] == "( ۡ )" and card["lone_marks"][0]["text"] == "ۡ", card


def test_colours(pages, src):
    card = parse_one("أَ[بۡ]", "marks=red")
    assert card["colours"] == [
        [0, "base", "ink"],
        [1, "mark", "red"],
        [2, "base", "red"],
        [3, "mark", "red"],
    ], card["colours"]


_MUSHAF = []


def mushaf():
    """The Mushaf index, built once (it takes a few seconds)."""
    if not _MUSHAF:
        _MUSHAF.append(compare.Mushaf(Path(compare.config_path("mushaf"))))
    return _MUSHAF[0]


def find_card(pages, ident):
    return next(c for c in all_cards(pages) if c["id"] == ident)


def test_mushaf_places(pages, src):
    """plan.md: one example has three places, the other only one."""
    level, res = compare.check_mushaf(find_card(pages, "p043-r01-i1"), mushaf())
    assert (level, res[0]["refs"]) == ("exact", ["15:88", "16:127", "27:70"]), res
    level, res = compare.check_mushaf(find_card(pages, "p046-r01-i1"), mushaf())
    # أَوۡفُوا۟: the book's rounded zero U+06DF is the Mujamma's U+0652.
    assert (level, res[0]["refs"]) == ("normalized", ["26:181"]), res


def test_mushaf_normalising(pages, src):
    """p88 ءَآلۡـَٔـٰنَ: NFC puts the marks in order and joins alif + madda, so
    the only difference left is the Mushaf's pause mark after بِهِۦٓ."""
    level, res = compare.check_mushaf(find_card(pages, "p088-r07-i1"), mushaf())
    assert (level, res[0]["refs"], res[0]["diff"]) == ("waqf", ["10:51"], "->U+06DA")


def test_mushaf_prefix_and_cells(pages, src):
    """p37 leaves off the Mushaf's wa-; p42 splits one word into two cells."""
    level, res = compare.check_mushaf(find_card(pages, "p037-r09-i1"), mushaf())
    assert (level, res[0]["refs"], res[0]["prefix"]) == ("waqf", ["2:61"], "yes")
    level, res = compare.check_mushaf(find_card(pages, "p042-r01-i2"), mushaf())
    assert level == "exact" and res[0]["text"] == "ٱلۡبُرُوجِ", res


def test_changes_applied(pages, src):
    """changes.csv corrects a card only while it still reads the old text."""
    assert find_card(pages, "p021-r04-i4")["text"] == "مَثَلُ"
    stale = [{"sections": [{"cards": [{"id": "x", "text": "أ"}]}]}]
    problems: list[str] = []
    tmp = ROOT / ".tmp" / "changes-test.csv"
    tmp.parent.mkdir(exist_ok=True)
    tmp.write_text("id,old,new\nx,ب,ت\n", encoding="utf-8")
    convert.apply_changes(stale, tmp, problems)
    assert problems and stale[0]["sections"][0]["cards"][0]["text"] == "أ"


def test_section_options(pages, src):
    """section-options.csv adds marks=red where seed/book left it out (p50 s4)."""
    card = find_card(pages, "p050-r04-i1")  # خِطۡـࣰٔا: kasra and sukun on ink
    assert card["colours"][1] == [1, "mark", "red"], card["colours"][:3]
    # inkmarks=red: marks on black letters red, on blue letters blue (p33 s1).
    runs = {c[0]: c[2] for c in find_card(pages, "p033-r01-i2")["colours"]}
    assert (runs[1], runs[11]) == ("blue", "red"), runs  # قُ and the kasra of لِ
    # The small waw takes the harakat colour (p37 قَمِيصَهُۥ).
    assert find_card(pages, "p037-r04-i1")["colours"][-1][2] == "red"
    assert find_card(pages, "p031-r01-i1")["colours"][0][2] == "blue"
    # retint=purple:blue: the p74 story prints blue; its title keeps red.
    story = {c[2] for c in find_card(pages, "p074-r02-i1")["colours"] if c[1] == "base"}
    assert story == {"blue"}, story
    assert find_card(pages, "p049-r02-i1")["colours"][0][2] == "blue"  # ink=blue
    # inkcol / inkitem: one column or some cards of a section take another ink.
    assert find_card(pages, "p089-r02-i2")["colours"][0][2] == "ink"
    assert find_card(pages, "p089-r02-i3")["colours"][0][2] == "purple"
    assert find_card(pages, "p094-r04-i1")["colours"][0][2] == "ink"
    assert find_card(pages, "p094-r05-i1")["colours"][0][2] == "purple"
    # recolour=green:red@1: only the first column of the p89 table turns red.
    assert find_card(pages, "p089-r02-i1")["colours"][0][2] == "red"
    assert "green" in {c[2] for c in find_card(pages, "p089-r02-i2")["colours"]}
    # plainletters=ink: letters turn black, harakat and the small waw stay red;
    # with @columns the label column keeps its red.
    card = find_card(pages, "p084-r05-i1")
    letters = {(card["text"][i], c) for i, k, c in card["colours"] if k == "base"}
    assert {c for ch, c in letters if ch != "ۥ"} == {"ink"}, letters
    assert ("ۥ", "red") in letters
    assert "red" in {c for _, k, c in card["colours"] if k == "mark"}
    assert find_card(pages, "p080-r02-i1")["colours"][0][2] == "red"
    # tileform=initial: the one-letter tiles of p27 take an initial form.
    assert find_card(pages, "p027-r01-i1")["forms"][0]["form"] == "initial"
    assert "forms" not in find_card(pages, "p027-r02-i1")


def test_dropped_letter(pages, src):
    """changes.csv may drop a letter; every colour index still meets its letter."""
    import unicodedata

    for cid, kept in (
        ("p061-r02-i1", "عَلَى وَقْتِهِ"),
        ("p074-r04-i1", "عَلَى النِّعَمِ"),
    ):
        card = find_card(pages, cid)
        assert kept in card["text"], cid
        for n, kind, _ in card["colours"]:
            is_mark = unicodedata.category(card["text"][n]) == "Mn"
            assert is_mark == (kind == "mark"), (cid, n, card["text"][n], kind)


def test_html_alignment(pages, src):
    """Cards in another order on the site still pair; strangers stay apart."""
    book = ["ابتث", "جحخد", "ذرزس", "شصضط"]
    html = ["ابتث", "ذرزس", "جحخد", "ظعغف"]
    assert compare.align(book, html) == [0, 2, 1, None]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default=convert.default_src(), help="seed/book folder")
    src = Path(ap.parse_args().src)
    pages, _, problems = convert.convert(src, ROOT)
    if problems:
        print("converter stops:", *problems[:5], sep="\n  ", file=sys.stderr)
        return 1
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn(pages, src)
                print(f"ok   {name}")
            except AssertionError as exc:
                failed += 1
                print(f"FAIL {name}: {exc}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
