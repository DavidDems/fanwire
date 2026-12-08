/**
 * FRONTEND-070 (UI review F2): `ExpandToggle`, the one expand control behind
 * "More stats" (standings, F3) and "Show all N" (a team's games, F6), and the
 * later units' F12 and F17.
 *
 * The interface this file pins:
 *
 * - `components/ui/ExpandToggle.tsx` has the **named** export `ExpandToggle`,
 *   a controlled component: `expanded` (boolean), `onToggle()` (called on
 *   each press; the caller flips its own state), `controls` (the id of the
 *   element it shows more of), and the caller's two labels, `collapsedLabel`
 *   and `expandedLabel`.
 * - It renders one `Button` `ghost` `sm`: a native `button`, `type="button"`
 *   (it never submits a form it sits in: the compose picker), with
 *   `aria-expanded` and `aria-controls` naming the controlled element. Its
 *   accessible name is the label for its state: `collapsedLabel` when
 *   collapsed, `expandedLabel` when expanded.
 * - Pressing it flips the state only: focus stays on it, nothing scrolls, and
 *   pressing again returns the default view.
 *
 * Classes are read through `Button.module.css`'s own export
 * (`wiki/CodeContext/FrontendUI/verification.md`, section 2c): the mapping
 * to ghost and sm is the requirement.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import buttonStyles from "./Button.module.css";
import { ExpandToggle } from "./ExpandToggle";

function Harness({
  collapsedLabel,
  expandedLabel,
  onToggle,
}: {
  collapsedLabel: string;
  expandedLabel: string;
  onToggle?: () => void;
}) {
  const [expanded, setExpanded] = useState(false);
  return (
    <>
      <ExpandToggle
        expanded={expanded}
        onToggle={() => {
          onToggle?.();
          setExpanded((current) => !current);
        }}
        controls="more-panel"
        collapsedLabel={collapsedLabel}
        expandedLabel={expandedLabel}
      />
      <div id="more-panel">
        <p>The default figures</p>
        {expanded ? <p>The rest of the figures</p> : null}
      </div>
    </>
  );
}

function renderStats(onToggle?: () => void) {
  render(
    <Harness
      collapsedLabel="More stats"
      expandedLabel="Fewer stats"
      onToggle={onToggle}
    />,
  );
  return userEvent.setup();
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ExpandToggle", () => {
  it("is one native button, ghost and small, that submits nothing", () => {
    renderStats();

    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(1);
    const button = buttons[0];
    expect(button.tagName).toBe("BUTTON");
    expect(button).toHaveAttribute("type", "button");
    expect(button).toHaveClass(buttonStyles.button);
    expect(button).toHaveClass(buttonStyles.ghost);
    expect(button).toHaveClass(buttonStyles.sm);
  });

  it("starts collapsed: the collapsed label, aria-expanded false, aria-controls naming the controlled element", () => {
    renderStats();

    const button = screen.getByRole("button", { name: "More stats" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveAttribute("aria-controls", "more-panel");
    const controlled = document.getElementById(
      button.getAttribute("aria-controls") ?? "",
    );
    expect(controlled).not.toBeNull();
    expect(controlled).toHaveTextContent("The default figures");
    expect(screen.queryByText("The rest of the figures")).toBeNull();
  });

  it("a press flips it: the expanded label and aria-expanded true, the rest shown, focus kept on it", async () => {
    const onToggle = vi.fn();
    const user = renderStats(onToggle);

    await user.click(screen.getByRole("button", { name: "More stats" }));

    expect(onToggle).toHaveBeenCalledTimes(1);
    const button = screen.getByRole("button", { name: "Fewer stats" });
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveAttribute("aria-controls", "more-panel");
    expect(button).toHaveFocus();
    expect(screen.getByText("The rest of the figures")).toBeVisible();
    expect(screen.queryByRole("button", { name: "More stats" })).toBeNull();
  });

  it("pressing again returns the default view, focus still on it", async () => {
    const user = renderStats();

    await user.click(screen.getByRole("button", { name: "More stats" }));
    await user.click(screen.getByRole("button", { name: "Fewer stats" }));

    const button = screen.getByRole("button", { name: "More stats" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
    expect(screen.queryByText("The rest of the figures")).toBeNull();
  });

  it("works from the keyboard, Enter and Space, keeping focus", async () => {
    const user = renderStats();

    await user.tab();
    expect(screen.getByRole("button", { name: "More stats" })).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(screen.getByRole("button", { name: "Fewer stats" })).toHaveFocus();
    await user.keyboard(" ");
    expect(screen.getByRole("button", { name: "More stats" })).toHaveFocus();
  });

  it("scrolls nothing when pressed", async () => {
    const scrollTo = vi.fn();
    const scrollBy = vi.fn();
    const scrollIntoView = vi.fn();
    vi.stubGlobal("scrollTo", scrollTo);
    vi.stubGlobal("scrollBy", scrollBy);
    const original = Element.prototype.scrollIntoView;
    Element.prototype.scrollIntoView = scrollIntoView;
    try {
      const user = renderStats();

      await user.click(screen.getByRole("button", { name: "More stats" }));
      await user.click(screen.getByRole("button", { name: "Fewer stats" }));

      expect(scrollTo).not.toHaveBeenCalled();
      expect(scrollBy).not.toHaveBeenCalled();
      expect(scrollIntoView).not.toHaveBeenCalled();
    } finally {
      Element.prototype.scrollIntoView = original;
    }
  });

  it("names itself with whatever the caller passes: Show all 24 games / Show fewer games", async () => {
    render(
      <Harness
        collapsedLabel="Show all 24 games"
        expandedLabel="Show fewer games"
      />,
    );
    const user = userEvent.setup();

    const button = screen.getByRole("button", { name: "Show all 24 games" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    await user.click(button);
    expect(
      screen.getByRole("button", { name: "Show fewer games" }),
    ).toHaveAttribute("aria-expanded", "true");
  });
});
