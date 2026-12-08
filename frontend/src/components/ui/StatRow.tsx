import type { ReactNode } from "react";

import { LinkChevron } from "./LinkChevron";
import styles from "./StatRow.module.css";

/**
 * The shared stat row's table form (FRONTEND-070, UI review F2): a `tr` whose
 * row header holds the row's one control (a link, or a button in the compose
 * picker), stretched over the whole row, so the row is one hit area and one
 * tab stop, at least 48 px tall. Its figure cells (`children`, `td`s) are
 * right-aligned in tabular numbers, and a last cell holds the chevron. Give
 * the header row a matching empty last cell.
 *
 * The look lives on `StatRow.module.css`'s `.row` class, so a row without a
 * control can take the same look later. `tall` is for a row whose header has
 * a muted second line. `headerClassName` is the caller's (its table's
 * left-aligned name column).
 */
export function StatRow({
  header,
  headerClassName,
  tall = false,
  children,
}: {
  header: ReactNode;
  headerClassName?: string;
  tall?: boolean;
  children: ReactNode;
}) {
  return (
    <tr className={tall ? `${styles.row} ${styles.tall}` : styles.row}>
      <th scope="row" className={headerClassName}>
        {header}
      </th>
      {children}
      <td className={styles.end}>
        <LinkChevron />
      </td>
    </tr>
  );
}
