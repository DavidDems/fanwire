import { useLayoutEffect, useRef, type ReactNode, type RefObject } from "react";

import styles from "./Popover.module.css";

export interface PopoverProps {
  open: boolean;
  /** The control the panel hangs under. It owns its own toggle. */
  anchorRef: RefObject<HTMLElement | null>;
  /** The id of the panel's visible title, which is also its name. */
  labelledBy: string;
  /** Asks the owner to close: Escape, a press or focus outside. */
  onClose: () => void;
  children: ReactNode;
}

/** Space between the anchor and the panel, and between the panel and the viewport's edge. */
const OFFSET_PX = 4;
const EDGE_PX = 8;

/**
 * A non-modal panel under an anchor (brief 52; `components-shared.md` §2: the
 * Popover API before any dependency). `Menu` is an action list, so a panel of
 * rich rows with links and buttons, like the header's notifications, is this.
 *
 * **A `popover="manual"` `dialog`, shown with `showPopover()`**, so it sits in
 * the top layer over everything and is never clipped. Manual, as `Menu`'s is:
 * the browser's light dismiss would also close it on the anchor's own press,
 * which the click then reopens, so closing is this component's. It is placed
 * under the anchor's end edge (above it, near the bottom of the viewport) and
 * follows it while open. Where the API is missing (jsdom), it renders in place.
 *
 * **Rendered only while open**, beside the anchor in the DOM (no portal), so
 * Tab goes from the anchor straight into it. It is not modal: nothing behind it
 * is inert and focus is not trapped.
 *
 * **Closing:** Escape closes it, puts focus on the anchor and goes no further
 * (a parent's key handler must not see it); a press outside it and outside the
 * anchor closes it; focus moving outside both closes it. A press on the anchor
 * is the anchor's to handle. The owner's `onClose` is called once per close.
 */
export function Popover({
  open,
  anchorRef,
  labelledBy,
  onClose,
  children,
}: PopoverProps) {
  const panelRef = useRef<HTMLDivElement>(null);
  const onCloseRef = useRef(onClose);

  // The latest `onClose`, without re-binding the listeners on every render.
  useLayoutEffect(() => {
    onCloseRef.current = onClose;
  });

  useLayoutEffect(() => {
    const panel = panelRef.current;
    if (!open || panel === null) return;

    // Set here rather than as a prop: React 18's types predate the attribute.
    // Before the first paint, so the panel is never seen outside the top layer.
    panel.setAttribute("popover", "manual");
    let place = (): void => {};
    if (typeof panel.showPopover === "function") {
      panel.showPopover();
      place = () => {
        const anchor = anchorRef.current?.getBoundingClientRect();
        if (anchor === undefined) return;
        const below = anchor.bottom + OFFSET_PX;
        panel.style.maxHeight = `${window.innerHeight - 2 * EDGE_PX}px`;
        const fitsBelow = below + panel.offsetHeight <= window.innerHeight;
        const top = fitsBelow
          ? below
          : Math.max(EDGE_PX, anchor.top - OFFSET_PX - panel.offsetHeight);
        // End-aligned with the anchor, kept inside the viewport's edges.
        const left = Math.max(
          EDGE_PX,
          Math.min(
            anchor.right - panel.offsetWidth,
            window.innerWidth - EDGE_PX - panel.offsetWidth,
          ),
        );
        panel.style.top = `${top}px`;
        panel.style.left = `${left}px`;
      };
      place();
      window.addEventListener("resize", place);
      document.addEventListener("scroll", place, true);
    }

    let closed = false;
    const close = (): void => {
      if (closed) return;
      closed = true;
      onCloseRef.current();
    };
    const outside = (target: EventTarget | null): boolean =>
      target instanceof Node &&
      !panel.contains(target) &&
      anchorRef.current?.contains(target) !== true;

    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      anchorRef.current?.focus();
      close();
    };
    const onPointerDown = (event: PointerEvent): void => {
      if (outside(event.target)) close();
    };
    const onFocusIn = (event: FocusEvent): void => {
      if (outside(event.target)) close();
    };
    // Captured, so a handler further in cannot hide the key or the press.
    document.addEventListener("keydown", onKeyDown, true);
    document.addEventListener("pointerdown", onPointerDown, true);
    document.addEventListener("focusin", onFocusIn);

    return () => {
      window.removeEventListener("resize", place);
      document.removeEventListener("scroll", place, true);
      document.removeEventListener("keydown", onKeyDown, true);
      document.removeEventListener("pointerdown", onPointerDown, true);
      document.removeEventListener("focusin", onFocusIn);
      if (
        typeof panel.hidePopover === "function" &&
        panel.matches(":popover-open")
      ) {
        panel.hidePopover();
      }
    };
  }, [open, anchorRef]);

  if (!open) return null;
  return (
    <div
      ref={panelRef}
      role="dialog"
      aria-labelledby={labelledBy}
      className={styles.popover}
    >
      {children}
    </div>
  );
}
