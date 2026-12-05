// ui-evaluator page measurement. Read-only: it changes nothing on the page.
//
// Playwright MCP: pass this file's text as browser_evaluate's `function`.
// Claude in Chrome: pass the text followed by `()` to javascript_tool.
// It resolves to one JSON-safe object; paste it into the review as evidence.
// Thresholds come from ADR 0050 and FrontendUI/accessibility.md A6.
async () => {
  const MAX = 15; // samples kept per list
  const ROW_MIN = 48; // ADR 0050 item 6
  const TWO_LINE_ROW_MIN = 56;
  const TARGET_MIN = 24; // A6 floor
  const SMALL_TEXT_PX = 14;
  const PANEL_NUMBERS = 12; // more figures than this in one panel is flagged
  const LONG_LIST = 10;
  const NUM = /[+-]?\d+(?:[.,:–-]\d+)*%?/g;

  const vh = innerHeight;
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && cs.visibility !== "hidden";
  };
  const text = (el) =>
    (el.getAttribute("aria-label") || el.textContent || "")
      .replace(/\s+/g, " ")
      .trim()
      .slice(0, 60);
  const name = (el) => {
    const own = el.querySelector?.(":scope > caption, :scope > h2, :scope > h3");
    const labelled = el.getAttribute?.("aria-labelledby");
    const byId = labelled && document.getElementById(labelled.split(" ")[0]);
    const near = el.closest?.("section,article,[role=region],[role=dialog]");
    const head = near?.querySelector("h1,h2,h3,caption");
    return text(
      el.getAttribute?.("aria-label") ? el : own || byId || head || el,
    );
  };
  const cap = (list) => ({ count: list.length, samples: list.slice(0, MAX) });
  const median = (xs) => {
    const s = [...xs].sort((a, b) => a - b);
    return s.length ? Math.round(s[Math.floor(s.length / 2)]) : 0;
  };
  const root = document.querySelector("main") || document.body;

  // Links: standalone (row, card, list entry, nav) versus inline in prose.
  const underlinedStandalone = [];
  const inlineNoCue = [];
  for (const a of root.querySelectorAll("a[href]")) {
    if (!shown(a)) continue;
    const block = a.parentElement?.closest("p,li,dd,td,th,figcaption,blockquote,h1,h2,h3,h4,div");
    const all = (block?.textContent || "").replace(/\s+/g, "").length;
    const own = a.textContent.replace(/\s+/g, "").length;
    const inline = all > 0 && own / all < 0.6;
    const underlined = getComputedStyle(a).textDecorationLine.includes("underline");
    if (!inline && underlined) underlinedStandalone.push({ link: text(a), in: name(a) });
    if (inline && !underlined) inlineNoCue.push({ link: text(a), in: name(a) });
  }

  // Targets under the 24 px floor.
  const smallTargets = [];
  const controls = root.querySelectorAll(
    "a[href],button,[role=button],[role=tab],[role=option],input,select,summary,[tabindex='0']",
  );
  for (const c of controls) {
    if (!shown(c)) continue;
    const r = c.getBoundingClientRect();
    if (r.height < TARGET_MIN || r.width < TARGET_MIN) {
      // 2.5.8 allows a smaller target with 24 px of spacing: check before filing.
      smallTargets.push({ control: text(c), w: Math.round(r.width), h: Math.round(r.height) });
    }
  }

  // Rows: tables, and list entries that lead somewhere.
  const tables = [];
  for (const t of root.querySelectorAll("table")) {
    if (!shown(t)) continue;
    const rows = [...t.querySelectorAll("tbody tr")].filter(shown);
    const heights = rows.map((r) => r.getBoundingClientRect().height);
    const cols = t.querySelector("thead tr, tr")?.children.length || 0;
    // Count per cell: a row's textContent runs cells together ("4812.800").
    const figures = rows.map((r) =>
      [...r.cells].reduce((n, c) => n + (c.textContent.match(NUM) || []).length, 0),
    );
    let partialHit = 0;
    for (const r of rows) {
      const a = r.querySelector("a[href],button");
      if (!a) continue;
      const ra = a.getBoundingClientRect();
      const rr = r.getBoundingClientRect();
      const covers = (ra.width * ra.height) / (rr.width * rr.height || 1);
      if (covers < 0.5 && getComputedStyle(r).cursor !== "pointer") partialHit += 1;
    }
    const scroller = t.closest("[role=region]") || t.parentElement;
    tables.push({
      table: name(t),
      rows: rows.length,
      columns: cols,
      medianRowPx: median(heights),
      rowsUnderMin: heights.filter((h) => h < ROW_MIN).length,
      medianFiguresPerRow: median(figures),
      rowsWithSmallLinkOnly: partialHit,
      scrollsSideways: scroller.scrollWidth > scroller.clientWidth + 1,
    });
  }
  const entries = [];
  for (const li of root.querySelectorAll("li")) {
    const hit = li.querySelector("a[href],button");
    if (!hit || !shown(li) || li.closest("nav")) continue;
    const rl = li.getBoundingClientRect();
    const rh = hit.getBoundingClientRect();
    const twoLine = rl.height > 1.8 * parseFloat(getComputedStyle(li).lineHeight || "20");
    const min = twoLine ? TWO_LINE_ROW_MIN : ROW_MIN;
    const whole = (rh.width * rh.height) / (rl.width * rl.height || 1) >= 0.8;
    if (rl.height < min || !whole) {
      entries.push({
        entry: text(li),
        in: name(li),
        h: Math.round(rl.height),
        wholeEntryClickable: whole,
      });
    }
  }

  // Figures per panel, and how many sit in the first screen.
  const panels = new Map();
  let aboveFold = 0;
  let smallFigures = 0;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const hits = n.textContent.match(NUM);
    const el = n.parentElement;
    if (!hits || !el || !shown(el) || el.closest("[aria-hidden=true]")) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    const r = range.getBoundingClientRect();
    if (r.top < vh && r.bottom > 0) aboveFold += hits.length;
    if (parseFloat(getComputedStyle(el).fontSize) < SMALL_TEXT_PX) smallFigures += hits.length;
    const panel = el.closest("table,section,article,[role=region],[role=dialog],aside,li") || root;
    const key = panel.closest("table,section,article,[role=region],[role=dialog],aside") || panel;
    panels.set(key, (panels.get(key) || 0) + hits.length);
  }
  const busyPanels = [...panels]
    .filter(([, c]) => c > PANEL_NUMBERS)
    .sort((a, b) => b[1] - a[1])
    .map(([el, c]) => ({ panel: name(el), figures: c }));

  // Long lists with no visible way to see less or more.
  const MORE = /\b(more|all|expand|show|full|details)\b/i;
  const longNoDisclosure = [];
  for (const list of root.querySelectorAll("table, ol, ul")) {
    if (!shown(list) || list.closest("nav")) continue;
    const n = list.matches("table")
      ? list.querySelectorAll("tbody tr").length
      : list.querySelectorAll(":scope > li").length;
    if (n <= LONG_LIST) continue;
    const box = list.closest("section,article,[role=region],[role=dialog]") || list.parentElement;
    const control = [...box.querySelectorAll("button,summary,a[href]")].some(
      (b) => !list.contains(b) && MORE.test(b.textContent),
    );
    if (!control) longNoDisclosure.push({ list: name(list), items: n });
  }

  // Small body text (not figures, counted above).
  const smallText = [];
  for (const el of root.querySelectorAll("p,span,td,th,dd,dt,li,small,a,button,label")) {
    if (!shown(el) || el.children.length) continue;
    const t = el.textContent.trim();
    if (!t || /\d/.test(t)) continue;
    const px = parseFloat(getComputedStyle(el).fontSize);
    if (px < SMALL_TEXT_PX) smallText.push({ text: t.slice(0, 40), px });
  }

  // Speed: navigation, largest paint, the API, and anything still loading.
  const nav = performance.getEntriesByType("navigation")[0];
  const lcp = await new Promise((resolve) => {
    let last = 0;
    try {
      const po = new PerformanceObserver((l) => {
        for (const e of l.getEntries()) last = e.startTime;
      });
      po.observe({ type: "largest-contentful-paint", buffered: true });
      setTimeout(() => {
        po.disconnect();
        resolve(Math.round(last));
      }, 300);
    } catch {
      resolve(null);
    }
  });
  const api = performance
    .getEntriesByType("resource")
    .filter((e) => e.name.includes("/api/"));
  const stillLoading = [...document.querySelectorAll("[role=status],[aria-busy=true]")]
    .filter((el) => shown(el) && (/loading/i.test(el.textContent) || el.getAttribute("aria-busy") === "true"))
    .map((el) => text(el));

  return {
    url: location.pathname + location.search,
    viewport: `${innerWidth}x${innerHeight}`,
    scheme: matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light",
    h1: text(document.querySelector("h1") || document.body),
    pageScrollsSideways: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    figures: { aboveFold, inSmallText: smallFigures, busyPanels: cap(busyPanels) },
    tables: cap(tables),
    entriesShortOrPartlyClickable: cap(entries),
    longListsWithoutMore: cap(longNoDisclosure),
    underlinedStandaloneLinks: cap(underlinedStandalone),
    inlineLinksWithoutUnderline: cap(inlineNoCue),
    targetsUnder24px: cap(smallTargets),
    smallText: cap(smallText),
    speed: {
      domContentLoadedMs: nav ? Math.round(nav.domContentLoadedEventEnd) : null,
      largestPaintMs: lcp,
      apiCalls: api.length,
      slowestApiMs: api.length ? Math.round(Math.max(...api.map((e) => e.duration))) : 0,
      stillLoading,
    },
  };
}
