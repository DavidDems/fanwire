import { useQuery } from "@tanstack/react-query";
import { useId, type ReactNode } from "react";

import { Button } from "../../components/ui/Button";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { ColumnHeader, ScrollTable } from "../../components/ui/ScrollTable";
import { StatusLine } from "../../components/ui/StatusLine";
import type { components } from "../../api/schema";
import { NotFoundView } from "../../routes/views";
import { modelRecordQuery, type ModelRecord } from "./api";
import { percentText, wholePercent } from "./figures";
import { MethodSection } from "./MethodSection";
import styles from "./ModelRecordPage.module.css";

type BacktestOut = components["schemas"]["BacktestOut"];
type LiveRecordOut = components["schemas"]["LiveRecordOut"];
type CalibrationBinOut = components["schemas"]["CalibrationBinOut"];

/**
 * `/predictions/model` (FRONTEND-063, ADR 0039): how accurate the model is,
 * as two records never merged, the backtest over past seasons and the live
 * record since launch. Each section leads with one plain figure, keeps its
 * Brier line in a closed "Details" disclosure and ends with its calibration
 * as a table (FRONTEND-077); the live record shows only its sentence while
 * `small_sample` holds.
 *
 * Every figure is a field of `GET /predictions/model` or a direct derivation
 * of one (the season count, whole percents, grouped counts, the Brier score
 * to three places, `since` as an Eastern date); nothing is computed from the
 * bins. A 404 is the flag off, so the address reads as the app's not-found
 * view, as it does without the route.
 */
export function ModelRecordPage() {
  const record = useQuery(modelRecordQuery());

  if (record.data === null) return <NotFoundView />;

  if (record.data !== undefined) return <Record record={record.data} />;

  if (record.isError) {
    return (
      <div className={styles.page}>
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
      </div>
    );
  }

  return (
    <div className={styles.page}>
      <StatusLine>Loading the record…</StatusLine>
    </div>
  );
}

const TITLE = "How accurate is our prediction?";

/** `since`, a long en-US date in Eastern whatever the viewer's zone. */
const SINCE_FORMAT = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "long",
  day: "numeric",
  year: "numeric",
});

/** A count grouped en-US: "1,234". */
function count(value: number): string {
  return value.toLocaleString("en-US");
}

/** A 0..1 share as "66 %". */
function share(value: number): string {
  return percentText(wholePercent(value));
}

/** The Brier line, the score beside a coin flip's. */
function brierLine(score: number): string {
  return `Brier score ${score.toFixed(3)} (a coin flip scores 0.250; lower is better).`;
}

/** "2005-06" → 2005. */
function startYear(season: string): number {
  return Number(season.slice(0, 4));
}

/** A half counts as half a win: whole when whole, otherwise one decimal. */
function wonText(won: number): string {
  const digits = Number.isInteger(won) ? 0 : 1;
  return won.toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function Record({ record }: { record: ModelRecord }) {
  return (
    <div className={styles.page}>
      <header className={styles.intro}>
        <h1>{TITLE}</h1>
        {record.name === null || record.name === "" ? null : (
          <p className={styles.name}>{record.name}</p>
        )}
        {record.description === null || record.description === "" ? (
          <p>
            Our model rates teams from past results only (no player or injury
            data).
          </p>
        ) : (
          <p>{record.description}</p>
        )}
        {record.mov_formula_verified === false ? (
          <p>
            The margin-of-victory formula could not be confirmed against
            FiveThirtyEight&apos;s published ratings.
          </p>
        ) : null}
      </header>
      <BacktestSection backtest={record.backtest} />
      <LiveSection live={record.live} />
      <MethodSection />
    </div>
  );
}

function RecordSection({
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

function BacktestSection({ backtest }: { backtest: BacktestOut | null }) {
  if (backtest === null) {
    return (
      <RecordSection heading="Tested on past seasons">
        <p>No backtest has been published yet.</p>
      </RecordSection>
    );
  }
  const seasons =
    startYear(backtest.last_season) - startYear(backtest.first_season) + 1;
  return (
    <RecordSection heading="Tested on past seasons">
      <p className={styles.figures}>
        The favourite won {share(backtest.accuracy)} of {count(backtest.games)}{" "}
        past games.
      </p>
      <p>
        Tested on {seasons} past {seasons === 1 ? "season" : "seasons"} (
        {backtest.first_season} to {backtest.last_season}), each forecast made
        only from games before it.
      </p>
      <p>This is a backtest, not a live record.</p>
      <Details>{brierLine(backtest.brier)}</Details>
      <Calibration
        caption="Past seasons: when we gave a team…"
        bins={backtest.calibration}
      />
    </RecordSection>
  );
}

function LiveSection({ live }: { live: LiveRecordOut | null }) {
  if (live === null || live.games === 0) {
    return (
      <RecordSection heading="Since launch">
        <p>No live games yet. The live record starts at launch.</p>
      </RecordSection>
    );
  }
  return (
    <RecordSection heading="Since launch">
      <p className={styles.figures}>
        The favourite won {wonText(live.won)} of {count(live.games)} games since
        launch
        {live.since === null ? null : (
          <>
            {" ("}
            <time dateTime={live.since}>
              {SINCE_FORMAT.format(new Date(live.since))}
            </time>
            {")"}
          </>
        )}
        {live.accuracy === null ? null : ` (${share(live.accuracy)})`}.
      </p>
      {live.small_sample ? (
        <p>Fewer than 100 games so far: too few to judge the model by.</p>
      ) : (
        <>
          {live.brier === null ? null : (
            <Details>{brierLine(live.brier)}</Details>
          )}
          <Calibration
            caption="Since launch: when we gave a team…"
            bins={live.calibration}
          />
        </>
      )}
    </RecordSection>
  );
}

/** The method note, closed by default: a native `<details>` (stats-patterns §1). */
function Details({ children }: { children: ReactNode }) {
  return (
    <details className={styles.details}>
      <summary>Details</summary>
      <p className={styles.figures}>{children}</p>
    </details>
  );
}

/** The calibration bins in API order; a bin of 0 games has no shares. */
function Calibration({
  caption,
  bins,
}: {
  caption: string;
  bins: CalibrationBinOut[];
}) {
  return (
    <ScrollTable
      caption={caption}
      scrollClassName={styles.scroll}
      tableClassName={styles.table}
      captionClassName={styles.caption}
    >
      <thead>
        <tr>
          <ColumnHeader label="Our prediction" className={styles.bin} />
          <ColumnHeader label="Games" />
          <ColumnHeader label="The team won" />
        </tr>
      </thead>
      <tbody>
        {bins.map((bin) => (
          <tr key={`${bin.low}-${bin.high}`}>
            <th scope="row" className={styles.bin}>
              {`${wholePercent(bin.low)}–${share(bin.high)}`}
            </th>
            <td>{count(bin.n)}</td>
            <td>{bin.n === 0 ? "–" : share(bin.observed)}</td>
          </tr>
        ))}
      </tbody>
    </ScrollTable>
  );
}
