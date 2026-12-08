"""Write viewer/data.js from pages/*.json and fonts/fonts.json.

The viewer opens straight from disk (file://), where browsers refuse to fetch
JSON, so the pages travel inside one script instead.

    python scripts/build_viewer.py
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT, help="dataset folder")
    root = ap.parse_args().root
    try:
        pages = [
            json.loads(p.read_text(encoding="utf-8-sig"))
            for p in sorted((root / "pages").glob("*.json"))
        ]
        style = json.loads((root / "fonts" / "fonts.json").read_text("utf-8-sig"))
    except (OSError, ValueError) as err:
        print(f"cannot read the dataset: {err}", file=sys.stderr)
        return 1
    out = root / "viewer" / "data.js"
    out.write_text(
        "// Built by scripts/build_viewer.py; do not edit.\n"
        f"window.NUR_STYLE = {dump(style)};\n"
        f"window.NUR_PAGES = {dump(pages)};\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"{out.relative_to(root)}: {len(pages)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
