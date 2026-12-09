import { ChevronDownIcon } from "./icons";
import styles from "./LinkChevron.module.css";

/**
 * The chevron that ends a standalone text link (FRONTEND-069, UI review F1):
 * lucide's chevron-down turned to point forward, 16 px, in the link's own
 * colour. It names nothing (`aria-hidden`, `accessibility.md` A14), so the
 * link's accessible name stays its text. Place it after the text.
 */
export function LinkChevron() {
  return <ChevronDownIcon size={16} className={styles.chevron} />;
}
