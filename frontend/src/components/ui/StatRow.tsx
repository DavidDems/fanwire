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
 * left-aligned name column). `lead` are cells before the row header (a
 * record list's rank, FRONTEND-071). `linked={false}` is a row that leads
 * nowhere: its last cell stays, empty, with no chevron.
 */
export function StatRow({
  header,
  headerClassName,
  tall = false,
  lead,
  linked = true,
  children,
}: {
  header: ReactNode;
  headerClassName?: string;
  tall?: boolean;
  lead?: ReactNode;
  linked?: boolean;
  children: ReactNode;
}) {
  return (
    <tr className={tall ? `${styles.row} ${styles.tall}` : styles.row}>
      {lead}
      <th scope="row" className={headerClassName}>
        {header}
      </th>
      {children}
      <td className={styles.end}>{linked ? <LinkChevron /> : null}</td>
    </tr>
  );
}

/**
 * The shared stat row's list form (FRONTEND-073, UI review F2): an `li` whose
 * one control (`control`: a link, or a button in the compose picker) is
 * stretched over the whole item, so the item is one hit area and one tab
 * stop, at least 48 px tall, ending in a chevron. `detail` is a muted second
 * line under the control and outside it (after a space, which the flex
 * layout drops), so the control's accessible name stays its own text. Place it in a `ul` or `ol` with no bullets.
 */
export function StatListRow({
  control,
  detail,
}: {
  control: ReactNode;
  detail?: ReactNode;
}) {
  return (
    <li className={styles.item}>
      <span className={styles.itemText}>
        {control}
        {detail === undefined ? null : (
          <>
            {" "}
            <span className={styles.detail}>{detail}</span>
          </>
        )}
      </span>
      <LinkChevron />
    </li>
  );
}
