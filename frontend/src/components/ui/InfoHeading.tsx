import { useEffect, useId, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { VisuallyHidden } from "./VisuallyHidden";
import { InfoIcon } from "./icons";
import styles from "./InfoHeading.module.css";

/**
 * A heading with a small "i" after it (ADR 0059): a link to the page that
 * explains it, with a short tooltip on hover or keyboard focus. Escape hides
 * the tooltip, and the pointer may move onto it (WCAG 2.2 SC 1.4.13). A touch
 * has no hover, so a tap simply opens the page.
 */
export function InfoHeading({
  heading,
  to,
  label,
  tip,
  end,
}: {
  /** The heading element itself, at the caller's level. */
  heading: ReactNode;
  to: string;
  /** The link's accessible name. */
  label: string;
  tip: string;
  /** Something at the row's end (a section's link). */
  end?: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const id = useId();

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent): void => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [open]);

  return (
    <div className={styles.row}>
      {heading}
      <span
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
      >
        <Link
          to={to}
          className={styles.link}
          aria-describedby={open ? id : undefined}
        >
          <InfoIcon size={18} />
          <VisuallyHidden>{label}</VisuallyHidden>
        </Link>
        {open ? (
          <span role="tooltip" id={id} className={styles.tip}>
            {tip}
          </span>
        ) : null}
      </span>
      {end === undefined ? null : <div className={styles.end}>{end}</div>}
    </div>
  );
}
