import { useState } from "react";
import { Link } from "react-router-dom";

import { usePlayerRating, type PlayerRatingDetailOut } from "../../api/ratings";
import { RatingHeading } from "../../components/RatingHeading";
import { Dialog } from "../../components/ui/Dialog";
import { LinkChevron } from "../../components/ui/LinkChevron";
import styles from "./Players.module.css";

/** The seasons the block lists before "Show all". */
const RECENT_SEASONS = 5;

/**
 * The player page's "Fanwire Rating" block (FRONTEND-083, ADR 0058), from
 * `GET /ratings/players/{id}`: the rating, its current rank (a current,
 * non-provisional player's), "Provisional" while the rating is still moving
 * fast, the peak and its season, and the end rating of the five newest
 * seasons, then "Career". A longer career has "Show all", which opens every
 * season in a small dialog, from the same read. A player with no rating, an
 * unknown one, a read still pending and a failed read show nothing at all: the
 * page is as it was.
 */
export function RatingBlock({ playerId }: { playerId: number }) {
  const { data } = usePlayerRating(playerId);
  const [showingAll, setShowingAll] = useState(false);
  if (data == null || data.rating === null) return null;

  return (
    <section className={styles.section} aria-labelledby="player-rating">
      <RatingHeading
        id="player-rating"
        end={
          <Link to="/stats/players" className={styles.seeAll}>
            All ratings
            <LinkChevron />
          </Link>
        }
      />
      <p className={styles.ratingFigure}>
        <span className={styles.ratingNumber}>{data.rating}</span>
        {data.rank === null ? null : (
          <span className={styles.ratingNote}>Rank {data.rank}</span>
        )}
        {data.provisional ? (
          <span className={styles.ratingNote}>Provisional</span>
        ) : null}
        {data.peak === null || data.peak_season === null ? null : (
          <span className={styles.ratingNote}>
            Peak {data.peak} · {data.peak_season}
          </span>
        )}
      </p>
      <RatingSeasons
        rating={data}
        seasons={data.seasons.slice(0, RECENT_SEASONS)}
      />
      {data.seasons.length <= RECENT_SEASONS ? null : (
        <button
          type="button"
          className={`${styles.seeAll} ${styles.showAll}`}
          aria-label="Show all seasons' ratings"
          aria-haspopup="dialog"
          onClick={() => setShowingAll(true)}
        >
          Show all
        </button>
      )}
      <Dialog
        open={showingAll}
        onClose={() => setShowingAll(false)}
        title="Fanwire Rating by season"
        size="sm"
      >
        <RatingSeasons rating={data} seasons={data.seasons} />
      </Dialog>
    </section>
  );
}

/**
 * One row a season, newest first, then "Career": the all-time rating, which is
 * the peak, as the All-time list ranks it.
 */
function RatingSeasons({
  rating: { peak, peak_season: peakSeason },
  seasons,
}: {
  rating: PlayerRatingDetailOut;
  seasons: PlayerRatingDetailOut["seasons"];
}) {
  if (seasons.length === 0) return null;
  return (
    <ul className={styles.ratingSeasons}>
      {seasons.map((season) => (
        <li key={season.season}>
          <span>{season.season}</span>
          <span>{season.team_abbreviation}</span>
          <span className={styles.ratingEnd}>{season.end_rating}</span>
        </li>
      ))}
      {peak === null || peakSeason === null ? null : (
        <li>
          <span>Career</span>
          <span>Peak, {peakSeason}</span>
          <span className={styles.ratingEnd}>{peak}</span>
        </li>
      )}
    </ul>
  );
}
