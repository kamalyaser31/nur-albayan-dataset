"""Write exports/items.csv, one row per card, from pages/*.json.

python scripts/export_items.py
"""

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = (
    "id page section kind label type script number text forms lone_marks picture"
    " pill colours"
).split()


def colour_runs(colours: list) -> str:
    """Compact colours: start-end:kind:colour, runs of one colour."""
    runs: list[list] = []
    for n, kind, col in colours:
        if runs and runs[-1][1] == n - 1 and runs[-1][2:] == [kind, col]:
            runs[-1][1] = n
        else:
            runs.append([n, n, kind, col])
    return " ".join(f"{a}-{b}:{k}:{c}" for a, b, k, c in runs)


def rows(root: Path):
    for path in sorted((root / "pages").glob("*.json")):
        page = json.loads(path.read_text(encoding="utf-8-sig"))
        for sec in page["sections"]:
            for c in sec["cards"]:
                yield [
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT, help="dataset folder")
    root = ap.parse_args().root
    out = root / "exports" / "items.csv"
    try:
        out.parent.mkdir(exist_ok=True)
        with out.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(FIELDS)
            n = 0
            for n, row in enumerate(rows(root), 1):
                w.writerow(row)
    except (OSError, ValueError, KeyError) as err:
        print(f"export_items: {err}", file=sys.stderr)
        return 1
    print(f"{out.relative_to(root)}: {n} cards")
    return 0


if __name__ == "__main__":
    sys.exit(main())
