import { useQuery } from "@tanstack/react-query";

import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import { easternToday, seasonKey } from "../../lib/season";
import { pickRecordQuery, type PickRecord } from "./api";

/**
 * A user's season record, one line on their profile (FRONTEND-067, ADR 0040
 * item 16): "38–21 · 412 pts · our prediction 35–24 on the same picks",
 * settled picks only, in the season the current Eastern day falls in.
 *
 * A secondary line: nothing at all while the read is pending, on a 404
 * (predictions off), on a failure, and for a user with no settled picks, so
 * an empty record never looks like a bad one.
 */

const POINTS = new Intl.NumberFormat();

/**
 * "38–21 · 412 pts", then our prediction's record on the picks made while we
 * had one: "on the same picks", or "on 54 of them" when some were not.
 */
function recordText(record: PickRecord): string {
  const parts = [
    `${record.won}–${record.lost}`,
    `${POINTS.format(record.points)} pts`,
  ];
  const { vs_model: vs } = record;
  const compared = vs.won + vs.lost;
  if (compared > 0) {
    const which =
      compared === record.won + record.lost
        ? "the same picks"
        : `${compared} of them`;
    parts.push(`our prediction ${vs.model_won}–${vs.model_lost} on ${which}`);
  }
  return parts.join(" · ");
}

export interface PicksRecordProps {
  /** The viewed user's id. */
  userId: number;
  /** The caller's placement class (the profile's spacing). */
  className?: string;
}

export function PicksRecord({ userId, className }: PicksRecordProps) {
  const season = seasonKey(easternToday());
  const { data } = useQuery(pickRecordQuery(userId, season));
  if (data === undefined || data === null || data.won + data.lost === 0)
    return null;
  return (
    <p className={className}>
      <VisuallyHidden>Picks this season:</VisuallyHidden> {recordText(data)}
    </p>
  );
}
