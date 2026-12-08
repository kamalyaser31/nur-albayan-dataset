/*
 * render.js: draw a Nur al-Bayan card (pages/NNN.json) as the book prints it.
 *
 *   await NurBayan.init(window.NUR_ASSETS)     -> true when the Mushaf font is ready
 *   NurBayan.renderCard(card, section, style)  -> <li> element
 *   NurBayan.renderPage(page, style)           -> <article> element
 *   NurBayan.fitRows(scope)                    after layout
 *
 * style is fonts/fonts.json (colours, pills). Load ../fonts/fonts.css first,
 * and before init: vendor/hb.js, vendor/hbjs.js (harfbuzzjs 0.10.3), assets.js.
 * Cards whose script is uthmani are drawn in SVG once init has resolved true.
 * No framework and no build step, so any page or app can reuse it.
 */
(function (root) {
  "use strict";

  const TATWEEL = "\u0640";

  // Where the book shows a letter's joining form, seed/book typed a tatweel
  // and the dataset records the form instead; draw the tatweel back.
  function insertions(card) {
    const before = {};
    const after = {};
    const add = (map, i) => { map[i] = (map[i] || 0) + 1; };
    for (const f of card.forms || []) {
      if (f.form === "initial" || f.form === "medial") add(after, f.end - 1);
      if (f.form === "final" || f.form === "medial") add(before, f.start);
    }
    for (const m of card.lone_marks || []) add(before, m.index);
    return { before, after };
  }

  // One piece per character, each with the colour of its letter or mark.
  function pieces(card, from, to, lineBreak) {
    const chars = Array.from(card.text);
    const colour = {};
    const kind = {};
    for (const [i, k, c] of card.colours || []) {
      colour[i] = c;
      kind[i] = k;
    }
    // A kashida after a letter's marks still lengthens the letter, not a mark.
    const letterColour = (i) => {
      let j = i;
      while (j > 0 && kind[j] === "mark") j--;
      return colour[j];
    };
    const { before, after } = insertions(card);
    const out = [];
    for (let i = from; i < to; i++) {
      const own = colour[i] || null;
      // A tatweel takes the colour of the letter it lengthens.
      const near = own || colour[i + 1] || colour[i - 1] || "ink";
      for (let k = 0; k < (before[i] || 0); k++) out.push([TATWEEL, near]);
      out.push([i === lineBreak ? "\n" : chars[i], own]);
      for (let k = 0; k < (after[i] || 0); k++) out.push([TATWEEL, letterColour(i) || near]);
    }
    return out;
  }

  const ZWJ = "\u200d";
  const MARK = /\p{Mn}/u;
  const ARABIC_LETTER = /[\u0620-\u064a\u0640\u066e-\u06d3\u06d5\u06fa-\u06ff]/;
  // Letters that join only to the letter before them, never to the next one.
  const RIGHT_JOINING = /[\u0621-\u0625\u0627\u0629\u062f-\u0632\u0648\u0671-\u0673\u0675-\u0677\u0688-\u0699\u06c0-\u06cb\u06cd\u06cf\u06d2\u06d3\u06d5\u06ee\u06ef]/;

  function lastLetter(text) {
    for (const ch of Array.from(text).reverse()) if (!MARK.test(ch) && ch !== ZWJ) return ch;
    return "";
  }

  function firstLetter(text) {
    for (const ch of text) if (!MARK.test(ch) && ch !== ZWJ) return ch;
    return "";
  }

  // Some browsers shape each element apart, and a font ligature takes one
  // colour: a ZWJ on both sides of a colour change between two joined letters
  // keeps them joined and each in its own colour.
  function joinBoundaries(runs) {
    for (let k = 1; k < runs.length; k++) {
      const prev = runs[k - 1];
      const next = runs[k];
      const before = lastLetter(prev[0]);
      const after = firstLetter(next[0]);
      const joins = ARABIC_LETTER.test(before) && !RIGHT_JOINING.test(before)
        && ARABIC_LETTER.test(after) && after !== "\u0621";
      if (joins) {
        prev[0] += ZWJ;
        next[0] = ZWJ + next[0];
      }
    }
    return runs;
  }

  // Chromium paints a mark in its letter's colour whatever element holds it.
  // So a mark coloured apart from its letter takes two layers: below, the full
  // text with each letter in its mark's colour; above, the letters alone in
  // their own colours, covering the letters below and leaving the marks.
  function layered(list, style) {
    const resolved = [];
    let current = "ink";
    for (const [ch, c] of list) {
      current = c || current;
      resolved.push([ch, current]);
    }
    const below = resolved.map(([ch, c], i) => {
      if (MARK.test(ch)) return [ch, c];
      for (let j = i + 1; j < resolved.length && MARK.test(resolved[j][0]); j++) {
        if (resolved[j][1] !== c) return [ch, resolved[j][1]];
      }
      return [ch, c];
    });
    const split = below.some(([, c], i) => c !== resolved[i][1]);
    if (!split) return colourRuns(resolved, style);
    const box = document.createElement("span");
    box.className = "nb-layers";
    const under = document.createElement("span");
    under.appendChild(colourRuns(below, style));
    const over = document.createElement("span");
    over.className = "nb-over";
    over.setAttribute("aria-hidden", "true");
    over.appendChild(colourRuns(resolved.filter(([ch]) => !MARK.test(ch)), style));
    box.append(under, over);
    box.flatten = () => colourRuns(resolved, style);
    return box;
  }

  // Runs of one colour become one span; spaces join the run they sit in.
  function colourRuns(list, style) {
    const runs = [];
    let current;
    for (const [ch, c] of list) {
      const colour = c || current || "ink";
      if (!runs.length || colour !== current) {
        runs.push([ch, colour]);
        current = colour;
      } else {
        runs[runs.length - 1][0] += ch;
      }
    }
    const frag = document.createDocumentFragment();
    for (const [text, colour] of joinBoundaries(runs)) {
      const span = document.createElement("span");
      span.style.color = (style.colours || {})[colour] || colour;
      span.dataset.colour = colour;
      span.textContent = text;
      frag.appendChild(span);
    }
    return frag;
  }

  // ---- Qur'anic cards: HarfBuzz shapes the text in the Madinah Mushaf font
  // (KFGQPC Uthmanic Hafs v3.0) and every glyph is drawn as an SVG path in the
  // colour of its own character, since Chromium paints a mark in its letter's
  // colour (Khaled Hosny, csswg-drafts#699).
  let quran = null;

  function fromBase64(text) {
    const bin = atob(text);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }

  // assets: window.NUR_ASSETS from assets.js; needs vendor/hb.js and hbjs.js.
  // Resolves false (and the Qur'anic cards fall back to plain text) on failure.
  async function init(assets) {
    try {
      const font = fromBase64(assets.quranFont);
      const hb = root.hbjs(await root.createHarfBuzz({ wasmBinary: fromBase64(assets.wasm) }));
      const face = hb.createFace(hb.createBlob(font), 0);
      const hbFont = hb.createFont(face);
      const ext = hbFont.hExtents();
      quran = { hb, font: hbFont, upem: face.upem, ascender: ext.ascender, descender: ext.descender,
        cmap: new Set(face.collectUnicodes()), paths: new Map() };
      if (root.FontFace && root.document) {
        // The spaces between the drawn words keep the Mushaf font's own width.
        const space = new FontFace("Nur Hafs Space", font, { unicodeRange: "U+0020" });
        document.fonts.add(await space.load());
      }
      return true;
    } catch (err) {
      console.error("Qur'anic font unavailable:", err);
      quran = null;
      return false;
    }
  }

  // The dataset follows hafs.json of quran-text; the font wants two of its
  // characters spelt otherwise. For display only: the data never changes.
  const DISPLAY_MAP = { "۟": "ْ", "آ": "آ" };
  // Signs the book prints in its Naskh: they stay text (fonts.json).
  const TEXT_ONLY = /[\s\-:=.()←]/;

  function shapeOnce(text, features) {
    const { hb, font } = quran;
    const buf = hb.createBuffer();
    buf.addText(text);
    buf.setDirection("rtl");
    buf.guessSegmentProperties();
    buf.setClusterLevel(2); // CHARACTERS: marks keep their own clusters
    hb.shape(font, buf, features.join(","));
    const infos = buf.getGlyphInfos();
    const pos = buf.getGlyphPositions();
    buf.destroy();
    return infos.map((g, i) => ({ gid: g.codepoint, cl: g.cluster, ...pos[i] }));
  }

  // The font's contextual ligatures swallow some marks and letters into one
  // glyph (إِ، رۡ، لۡأٓ، بِـَٔا، lam-lam-heh...). shapeWithTrace names each
  // ligature's components; the calt/liga/rlig features are then switched off
  // on each component coloured apart from the ligature's first character
  // (hb_feature_t start/end), so it is drawn as its own glyph.
  function ligatureSplits(text, colours, features) {
    const { hb, font } = quran;
    const buf = hb.createBuffer();
    buf.addText(text);
    buf.setDirection("rtl");
    buf.guessSegmentProperties();
    buf.setClusterLevel(2);
    const trace = hb.shapeWithTrace(font, buf, features.join(","), 0, 0);
    buf.destroy();
    const extra = [];
    let prev = null;
    for (const entry of trace) {
      if (!entry.glyphs) continue;
      const m = /^ligated glyph at (\d+)/.exec(entry.m);
      if (prev && m) {
        const after = new Set(entry.t.map((g) => g.cl));
        const head = prev[Number(m[1])].cl;
        for (const g of prev) {
          const i = g.cl;
          if (!after.has(i) && colours[i] !== colours[head]) {
            for (const f of ["calt", "liga", "rlig"]) extra.push(`-${f}[${i}:${i + 1}]`);
          }
        }
      }
      prev = entry.t;
    }
    return extra;
  }

  // One word (no spaces) -> glyphs in visual order with their colours.
  function shapeWord(text, colours) {
    const features = [];
    let glyphs = shapeOnce(text, features);
    for (let round = 0; round < 3; round++) {
      // Cluster level 2 leaves a character without a glyph of its own only
      // when a ligature took it in.
      const seen = new Set(glyphs.map((g) => g.cl));
      let swallowed = false;
      for (let i = 0; i < text.length; i++) if (!seen.has(i)) swallowed = true;
      if (!swallowed || new Set(colours).size < 2) break;
      const extra = ligatureSplits(text, colours, features);
      if (!extra.length) break;
      features.push(...extra);
      glyphs = shapeOnce(text, features);
    }
    let x = 0;
    for (const g of glyphs) {
      g.x = x + g.x_offset;
      g.y = g.y_offset;
      g.colour = colours[g.cl];
      x += g.x_advance;
    }
    return { glyphs, width: x, features };
  }

  function glyphPath(gid) {
    if (!quran.paths.has(gid)) quran.paths.set(gid, quran.font.glyphToPath(gid));
    return quran.paths.get(gid);
  }

  const SVG = "http://www.w3.org/2000/svg";

  function wordSvg(text, colours, style) {
    const { upem, ascender, descender } = quran;
    const { glyphs, width } = shapeWord(text, colours);
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("class", "nb-qw");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.setAttribute("viewBox", `0 ${-ascender} ${width} ${ascender - descender}`);
    svg.style.width = width / upem + "em";
    svg.style.height = (ascender - descender) / upem + "em";
    svg.style.verticalAlign = descender / upem + "em";
    for (const g of glyphs) {
      const d = glyphPath(g.gid);
      if (!d) continue;
      const path = document.createElementNS(SVG, "path");
      path.setAttribute("d", d);
      path.setAttribute("transform", `translate(${g.x} ${-g.y}) scale(1 -1)`);
      path.setAttribute("fill", (style.colours || {})[g.colour] || g.colour);
      path.dataset.colour = g.colour;
      svg.appendChild(path);
    }
    return svg;
  }

  // pieces() -> words drawn in the Mushaf font, the rest (spaces, line breaks,
  // signs not in the font) left as text in its colour.
  function quranRun(list, style) {
    const chars = [];
    const colours = [];
    let current = "ink";
    // The madda of a plain آ takes the colour of the harakat beside it: the
    // book prints a black alif with a red madda where the harakat are red.
    const markColour = (n) => {
      for (const k of [n - 1, n + 1, n - 2, n + 2]) {
        const e = list[k];
        if (e && /\p{Mn}/u.test(e[0]) && e[1]) return e[1];
      }
      return null;
    };
    list.forEach(([ch, c], n) => {
      current = c || current;
      for (const d of DISPLAY_MAP[ch] || ch) {
        chars.push(d);
        const madda = ch === "آ" && d === "ٓ" && current === "ink";
        colours.push((madda && markColour(n)) || current);
      }
    });
    const frag = document.createDocumentFragment();
    let i = 0;
    while (i < chars.length) {
      const asText = (k) => TEXT_ONLY.test(chars[k]) || !quran.cmap.has(chars[k].codePointAt(0));
      let j = i;
      const text = asText(i);
      while (j < chars.length && asText(j) === text) j++;
      if (text) {
        frag.appendChild(colourRuns(chars.slice(i, j).map((ch, k) => [ch, colours[i + k]]), style));
      } else {
        frag.appendChild(wordSvg(chars.slice(i, j).join(""), colours.slice(i, j), style));
      }
      i = j;
    }
    return frag;
  }

  // In a rule table the book sets the signs in brackets after an example,
  // as in ( ـۡ ), on a line of their own under it.
  function bracketBreak(card, kind) {
    if (kind !== "rule_table") return -1;
    const m = /(\s\([^()]*\))+\s*$/.exec(card.text);
    return m ? Array.from(card.text.slice(0, m.index)).length : -1;
  }

  function cardText(card, style, kind) {
    const box = document.createElement("span");
    box.className = "nb-text";
    box.lang = "ar";
    const length = Array.from(card.text).length;
    const lineBreak = bracketBreak(card, kind);
    const role = (style.roles || {}).quran || {};
    const page = parseInt(card.id.slice(1, 4), 10);
    const naskh = (role.naskh_kinds || []).includes(kind) && page <= (role.naskh_last_page || Infinity);
    const drawn = Boolean(quran) && card.script === "uthmani" && !naskh;
    const draw = drawn ? (list) => quranRun(list, style) : (list) => layered(list, style);
    if (drawn) {
      box.classList.add("nb-quran");
      box.setAttribute("aria-hidden", "true");
    }
    if (card.number) {
      const first = (card.colours || [])[0];
      box.appendChild(colourRuns([[card.number + TATWEEL + " ", first ? first[2] : "ink"]], style));
    }
    if (card.cells && card.cells.length > 1) {
      // Segmented pills: each cell sits in its own box with a divider.
      for (const [a, b] of card.cells) {
        const cell = document.createElement("span");
        cell.className = "nb-cell";
        cell.appendChild(draw(pieces(card, a, b, lineBreak)));
        box.appendChild(cell);
      }
    } else {
      box.appendChild(draw(pieces(card, 0, length, lineBreak)));
    }
    return box;
  }

  // The drawn card is hidden from screen readers; they read, and a copy takes,
  // the card's own text instead.
  function spokenText(card) {
    const span = document.createElement("span");
    span.className = "sr-only";
    span.lang = "ar";
    span.textContent = (card.number ? card.number + " " : "") + card.text;
    return span;
  }

  function renderCard(card, section, style) {
    const li = document.createElement("li");
    li.className = "nb-card nb-" + section.kind + " nb-" + card.script;
    if (!["story", "rule_definition", "rule_table"].includes(section.kind)) li.classList.add("nb-oneline");
    li.dataset.id = card.id;
    const pill = card.pill && (style.pills || {})[card.pill];
    if (pill) {
      li.style.setProperty("--fill", pill[0]);
      li.style.setProperty("--line", pill[1]);
    } else {
      li.classList.add("nb-plain");
    }
    const text = cardText(card, style, section.kind);
    if (text.classList.contains("nb-quran")) li.appendChild(spokenText(card));
    li.appendChild(text);
    if (card.picture) {
      const pic = document.createElement("span");
      pic.className = "nb-picture";
      pic.textContent = "صورة: " + card.picture;
      li.appendChild(pic);
    }
    const id = document.createElement("span");
    id.className = "nb-id";
    id.lang = "en";
    id.textContent = card.id;
    li.appendChild(id);
    return li;
  }

  // Header values keep seed/book's markup: [red] {blue} <purple> ~green~.
  // A value is a string or {text, number, forms}; forms are the joining forms
  // the book prints with a kashida, at code-point offsets of the raw text.
  const HEADER_BRACKETS = { "[": ["]", "red"], "{": ["}", "blue"], "<": [">", "purple"], "~": ["~", "green"] };

  function headerRuns(value, style) {
    const v = typeof value === "string" ? { text: value } : value;
    const chars = Array.from(v.text);
    const after = new Set();
    for (const f of v.forms || []) if (f.form === "initial" || f.form === "medial") after.add(f.end - 1);
    const runs = [];
    let colour = "inherit";
    let close = null;
    const push = (s, c) => {
      if (runs.length && runs[runs.length - 1][1] === c) runs[runs.length - 1][0] += s;
      else runs.push([s, c]);
    };
    if (v.number) push(v.number + TATWEEL + " ", "inherit");
    chars.forEach((ch, i) => {
      if (close && ch === close) {
        colour = "inherit";
        close = null;
      } else if (!close && HEADER_BRACKETS[ch]) {
        [close, colour] = HEADER_BRACKETS[ch];
      } else {
        push(ch + (after.has(i) ? TATWEEL : ""), colour);
      }
    });
    return colourRuns(runs, style);
  }

  function renderPage(page, style) {
    const article = document.createElement("article");
    article.className = "nb-page";
    article.lang = "ar";
    const h = page.header || {};
    const title = document.createElement("h2");
    title.className = "nb-title";
    if (h.title) title.appendChild(headerRuns(h.title, style));
    else title.textContent = "صفحة " + page.page;
    article.appendChild(title);
    if (h.subtitle) {
      const sub = document.createElement("p");
      sub.className = "nb-subtitle";
      sub.appendChild(headerRuns(h.subtitle, style));
      article.appendChild(sub);
    }
    page.sections.forEach((section, n) => {
      const sec = document.createElement("section");
      sec.className = "nb-section nb-kind-" + section.kind;
      const label = section.options && section.options.label;
      const heading = document.createElement("h3");
      heading.className = label ? "nb-label" : "nb-label nb-hidden";
      heading.textContent = label || "القسم " + (n + 1);
      sec.appendChild(heading);
      // One list per printed row, so a short row sits centred as in the book.
      // A printed row may hold more cards than cols= says (p77 has six).
      const perRow = {};
      for (const card of section.cards) perRow[card.row] = (perRow[card.row] || 0) + 1;
      const cols = Math.max(Number((section.options && section.options.cols) || 1), ...Object.values(perRow));
      let list = null;
      let row;
      for (const card of section.cards) {
        if (!list || card.row !== row) {
          list = document.createElement("ul");
          list.className = "nb-grid nb-cols-" + cols;
          list.style.setProperty("--cols", cols);
          if (section.options && section.options.frame) list.classList.add("nb-frame-" + section.options.frame);
          sec.appendChild(list);
          row = card.row;
        }
        list.appendChild(renderCard(card, section, style));
      }
      article.appendChild(sec);
    });
    if (h.note) {
      // The book prints the note to teachers and parents at the page foot.
      const note = document.createElement("p");
      note.className = "nb-note";
      note.appendChild(headerRuns(h.note, style));
      article.appendChild(note);
    }
    return article;
  }

  // After layout: shrink each printed row by one factor until every card in it
  // fits on one line, as the book sets a row of cards in one size.
  function textBox(el) {
    const range = document.createRange();
    range.selectNodeContents(el);
    const tops = new Set([...range.getClientRects()].map((r) => Math.round(r.top)));
    const { left, right } = range.getBoundingClientRect();
    return [left, right, tops.size];
  }

  // Where marks shift their letters in this font the layers drift apart and the
  // marks would show twice; such a card falls back to one layer.
  function settleLayers(scope) {
    for (const box of scope.querySelectorAll(".nb-layers")) {
      const [a, b] = [...box.children].map(textBox);
      if (Math.abs(a[0] - b[0]) > 1 || Math.abs(a[1] - b[1]) > 1 || a[2] !== b[2]) {
        box.replaceWith(box.flatten());
      }
    }
  }

  function fitRows(scope) {
    settleLayers(scope);
    for (const list of scope.querySelectorAll(".nb-grid")) {
      const cards = [...list.children].filter((li) => li.classList.contains("nb-oneline"));
      if (!cards.length) continue;
      let scale = 1;
      for (const li of cards) {
        const text = li.querySelector(".nb-text");
        const room = li.clientWidth - 16;
        // The box, not scrollWidth: the upper layer is absolute and would count twice.
        const width = text.getBoundingClientRect().width;
        if (width > room) scale = Math.min(scale, room / width);
      }
      if (scale < 1) for (const li of cards) li.style.fontSize = (parseFloat(getComputedStyle(li).fontSize) * scale * 0.97) + "px";
    }
    settleLayers(scope);
  }

  root.NurBayan = { init, renderCard, renderPage, fitRows, shapeWord };
})(typeof window !== "undefined" ? window : globalThis);
