"""Compare every dataset card with its two witnesses; change no text.

Witness 1: the nur-albayan-pages HTML cards, after folding that site's font tricks.
Witness 2: the Mushaf text (KFGQPC UthmanicHafs via hafs-quran-text.json), for
types A and B1 only. Writes review.csv (one row per card, the work list of step 4)
and quran-refs.csv (where each Quranic card is in the Mushaf).

    python scripts/compare.py [--pages 43-46]
"""

from __future__ import annotations

import argparse
import configparser
import csv
import difflib
import json
import re
import sys
import unicodedata
from bisect import bisect_right
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TATWEEL = "\u0640"

# --- witness 1: the HTML pages -------------------------------------------------
# Shorter cards are too common to be matched inside running text.
JOIN_MIN = 6
HTML_CARD = re.compile(r"""\{w:\s*(["'])(.*?)(?<!\\)\1""")
TAG = re.compile(r"<[^>]+>")
# The site's encodings for its font, folded on both sides (project_state.md):
# tanween forms, dotted final yeh, round sukun for the rounded zero, arrows.
HTML_FOLD = str.maketrans(
    {
        "\u08f0": "\u064b",
        "\u0657": "\u064b",
        "\u08f1": "\u064c",
        "\u065e": "\u064c",
        "\u08f2": "\u064d",
        "\u0656": "\u064d",
        "\u064a": "\u0649",
        "\u06df": "\u0652",
    }
)
HTML_DROP = re.compile("[\\s\u0640|\u25c4\u2190\\-\u2013=/()]+|&nbsp;")


def html_norm(text: str) -> str:
    text = HTML_DROP.sub("", TAG.sub("", text))
    return unicodedata.normalize("NFC", text.translate(HTML_FOLD))


def html_cards(path: Path) -> list[str] | None:
    """The page's HTML cards in order; None when the page has no card list."""
    if not path.exists():
        return None
    cards = [m.group(2) for m in HTML_CARD.finditer(path.read_text("utf-8-sig"))]
    return [html_norm(c) for c in cards] or None


def align(book: list[str], html: list[str]) -> list[int | None]:
    """For each book card, the index of its HTML card, or None.

    Equal runs pair in order; every card left over then takes the most similar
    free HTML card on the page (the site sometimes orders cards differently),
    and only when they are at least 60% alike.
    """
    match: list[int | None] = [None] * len(book)
    sm = difflib.SequenceMatcher(None, book, html, autojunk=False)
    for op, i1, i2, j1, _ in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                match[i1 + k] = j1 + k
    free = set(range(len(html))) - set(match)
    for i in range(len(book)):
        if match[i] is not None or not free:
            continue
        best = max(free, key=lambda j: ratio(book[i], html[j]))
        if ratio(book[i], html[best]) >= 0.6:
            match[i] = best
            free.remove(best)
    return match


def ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def describe(a: str, b: str) -> str:
    """Code-point differences, a = book, b = witness: 'U+064E>U+0650 ...'."""
    out = []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op != "equal":
            x = " ".join(f"U+{ord(c):04X}" for c in a[i1:i2]) or "-"
            y = " ".join(f"U+{ord(c):04X}" for c in b[j1:j2]) or "-"
            out.append(f"{x}>{y}")
    return "; ".join(out)


# --- witness 2: the Mushaf -----------------------------------------------------
MARK_CLASS = "ً-ٰٟۖ-ࣰۭ-ࣲ"
PAUSE = re.compile(r"[ۖ-ۜ۞۩۝0-9٠-٩()\[\].,:;،؛]")
MARKS = re.compile(f"[{MARK_CLASS}ـ]")
FINAL_YEH = re.compile(f"ي(?=[{MARK_CLASS}]*$)")
SKELETON_FOLD = str.maketrans(
    {
        "ٱ": "ا",
        "آ": "ا",
        "أ": "ا",
        "إ": "ا",
        "ى": "ي",
    }
)
# The looser "spelling" level: alif and hamza seats ignored, so a Quranic word
# typed in ordinary spelling (مَئَارِبُ for the Mushaf's
# مَـَٔارِبُ) is still placed.
SPELLING_DROP = re.compile("[اءئؤ]")
# A prefix the book may leave off its first word: wa- or fa- with its fatha.
CLITIC = re.compile("^[وف]َ")
SPLIT = re.compile(" (?:-|←|=|ـ) ")
# The Mushaf shapes the tanween by the next word (open before idgham/ikhfa);
# the book often prints the closed form: its own way (plan.md), told apart.
TANWEEN_FOLD = str.maketrans({"ࣰ": "ً", "ࣱ": "ٌ", "ࣲ": "ٍ"})
LEVELS = ("exact", "tanween", "marks", "spelling")


def mushaf_word(word: str) -> str:
    """One word as compared with the Mushaf (normalization.md).

    NFC orders the marks and joins U+0627 U+0653 into U+0622; the book's rounded
    zero U+06DF is the Mujamma's U+0652; the book prints a word-final yeh dotless
    like the alif maqsura, the Mujamma dots it. Tatweel and pause marks are not
    compared.
    """
    word = PAUSE.sub("", word).replace(TATWEEL, "").replace("۟", "ْ")
    return FINAL_YEH.sub("ى", unicodedata.normalize("NFC", word))


def skeleton(word: str) -> str:
    return MARKS.sub("", mushaf_word(word)).translate(SKELETON_FOLD)


def form(word: str, level: str) -> str:
    if level == "exact":
        return mushaf_word(word)
    if level == "tanween":
        return mushaf_word(word).translate(TANWEEN_FOLD)
    if level == "marks":
        return skeleton(word)
    return SPELLING_DROP.sub("", skeleton(word))


class Mushaf:
    def __init__(self, path: Path):
        ayahs = json.loads(path.read_text("utf-8"))["ayahs"]
        self.raw: list[str] = []
        self.starts: list[int] = []
        self.keys: list[str] = []
        for key, text in ayahs.items():
            self.starts.append(len(self.raw))
            self.keys.append(key)
            self.raw += [w for w in text.split() if mushaf_word(w)]
        self.hay = {lv: [form(w, lv) for w in self.raw] for lv in LEVELS}
        self.index: dict[str, dict[str, list[int]]] = {lv: {} for lv in LEVELS}
        self.clitic_index: dict[str, dict[str, list[int]]] = {lv: {} for lv in LEVELS}
        for n, w in enumerate(self.raw):
            bare = CLITIC.sub("", mushaf_word(w))
            for lv in LEVELS:
                self.index[lv].setdefault(self.hay[lv][n], []).append(n)
                if bare != mushaf_word(w):
                    self.clitic_index[lv].setdefault(form(bare, lv), []).append(n)

    def ref(self, start: int, length: int) -> str:
        a = self.keys[bisect_right(self.starts, start) - 1]
        b = self.keys[bisect_right(self.starts, start + length - 1) - 1]
        if a == b:
            return a
        sa, _ = a.split(":")
        sb, vb = b.split(":")
        return f"{a}-{vb}" if sa == sb else f"{a}-{b}"

    def find(self, words: list[str], level: str) -> tuple[list[int], bool]:
        """Start positions of words in the Mushaf; True when the Mushaf's first
        word carries a wa- or fa- the book left off."""
        seq = [form(w, level) for w in words]
        hay, n = self.hay[level], len(seq)

        def hits(starts):
            return [p for p in starts if hay[p + 1 : p + n] == seq[1:]]

        found = hits(self.index[level].get(seq[0], []))
        if found:
            return found, False
        return hits(self.clitic_index[level].get(seq[0], [])), True


def quran_chunks(card: dict) -> list[list[str]]:
    """The Quranic runs of a card, split at separators. Cells are syllables of
    one word (p42 ٱلۡبُ/رُوجِ), so they join; parenthesised marks are dropped."""
    text = card["text"]
    if "cells" in card:
        text = "".join(text[a:b] for a, b in card["cells"])
    if re.sub(r"\([^)]*\)", "", text).strip():
        text = re.sub(r"\([^)]*\)", " ", text)
    chunks = []
    for part in SPLIT.split(text):
        words = [w for w in part.split() if skeleton(w)]
        if words:
            chunks.append(words)
    return chunks


def check_mushaf(card: dict, mushaf: Mushaf) -> tuple[str, list[dict]]:
    """Return (exact|tanween|marks|spelling|none, one result per chunk)."""
    results = []
    for words in quran_chunks(card):
        level, hits, clitic = "none", [], False
        for lv in LEVELS:
            hits, clitic = mushaf.find(words, lv)
            if hits:
                level = lv
                break
        refs = sorted({mushaf.ref(p, len(words)) for p in hits}, key=ref_key)
        found = " ".join(mushaf.raw[hits[0] : hits[0] + len(words)]) if hits else ""
        results.append(
            {
                "text": " ".join(words),
                "level": level,
                "refs": refs,
                "mushaf": found,
                "prefix": "yes" if hits and clitic else "",
            }
        )
    order = ("none", "spelling", "marks", "tanween", "exact")
    worst = min((r["level"] for r in results), key=order.index, default="none")
    return worst, results


def ref_key(ref: str) -> tuple[int, int]:
    s, v = ref.split("-")[0].split(":")
    return int(s), int(v)


# --- the report ----------------------------------------------------------------
def page_range(spec: str | None) -> set[int] | None:
    if not spec:
        return None
    a, _, b = spec.partition("-")
    return set(range(int(a), int(b or a) + 1))


def compare(pages_dir: Path, html_dir: Path, mushaf: Mushaf, wanted):
    review, refs, extras = [], [], []
    for path in sorted(pages_dir.glob("*.json")):
        page = json.loads(path.read_text("utf-8"))
        if wanted and page["page"] not in wanted:
            continue
        cards = [c for s in page["sections"] for c in s["cards"]]
        html = html_cards(html_dir / f"{page['page']}.html")
        book = [html_norm(c["text"]) for c in cards]
        match = align(book, html) if html else [None] * len(cards)
        # The site cuts stories and long verses at other points: a card read
        # whole inside the joined text of the other side still agrees.
        html_all, book_all = "".join(html or []), "".join(book)
        if html:
            used = {j for j in match if j is not None}
            extras += [
                (page["page"], html[j])
                for j in range(len(html))
                if j not in used and html[j] not in book_all
            ]
        for card, norm, j in zip(cards, book, match):
            if j is None and html and len(norm) >= JOIN_MIN and norm in html_all:
                h_state, h_note = "agree", ""
            elif j is None:
                h_state, h_note = "none", "" if html else "no HTML card list"
            elif html[j] == norm:
                h_state, h_note = "agree", ""
            else:
                h_state, h_note = "differ", f"{html[j]} ({describe(norm, html[j])})"
            m_state, chunks = "-", []
            if card["type"] in ("A", "B1"):
                m_state, chunks = check_mushaf(card, mushaf)
                for ch in chunks:
                    refs.append(
                        [card["id"], card["type"], ch["text"], ch["level"]]
                        + [len(ch["refs"]), " ".join(ch["refs"]), ch["prefix"]]
                        + [ch["mushaf"], ""]
                    )
            # Most serious first: the HTML reads otherwise (a typing slip is
            # likely), the Mushaf lacks the words, or only the marks differ
            # (often the book's own teaching spelling).
            if h_state == "differ":
                status = "differ_html"
            elif m_state == "none":
                status = "not_in_mushaf"
            elif m_state == "spelling":
                status = "mushaf_spelling"
            elif m_state == "marks":
                status = "mushaf_marks"
            elif m_state == "tanween":
                status = "mushaf_tanween"
            elif h_state == "agree" or m_state == "exact":
                status = "agree"
            else:
                status = "no_witness"
            notes = [h_note] if h_note and h_state == "differ" else []
            for ch in chunks:
                if ch["level"] in ("tanween", "marks", "spelling"):
                    notes.append(f"mushaf: {ch['mushaf']}")
                elif ch["level"] == "none":
                    notes.append(f"not in mushaf: {ch['text']}")
            review.append(
                [card["id"], page["page"], card["type"], card["script"], card["text"]]
                + [h_state, m_state, status, " | ".join(notes)]
            )
    return review, refs, extras


def write_csv(path: Path, header: list[str], rows: list) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def config_path(key: str) -> str | None:
    cfg = configparser.ConfigParser()
    cfg.read(ROOT / "config.local.ini", encoding="utf-8")
    return cfg.get("paths", key, fallback=None)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--html", default=config_path("html_pages"), help="pages/ of nur-albayan-pages"
    )
    ap.add_argument(
        "--mushaf", default=config_path("mushaf"), help="hafs-quran-text.json"
    )
    ap.add_argument("--pages", help="a page or range, e.g. 43-46 (default: all)")
    ap.add_argument(
        "--out", default=str(ROOT), help="where review.csv and quran-refs.csv go"
    )
    args = ap.parse_args(argv)
    if not (args.html and args.mushaf):
        ap.error("--html and --mushaf are required (or [paths] in config.local.ini)")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        mushaf = Mushaf(Path(args.mushaf))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    review, refs, extras = compare(
        ROOT / "pages", Path(args.html), mushaf, page_range(args.pages)
    )
    out = Path(args.out)
    write_csv(
        out / "review.csv",
        "id page type script text html mushaf status notes".split(),
        review,
    )
    write_csv(
        out / "quran-refs.csv",
        "id type text match count refs prefix mushaf_text decision".split(),
        refs,
    )
    count = {}
    for row in review:
        count[row[7]] = count.get(row[7], 0) + 1
    print(
        f"{len(review)} cards: "
        + ", ".join(f"{k} {v}" for k, v in sorted(count.items()))
    )
    level = {}
    for row in refs:
        level[(row[1], row[3])] = level.get((row[1], row[3]), 0) + 1
    print(
        "mushaf: " + ", ".join(f"{t} {lv} {n}" for (t, lv), n in sorted(level.items()))
    )
    print(f"HTML cards with no book card: {len(extras)}")
    for page, text in extras:
        print(f"  p{page}: {text}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
