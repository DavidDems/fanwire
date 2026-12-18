/**
 * The shared popover (brief 52, deliverable 3): a non-modal dialog placed
 * under an anchor, for a panel of rich content that `Menu` (an action list)
 * cannot hold.
 *
 * - Renders nothing while closed; a labelled `dialog` while open, not modal.
 * - **Escape** closes it and puts focus on the anchor, and the key goes no
 *   further. **A press outside** closes it; a press on the anchor does not
 *   (the anchor's own toggle decides). **Focus moving outside** closes it.
 */
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useRef, useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { Popover } from "./Popover";

function Harness({ onClose = () => {} }: { onClose?: () => void }) {
  const [open, setOpen] = useState(false);
  const anchor = useRef<HTMLButtonElement>(null);
  return (
    <div>
      <button ref={anchor} type="button" onClick={() => setOpen((o) => !o)}>
        Anchor
      </button>
      <Popover
        open={open}
        anchorRef={anchor}
        labelledBy="pop-title"
        onClose={() => {
          setOpen(false);
          onClose();
        }}
      >
        <h2 id="pop-title">Panel title</h2>
        <button type="button">Inside</button>
      </Popover>
      <button type="button">Outside</button>
    </div>
  );
}

describe("Popover", () => {
  it("renders nothing while closed and a labelled, non-modal dialog while open", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    expect(screen.queryByRole("dialog")).toBeNull();

    await user.click(screen.getByRole("button", { name: "Anchor" }));

    const dialog = screen.getByRole("dialog", { name: "Panel title" });
    expect(dialog).not.toHaveAttribute("aria-modal", "true");
    expect(screen.getByRole("button", { name: "Inside" })).toBeInTheDocument();
  });

  it("closes on Escape, focuses the anchor, and stops the key", async () => {
    const user = userEvent.setup();
    const outerKey = vi.fn();
    render(
      <div onKeyDown={outerKey}>
        <Harness />
      </div>,
    );
    await user.click(screen.getByRole("button", { name: "Anchor" }));
    await user.click(screen.getByRole("button", { name: "Inside" }));
    outerKey.mockClear();

    await user.keyboard("{Escape}");

    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: "Anchor" })).toHaveFocus();
    expect(outerKey).not.toHaveBeenCalled();
  });

  it("closes on a press outside, but not on the anchor or inside", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    await user.click(screen.getByRole("button", { name: "Anchor" }));

    await user.click(screen.getByRole("button", { name: "Inside" }));
    expect(onClose).not.toHaveBeenCalled();

    // The anchor's press is the anchor's own: it toggles, and Popover adds no second close.
    await user.pointer({
      keys: "[MouseLeft>]",
      target: screen.getByRole("button", { name: "Anchor" }),
    });
    expect(onClose).not.toHaveBeenCalled();
    await user.pointer({ keys: "[/MouseLeft]" });
    onClose.mockClear();

    await user.click(screen.getByRole("button", { name: "Outside" }));
    expect(onClose).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("closes when focus moves outside, and lets Tab move from the anchor into it", async () => {
    const user = userEvent.setup();
    render(<Harness />);
    await user.click(screen.getByRole("button", { name: "Anchor" }));

    await user.tab();
    expect(screen.getByRole("button", { name: "Inside" })).toHaveFocus();
    expect(screen.getByRole("dialog")).toBeInTheDocument();

    screen.getByRole("button", { name: "Outside" }).focus();
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
