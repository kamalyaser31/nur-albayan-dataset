/*
 * render.js: draw a Nur al-Bayan card (pages/NNN.json) as the book prints it.
 *
 *   NurBayan.renderCard(card, section, style)  -> <li> element
 *   NurBayan.renderPage(page, style)           -> <article> element
 *
 * style is fonts/fonts.json (colours, pills), plus uthmaniFont: true when the
 * Qur'anic cards use an Uthmani font. Load ../fonts/fonts.css first.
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
    for (const [i, , c] of card.colours || []) colour[i] = c;
    const { before, after } = insertions(card);
    const out = [];
    for (let i = from; i < to; i++) {
      const own = colour[i] || null;
      // A tatweel takes the colour of the letter it lengthens.
      const near = own || colour[i + 1] || colour[i - 1] || "ink";
      for (let k = 0; k < (before[i] || 0); k++) out.push([TATWEEL, near]);
      out.push([i === lineBreak ? "\n" : chars[i], own]);
      for (let k = 0; k < (after[i] || 0); k++) out.push([TATWEEL, colour[i] || near]);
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
  function layered(list, style, allowLayers) {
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
    // Fonts that reshape letters around their marks (the Uthmani options) cannot
    // be layered: there the marks keep their letter's colour in Chromium.
    if (!split || !allowLayers) return colourRuns(resolved, style);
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
    const layers = !(style.uthmaniFont && card.script === "uthmani");
    if (card.number) {
      const first = (card.colours || [])[0];
      box.appendChild(colourRuns([[card.number + TATWEEL + " ", first ? first[2] : "ink"]], style));
    }
    if (card.cells && card.cells.length > 1) {
      // Segmented pills: each cell sits in its own box with a divider.
      for (const [a, b] of card.cells) {
        const cell = document.createElement("span");
        cell.className = "nb-cell";
        cell.appendChild(layered(pieces(card, a, b, lineBreak), style, layers));
        box.appendChild(cell);
      }
    } else {
      box.appendChild(layered(pieces(card, 0, length, lineBreak), style, layers));
    }
    return box;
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
    li.appendChild(cardText(card, style, section.kind));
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

  function renderPage(page, style) {
    const article = document.createElement("article");
    article.className = "nb-page";
    article.lang = "ar";
    const h = page.header || {};
    const title = document.createElement("h2");
    title.className = "nb-title";
    title.textContent = [h.title, h.subtitle].filter(Boolean).join(" - ") || "صفحة " + page.page;
    article.appendChild(title);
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

  root.NurBayan = { renderCard, renderPage, fitRows };
})(typeof window !== "undefined" ? window : globalThis);
