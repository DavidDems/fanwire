/**
 * FRONTEND-078 (UI review F24): what each stats preview on a post card shows.
 *
 * - A player's game line is PTS, REB and AST only, each abbreviation with its
 *   full name as today; minutes and shooting are gone. A DNP keeps its reason.
 * - A player's career is PTS, REB and AST per game, with its kicker (the
 *   scope) and its meta line (seasons, games) unchanged.
 * - A game is its kicker, its headline (both teams and scores) and its meta
 *   line ("Final · <winner> won · <date>"), and no period table: the lazy
 *   `PeriodScores` is deleted with its only caller.
 * - Each stats preview is one link, to the same address as before.
 *
 * Rendered through `PostNode`, as the feed, search and the thread modal do.
 */
import { screen } from "@testing-library/react";
import { readdirSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

import { renderWithAuth } from "../../test/auth";
import { SRC_DIR } from "../../test/css";
import type { PostView } from "../../test/feed";
import {
  BARNES_LINE_ID,
  LEBRON_ID,
  PREVIEW_GAME_ID,
  dnpPlayerGamePreview,
  gameFinalPreview,
  playerCareerPreview,
  playerGamePreview,
  postWithPreview,
} from "../../test/previews";
import { PostNode } from "./PostNode";

const GAME_HREF = `/games/${PREVIEW_GAME_ID}`;
const LINE_HREF = `/games/${PREVIEW_GAME_ID}?line=${BARNES_LINE_ID}`;
const CAREER_HREF = `/players/${LEBRON_ID}`;

/** Labels that must not appear as a figure on either player preview. */
const GONE_LABELS = ["MIN", "FG", "3P", "FT", "FG%", "3P%", "FT%"];

function renderCard(post: PostView): HTMLElement {
  renderWithAuth(<PostNode post={post} />);
  const article = document.querySelector<HTMLElement>("article");
  if (article === null) throw new Error("no card rendered");
  return article;
}

/** The card's links into a game or player detail. */
function detailLinks(root: HTMLElement): HTMLAnchorElement[] {
  return [...root.querySelectorAll<HTMLAnchorElement>("a[href]")].filter(
    (link) => /^\/(games|players)\//.test(link.getAttribute("href") ?? ""),
  );
}

function onlyDetailLink(root: HTMLElement): HTMLAnchorElement {
  const links = detailLinks(root);
  expect(
    links.map((link) => link.getAttribute("href")),
    "one link to the preview's detail",
  ).toHaveLength(1);
  return links[0];
}

/** The smallest ancestor of `element` whose text includes `needle`. */
function nearestHolding(element: Element, needle: string): Element {
  let node: Element | null = element;
  while (node !== null && !(node.textContent ?? "").includes(needle)) {
    node = node.parentElement;
  }
  if (node === null) throw new Error(`nothing around the link holds ${needle}`);
  return node;
}

/** The preview's figures as `[label, full name, value]`, in order. */
function figures(root: Element): Array<[string, string, string]> {
  return [...root.querySelectorAll("dt")].map((term) => {
    const abbr = term.querySelector("abbr");
    const value = term.nextElementSibling;
    return [
      (term.textContent ?? "").trim(),
      abbr?.getAttribute("title") ?? "",
      value?.tagName === "DD" ? (value.textContent ?? "").trim() : "",
    ];
  });
}

/** Every abbreviation label in the card (`abbr` text). */
function abbreviations(root: Element): string[] {
  return [...root.querySelectorAll("abbr")].map((abbr) =>
    (abbr.textContent ?? "").trim(),
  );
}

describe("a player_game preview (F24 figures)", () => {
  it("shows exactly PTS, REB and AST, each with its full name and value", () => {
    const card = renderCard(postWithPreview(playerGamePreview()));

    expect(figures(card)).toEqual([
      ["PTS", "Points", "31"],
      ["REB", "Rebounds", "13"],
      ["AST", "Assists", "9"],
    ]);
  });

  it("shows no minutes and no shooting", () => {
    const card = renderCard(postWithPreview(playerGamePreview()));
    const body = card.textContent ?? "";

    for (const label of GONE_LABELS) {
      expect(abbreviations(card), `no ${label} figure`).not.toContain(label);
    }
    // 2175 seconds played: 36:15. Shooting 11-19.
    expect(body).not.toMatch(/(?<!\d)36:15(?!\d)/);
    expect(body).not.toMatch(/(?<!\d)11[-–/]19(?!\d)/);
  });

  it("keeps a DNP's reason line, with no figures", () => {
    const card = renderCard(postWithPreview(dnpPlayerGamePreview("Rest")));

    expect(card).toHaveTextContent("Did not play: Rest");
    expect(figures(card)).toEqual([]);
  });

  it("is one link, to /games/<game_id>?line=<line_id>", () => {
    const card = renderCard(postWithPreview(playerGamePreview()));
    const link = onlyDetailLink(card);

    expect(link).toHaveAttribute("href", LINE_HREF);
    const box = nearestHolding(link, "AST");
    expect(box.querySelectorAll("a")).toHaveLength(1);
  });
});

describe("a player_career preview (F24 figures)", () => {
  it("shows exactly PTS, REB and AST per game", () => {
    const card = renderCard(postWithPreview(playerCareerPreview()));

    expect(figures(card)).toEqual([
      ["PTS", "Points per game", "27.1"],
      ["REB", "Rebounds per game", "7.5"],
      ["AST", "Assists per game", "7.4"],
    ]);
  });

  it("shows no minutes and no shooting percentages", () => {
    const card = renderCard(postWithPreview(playerCareerPreview()));

    for (const label of GONE_LABELS) {
      expect(abbreviations(card), `no ${label} figure`).not.toContain(label);
    }
    // 37.9 minutes per game.
    expect(card.textContent ?? "").not.toMatch(/(?<![\d.])37\.9(?!\d)/);
  });

  it("keeps its kicker and its meta line (seasons, games)", () => {
    const card = renderCard(postWithPreview(playerCareerPreview()));

    expect(screen.getByText("Regular season")).toBeInTheDocument();
    expect(card).toHaveTextContent("2003-04 to 2024-25 · 1492 games");
  });

  it("is one link, to /players/<player_id>", () => {
    const card = renderCard(postWithPreview(playerCareerPreview()));
    const link = onlyDetailLink(card);

    expect(link).toHaveAttribute("href", CAREER_HREF);
    const box = nearestHolding(link, "AST");
    expect(box.querySelectorAll("a")).toHaveLength(1);
  });
});

describe("a game_final preview (F24 game)", () => {
  /** Line scores that reconcile with the final, which today draw the table. */
  const withPeriods = {
    ...gameFinalPreview({
      game_type: "playoffs",
      label: "East Conference Finals",
      sub_label: "Game 4",
      series_game_number: 4,
    }),
    home_line_score: [25, 30, 30, 32],
    away_line_score: [20, 25, 32, 32],
  };

  it("shows no period table, even when line scores reconcile", async () => {
    const card = renderCard(postWithPreview(withPeriods));

    // The table was lazy: give it the chance to arrive before saying it did not.
    await expect(
      screen.findByRole("table", {}, { timeout: 500 }),
    ).rejects.toThrow();
    expect(card.querySelector("table")).toBeNull();
    expect(screen.queryByRole("columnheader")).toBeNull();
    expect(card).not.toHaveTextContent(/period score/i);
    expect(card.textContent ?? "").not.toMatch(/\bQ[1-4]\b/);
  });

  it("keeps the kicker, the headline with both teams and scores, and the meta line", () => {
    const card = renderCard(postWithPreview(withPeriods));
    const link = onlyDetailLink(card);

    expect(
      screen.getByText("East Conference Finals, Game 4"),
    ).toBeInTheDocument();
    expect(link).toHaveAccessibleName(
      /Phoenix Suns.*109.*Toronto Raptors.*117/,
    );
    expect(card).toHaveTextContent("Final · Toronto Raptors won · 15 Jan 2024");
  });

  it("is one link, to /games/<game_id>", () => {
    const card = renderCard(postWithPreview(withPeriods));
    const link = onlyDetailLink(card);

    expect(link).toHaveAttribute("href", GAME_HREF);
    const box = nearestHolding(link, "won");
    expect(box.querySelectorAll("a")).toHaveLength(1);
  });
});

describe("the previews folder", () => {
  it("has no PeriodScores module", () => {
    const files = readdirSync(
      join(SRC_DIR, "features", "feed", "previews"),
    ).filter((name) => /^PeriodScores\./.test(name));

    expect(files).toEqual([]);
  });
});
