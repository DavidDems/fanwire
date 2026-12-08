/**
 * FRONTEND-069 (UI review F1): links inside sentences keep their underline,
 * and a link that is a row's whole text does not.
 *
 * `base.css` no longer underlines any `<a>` (`styles/links.test.ts`), so a
 * link inside running text keeps its underline only through a rule of its
 * own module's stylesheet. This file renders the sentences and shows that
 * each prose link is matched by a rule of that stylesheet which, at rest,
 * sets `text-decoration-line: underline` (read with `test/css.ts`, the class
 * names translated through the module's own export, `verification.md` §2c):
 *
 * - a follow notification's actor link, and a reply notification's actor
 *   link and its "your post" link (`Notifications.module.css`);
 * - a post's game-mention link (`PostNode.module.css`, `.text a`);
 * - and **not** a `picks_settled` row's link, which is the row's whole text
 *   (a standalone link: `measure.js` would flag it if it were underlined).
 *
 * Whether the rule puts the class on the link (`.actor`) or on the sentence
 * around it (`.sentence a`) is the implementation's choice: the test matches
 * the link against the rule's selector, as the browser would.
 */
import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import postStyles from "../../features/feed/PostNode.module.css";
import { PostNode } from "../../features/feed/PostNode";
import notificationStyles from "../../features/notifications/Notifications.module.css";
import { NotificationsPage } from "../../features/notifications/NotificationsPage";
import {
  FakeAuthService,
  profileFound,
  renderWithAuth,
  testSession,
} from "../../test/auth";
import {
  allBlocks,
  isAtRule,
  normaliseValue,
  parseCss,
  readSrcFile,
  selectors,
  type CssBlock,
} from "../../test/css";
import { testPostView } from "../../test/feed";
import {
  ACTOR_USER_ID,
  REFERENCED_POST_ID,
  actorProfilesStub,
  clearStub,
  followNotification,
  notificationsStub,
  picksSettledNotification,
  preferenceStub,
  replyNotification,
} from "../../test/notifications";
import { server } from "../../test/server";
import { usernameForId } from "../../test/users";

type NotificationOut = components["schemas"]["NotificationOut"];
type ModuleClasses = Readonly<Record<string, string>>;

const NOTIFICATIONS_CSS = "features/notifications/Notifications.module.css";
const POST_CSS = "features/feed/PostNode.module.css";

const STATE =
  /:(hover|focus-visible|focus-within|focus|active|visited|link|any-link)(?![\w-])/;

function declared(rule: CssBlock, property: string): string | undefined {
  const found = [...rule.declarations]
    .reverse()
    .find((declaration) => declaration.property === property);
  return found === undefined ? undefined : normaliseValue(found.value);
}

function underlines(rule: CssBlock): boolean {
  return ["text-decoration", "text-decoration-line"].some((property) =>
    /\bunderline\b/.test(declared(rule, property) ?? ""),
  );
}

/**
 * The selectors, at rest, of the stylesheet's rules that underline, with each
 * `.name` turned into the class the module exports for it.
 */
function underliningSelectors(file: string, classes: ModuleClasses): string[] {
  return allBlocks(parseCss(readSrcFile(file)))
    .filter((block) => !isAtRule(block) && underlines(block))
    .flatMap((rule) => selectors(rule))
    .filter((selector) => !STATE.test(selector))
    .map((selector) =>
      selector.replace(
        /\.([A-Za-z_][\w-]*)/g,
        (_whole, name: string) => `.${classes[name]}`,
      ),
    );
}

/** The rules of `file` that underline `link` at rest. */
function underlinedBy(
  link: HTMLElement,
  file: string,
  classes: ModuleClasses,
): string[] {
  return underliningSelectors(file, classes).filter((selector) =>
    link.matches(selector),
  );
}

function renderNotifications(notifications: NotificationOut[]) {
  server.use(
    notificationsStub(notifications).handler,
    clearStub().handler,
    actorProfilesStub().handler,
    ...preferenceStub(true).handlers,
    profileFound(),
  );
  renderWithAuth(<NotificationsPage />, {
    authService: new FakeAuthService({ session: testSession() }),
    route: "/notifications",
  });
}

const ACTOR = usernameForId(ACTOR_USER_ID);
const SIX_FOUR = "Your picks: 6 won, 4 lost · +68 points";

function rowOf(element: HTMLElement): HTMLElement {
  const row = element.closest("li");
  expect(row, "the notification's row").not.toBeNull();
  return row as HTMLElement;
}

describe("notification sentences keep their underline (Notifications.module.css)", () => {
  async function arrange() {
    renderNotifications([
      followNotification({ id: 1 }),
      replyNotification({ id: 2 }),
      picksSettledNotification({}, { id: 3 }),
    ]);
    await waitFor(() =>
      expect(screen.getAllByRole("link", { name: ACTOR })).toHaveLength(2),
    );
  }

  it("underlines the actor link of a follow and of a reply", async () => {
    await arrange();

    const actors = screen.getAllByRole("link", { name: ACTOR });
    for (const actor of actors) {
      expect(
        underlinedBy(actor, NOTIFICATIONS_CSS, notificationStyles),
        `${rowOf(actor).textContent ?? ""}: the actor link`,
      ).not.toEqual([]);
    }
    const follow = actors.find((actor) =>
      (rowOf(actor).textContent ?? "").includes("started following you"),
    );
    expect(follow, "the follow row's actor link").toBeDefined();
  });

  it("underlines a reply's your post link", async () => {
    await arrange();

    const post = screen.getByRole("link", { name: "your post" });
    expect(post).toHaveAttribute("href", `/posts/${REFERENCED_POST_ID}`);
    expect(
      underlinedBy(post, NOTIFICATIONS_CSS, notificationStyles),
    ).not.toEqual([]);
  });

  it("does not underline the picks_settled link, the row's whole text", async () => {
    await arrange();

    const link = await screen.findByRole("link", { name: SIX_FOUR });
    expect(within(rowOf(link)).getAllByRole("link")).toEqual([link]);
    expect(underlinedBy(link, NOTIFICATIONS_CSS, notificationStyles)).toEqual(
      [],
    );
  });
});

describe("a post's game mention keeps its underline (PostNode.module.css .text a)", () => {
  it("underlines the game-mention link in a post's text", () => {
    renderWithAuth(
      <PostNode
        post={testPostView({
          text: "Watch #GameId501 tonight",
          mentioned_game_ids: [501],
        })}
      />,
    );

    const mention = screen.getByRole("link", { name: "#GameId501" });
    expect(mention).toHaveAttribute("href", "/games/501");
    expect(underlinedBy(mention, POST_CSS, postStyles)).toContain(
      `.${postStyles.text} a`,
    );
  });

  it("underlines nothing else on the card: the author and the time stay standalone", () => {
    renderWithAuth(
      <PostNode
        post={testPostView({
          text: "Watch #GameId501 tonight",
          mentioned_game_ids: [501],
        })}
      />,
    );

    const underlined = within(screen.getByRole("article"))
      .getAllByRole("link")
      .filter((link) => underlinedBy(link, POST_CSS, postStyles).length > 0)
      .map((link) => link.textContent);
    expect(underlined).toEqual(["#GameId501"]);
  });
});
