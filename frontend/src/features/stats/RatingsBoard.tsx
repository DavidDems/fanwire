import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";

import {
  RATINGS_PAGE_SIZE,
  usePlayerRatings,
  type PlayerRatingRowOut,
  type RatingScope,
} from "../../api/ratings";
import { seasonsQuery } from "../../api/stats";
import { Field } from "../../components/FormField";
import {
  NoSeason,
  SeasonSelect,
} from "../../components/stats-nav/SeasonSelect";
import navStyles from "../../components/stats-nav/StatsNav.module.css";
import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { InfoHeading } from "../../components/ui/InfoHeading";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { SegmentedTabs } from "../../components/ui/SegmentedTabs";
import { StatRow } from "../../components/ui/StatRow";
import { StatusLine } from "../../components/ui/StatusLine";
import { TeamIcon } from "../../components/ui/TeamIcon";
import styles from "./RatingsBoard.module.css";

const TABS: { id: string; label: string; scope: RatingScope }[] = [
  { id: "current", label: "Current", scope: "current" },
  { id: "season", label: "Season", scope: "season" },
  { id: "all-time", label: "All-time", scope: "all-time" },
];

/** 1979-80 and 1980-81 are burn-in: every player started at 1500 (ADR 0058). */
const FIRST_RANKED_SEASON = "1981-82";

function tabOf(value: string | null): (typeof TABS)[number] {
  return TABS.find((tab) => tab.id === value) ?? TABS[0];
}

/**
 * The Fanwire Rating's leaderboards (FRONTEND-083, ADR 0058), on the Players
 * tab under the search box (ADR 0059). Current, Season and All-time are one ranked table each, from
 * `GET /ratings/players`, 50 a page.
 *
 * **The address holds the state**: `?tab=` (Current is the default and is not
 * written), `?season=` (the Season tab; absent means the newest), `?page=`
 * (1-based) and `?provisional=1`. Every control replaces the history entry.
 * Provisional ratings (a player not yet seen for long enough) are hidden
 * unless asked for; All-time always includes them, so its checkbox is checked
 * and disabled, and the address keeps the other tabs' choice. Every figure and the rank are the response's.
 */
export function RatingsBoard() {
  const [params, setParams] = useSearchParams();
  const tab = tabOf(params.get("tab"));
  const allTime = tab.scope === "all-time";
  const includeProvisional = allTime || params.get("provisional") === "1";
  const rawPage = Number(params.get("page"));
  const page = Number.isSafeInteger(rawPage) && rawPage > 1 ? rawPage : 1;

  const seasons = useQuery({
    ...seasonsQuery(),
    enabled: tab.scope === "season",
  });
  const options = (seasons.data ?? []).filter(
    (season) => season >= FIRST_RANKED_SEASON,
  );
  const season = params.get("season") ?? options[0] ?? null;
  const waitingForSeason = tab.scope === "season" && season === null;
  const read = usePlayerRatings(
    { scope: tab.scope, season, includeProvisional, page },
    !waitingForSeason,
  );

  /** Write parameters (a `null` deletes one), replacing the history entry. */
  function write(changes: Record<string, string | null>): void {
    setParams(
      (current) => {
        const next = new URLSearchParams(current);
        for (const [name, value] of Object.entries(changes)) {
          if (value === null) next.delete(name);
          else next.set(name, value);
        }
        return next;
      },
      { replace: true },
    );
  }

  const body = read.data;
  const total = body?.total ?? 0;
  const hasNext = page * RATINGS_PAGE_SIZE < total;

  return (
    <section className={styles.board}>
      <InfoHeading
        heading={<h2>Fanwire Rating</h2>}
        to="/predictions/model"
        label="How the Fanwire Rating works"
        tip="Every player rated from how his team does while he is on the floor. Click on 'i' to read more about the Fanwire Rating."
      />
      <SegmentedTabs
        label="Leaderboard"
        tabs={TABS.map(({ id, label }) => ({ id, label }))}
        value={tab.id}
        onChange={(id) =>
          write({
            tab: id === TABS[0].id ? null : id,
            season: null,
            page: null,
          })
        }
        end={
          <Field
            id="ratings-provisional"
            label="Show provisional ratings"
            layout="checkbox"
          >
            <input
              id="ratings-provisional"
              type="checkbox"
              checked={includeProvisional}
              disabled={allTime}
              onChange={(event) =>
                write({
                  provisional: event.target.checked ? "1" : null,
                  page: null,
                })
              }
            />
          </Field>
        }
      >
        <div className={styles.board}>
          {tab.scope !== "season" ? null : seasons.isError ||
            seasons.isPending ? (
            <NoSeason seasons={seasons} />
          ) : (
            <div className={styles.controls}>
              <SeasonSelect
                season={season}
                options={options}
                onPick={(picked) =>
                  write({
                    season: picked === options[0] ? null : picked,
                    page: null,
                  })
                }
              />
            </div>
          )}
          {read.isError ? (
            <InlineAlert>
              We could not load the ratings just now. Please try again.
            </InlineAlert>
          ) : body === undefined ? (
            <StatusLine>Loading ratings...</StatusLine>
          ) : body.items.length === 0 ? (
            <EmptyState>No ratings yet.</EmptyState>
          ) : (
            <>
              <ScrollTable
                caption={tab.label}
                scrollClassName={navStyles.scroll}
                tableClassName={navStyles.table}
              >
                <thead>
                  <tr>
                    <ColumnHeader label="#" title="Rank" />
                    <ColumnHeader label="Player" className={navStyles.name} />
                    <ColumnHeader label="Team" />
                    {allTime ? (
                      <ColumnHeader
                        label="Peak season"
                        className={navStyles.wideOnly}
                      />
                    ) : null}
                    <ColumnHeader label="Rating" />
                    <td />
                  </tr>
                </thead>
                <tbody>
                  {body.items.map((row) => (
                    <RatingRow
                      key={row.player_id}
                      row={row}
                      peakSeason={allTime}
                    />
                  ))}
                </tbody>
              </ScrollTable>
              <div className={styles.pager}>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={page === 1}
                  onClick={() =>
                    write({ page: page - 1 > 1 ? String(page - 1) : null })
                  }
                >
                  Previous
                </Button>
                <span className={styles.pageNumber}>
                  Page {page} of{" "}
                  {Math.max(1, Math.ceil(total / RATINGS_PAGE_SIZE))}
                </span>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={!hasNext}
                  onClick={() => write({ page: String(page + 1) })}
                >
                  Next
                </Button>
              </div>
            </>
          )}
        </div>
      </SegmentedTabs>
    </section>
  );
}

function RatingRow({
  row,
  peakSeason,
}: {
  row: PlayerRatingRowOut;
  peakSeason: boolean;
}) {
  return (
    <StatRow
      lead={<td>{row.rank}</td>}
      headerClassName={`${navStyles.name} ${styles.player}`}
      header={
        <Link to={`/players/${row.player_id}`} className={navStyles.control}>
          {row.name}
        </Link>
      }
    >
      <td>
        <span className={navStyles.team}>
          <TeamIcon abbreviation={row.team_abbreviation} size="sm" />
          <span className={styles.abbreviation}>{row.team_abbreviation}</span>
        </span>
      </td>
      {peakSeason ? <td className={navStyles.wideOnly}>{row.season}</td> : null}
      <td className={navStyles.figure}>
        {row.rating}
        {row.provisional ? (
          <span className={styles.provisional}>Provisional</span>
        ) : null}
      </td>
    </StatRow>
  );
}
