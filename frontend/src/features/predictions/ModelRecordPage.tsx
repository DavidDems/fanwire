import { useQuery } from "@tanstack/react-query";
import { useId, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import type { components } from "../../api/schema";
import { Button } from "../../components/ui/Button";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { StatusLine } from "../../components/ui/StatusLine";
import { NotFoundView } from "../../routes/views";
import { modelRecordQuery, type ModelRecord } from "./api";
import { percentText, wholePercent } from "./figures";
import { PlayerFormulas, TeamFormulas } from "./RatingFormulas";
import styles from "./ModelRecordPage.module.css";

type SeasonRecordOut = components["schemas"]["SeasonRecordOut"];
type CalibrationBinOut = components["schemas"]["CalibrationBinOut"];

const TITLE = "How does Fanwire calculate team and player ratings?";

/**
 * `/predictions/model` (ADR 0059): how the ratings and predictions are made, in
 * the human's own short text, then this season's record and the formulas.
 *
 * Every figure of the record is `GET /predictions/model`'s `this_season`, or a
 * direct derivation of it. **The predictions paragraph states what the
 * featured model reads** (ADR 0039 item 5): it changes when a model that reads
 * player ratings or injuries is featured. A 404 is the predictions flag off,
 * so the address reads as the app's not-found view.
 */
export function ModelRecordPage() {
  const record = useQuery(modelRecordQuery());

  if (record.data === null) return <NotFoundView />;

  return (
    <div className={styles.page}>
      <BackButton />
      {record.data !== undefined ? (
        <Content record={record.data} />
      ) : record.isError ? (
        <>
          <h1>{TITLE}</h1>
          <div className={styles.failure}>
            <InlineAlert>We could not load the record just now.</InlineAlert>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => void record.refetch()}
            >
              Retry
            </Button>
          </div>
        </>
      ) : (
        <StatusLine>Loading the record…</StatusLine>
      )}
    </div>
  );
}

/**
 * The history's own Back. The router's first entry (key "default": the page
 * was opened directly) has nothing of ours behind it, so there it goes to the
 * ratings instead of out of the app.
 */
function BackButton() {
  const navigate = useNavigate();
  const { key } = useLocation();
  return (
    <div>
      <Button
        type="button"
        variant="secondary"
        size="sm"
        onClick={() =>
          void (key === "default" ? navigate("/stats/players") : navigate(-1))
        }
      >
        Back
      </Button>
    </div>
  );
}

function Content({ record }: { record: ModelRecord }) {
  return (
    <>
      <h1>{TITLE}</h1>
      <p>
        All our team and player rating calculations are purely based on game
        outcomes and box score figures. We are constantly working to make sure
        the statistical models we use to project team and player strength are as
        accurate as possible. This means that our team and player ratings could
        change a lot overnight, not due to a game outcome, but rather due to a
        statistical model change.
      </p>
      <Section heading="Game Predictions">
        <p>
          Using our team ratings, we make predictions for the winner of each
          game. They do not yet take player ratings or the injury list into
          account. All our game predictions include a win probability (which
          will always be {percentText(50)} or more) to signify how confident we
          are in a team winning.
        </p>
      </Section>
      <Section heading="Our predictions so far this season">
        <SeasonRecord record={record.this_season} />
      </Section>
      <Section heading="Team Ratings Formula">
        <TeamFormulas modelKey={record.key} />
      </Section>
      <Section heading="Player Ratings Formula">
        <PlayerFormulas />
      </Section>
    </>
  );
}

function Section({
  heading,
  children,
}: {
  heading: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section className={styles.section} aria-labelledby={id}>
      <h2 id={id}>{heading}</h2>
      {children}
    </section>
  );
}

/** A half counts as half a win: whole when whole, otherwise one decimal. */
function wins(won: number): string {
  return won.toLocaleString("en-US", { maximumFractionDigits: 1 });
}

function SeasonRecord({ record }: { record: SeasonRecordOut | null }) {
  if (record === null || record.games === 0 || record.accuracy === null)
    return <p>No finished games yet this season.</p>;

  return (
    <>
      <p className={styles.headline}>
        <span className={styles.share}>
          {percentText(wholePercent(record.accuracy))}
        </span>
        <span>
          We picked the winner in {wins(record.won)} of{" "}
          {record.games.toLocaleString("en-US")} games
        </span>
      </p>
      <ScrollTable
        caption={`Correct predictions by win probability, ${record.season}`}
        scrollClassName={styles.scroll}
        tableClassName={styles.table}
        captionClassName={styles.caption}
      >
        <thead>
          <tr>
            <ColumnHeader label="Win probability" className={styles.band} />
            <td />
            <ColumnHeader label="Correct" />
          </tr>
        </thead>
        <tbody>
          {bands(record.calibration).map((band) => (
            <tr key={band.low}>
              <th scope="row" className={styles.band}>
                {`${band.low}–${percentText(band.low + 10)}`}
              </th>
              <td className={styles.barCell}>
                <span className={styles.bar} aria-hidden="true">
                  <span
                    className={styles.barWon}
                    style={{ inlineSize: `${(100 * band.won) / band.games}%` }}
                  />
                </span>
              </td>
              <td>
                {wins(band.won)} of {band.games.toLocaleString("en-US")}
              </td>
            </tr>
          ))}
        </tbody>
      </ScrollTable>
      {record.small_sample ? (
        <p className={styles.note}>
          Fewer than 100 games so far: too few to judge us by.
        </p>
      ) : null}
    </>
  );
}

interface Band {
  /** The band's lower edge, a whole percent: 50, 60, … 90. */
  low: number;
  games: number;
  won: number;
}

/**
 * The API's bins added up into ten-point bands, those with no games left out.
 * A bin's wins are a whole number of halves, so the product is rounded to one.
 */
function bands(bins: CalibrationBinOut[]): Band[] {
  const found = new Map<number, Band>();
  for (const bin of bins) {
    if (bin.n === 0) continue;
    const low = Math.floor(wholePercent(bin.low) / 10) * 10;
    const band = found.get(low) ?? { low, games: 0, won: 0 };
    band.games += bin.n;
    band.won += Math.round(bin.n * bin.observed * 2) / 2;
    found.set(low, band);
  }
  return [...found.values()].sort((a, b) => a.low - b.low);
}
