"""Compare seed/book cards with the nur-albayan-pages HTML cards, page by page.

Report only: nothing is written. Text is compared after removing tags, seed
markup, tatweel, spaces and separators, then NFC normalisation (so mark order
such as shadda+kasra does not count as a difference).
"""

import argparse
import difflib
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

TAG = re.compile(r"<[^>]+>")
SEED_MARKUP = re.compile(r"[\[\]<>{}~@]")
SEPARATORS = re.compile(r"[A-Za-z\s=/\-–()]+")
HTML_CARD = re.compile(r"""\{w:\s*(["'])(.*?)(?<!\\)\1""")


def norm(text):
    text = TAG.sub("", text).replace("&nbsp;", "").replace("\u0640", "")
    return unicodedata.normalize("NFC", SEPARATORS.sub("", text))


def html_cards(path):
    text = path.read_text(encoding="utf-8-sig")
    return [norm(m.group(2)) for m in HTML_CARD.finditer(text)]


def seed_cards(path):
    cards, in_section = [], False
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("## "):
            in_section = True
        elif in_section and line.strip() and not line.startswith(("//", "note:")):
            cards += [
                norm(SEED_MARKUP.sub("", c)) for c in line.split(";") if c.strip()
            ]
    return cards


def page_pairs(pages_dir, seed_dir):
    for n in range(1, 96):
        html, seed = pages_dir / f"{n}.html", seed_dir / f"{n:03d}.txt"
        if not html.exists():
            yield n, None, seed_cards(seed)
        else:
            yield n, html_cards(html), seed_cards(seed)


def report(pairs):
    total = Counter()
    for n, hc, sc in pairs:
        if hc is None:
            print(f"{n}\tno-html\tseed={len(sc)}")
            continue
        if not hc:
            print(f"{n}\thtml-other-format\tseed={len(sc)}")
            continue
        h, s = Counter(hc), Counter(sc)
        same = sum((h & s).values())
        only_h, only_s = list((h - s).elements()), list((s - h).elements())
        total.update(same=same, only_html=len(only_h), only_seed=len(only_s))
        line = f"{n}\thtml={len(hc)}\tseed={len(sc)}\tsame={same}"
        if only_h or only_s:
            line += f"\tH:{' | '.join(only_h)}\tS:{' | '.join(only_s)}"
        print(line)
    print(dict(total))


def stats(pairs, top):
    """Tally code-point substitutions on pages whose card counts match."""
    subs, example = Counter(), {}
    for n, hc, sc in pairs:
        if not hc or len(hc) != len(sc):
            continue
        for a, b in zip(hc, sc):
            sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op == "equal":
                    continue
                key = (
                    " ".join(f"{ord(c):04X}" for c in a[i1:i2]) or "-",
                    " ".join(f"{ord(c):04X}" for c in b[j1:j2]) or "-",
                )
                subs[key] += 1
                example.setdefault(key, f"p{n} H:{a} S:{b}")
    for (x, y), count in subs.most_common(top):
        print(f"{count}\tH[{x}] S[{y}]\t{example[(x, y)]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pages", type=Path, help="nur-albayan-pages/pages folder")
    parser.add_argument("seed", type=Path, help="nur-albayan/seed/book folder")
    parser.add_argument(
        "--stats", type=int, metavar="N", help="show the N most common substitutions"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    pairs = list(page_pairs(args.pages, args.seed))
    if args.stats:
        stats(pairs, args.stats)
    else:
        report(pairs)


if __name__ == "__main__":
    main()
