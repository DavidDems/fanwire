import { useQuery } from "@tanstack/react-query";

import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import { easternToday, seasonKey } from "../../lib/season";
import { pickRecordQuery, type PickRecord } from "./api";

/**
 * A user's season record, one line on their profile (FRONTEND-067, ADR 0040
 * item 16): "38–21 · 412 pts · vs our prediction 9–6", settled picks only,
 * in the season the current Eastern day falls in.
 *
 * A secondary line: nothing at all while the read is pending, on a 404
 * (predictions off), on a failure, and for a user with no settled picks, so
 * an empty record never looks like a bad one.
 */

const POINTS = new Intl.NumberFormat();

/** "38–21 · 412 pts", then "· vs our prediction 9–6" unless that is 0–0. */
function recordText(record: PickRecord): string {
  const parts = [
    `${record.won}–${record.lost}`,
    `${POINTS.format(record.points)} pts`,
  ];
  const { vs_model: vs } = record;
  if (vs.won + vs.lost > 0)
    parts.push(`vs our prediction ${vs.won}–${vs.lost}`);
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
