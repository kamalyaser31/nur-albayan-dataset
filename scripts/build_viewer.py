"""Write viewer/data.js and viewer/assets.js for the card viewer.

data.js holds pages/*.json and fonts/fonts.json; assets.js holds the HarfBuzz
wasm and, base64, the fonts that draw the cards: the Mushaf font, the shipped
Noto Naskh Arabic, and the book's card font when config.local.ini names its
file ([paths] imlaei_font_file, e.g. Simplified Arabic Bold simpbdo.ttf). The
viewer opens straight from disk (file://), where browsers refuse to fetch
files, so all of it travels inside scripts instead.

    python scripts/build_viewer.py
"""

import argparse
import base64
import configparser
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WASM = Path("viewer") / "vendor" / "hb.wasm"
QURAN_FONT = Path("fonts") / "UthmanicHafs-v-3.0.ttf"
FREE_FONT = Path("fonts") / "NotoNaskhArabic.ttf"


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode("ascii")


def book_font(root: Path) -> Path | None:
    """The book's card font file named in config.local.ini, if it exists."""
    config = configparser.ConfigParser()
    config.read(root / "config.local.ini", encoding="utf-8-sig")
    name = config.get("paths", "imlaei_font_file", fallback="").strip()
    if name and Path(name).is_file():
        return Path(name)
    if name:
        print(f"imlaei_font_file not found: {name}", file=sys.stderr)
    return None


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
            "wasm": b64(root / WASM),
            "quranFont": b64(root / QURAN_FONT),
            "freeFont": b64(root / FREE_FONT),
        }
        book = book_font(root)
        if book:
            assets["bookFont"] = b64(book)
            assets["bookFontFile"] = book.name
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
    print(
        f"{out.relative_to(root)}: {out.stat().st_size // 1024} KB, "
        f"card font {assets.get('bookFontFile', FREE_FONT.name)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
