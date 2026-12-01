/**
 * FRONTEND-068: a post card's pick preview. `LinkPreview` routes a
 * `data_link_preview` of `type` "pick" to
 * `features/feed/previews/PickPreview.tsx`, typed from the generated
 * `PickPreviewView` (POSTS-011's `pick_previews`, read live, so a shared open
 * pick later shows "Won +14").
 *
 * - The kicker "Pick"; the game "BOS at MIA" (away at home), a `TeamIcon sm`
 *   beside each abbreviation (hidden: the abbreviation is the text), and its
 *   date as the other previews write one (`formatDate`, "28 Nov 2026");
 *   "Picked Boston Celtics · +14", the team named by `picked_team_id`.
 * - The state in `lib/pickState`'s words: "Won +14", "Lost", "Postponed, not
 *   counted". The generated `PickPreviewView` carries no `lock_at` and no game
 *   state, so an open pick's preview cannot tell "Locks 7:30 PM ET" from
 *   "Locked": the test author's resolution is that an open pick shows no state
 *   word at all rather than a guessed one (an open question for the Director:
 *   the spec lists "Locks 7:30 PM ET" and "Locked" among the preview's words).
 * - The game is plain text, never a link: the preview carries no `games.id`
 *   (ADR 0049 item 7). The preview adds no link to the card.
 * - A pick link whose preview is null shows "Pick unavailable"; a stats link's
 *   stays "Stats unavailable" (`previews.test.tsx`).
 * - A plain repost shows its original's pick preview.
 *
 * Rendered through `PostNode`, as `previews.test.tsx` renders the other three.
 * The process runs in America/Los_Angeles, so a `game_date` read as a UTC
 * midnight shows the day before.
 */
import { cleanup, screen } from "@testing-library/react";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import teamIconStyles from "../../components/ui/TeamIcon.module.css";
import { renderWithAuth } from "../../test/auth";
import { testPlainRepost, type PostView } from "../../test/feed";
import { elementsSaying, processZone, spokenText } from "../../test/my-picks";
import { elementsWithText } from "../../test/predictions";
import {
  pickPreview,
  postWithPreview,
  postWithUnavailableLink,
  postWithUnavailablePick,
} from "../../test/previews";
import { PostNode } from "./PostNode";

let restoreZone: () => void = () => {};

beforeEach(() => {
  restoreZone = processZone("America/Los_Angeles");
});

afterEach(() => {
  restoreZone();
});

function renderCard(post: PostView): HTMLElement {
  renderWithAuth(<PostNode post={post} />);
  const article = document.querySelector<HTMLElement>("article");
  if (article === null) throw new Error("no card rendered");
  return article;
}

function hrefs(root: HTMLElement): string[] {
  return [...root.querySelectorAll("a")].map(
    (link) => link.getAttribute("href") ?? "",
  );
}

const STATE_WORDS = /Locks|Locked|Won|Lost|Postponed/;

describe("a pick preview", () => {
  it("shows the kicker Pick", () => {
    const card = renderCard(postWithPreview(pickPreview()));

    expect(elementsWithText(card, "Pick")).toHaveLength(1);
  });

  it("shows the game, away at home, with a small hidden TeamIcon beside each abbreviation", () => {
    const card = renderCard(postWithPreview(pickPreview()));

    expect(elementsSaying(card, "BOS at MIA")).toHaveLength(1);
    const icons = [
      ...card.querySelectorAll<HTMLElement>(`.${teamIconStyles.icon}`),
    ];
    expect(icons.map((icon) => icon.textContent)).toEqual(["BOS", "MIA"]);
    for (const icon of icons) {
      expect(icon.classList.contains(teamIconStyles.sm)).toBe(true);
      expect(icon).toHaveAttribute("aria-hidden", "true");
    }
  });

  it("shows the game's date as the other previews write one", () => {
    const card = renderCard(postWithPreview(pickPreview()));

    expect(spokenText(card)).toContain("28 Nov 2026");
    expect(spokenText(card)).not.toContain("27 Nov 2026");
  });

  it("names the picked team and the value: Picked Boston Celtics · +14", () => {
    const card = renderCard(postWithPreview(pickPreview()));

    expect(elementsWithText(card, "Picked Boston Celtics · +14")).toHaveLength(
      1,
    );
  });

  it("names a home pick's team from picked_team_id", () => {
    const card = renderCard(
      postWithPreview(
        pickPreview({
          picked_side: "home",
          picked_team_id: 16,
          points_if_correct: 9,
        }),
      ),
    );

    expect(elementsWithText(card, "Picked Miami Heat · +9")).toHaveLength(1);
  });

  it("makes the game plain text, never a link, and adds no link of its own", () => {
    const withPick = renderCard(postWithPreview(pickPreview()));
    const game = elementsSaying(withPick, "BOS at MIA")[0];
    expect(game.closest("a")).toBeNull();
    const pickLinks = hrefs(withPick);
    // Unmount through React: removing the React-owned article by hand made
    // cleanup throw and left a card mounted for the next test.
    cleanup();

    const plain = renderCard(
      postWithPreview(pickPreview(), {
        data_link: null,
        data_link_preview: null,
      }),
    );
    expect(pickLinks).toEqual(hrefs(plain));
  });

  it.each([
    ["won", "Won +14"],
    ["lost", "Lost"],
    ["void", "Postponed, not counted"],
  ])("a %s pick shows %s", (status, words) => {
    const card = renderCard(postWithPreview(pickPreview({ status })));

    expect(elementsWithText(card, words)).toHaveLength(1);
  });

  it("an open pick shows no state word, having no lock time to tell Locks from Locked", () => {
    const card = renderCard(postWithPreview(pickPreview({ status: "open" })));

    expect(elementsWithText(card, "Picked Boston Celtics · +14")).toHaveLength(
      1,
    );
    expect(spokenText(card)).not.toMatch(STATE_WORDS);
  });
});

describe("a pick link with no preview", () => {
  it("shows Pick unavailable", () => {
    renderCard(postWithUnavailablePick({ text: "Called it" }));

    expect(screen.getByText("Pick unavailable")).toBeInTheDocument();
    expect(screen.queryByText(/stats unavailable/i)).toBeNull();
    expect(screen.getByText("Called it")).toBeInTheDocument();
  });

  it("leaves a stats link's Stats unavailable", () => {
    renderCard(postWithUnavailableLink({ text: "Look at this game" }));

    expect(screen.getByText("Stats unavailable")).toBeInTheDocument();
    expect(screen.queryByText("Pick unavailable")).toBeNull();
  });
});

describe("a plain repost", () => {
  it("shows its original's pick preview", () => {
    const original = postWithPreview(pickPreview({ status: "won" }), {
      id: 400,
      text: "Called it",
    });

    const card = renderCard(testPlainRepost(original));

    expect(elementsSaying(card, "BOS at MIA")).toHaveLength(1);
    expect(elementsWithText(card, "Picked Boston Celtics · +14")).toHaveLength(
      1,
    );
    expect(elementsWithText(card, "Won +14")).toHaveLength(1);
  });
});

describe("the component", () => {
  // Run from `frontend/` (npm test) or the repository root.
  const src = [
    join(process.cwd(), "src"),
    join(process.cwd(), "frontend", "src"),
  ].find((candidate) => existsSync(candidate)) as string;
  const file = join(src, "features", "feed", "previews", "PickPreview.tsx");

  it("lives in features/feed/previews/PickPreview.tsx", () => {
    expect(existsSync(file)).toBe(true);
  });

  it("is typed from the generated PickPreviewView and spells states through lib/pickState", () => {
    const source = readFileSync(file, "utf8");

    expect(source).toContain("PickPreviewView");
    expect(source).toMatch(/from\s+["'](\.\.\/){3}lib\/pickState["']/);
  });
});
