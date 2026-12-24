import { Link } from "react-router-dom";

import { usePlayerRating } from "../../api/ratings";
import { LinkChevron } from "../../components/ui/LinkChevron";
import styles from "./Players.module.css";

/**
 * The player page's "Fanwire Rating" block (FRONTEND-083, ADR 0058), from
 * `GET /ratings/players/{id}`: the rating, its current rank (a current,
 * non-provisional player's), "Provisional" while the rating is still moving
 * fast, the peak and its season, and the end rating of every season played,
 * newest first, then "Career": the all-time rating, which is the peak, as the
 * All-time list ranks it. A player with no rating, an unknown one, a read still pending
 * and a failed read show nothing at all: the page is as it was.
 */
export function RatingBlock({ playerId }: { playerId: number }) {
  const { data } = usePlayerRating(playerId);
  if (data == null || data.rating === null) return null;

  return (
    <section className={styles.section} aria-labelledby="player-rating">
      <div className={styles.sectionHead}>
        <h2 id="player-rating">Fanwire Rating</h2>
        <Link to="/stats/players" className={styles.seeAll}>
          All ratings
          <LinkChevron />
        </Link>
      </div>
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
      {data.seasons.length === 0 ? null : (
        <ul className={styles.ratingSeasons}>
          {data.seasons.map((season) => (
            <li key={season.season}>
              <span>{season.season}</span>
              <span>{season.team_abbreviation}</span>
              <span className={styles.ratingEnd}>{season.end_rating}</span>
            </li>
          ))}
          {data.peak === null || data.peak_season === null ? null : (
            <li>
              <span>Career</span>
              <span>Peak, {data.peak_season}</span>
              <span className={styles.ratingEnd}>{data.peak}</span>
            </li>
          )}
        </ul>
      )}
    </section>
  );
}
