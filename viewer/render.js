/*
 * render.js: draw a Nur al-Bayan card (pages/NNN.json) as the book prints it.
 *
 *   await NurBayan.init(window.NUR_ASSETS)     -> true when the Mushaf font is ready
 *   NurBayan.setCardFont("book" | "free")      font of the non-Qur'anic cards
 *   NurBayan.hasBookFont()                     assets.js carries the book's font
 *   NurBayan.renderCard(card, section, style)  -> <li> element
 *   NurBayan.renderPage(page, style)           -> <article> element
 *   NurBayan.fitRows(scope)                    after layout
 *   NurBayan.cardText(card, style, kind)       the drawn words of a card alone
 *   NurBayan.spokenText(card)                  its text for screen readers
 *
 * init takes the wasm and fonts as base64 (assets.js) or as bytes
 * (ArrayBuffer or Uint8Array), for a site that serves them as files.
 * style is fonts/fonts.json (colours, pills). Load ../fonts/fonts.css first,
 * and before init: vendor/hb.js, vendor/hbjs.js (harfbuzzjs 0.10.3), assets.js.
 * Once init has resolved, every card is drawn in SVG (HarfBuzz glyph paths).
 * No framework and no build step, so any page or app can reuse it.
 */
(function (root) {
  "use strict";

  const TATWEEL = "\u0640";

  // Where the book shows a letter's joining form, the source typed a tatweel
  // and the dataset records the form instead; draw the tatweel back.
  function insertions(card) {
    const before = {};
    const after = {};
    const add = (map, i) => { map[i] = (map[i] || 0) + 1; };
    const chars = Array.from(card.text);
    for (const f of card.forms || []) {
      // The book sets a dagger alif over the kashida, not stacked on the
      // letter's haraka (p. 27 بَٰـ): the kashida goes before it.
      let last = f.end - 1;
      while (last > f.start && chars[last] === "ٰ") last--;
      if (f.form === "initial" || f.form === "medial") add(after, last);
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
    for (const [text, colour] of runs) {
      const span = document.createElement("span");
      span.style.color = (style.colours || {})[colour] || colour;
      span.dataset.colour = colour;
      span.textContent = text;
      frag.appendChild(span);
    }
    return frag;
  }

  // ---- Every card is drawn: HarfBuzz shapes its text in the font of its
  // role and every glyph becomes an SVG path in the colour of its own
  // character, since Chromium paints a mark in its letter's colour (Khaled
  // Hosny, csswg-drafts#699). Qur'anic examples take the Madinah Mushaf font
  // (KFGQPC Uthmanic Hafs v3.0); the rest the book's card Naskh (Simplified
  // Arabic Bold when assets.js carries it, else the shipped Noto Naskh).
  let fonts = null; // { quran, free, book? }
  let cardFont = "free";
  // The spaces between drawn words keep the drawing font's own width.
  const SPACE_FAMILY = { quran: "Nur Hafs Space", free: "Nur Free Space", book: "Nur Book Space" };

  // assets.js carries base64 text; a site that fetches the files passes bytes.
  function fromBase64(text) {
    if (text instanceof ArrayBuffer) return new Uint8Array(text);
    if (ArrayBuffer.isView(text)) return new Uint8Array(text.buffer, text.byteOffset, text.byteLength);
    const bin = atob(text);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes;
  }

  function loadFont(hb, bytes, variations) {
    const face = hb.createFace(hb.createBlob(bytes), 0);
    const font = hb.createFont(face);
    if (variations) font.setVariations(variations);
    const ext = font.hExtents();
    return { hb, font, upem: face.upem, ascender: ext.ascender, descender: ext.descender,
      cmap: new Set(face.collectUnicodes()), paths: new Map() };
  }

  // assets: window.NUR_ASSETS from assets.js; needs vendor/hb.js and hbjs.js.
  // Resolves true when the Mushaf font is ready; on failure every card falls
  // back to plain text.
  async function init(assets) {
    try {
      const hb = root.hbjs(await root.createHarfBuzz({ wasmBinary: fromBase64(assets.wasm) }));
      const loaded = {};
      for (const [key, data] of [["quran", assets.quranFont], ["free", assets.freeFont], ["book", assets.bookFont]]) {
        if (!data) continue;
        const bytes = fromBase64(data);
        // Noto Naskh is a variable font: draw the bold the book prints.
        loaded[key] = loadFont(hb, bytes, key === "free" ? { wght: 700 } : null);
        loaded[key].space = SPACE_FAMILY[key];
        loaded[key].mushaf = key === "quran";
        if (root.FontFace && root.document) {
          const space = new FontFace(SPACE_FAMILY[key], bytes, { unicodeRange: "U+0020" });
          document.fonts.add(await space.load());
        }
      }
      fonts = loaded;
      cardFont = fonts.book ? "book" : "free";
      return Boolean(fonts.quran);
    } catch (err) {
      console.error("Card fonts unavailable:", err);
      fonts = null;
      return false;
    }
  }

  // "book" (the card font assets.js carries, if any) or "free" (Noto Naskh).
  function setCardFont(name) {
    if (fonts && fonts[name]) cardFont = name;
    return cardFont;
  }

  function hasBookFont() {
    return Boolean(fonts && fonts.book);
  }

  // The dataset follows hafs.json of quran-text; the Mushaf font wants two of
  // its characters spelt otherwise. For display only: the data never changes.
  const DISPLAY_MAP = { "۟": "ْ", "آ": "آ" };
  // Signs the book prints in its Naskh beside Mushaf words: they stay text.
  const MUSHAF_TEXT = /[\s\-:=.()←]/;
  // In the card font only spaces and line breaks stay text, so lines break
  // between words; digits would also need the browser's bidi (none in cards).
  const CARD_TEXT = /[\s0-9٠-٩]/;

  function shapeOnce(f, text, features) {
    const { hb, font } = f;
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

  // The Mushaf font's contextual ligatures swallow some marks and letters
  // into one glyph (إِ، رۡ، لۡأٓ، بِـَٔا، lam-lam-heh...). shapeWithTrace names
  // each ligature's components; the calt/liga/rlig features are then switched
  // off on each component coloured apart from the ligature's first character
  // (hb_feature_t start/end), so it is drawn as its own glyph.
  function ligatureSplits(f, text, colours, features) {
    const { hb, font } = f;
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
        // Lam-alif is a required ligature in the card Naskh: split, it would
        // print a lone lam and alif, while the book prints the ligature with
        // its lam and alif in two colours (p. 24). It keeps the lam's colour.
        const lamAlif = !f.mushaf && text[head] === "ل";
        for (const g of prev) {
          const i = g.cl;
          if (!after.has(i) && colours[i] !== colours[head] && !lamAlif) {
            for (const ft of ["calt", "liga", "rlig"]) extra.push(`-${ft}[${i}:${i + 1}]`);
          }
        }
      }
      prev = entry.t;
    }
    return extra;
  }

  // One word (no spaces) -> glyphs in visual order with their colours.
  // key names the font: "quran" (default), "book" or "free".
  function shapeWord(text, colours, key) {
    const f = fonts[key || "quran"];
    const features = [];
    let glyphs = shapeOnce(f, text, features);
    for (let round = 0; round < 3; round++) {
      // Cluster level 2 leaves a character without a glyph of its own only
      // when a ligature took it in.
      const seen = new Set(glyphs.map((g) => g.cl));
      let swallowed = false;
      for (let i = 0; i < text.length; i++) if (!seen.has(i)) swallowed = true;
      if (!swallowed || new Set(colours).size < 2) break;
      const extra = ligatureSplits(f, text, colours, features);
      if (!extra.length) break;
      features.push(...extra);
      glyphs = shapeOnce(f, text, features);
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

  function glyphPath(f, gid) {
    if (!f.paths.has(gid)) f.paths.set(gid, f.font.glyphToPath(gid));
    return f.paths.get(gid);
  }

  const SVG = "http://www.w3.org/2000/svg";

  function wordSvg(key, text, colours, style) {
    const f = fonts[key];
    const { upem, ascender, descender } = f;
    const { glyphs, width } = shapeWord(text, colours, key);
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("class", "nb-qw");
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
    svg.setAttribute("viewBox", `0 ${-ascender} ${width} ${ascender - descender}`);
    svg.style.width = width / upem + "em";
    svg.style.height = (ascender - descender) / upem + "em";
    svg.style.verticalAlign = descender / upem + "em";
    for (const g of glyphs) {
      const d = glyphPath(f, g.gid);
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

  // pieces() -> words drawn in the font named by key, the rest (spaces, line
  // breaks, signs left as text) as text in its colour.
  function drawnRun(list, style, key) {
    const mushaf = key === "quran";
    const chars = [];
    const colours = [];
    let current = "ink";
    // Display rule, Mushaf font only: the madda of a plain آ takes the colour
    // of the harakat beside it, as the book prints a black alif with a red
    // madda where the harakat are red (pp. 65-89). The card Naskh prints آ in
    // one colour (p. 34), and HarfBuzz composes ا+ٓ back into it anyway.
    const markColour = (n) => {
      for (const k of [n - 1, n + 1, n - 2, n + 2]) {
        const e = list[k];
        if (e && /\p{Mn}/u.test(e[0]) && e[1]) return e[1];
      }
      return null;
    };
    list.forEach(([ch, c], n) => {
      current = c || current;
      for (const d of (mushaf && DISPLAY_MAP[ch]) || ch) {
        chars.push(d);
        const madda = ch === "آ" && d === "ٓ" && current === "ink";
        colours.push((madda && markColour(n)) || current);
      }
    });
    const f = fonts[key];
    const textOnly = mushaf ? MUSHAF_TEXT : CARD_TEXT;
    // In the card font a space before a punctuation mark is drawn with the word
    // before it, so a line never starts with «،» (the book keeps them together).
    const keepsPunct = (k) => !mushaf && chars[k] === " " && k > 0 && !/\s/.test(chars[k - 1])
      && /[،؛؟.:!]/.test(chars[k + 1] || "");
    const asText = (k) => !keepsPunct(k) && (textOnly.test(chars[k]) || !f.cmap.has(chars[k].codePointAt(0)));
    const frag = document.createDocumentFragment();
    let i = 0;
    while (i < chars.length) {
      let j = i;
      const text = asText(i);
      while (j < chars.length && asText(j) === text) j++;
      if (text) {
        frag.appendChild(colourRuns(chars.slice(i, j).map((ch, k) => [ch, colours[i + k]]), style));
      } else {
        frag.appendChild(wordSvg(key, chars.slice(i, j).join(""), colours.slice(i, j), style));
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
    const key = card.script === "uthmani" && !naskh ? "quran" : cardFont;
    const drawn = Boolean(fonts && fonts[key]);
    const draw = drawn ? (list) => drawnRun(list, style, key) : (list) => colourRuns(list, style);
    if (drawn) {
      box.classList.add("nb-drawn");
      if (key === "quran") box.classList.add("nb-quran");
      else box.style.fontFamily = `"${fonts[key].space}", var(--card-font)`;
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
    if (text.classList.contains("nb-drawn")) li.appendChild(spokenText(card));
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

  // Header values keep the source's colour markup: [red] {blue} <purple> ~green~.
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
  function fitRows(scope) {
    for (const list of scope.querySelectorAll(".nb-grid")) {
      const cards = [...list.children].filter((li) => li.classList.contains("nb-oneline"));
      if (!cards.length) continue;
      let scale = 1;
      for (const li of cards) {
        const text = li.querySelector(".nb-text");
        const room = li.clientWidth - 16;
        const width = text.getBoundingClientRect().width;
        if (width > room) scale = Math.min(scale, room / width);
      }
      if (scale < 1) for (const li of cards) li.style.fontSize = (parseFloat(getComputedStyle(li).fontSize) * scale * 0.97) + "px";
    }
  }

  root.NurBayan = { init, setCardFont, hasBookFont, renderCard, renderPage, fitRows, shapeWord, pieces,
    cardText, spokenText };
})(typeof window !== "undefined" ? window : globalThis);
