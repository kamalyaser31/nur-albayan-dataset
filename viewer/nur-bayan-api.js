/*
 * nur-bayan-api.js: the site-facing part of the nur-bayan package. It loads
 * the package's own files over HTTP and draws into a Shadow DOM, so the host
 * page's CSS (class names, resets such as Tailwind's preflight) cannot reach
 * the cards. scripts/build_package.py appends it to hb.js, hbjs.js and
 * render.js to make nur-bayan/nur-bayan.js.
 *
 *   NurBayan.setup({ base })        folder of the package (default: the script's)
 *   await NurBayan.ready()          load the fonts once (page/card/word call it)
 *   await NurBayan.load(34)         -> the page's JSON
 *   await NurBayan.page(34, into)   -> element drawing the whole page
 *   await NurBayan.card(id, into)   -> element drawing one card
 *   await NurBayan.word(text, colours, into) -> element drawing one word
 *
 * into is optional: the element is appended to it when given.
 */
(function (root) {
  "use strict";

  const NB = root.NurBayan;
  const script = root.document && document.currentScript;
  let base = script && script.src ? new URL(".", script.src).href : "./";
  let starting = null;
  let style = null;
  let css = "";
  const pageCache = {};

  function setup(options) {
    if (options && options.base) base = new URL(String(options.base).replace(/\/?$/, "/"), location.href).href;
  }

  const url = (path) => new URL(path, base).href;

  async function fetched(path, as) {
    const res = await fetch(url(path));
    if (!res.ok) throw new Error(`nur-bayan: ${path} ${res.status}`);
    return res[as]();
  }

  // The text fonts (titles, notes, the spaces between drawn words) must live
  // in the document: Chromium ignores @font-face inside a shadow root.
  function addFontFaces() {
    const faces = [["Nur Naskh", "fonts/naskh.ttf", "font-weight: 400 700;"],
      ["Nur Heading", "fonts/heading.ttf", ""], ["Nur Book", "fonts/book.ttf", ""]];
    const sheet = document.createElement("style");
    sheet.textContent = faces.map(([family, file, extra]) =>
      `@font-face { font-family: "${family}"; src: url("${url(file)}") format("truetype"); ${extra} font-display: swap; }`).join("\n");
    document.head.appendChild(sheet);
  }

  function ready() {
    if (!starting) {
      starting = (async () => {
        const [wasm, quranFont, freeFont, bookFont, sheet, json] = await Promise.all([
          fetched("hb.wasm", "arrayBuffer"),
          fetched("fonts/quran.ttf", "arrayBuffer"),
          fetched("fonts/naskh.ttf", "arrayBuffer"),
          fetched("fonts/book.ttf", "arrayBuffer").catch(() => null),
          fetched("nur-bayan.css", "text"),
          fetched("style.json", "json"),
        ]);
        css = sheet;
        style = json;
        addFontFaces();
        if (!(await NB.init({ wasm, quranFont, freeFont, bookFont }))) throw new Error("nur-bayan: the fonts did not load");
      })();
      starting.catch(() => { starting = null; });
    }
    return starting;
  }

  function load(number) {
    const n = Number(number);
    if (!pageCache[n]) {
      pageCache[n] = fetched(`pages/${String(n).padStart(3, "0")}.json`, "json");
      pageCache[n].catch(() => { delete pageCache[n]; });
    }
    return pageCache[n];
  }

  // A host element with its own shadow root. The content is drawn again when
  // the host's width changes (a phone turned sideways), then fitted to it.
  function mount(into, build, inline) {
    const host = document.createElement(inline ? "span" : "div");
    host.className = "nur-bayan";
    host.dir = "rtl";
    host.lang = "ar";
    const shadow = host.attachShadow({ mode: "open" });
    const sheet = document.createElement("style");
    sheet.textContent = css;
    const box = document.createElement(inline ? "span" : "div");
    box.className = "nb-viewer";
    shadow.append(sheet, box);
    build(box);
    let width = 0;
    new ResizeObserver(() => {
      const w = host.clientWidth;
      if (!w || w === width) return;
      if (width) box.replaceChildren(), build(box);
      width = w;
      NB.fitRows(box);
    }).observe(host);
    if (into) into.appendChild(host);
    return host;
  }

  async function page(number, into) {
    await ready();
    const data = await load(number);
    return mount(into, (box) => box.appendChild(NB.renderPage(data, style)));
  }

  async function card(id, into) {
    await ready();
    const data = await load(parseInt(String(id).slice(1, 4), 10));
    for (const section of data.sections) {
      const found = section.cards.find((c) => c.id === id);
      if (!found) continue;
      return mount(into, (box) => {
        const list = document.createElement("ul");
        list.className = "nb-grid nb-cols-1";
        list.style.setProperty("--cols", 1);
        if (section.options && section.options.frame) list.classList.add("nb-frame-" + section.options.frame);
        list.appendChild(NB.renderCard(found, section, style));
        box.appendChild(list);
      });
    }
    throw new Error(`nur-bayan: no card ${id}`);
  }

  // colours as in the dataset: [[index, "base" | "mark", colour], ...];
  // options.script "uthmani" draws in the Mushaf font.
  async function word(text, colours, into, options) {
    await ready();
    const data = { id: "p000-word", text, colours: colours || [], script: (options && options.script) || "imlaei" };
    return mount(into, (box) => {
      box.appendChild(NB.spokenText(data));
      box.appendChild(NB.cardText(data, style, "word"));
    }, true);
  }

  Object.assign(NB, { setup, ready, load, page, card, word });
})(typeof window !== "undefined" ? window : globalThis);
