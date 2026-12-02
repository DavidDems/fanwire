import type { components } from "../../../api/schema";
import { TeamIcon } from "../../../components/ui/TeamIcon";
import { settledText } from "../../../lib/pickState";
import { formatDate } from "./format";
import styles from "./Previews.module.css";

type PickPreviewView = components["schemas"]["PickPreviewView"];

const SETTLED = ["won", "lost", "void"] as const;
type SettledStatus = (typeof SETTLED)[number];

function isSettled(status: string): status is SettledStatus {
  return (SETTLED as readonly string[]).includes(status);
}

/**
 * A `pick` data link on a post card (`FRONTEND-068`): the game, away at home,
 * with its Eastern date, the team picked and its value, and the pick's state
 * in `lib/pickState`'s words. Read live (`pick_previews`), so a pick shared
 * open later reads "Won +14".
 *
 * The game is plain text: the preview carries no `games.id` (ADR 0049 item
 * 7), so there is nothing to link to. It carries no `lock_at` and no game
 * state either, so an open pick cannot tell "Locks 7:30 PM ET" from "Locked"
 * and shows no state word rather than a guessed one. A game whose teams are
 * gone reads "Game unavailable", as "Your picks" does.
 */
export function PickPreview({ preview }: { preview: PickPreviewView }) {
  const { away_team: away, home_team: home, status } = preview;
  const value = `+${preview.points_if_correct}`;
  const picked =
    [away, home].find((team) => team?.id === preview.picked_team_id) ??
    (preview.picked_side === "home" ? home : away);

  return (
    <div className={styles.preview}>
      <p className={styles.kicker}>Pick</p>
      <p className={styles.headline}>
        {away === null || home === null ? (
          "Game unavailable"
        ) : (
          <>
            <TeamIcon abbreviation={away.abbreviation} size="sm" />{" "}
            {away.abbreviation} at{" "}
            <TeamIcon abbreviation={home.abbreviation} size="sm" />{" "}
            {home.abbreviation}
          </>
        )}
      </p>
      <p className={styles.meta}>
        <time dateTime={preview.game_date}>
          {formatDate(preview.game_date)}
        </time>
      </p>
      <p className={styles.pick}>
        {picked === null ? value : `Picked ${picked.name} · ${value}`}
      </p>
      {isSettled(status) ? (
        <p className={styles.meta}>
          {settledText(status, preview.points_if_correct)}
        </p>
      ) : null}
    </div>
  );
}
