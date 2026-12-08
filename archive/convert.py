"""Convert the hand-typed book pages (seed/book/NNN.txt) into the dataset files.

Reads the page DSL of the nur-albayan repo (read only) and writes pages/NNN.json and
exports/items.csv. The text stays as typed in seed/book; the only change is the
tatweel (U+0640) rule of normalization.md. A tatweel that fits no class stops the run
with a report on stderr, and nothing is written.

    python scripts/convert.py --src <nur-albayan>/seed/book
"""

from __future__ import annotations

import argparse
import configparser
import csv
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TATWEEL = "ـ"
HAMZA_ABOVE = "ٔ"
SMALL_HIGH_YEH = "ۧ"
DAGGER_ALEF = "ٰ"

# What the book app draws as a mark (src/components/book/word.tsx in nur-albayan):
# these characters take the section's marks= colour.
APP_MARKS = re.compile("[ؐ-ًؚ-ٰٟۖ-ۜ۟-ۤۧۨ" "۪-ۭ࣓-ࣿ]")
# For the tatweel rule the small waw and yeh (U+06E5, U+06E6) also sit on a carrier.
CLUSTER_MARKS = re.compile(APP_MARKS.pattern[:-1] + "ۥۦ]")
# Uthmani marks make an item Uthmani, the naskh sukun makes it naskh (scriptOf in
# nur-albayan src/modules/book/item-dsl.ts).
UTHMANI_MARKS = re.compile("[ٱۖ-ࣰۭۜۡۢ-ࣲ]")
NASKH_MARKS = re.compile("ْ")
BOUNDARY_PUNCT = set("()[]{}.,:;!?«»\"'،؛؟۝")

ROLE_OF_BRACKET = {"[": "target", "{": "contrast", "<": "secondary", "~": "rule"}
CLOSE_OF = {"[": "]", "{": "}", "<": ">", "~": "~"}
ROLE_COLOUR = {
    "target": "red",
    "contrast": "blue",
    "secondary": "purple",
    "rule": "green",
    "separator": "green",
    "base": "ink",
}
SEPARATORS = re.compile("( - | ← | = )")
SUFFIX = re.compile(r"(?:#([gsd])|@([a-z]+)|&([a-z0-9-]+))$")
# Tiles, pictures and the prose that states a rule are never Mushaf text.
MANUAL_KINDS = {"letter_tiles", "picture_grid", "rule_definition"}
HEADER_KEYS = ("unit", "lesson", "observe", "title", "subtitle", "note")
STAT_KEYS = (
    "dagger",
    "carrier_kept",
    "carrier_dropped",
    "form",
    "join",
    "lone_mark",
    "number",
    "stretch",
    "dash",
)
CELL = "\x00"  # stands for the "/" cell divider while the text is processed
# Kamal (2026-12-07): the dataset covers book pages 8 to 95 only.
FIRST_PAGE = 8
SMALL_WAW_YEH = "ۥۦ"


@dataclass
class Char:
    ch: str
    role: str
    seg: int
    cell: int


def is_letter(ch: str) -> bool:
    return (
        ch != TATWEEL
        and unicodedata.category(ch).startswith("L")
        and not CLUSTER_MARKS.match(ch)
    )


def is_boundary(c: Char) -> bool:
    return (
        c.ch.isspace()
        or c.ch == CELL
        or c.role == "separator"
        or c.ch in BOUNDARY_PUNCT
    )


def token_span(chars: list[Char], i: int) -> tuple[int, int]:
    a = i
    while a > 0 and not is_boundary(chars[a - 1]):
        a -= 1
    b = i + 1
    while b < len(chars) and not is_boundary(chars[b]):
        b += 1
    return a, b


def cluster_end(chars: list[Char], i: int) -> int:
    j = i + 1
    while j < len(chars) and CLUSTER_MARKS.match(chars[j].ch):
        j += 1
    return j


def classify_tatweel(chars: list[Char], i: int, quranic: bool) -> tuple[str, str]:
    """Return (class, detail) for the tatweel at chars[i]; class "?" is unknown."""
    end = cluster_end(chars, i)
    cluster = "".join(x.ch for x in chars[i + 1 : end])
    if HAMZA_ABOVE in cluster or SMALL_HIGH_YEH in cluster:
        return ("carrier_kept", "") if quranic else ("carrier_dropped", "")
    if DAGGER_ALEF in cluster:
        return "dagger", ""
    a, b = token_span(chars, i)
    letters = [k for k in range(a, b) if is_letter(chars[k].ch)]
    prev = [k for k in letters if k < i]
    nxt = [k for k in letters if k >= end]
    if not letters and any(chars[k].ch.isdigit() for k in range(a, i)):
        first = next(k for k, x in enumerate(chars) if not x.ch.isspace())
        if a <= first < b:
            return "number", ""
        return "?", "numbering tatweel not at the start of the text"
    if not letters:
        if cluster:
            return "lone_mark", ""
        if any(CLUSTER_MARKS.match(chars[k].ch) for k in range(a, b)):
            # The second carrier of a mark shown medially, as in (ـٌـ) on p60.
            return "lone_mark", "second"
        # Kamal (2026-12-07): a lone tatweel between two spaces is the printed
        # dash between listed items; it stays as typed.
        spaced = 0 < i < len(chars) - 1 and all(
            chars[k].ch.isspace() for k in (i - 1, i + 1)
        )
        if spaced:
            return "dash", ""
        return "?", "bare tatweel not between two spaces"
    if prev and nxt:
        if chars[prev[-1]].seg != chars[nxt[0]].seg:
            return "join", ""
        # Kamal (2026-12-07): a decorative stretch inside a word is dropped.
        return "stretch", ""
    if nxt:
        return "form", "final"
    if not cluster.strip(SMALL_WAW_YEH):
        return "form", "initial"
    return "?", "harakah written after a trailing tatweel"


def apply_tatweel_rule(chars, quranic, stats, problems, where):
    """Resolve every tatweel; return (chars, forms, lone_mark_indexes, number)."""
    drop: set[int] = set()
    forms: dict[tuple[int, int], set] = {}
    lone: list[int] = []
    number = None
    for i, c in enumerate(chars):
        if c.ch != TATWEEL:
            continue
        kind, detail = classify_tatweel(chars, i, quranic)
        if kind == "?":
            text = "".join(x.ch for x in chars).replace(CELL, "/")
            problems.append(f"{where}: {detail}: {text[:90]}")
            continue
        stats[kind] += 1
        if kind in ("carrier_kept", "dash"):
            continue
        drop.add(i)
        if kind == "lone_mark" and detail != "second":
            lone.append(i + 1)
        elif kind == "form":
            forms.setdefault(token_span(chars, i), set()).add(detail)
        elif kind == "number":
            a, _ = token_span(chars, i)
            number = "".join(x.ch for x in chars[a:i] if x.ch.isdigit())
            b = i + 1
            while b < len(chars) and chars[b].ch.isspace():
                b += 1
            drop.update(range(a, b))
    keep = [k for k in range(len(chars)) if k not in drop]
    new_index = {k: n for n, k in enumerate(keep)}

    def remap(a: int, b: int) -> tuple[int, int]:
        kept = [new_index[k] for k in range(a, b) if k in new_index]
        return kept[0], kept[-1] + 1

    form_list = [
        (*remap(a, b), "medial" if len(sides) == 2 else next(iter(sides)))
        for (a, b), sides in sorted(forms.items())
    ]
    lone_kept = [new_index[k] for k in lone if k in new_index]
    return [chars[k] for k in keep], form_list, lone_kept, number


def split_segments(text: str) -> list[tuple[str, str]]:
    """Split one item into (text, role) runs; "/" becomes the CELL mark."""
    runs: list[tuple[str, str]] = []

    def push(t: str, role: str) -> None:
        for part in SEPARATORS.split(t):
            if part:
                runs.append((part, "separator" if SEPARATORS.fullmatch(part) else role))

    i, buf = 0, ""
    while i < len(text):
        ch = text[i]
        if ch in ROLE_OF_BRACKET:
            push(buf, "base")
            buf = ""
            end = text.find(CLOSE_OF[ch], i + 1)
            if end < 0:
                raise ValueError(f"unclosed {ch} in: {text}")
            push(text[i + 1 : end].replace("/", CELL), ROLE_OF_BRACKET[ch])
            i = end + 1
        else:
            buf += CELL if ch == "/" else ch
            i += 1
    push(buf, "base")
    return runs


def script_of(text: str, page_script: str) -> str:
    if UTHMANI_MARKS.search(text):
        return "uthmani"
    if NASKH_MARKS.search(text):
        return "imlaei"
    return page_script


def to_chars(runs: list[tuple[str, str]]) -> list[Char]:
    chars, cell = [], 0
    for seg, (text, role) in enumerate(runs):
        for ch in text:
            chars.append(Char(ch, role, seg, cell))
            if ch == CELL:
                cell += 1
    return chars


def finish(chars, forms, lone, number, colour_of) -> dict:
    """Build the output fields; each CELL mark becomes one space in the text."""
    text, colours, cells, start = [], [], [], 0
    for n, c in enumerate(chars):
        if c.ch == CELL:
            cells.append([start, n])
            start = n + 1
            text.append(" ")
            continue
        text.append(c.ch)
        if not c.ch.isspace():
            kind = "mark" if APP_MARKS.match(c.ch) else "base"
            colours.append([n, kind, colour_of(c, kind)])
    if cells:
        cells.append([start, len(chars)])
    s = "".join(text)
    lead = len(s) - len(s.lstrip())
    s = s.strip()
    out = {"text": s}
    if number:
        out["number"] = number
    if cells:
        out["cells"] = [[a - lead, b - lead] for a, b in cells]
    if forms:
        out["forms"] = [
            {"start": a - lead, "end": b - lead, "form": f} for a, b, f in forms
        ]
    if lone:
        out["lone_marks"] = [
            {
                "index": k - lead,
                "text": s[k - lead],
                "name": unicodedata.name(s[k - lead]),
            }
            for k in lone
        ]
    out["colours"] = [[n - lead, k, col] for n, k, col in colours]
    return out


def parse_options(line: str) -> tuple[str, dict]:
    kind, *opts = re.split(r"\s+(?=\w+=)", line[3:].strip())
    cfg = {}
    for o in opts:
        k, _, v = o.partition("=")
        cfg[k] = v
    return kind.strip(), cfg


def pill_of(cfg: dict, row_band: int, index: int) -> str | None:
    """The card's printed pill colour (paletteOf in nur-albayan page-view.tsx)."""
    if cfg.get("colors"):
        rows = cfg["colors"].split(",")
        return rows[min(row_band, len(rows) - 1)]
    if cfg.get("colcolors"):
        cols = cfg["colcolors"].split(",")
        return cols[index % int(cfg.get("cols", len(cols)))]
    return None


def word_tokens(text: str) -> list[str]:
    """Words of a card: whitespace tokens that hold at least one letter."""
    return [t for t in text.split() if any(is_letter(ch) for ch in t)]


def letters_in(token: str) -> int:
    return sum(1 for ch in token if is_letter(ch))


def is_quranic(card: dict, check: str, kind: str, titles: str, label: str) -> bool:
    """Whether a card goes to the Mushaf check (project_state.md, 2026-12-07).

    When in doubt a card goes to the check: it only raises differences.
    """
    if check == "manual" or kind in MANUAL_KINDS:
        return False
    if check == "quran" or "قرآن" in label:
        return True
    return card["script"] == "uthmani" and (
        card["page_script"] == "uthmani" or "قرآن" in titles
    )


def card_type(card: dict, quranic: bool) -> str:
    """A, B1, C or D; the rule is written out in README.md."""
    tokens = word_tokens(card["text"])
    if not quranic:
        return "C" if all(letters_in(t) <= 2 for t in tokens) else "D"
    if card.get("forms") or card.get("lone_marks") or not tokens:
        return "C"
    if all(letters_in(t) <= 1 for t in tokens):
        return "C"
    return "B1" if len(tokens) == 1 else "A"


def parse_item(src, page_script, section, row, band, stats, problems, where):
    text = src
    tint = picture = None
    while m := SUFFIX.search(text):
        if m.group(2):
            tint = m.group(2)
        elif m.group(3):
            picture = m.group(3)
        text = text[: m.start()].rstrip()
    runs = split_segments(text)
    script = script_of("".join(t for t, _ in runs), page_script)
    if section.get("kind") == "rule_definition":
        # Rule text is prose the book sets in its Naskh, even on Qur'anic pages
        # and around a word with a Mushaf mark (p. 83).
        script = "imlaei"
    chars, forms, lone, number = apply_tatweel_rule(
        to_chars(runs), script == "uthmani", stats, problems, where
    )
    cfg = section["options"]
    # tileform=<form>: the book prints each one-letter tile in that joining form
    # with a kashida, as the dagger-alif tiles of page 27 that seed/book typed
    # without a tatweel.
    letters = [c for c in chars if c.ch.strip() and not APP_MARKS.match(c.ch)]
    if cfg.get("tileform") and not forms and len(letters) == 1:
        forms = [(0, len(chars), cfg["tileform"])]
    strip = cfg["strip"].split(",") if cfg.get("strip") else []
    last_cell = max((c.cell for c in chars), default=0)
    # retint=<from>:<to>: seed/book tinted the letters one colour where the book
    # prints another, as purple for the blue stories of pages 69 and 74.
    old_tint, _, new_tint = cfg.get("retint", "").partition(":")
    if tint and tint == old_tint:
        tint = new_tint
    # inkcol=<column>:<colour> and inkitem=<n>,<n>:<colour> (1-based) give the
    # plain letters of one table column or of some cards another ink, as the
    # ordinary-spelling column of pages 89-91 and the hadith lines of page 94.
    ink = cfg.get("ink")
    index = len(section["cards"])
    for opt, place in (
        ("inkcol", index % int(cfg.get("cols", 1)) + 1),
        ("inkitem", index + 1),
    ):
        where, _, colour = cfg.get(opt, "").partition(":")
        if str(place) in where.split(","):
            ink = colour

    # recolour=<from>:<to>[@<column>]: a role colour seed/book gives that the
    # book prints otherwise, as the red table headings of pages 89-91.
    swap, _, column = cfg.get("recolour", "").partition("@")
    old_colour, _, new_colour = swap.partition(":")
    if column and int(column) != index % int(cfg.get("cols", 1)) + 1:
        old_colour = ""

    # plainletters=<colour>[@<column>,<column>]: the book prints the letters
    # seed/book coloured in that colour and keeps only their harakat and the
    # small waw and yeh coloured, as the tarteel examples of pages 65-89.
    plain, _, plain_cols = cfg.get("plainletters", "").partition("@")
    if plain_cols and str(index % int(cfg.get("cols", 1)) + 1) not in plain_cols.split(
        ","
    ):
        plain = ""

    def colour_of(c: Char, kind: str) -> str:
        if (
            plain
            and kind == "base"
            and c.role != "separator"
            and c.ch not in SMALL_WAW_YEH
        ):
            return plain
        colour = book_colour(c, kind)
        return new_colour if old_colour and colour == old_colour else colour

    def book_colour(c: Char, kind: str) -> str:
        # picture_grid: the letter's forms before the picture word take strip=.
        if strip and c.cell < last_cell:
            return strip[c.cell % len(strip)]
        if kind == "mark" and cfg.get("marks"):
            return cfg["marks"]
        ink_mark = c.role == "base" and tint in (None, "ink")
        # The book prints the small waw and yeh like harakat, though Unicode
        # counts them as letters.
        mark_like = kind == "mark" or c.ch in SMALL_WAW_YEH
        if ink_mark and mark_like and (cfg.get("inkmarks") or cfg.get("marks")):
            return cfg.get("inkmarks") or cfg["marks"]
        # ink=<colour>: the section prints its plain letters (and their marks)
        # in that colour instead of black, as on pages 70-71.
        if c.role == "base" and not tint and ink:
            return ink
        if c.role == "base" and tint:
            return tint
        return ROLE_COLOUR[c.role]

    card = {"row": row, "script": script}
    card |= finish(chars, forms, lone, number, colour_of)
    if picture:
        card["picture"] = picture
    pill = pill_of(cfg, band, len(section["cards"]))
    if pill:
        card["pill"] = pill
    card["colours"] = card.pop("colours")
    return card


def read_section_options(options_csv: Path) -> dict:
    """section-options.csv: reviewed section options seed/book left out."""
    try:
        with options_csv.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except FileNotFoundError:
        return {}
    extra: dict = {}
    for row in rows:
        key = (int(row["page"]), int(row["section"]))
        extra.setdefault(key, {})[row["option"].strip()] = row["value"].strip()
    return extra


def parse_page(
    path: Path, check: str, stats: dict, problems: list, extra: dict | None = None
) -> dict:
    extra = extra or {}
    head: dict[str, str] = {}
    sections: list[dict] = []
    current = None
    row = band = 0
    for lineno, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("## "):
            kind, cfg = parse_options(line)
            key = (int(path.stem), len(sections) + 1)
            for opt, value in extra.pop(key, {}).items():
                # "-" removes an option; a row seed/book has caught up with is stale.
                if (opt in cfg) != (value == "-"):
                    problems.append(f"section-options.csv p{key[0]} s{key[1]}: {opt}")
                if value == "-":
                    cfg.pop(opt, None)
                else:
                    cfg[opt] = value
            current = {"kind": kind, "options": cfg, "cards": []}
            sections.append(current)
            band = 0
            continue
        kv = re.match(r"^([a-z]+):\s*(.*)$", line)
        if kv and current is None:
            head[kv.group(1)] = kv.group(2)
            continue
        if current is None:
            raise ValueError(f"{path.name}:{lineno} content before the first section")
        row += 1
        page_script = "uthmani" if head.get("script") == "uthmani" else "imlaei"
        for n, item in enumerate(line.split(" ; "), 1):
            where = f"{path.name}:{lineno} item {n}"
            card = parse_item(
                item.strip(), page_script, current, row, band, stats, problems, where
            )
            card = {"item": n} | card
            current["cards"].append(card)
        band += 1
    page = int(head["page"])
    page_script = "uthmani" if head.get("script") == "uthmani" else "imlaei"
    header = {}
    for key in HEADER_KEYS:
        if key in head:
            chars, forms, lone, number = apply_tatweel_rule(
                [Char(ch, "base", 0, 0) for ch in head[key]],
                False,
                stats,
                problems,
                f"{path.name} {key}:",
            )
            out = finish(chars, forms, lone, number, lambda c, k: "ink")
            out.pop("colours")
            header[key] = out if len(out) > 1 else out["text"]
    titles = head.get("title", "") + " " + head.get("subtitle", "")
    width = max(2, len(str(row)))
    for s_index, sec in enumerate(sections, 1):
        label = sec["options"].get("label", "")
        for card in sec["cards"]:
            card["page_script"] = page_script
            quranic = is_quranic(card, check, sec["kind"], titles, label)
            del card["page_script"]
            if card.get("number") and label.startswith(card["number"]):
                # The number belongs to the heading printed above the rule (p. 83).
                del card["number"]
            card["type"] = card_type(card, quranic)
            row_id = f"{card['row']:0{width}d}"
            ident = f"p{page:03d}-r{row_id}-i{card['item']}"
            card_with_id = {"id": ident, "section": s_index, "type": card["type"]}
            card_with_id |= {k: v for k, v in card.items() if k != "type"}
            card.clear()
            card.update(card_with_id)
    return {
        "page": page,
        "script": page_script,
        "check": check,
        "header": header,
        "sections": sections,
    }


def compact_json(data) -> str:
    """Indented JSON with each innermost list on one line."""
    text = json.dumps(data, ensure_ascii=False, indent=1)
    return re.sub(
        r"\[\s+([^\[\]{}]*?)\s+\]",
        lambda m: "[" + re.sub(r",\s+", ", ", m.group(1)) + "]",
        text,
    )


def colour_runs(colours: list) -> str:
    """Compact colours for the CSV: start-end:kind:colour, runs of one colour."""
    runs: list[list] = []
    for n, kind, col in colours:
        if runs and runs[-1][1] == n - 1 and runs[-1][2:] == [kind, col]:
            runs[-1][1] = n
        else:
            runs.append([n, n, kind, col])
    return " ".join(f"{a}-{b}:{k}:{c}" for a, b, k, c in runs)


def read_checks(status_csv: Path) -> dict[int, str]:
    with status_csv.open(encoding="utf-8-sig", newline="") as fh:
        return {int(r["page"]): r["check"] for r in csv.DictReader(fh)}


def convert(src: Path, out_root: Path) -> tuple[list, dict, list]:
    """Parse every page; return (pages, tatweel counts, unclassified places)."""
    checks = read_checks(out_root / "status.csv")
    stats = dict.fromkeys(STAT_KEYS, 0)
    problems: list[str] = []
    extra = read_section_options(out_root / "section-options.csv")
    pages = [
        parse_page(path, checks[int(path.stem)], stats, problems, extra)
        for path in sorted(src.glob("*.txt"))
        if int(path.stem) >= FIRST_PAGE
    ]
    problems += [f"section-options.csv p{p} s{s}: no such section" for p, s in extra]
    apply_changes(pages, out_root / "changes.csv", problems)
    apply_colour_changes(pages, out_root / "colour-changes.csv", problems)
    return pages, stats, problems


def apply_colour_changes(pages: list, colours_csv: Path, problems: list) -> None:
    """colour-changes.csv: id,index,old,new for one letter or mark of a card."""
    try:
        with colours_csv.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except FileNotFoundError:
        return
    cards = {c["id"]: c for p in pages for s in p["sections"] for c in s["cards"]}
    for row in rows:
        where = f"colour-changes.csv {row['id']}[{row['index']}]"
        card = cards.get(row["id"])
        entry = next(
            (e for e in (card or {}).get("colours", []) if e[0] == int(row["index"])),
            None,
        )
        if entry is None:
            problems.append(f"{where}: no such card or index")
        elif entry[2] != row["old"]:
            problems.append(f"{where}: reads {entry[2]}")
        else:
            entry[2] = row["new"]


def apply_changes(pages: list, changes_csv: Path, problems: list) -> None:
    """Apply the reviewed corrections of changes.csv (seed/book stays read-only).

    A change applies only when the card still reads its old value. A new text of
    the same length replaces it; a shorter one may only drop characters, and the
    card's colour, form and cell indexes then shift so each keeps its letter.
    """
    try:
        with changes_csv.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except FileNotFoundError:
        return
    cards = {c["id"]: c for p in pages for s in p["sections"] for c in s["cards"]}
    for row in rows:
        card = cards.get(row["id"])
        if card is None:
            problems.append(f"changes.csv {row['id']}: no such card")
        elif card["text"] != row["old"]:
            problems.append(f"changes.csv {row['id']}: card reads {card['text']}")
        elif len(row["new"]) == len(row["old"]):
            card["text"] = row["new"]
        elif (gone := dropped_indexes(row["old"], row["new"])) is None:
            problems.append(
                f"changes.csv {row['id']}: a shorter text may only drop characters"
            )
        else:
            card["text"] = row["new"]
            drop_from_card(card, gone)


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
    """Shift every index of a card past the dropped characters (Kamal 2026-12-07:
    the book prints «عَلَى» without the dagger alef in p061-r02-i1, p074-r04-i1)."""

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


CSV_FIELDS = (
    "id page section kind label type script number text forms lone_marks picture"
    " pill colours"
).split()


def write_outputs(pages: list, out_root: Path) -> None:
    pages_dir = out_root / "pages"
    pages_dir.mkdir(exist_ok=True)
    (out_root / "exports").mkdir(exist_ok=True)
    rows = []
    for page in pages:
        path = pages_dir / f"{page['page']:03d}.json"
        path.write_text(compact_json(page) + "\n", encoding="utf-8", newline="\n")
        for sec in page["sections"]:
            for c in sec["cards"]:
                rows.append(
                    [
                        c["id"],
                        page["page"],
                        c["section"],
                        sec["kind"],
                        sec["options"].get("label", ""),
                        c["type"],
                        c["script"],
                        c.get("number", ""),
                        c["text"],
                        " ".join(
                            f"{f['start']}-{f['end']}:{f['form']}"
                            for f in c.get("forms", [])
                        ),
                        " ".join(m["name"] for m in c.get("lone_marks", [])),
                        c.get("picture", ""),
                        c.get("pill", ""),
                        colour_runs(c["colours"]),
                    ]
                )
    with (out_root / "exports" / "items.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(CSV_FIELDS)
        w.writerows(rows)


def default_src() -> str | None:
    cfg = configparser.ConfigParser()
    try:
        cfg.read(ROOT / "config.local.ini", encoding="utf-8")
        return cfg.get("paths", "seed_book")
    except configparser.Error:
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--src",
        default=default_src(),
        help="the seed/book folder of nur-albayan "
        "(default: [paths] seed_book in config.local.ini)",
    )
    ap.add_argument("--out", default=str(ROOT), help="dataset root (default: repo)")
    ap.add_argument(
        "--dry-run", action="store_true", help="check and count, write nothing"
    )
    args = ap.parse_args(argv)
    if not args.src:
        ap.error("--src is required (or set [paths] seed_book in config.local.ini)")
    src = Path(args.src)
    if not src.is_dir():
        print(f"error: no such folder: {src}", file=sys.stderr)
        return 1
    pages, stats, problems = convert(src, Path(args.out))
    if problems:
        print(
            f"{len(problems)} problem(s) (tatweel or changes.csv); nothing written:",
            file=sys.stderr,
        )
        for p in problems:
            print(f"  {p}", file=sys.stderr)
        return 2
    if not args.dry_run:
        write_outputs(pages, Path(args.out))
    cards = sum(len(s["cards"]) for p in pages for s in p["sections"])
    print(f"{len(pages)} pages, {cards} cards")
    print("tatweel: " + ", ".join(f"{k} {v}" for k, v in stats.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
