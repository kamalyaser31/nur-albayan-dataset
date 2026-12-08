"""Write viewer/data.js and viewer/assets.js for the card viewer.

data.js holds pages/*.json and fonts/fonts.json; assets.js holds the HarfBuzz
wasm and the Mushaf font (base64) that draw the Qur'anic cards. The viewer
opens straight from disk (file://), where browsers refuse to fetch files, so
both travel inside scripts instead.

    python scripts/build_viewer.py
"""

import argparse
import base64
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WASM = Path("viewer") / "vendor" / "hb.wasm"
QURAN_FONT = Path("fonts") / "UthmanicHafs-v-3.0.ttf"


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
        assets = {
            "wasm": base64.b64encode((root / WASM).read_bytes()).decode("ascii"),
            "quranFont": base64.b64encode((root / QURAN_FONT).read_bytes()).decode(
                "ascii"
            ),
        }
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
    out = root / "viewer" / "assets.js"
    out.write_text(
        "// Built by scripts/build_viewer.py; do not edit.\n"
        f"window.NUR_ASSETS = {dump(assets)};\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"{out.relative_to(root)}: {out.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
