import { useId } from "react";

import { useRatingsMethod, type MethodOut } from "../../api/ratings";
import styles from "./ModelRecordPage.module.css";

/** A value of the API's free-form `scores` object, when it is a number. */
function figure(source: unknown, ...path: string[]): number | null {
  let value: unknown = source;
  for (const key of path) {
    if (typeof value !== "object" || value === null) return null;
    value = (value as Record<string, unknown>)[key];
  }
  return typeof value === "number" ? value : null;
}

function score(value: number | null): string {
  return value === null ? "–" : value.toFixed(3);
}

function window(range: string[]): string {
  return `${range[0]} to ${range[range.length - 1]}`;
}

/**
 * "How the Fanwire Rating works" (FRONTEND-083, ADR 0058 item 4), after the
 * record's own sections: the inputs, the fitted weights, the windows the
 * constants were fitted and reported on, the fit's date and the report
 * window's lineup forecast against elo-mov-1. Every figure is
 * `GET /ratings/method`'s (0x08l "The record page"). Not published until the
 * constants are fitted; nothing at all on a 404 or a failed read.
 */
export function MethodSection() {
  const { data } = useRatingsMethod();
  if (data == null) return null;
  return <Method method={data} />;
}

function Method({ method }: { method: MethodOut }) {
  const id = useId();
  const { fit, scores } = method;
  const lineup = figure(scores, "lineup", "brier");
  const baseline = figure(scores, "elo_mov_1", "brier");
  const delta = figure(scores, "delta_brier");
  const low = figure(scores, "ci_low");
  const high = figure(scores, "ci_high");

  return (
    <section className={styles.section} aria-labelledby={id}>
      <h2 id={id}>How the Fanwire Rating works</h2>
      <ul>
        {method.inputs.map((input) => (
          <li key={input}>{input}</li>
        ))}
      </ul>
      {!method.fitted || fit === null ? (
        <p>The rating&apos;s weights are not published yet.</p>
      ) : (
        <>
          <div
            className={styles.scroll}
            role="region"
            aria-label="Fitted weights"
            tabIndex={0}
          >
            <table className={styles.table}>
              <caption className={styles.caption}>Fitted weights</caption>
              <thead>
                <tr>
                  <th scope="col">Stat</th>
                  <th scope="col">Weight</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(method.params.weights).map(([stat, weight]) => (
                  <tr key={stat}>
                    <th scope="row">{stat}</th>
                    <td>{String(weight)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p>
            Fitted on {window(fit.fit_window)}, checked on{" "}
            {window(fit.validation_window)} and reported on{" "}
            {window(fit.report_window)} (never used to choose a weight), on{" "}
            {fit.fitted_on} from the dataset downloaded {fit.dataset_downloaded}
            .
          </p>
          {lineup === null || baseline === null ? null : (
            <p>
              On the report seasons the lineup forecast scores a Brier of{" "}
              {score(lineup)} against {score(baseline)} for our team-only model
              (lower is better)
              {delta === null || low === null || high === null
                ? "."
                : `: a difference of ${score(delta)}, interval ${score(low)} to ${score(high)}.`}
            </p>
          )}
        </>
      )}
    </section>
  );
}
