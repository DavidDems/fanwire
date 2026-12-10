import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { InlineAlert } from "../../components/ui/InlineAlert";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { StatusLine } from "../../components/ui/StatusLine";
import { formatAverage } from "../../lib/format";
import { playerQuery, type PlayerDetailOut } from "./api";

/**
 * What the player page and its stats page (FRONTEND-081) share, kept out of
 * both so neither lazy chunk pulls in the other: the id from the path, the
 * player read's states, the name and the percentage format. It imports no
 * stylesheet; each page passes its own `page` class.
 */

/** The path's `:playerId` as a positive integer, or null for anything else. */
export function playerIdParam(raw: string | undefined): number | null {
  const playerId = Number(raw);
  return Number.isSafeInteger(playerId) && playerId > 0 ? playerId : null;
}

/**
 * The player read (`playerQuery`) for `playerId`, and its states: a malformed
 * id (asking nothing) or one the backend does not know is the not-found page,
 * not an error; a failure is an alert; then a loading line. Once the player
 * has loaded, `children` renders it.
 */
export function PlayerGate({
  playerId,
  className,
  children,
}: {
  playerId: number | null;
  className: string;
  children: (player: PlayerDetailOut) => ReactNode;
}) {
  const player = useQuery({
    ...playerQuery(playerId ?? 0),
    enabled: playerId !== null,
  });

  if (playerId === null || player.data === null)
    return <PlayerNotFound className={className} />;

  if (player.isError) {
    return (
      <section className={className}>
        <InlineAlert>
          We could not load this player just now. Please try again.
        </InlineAlert>
      </section>
    );
  }

  if (player.data === undefined) {
    return (
      <section className={className}>
        <StatusLine>Loading the player…</StatusLine>
      </section>
    );
  }

  return children(player.data);
}

function PlayerNotFound({ className }: { className: string }) {
  return (
    <section className={className}>
      <h1>Player not found</h1>
      <p>
        We could not find that player. The link may be mistyped or out of date.
      </p>
      <p>
        <Link to="/stats/players">
          Search for a player
          <LinkChevron />
        </Link>
      </p>
    </section>
  );
}

/** The player's name, or "Player <id>" when the API knows neither part. */
export function fullName(player: PlayerDetailOut): string {
  const name = [player.first_name, player.last_name]
    .filter((part): part is string => part !== null && part !== "")
    .join(" ");
  return name === "" ? `Player ${player.id}` : name;
}

/** A 0-1 fraction as a percentage to one place: 0.536 → "53.6". */
export function formatPercent(value: number | null): string {
  return value === null ? formatAverage(null) : (value * 100).toFixed(1);
}
