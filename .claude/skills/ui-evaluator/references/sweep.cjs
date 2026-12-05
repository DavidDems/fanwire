#!/usr/bin/env node
/*
 * sweep.cjs: the ui-evaluator's guest sweep. For each route and width it loads
 * the page cold in headless Chrome, saves a full-page screenshot, and runs
 * measure.js, writing everything to .playwright-mcp/ui-review/ (gitignored).
 *
 *   node .claude/skills/ui-evaluator/references/sweep.cjs <base-url> [route ...]
 *
 * - Guest only: it never signs in, so it is safe against the live site.
 * - Hosts: localhost, 127.0.0.1 and fanwire.daviddems.com. Anything else is
 *   refused.
 * - The browser is the installed Chrome via frontend/node_modules'
 *   playwright-core (run `npm ci` in frontend/ once), in a fresh context.
 * - With no routes, it sweeps the default list below, then finds a game, a
 *   player and a team from the pages themselves.
 *
 * Prints one summary line per page; the full JSON is <name>-<width>.json.
 */
"use strict";

const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");

const ROOT = path.resolve(__dirname, "../../../..");
const { chromium } = createRequire(path.join(ROOT, "frontend/package.json"))(
  "playwright-core",
);
const MEASURE = fs.readFileSync(path.join(__dirname, "measure.js"), "utf8");
const OUT = path.join(ROOT, ".playwright-mcp/ui-review");
const HOSTS = ["localhost", "127.0.0.1", "fanwire.daviddems.com"];
const WIDTHS = [1280, 360];
const DEFAULT_ROUTES = [
  "/",
  "/stats/seasons",
  "/stats/records",
  "/stats/records?view=seasonal",
  "/stats/players",
  "/schedule",
  "/rankings",
  "/predictions/model",
];
// Detail pages, found from the first matching link on a swept page.
const DISCOVER = [
  { name: "game", from: "/", match: /^\/games\/\d+/ },
  { name: "player", from: "game", match: /^\/players\/\d+/ },
  { name: "team", from: "/stats/seasons", match: /[?&]team=/ },
];

const BASE = new URL(process.argv[2] || "http://localhost:5173");
if (!HOSTS.includes(BASE.hostname)) {
  console.error(`Refused: ${BASE.hostname} is not one of ${HOSTS.join(", ")}.`);
  process.exit(2);
}
const fileName = (route) =>
  route.replace(/^\//, "").replace(/[^a-z0-9]+/gi, "_") || "home";

async function visit(browser, route, width) {
  const page = await browser.newPage({ viewport: { width, height: 900 } });
  try {
    await page.goto(new URL(route, BASE).href, { waitUntil: "networkidle" });
    await page.waitForTimeout(1000);
    const result = await page.evaluate(`(${MEASURE})()`);
    const links = await page.$$eval("main a[href]", (as) =>
      as.map((a) => a.getAttribute("href")),
    );
    const name = `${fileName(route)}-${width}`;
    await page.screenshot({ path: path.join(OUT, `${name}.png`), fullPage: true });
    fs.writeFileSync(path.join(OUT, `${name}.json`), JSON.stringify(result, null, 2));
    const worst = (result.tables.samples || []).reduce(
      (m, t) => Math.max(m, t.medianFiguresPerRow),
      0,
    );
    console.log(
      [
        `${route} @${width}`,
        `figures above fold ${result.figures.aboveFold}`,
        `busy panels ${result.figures.busyPanels.count}`,
        `max figures/row ${worst}`,
        `short or partly clickable entries ${result.entriesShortOrPartlyClickable.count}`,
        `underlined standalone links ${result.underlinedStandaloneLinks.count}`,
        `long lists without more ${result.longListsWithoutMore.count}`,
        `sideways ${result.pageScrollsSideways}`,
        `LCP ${result.speed.largestPaintMs} ms`,
        `slowest API ${result.speed.slowestApiMs} ms`,
      ].join(" | "),
    );
    return links;
  } catch (error) {
    console.log(`${route} @${width} | NOT DONE: ${error.message.split("\n")[0]}`);
    return [];
  } finally {
    await page.close();
  }
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const routes = process.argv.slice(3);
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    const linksFrom = {};
    for (const route of routes.length ? routes : DEFAULT_ROUTES) {
      for (const width of WIDTHS) {
        const links = await visit(browser, route, width);
        if (width === WIDTHS[0]) linksFrom[route] = links;
      }
    }
    if (routes.length) return;
    for (const { name, from, match } of DISCOVER) {
      const found = (linksFrom[from] || []).find((href) => match.test(href));
      if (!found) {
        console.log(`${name} | NOT DONE: no link matching ${match} on ${from}`);
        continue;
      }
      for (const width of WIDTHS) {
        const links = await visit(browser, found, width);
        if (width === WIDTHS[0]) linksFrom[name] = links;
      }
    }
  } finally {
    await browser.close();
  }
})().catch((error) => {
  console.error(error.message);
  process.exit(1);
});
