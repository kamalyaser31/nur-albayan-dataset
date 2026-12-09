"""Build nur-bayan/, the folder a site copies to draw the cards as the viewer does.

nur-bayan.js joins HarfBuzz (viewer/vendor/hb.js, hbjs.js), viewer/render.js
and viewer/nur-bayan-api.js; nur-bayan.css is viewer/cards.css turned for a
shadow root; style.json is fonts/fonts.json; pages/ copies the dataset; the
fonts take fixed names; checksums.txt lists every file's SHA-256.

    python scripts/build_package.py
"""

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

from build_viewer import book_font

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [
    "viewer/vendor/hb.js",
    "viewer/vendor/hbjs.js",
    "viewer/render.js",
    "viewer/nur-bayan-api.js",
]
FONTS = {
    "quran.ttf": "fonts/UthmanicHafs-v-3.0.ttf",
    "naskh.ttf": "fonts/NotoNaskhArabic.ttf",
    "heading.ttf": "fonts/Lalezar-Regular.ttf",
}
LICENCES = {
    "LICENSE-harfbuzzjs.txt": "viewer/vendor/LICENSE-harfbuzzjs.txt",
    "fonts/OFL-notonaskharabic.txt": "fonts/OFL-notonaskharabic.txt",
    "fonts/OFL-lalezar.txt": "fonts/OFL-lalezar.txt",
}
# cards.css speaks to a page (:root, body); in the package it lives in a
# shadow root, whose host takes those rules.
SHADOW = [
    (
        ":root {",
        ":host {\n  display: block;\n  background: var(--paper);\n  color: var(--ink);",
    ),
    ("body.free-font {", ":host(.free-font) {"),
]
SHADOW_EXTRA = (
    "\n/* Card numbers when the host carries class show-ids. */\n"
    ":host(.show-ids) .nb-id { display: block; }\n"
    "/* word() draws inline, in the host text's size, on no paper. */\n"
    ":host(span) { display: inline-block; background: none; }\n"
    "span.nb-viewer { display: inline; }\n"
)


def shadow_css(text: str) -> str:
    for old, new in SHADOW:
        if old not in text:
            raise ValueError(f"cards.css lacks {old!r}")
        text = text.replace(old, new, 1)
    return text + SHADOW_EXTRA


def build(root: Path) -> Path:
    out = root / "nur-bayan"
    if out.exists():
        shutil.rmtree(out)
    (out / "fonts").mkdir(parents=True)
    (out / "pages").mkdir()
    parts = [
        "/* nur-bayan: Nur al-Bayan cards drawn as the book prints them."
        " Built by scripts/build_package.py; do not edit. */"
    ]
    parts += [(root / s).read_text(encoding="utf-8-sig") for s in SCRIPTS]
    (out / "nur-bayan.js").write_text(
        "\n;\n".join(parts), encoding="utf-8", newline="\n"
    )
    css = shadow_css((root / "viewer" / "cards.css").read_text(encoding="utf-8-sig"))
    (out / "nur-bayan.css").write_text(css, encoding="utf-8", newline="\n")
    shutil.copyfile(root / "fonts" / "fonts.json", out / "style.json")
    shutil.copyfile(root / "viewer" / "vendor" / "hb.wasm", out / "hb.wasm")
    for name, src in FONTS.items():
        shutil.copyfile(root / src, out / "fonts" / name)
    for name, src in LICENCES.items():
        shutil.copyfile(root / src, out / name)
    book = book_font(root)
    if book:
        shutil.copyfile(book, out / "fonts" / "book.ttf")
    else:
        print("no book font: imlaei cards fall back to Noto Naskh", file=sys.stderr)
    for page in sorted((root / "pages").glob("*.json")):
        shutil.copyfile(page, out / "pages" / page.name)
    files = sorted(p for p in out.rglob("*") if p.is_file())
    lines = [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}"
        for p in files
    ]
    (out / "checksums.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8", newline="\n"
    )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=ROOT, help="dataset folder")
    root = ap.parse_args().root
    try:
        out = build(root)
    except (OSError, ValueError) as err:
        print(f"cannot build the package: {err}", file=sys.stderr)
        return 1
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"{out.relative_to(root)}: {size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
