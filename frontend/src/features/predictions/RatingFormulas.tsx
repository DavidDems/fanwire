import type { ReactNode } from "react";

import { useRatingsMethod, type MethodOut } from "../../api/ratings";
import { Bar, Formula, Frac, Over, V } from "./MathMl";
import styles from "./ModelRecordPage.module.css";

/*
 * The two rating formulas in full (ADR 0059), as the backend computes them:
 * `app/ratings/computation.py` for the Fanwire Rating, and
 * `app/predictions/forecasting/elo.py` for the strength the predictions read.
 * A change to either formula changes this file.
 */

/** The one model the predictive-strength formulas describe; it never changes. */
const ELO_MODEL = "elo-mov-1";

/** `t_i / Σ t_j`: a player's share of his team's minutes. */
function MinutesShare() {
  return (
    <Frac
      over={<V sub={<mi>i</mi>}>t</V>}
      under={
        <>
          <Over
            under={
              <>
                <mi>j</mi>
                <mo>∈</mo>
                <mi>T</mi>
              </>
            }
          />
          <V sub={<mi>j</mi>}>t</V>
        </>
      }
    />
  );
}

export function TeamFormulas({ modelKey }: { modelKey: string | null }) {
  return (
    <>
      <Formula title="Team rating">
        <V sub={<mi>T</mi>}>R</V>
        <mo>=</mo>
        <Over
          under={
            <>
              <mi>i</mi>
              <mo>∈</mo>
              <mi>T</mi>
            </>
          }
        />
        <MinutesShare />
        <V sub={<mi>i</mi>}>r</V>
      </Formula>
      <Key
        entries={[
          ["r", "a player’s current rating"],
          ["t", "seconds played in the team’s last game"],
        ]}
      />
      {modelKey === ELO_MODEL ? <EloFormulas /> : null}
    </>
  );
}

function EloFormulas() {
  const home = <mi>h</mi>;
  const away = <mi>a</mi>;
  return (
    <>
      <Formula title="Win probability">
        <mi>P</mi>
        <mo>=</mo>
        <Frac
          over={<mn>1</mn>}
          under={
            <>
              <mn>1</mn>
              <mo>+</mo>
              <msup>
                <mn>10</mn>
                <mrow>
                  <mo>−</mo>
                  <mo>(</mo>
                  <V sub={home}>E</V>
                  <mo>+</mo>
                  <mi>H</mi>
                  <mo>−</mo>
                  <V sub={away}>E</V>
                  <mo>)</mo>
                  <mo>/</mo>
                  <mn>400</mn>
                </mrow>
              </msup>
            </>
          }
        />
      </Formula>
      <Formula title="Predictive strength, after each game">
        <V sub={home}>E</V>
        <mo>←</mo>
        <V sub={home}>E</V>
        <mo>+</mo>
        <mi>K</mi>
        <mo>·</mo>
        <Frac
          over={
            <msup>
              <mrow>
                <mo>(</mo>
                <mo>|</mo>
                <mi>m</mi>
                <mo>|</mo>
                <mo>+</mo>
                <mn>3</mn>
                <mo>)</mo>
              </mrow>
              <mn>0.8</mn>
            </msup>
          }
          under={
            <>
              <mn>7.5</mn>
              <mo>+</mo>
              <mn>0.006</mn>
              <V sub={<mi>w</mi>}>Δ</V>
            </>
          }
        />
        <mo>·</mo>
        <mrow>
          <mo>(</mo>
          <mi>S</mi>
          <mo>−</mo>
          <mi>P</mi>
          <mo>)</mo>
        </mrow>
      </Formula>
      <Formula title="Predictive strength, between seasons">
        <mi>E</mi>
        <mo>←</mo>
        <mn>0.75</mn>
        <mi>E</mi>
        <mo>+</mo>
        <mn>0.25</mn>
        <mo>·</mo>
        <mn>1505</mn>
      </Formula>
      <Key
        entries={[
          ["E", "predictive strength of the home (h) or away (a) team"],
          ["H = 100", "home advantage, 0 on a neutral floor"],
          ["K = 20", "learning rate"],
          ["m", "final margin"],
          ["Δw", "winner’s strength minus loser’s, home advantage included"],
          ["S", "1 for a home win, 0 for a loss"],
        ]}
      />
    </>
  );
}

export function PlayerFormulas() {
  const { data } = useRatingsMethod();
  const params = data?.fitted ? data.params : null;
  const i = <mi>i</mi>;
  const ik = (
    <>
      <mi>i</mi>
      <mi>k</mi>
    </>
  );
  const teamMean = (
    <Bar>
      <V sub={<mi>T</mi>}>B</V>
    </Bar>
  );
  return (
    <>
      <h3>Performance score</h3>
      <Formula title="Box score value">
        <V sub={i}>B</V>
        <mo>=</mo>
        <Over under={<mi>k</mi>} />
        <V sub={<mi>k</mi>}>w</V>
        <mo>(</mo>
        <Frac
          over={
            <>
              <mn>100</mn>
              <V sub={ik}>n</V>
            </>
          }
          under={
            <>
              <V sub={i}>c</V>
              <mi>Π</mi>
            </>
          }
        />
        <mo>−</mo>
        <V sub={<mi>k</mi>}>λ</V>
        <mo>)</mo>
      </Formula>
      <Formula title="Game performance score">
        <V sub={i}>G</V>
        <mo>=</mo>
        {teamMean}
        <mo>+</mo>
        <mi>δ</mi>
        <mrow>
          <mo>(</mo>
          <V sub={i}>B</V>
          <mo>−</mo>
          {teamMean}
          <mo>)</mo>
        </mrow>
        <mo>+</mo>
        <mi>α</mi>
        <mo>(</mo>
        <Frac
          over={
            <>
              <mn>100</mn>
              <V sub={<mi>T</mi>}>m</V>
            </>
          }
          under={<mi>Π</mi>}
        />
        <mo>−</mo>
        {teamMean}
        <mo>)</mo>
      </Formula>
      <Key
        entries={[
          ["n", "the player’s count of box score stat k"],
          ["λ", "league rate of stat k so far this season"],
          ["c", "share of the game on court"],
          ["Π", "possessions: FGA − OREB + TOV + 0.44 FTA, both teams’ mean"],
          ["B̄", "the team’s minutes-weighted mean of B"],
          ["m", "the team’s final margin"],
          ...constant(params?.deviation_scale, "δ", "individual spread"),
          ...constant(params?.anchor, "α", "pull toward the final score"),
        ]}
      />
      {params === null ? null : (
        <p className={styles.weights}>
          Weights w:{" "}
          {Object.entries(params.weights)
            .map(([stat, weight]) => `${statLabel(stat)} ${figure(weight)}`)
            .join(" · ")}
        </p>
      )}

      <h3>Current rating</h3>
      <Formula title="Current rating, after each game">
        <V sub={i}>r</V>
        <mo>←</mo>
        <V sub={i}>r</V>
        <mo>+</mo>
        <mi>K</mi>
        <mo>(</mo>
        <mn>1</mn>
        <mo>+</mo>
        <Frac
          over={
            <>
              <mi>b</mi>
              <mi>h</mi>
            </>
          }
          under={
            <>
              <mi>h</mi>
              <mo>+</mo>
              <V sub={i}>τ</V>
            </>
          }
        />
        <mo>)</mo>
        <MinutesShare />
        <mo>[</mo>
        <mn>28.6</mn>
        <Frac
          over={
            <>
              <V sub={i}>G</V>
              <mi>Π</mi>
            </>
          }
          under={<mn>100</mn>}
        />
        <mo>−</mo>
        <mrow>
          <mo>(</mo>
          <V sub={i}>r</V>
          <mo>−</mo>
          <V sub={<mtext>opp</mtext>}>R</V>
          <mo>±</mo>
          <mi>H</mi>
          <mo>)</mo>
        </mrow>
        <mo>]</mo>
      </Formula>
      <Formula title="Current rating, between seasons">
        <V sub={i}>r</V>
        <mo>←</mo>
        <mn>1500</mn>
        <mo>+</mo>
        {params?.spread_rescale === false ? null : (
          <Frac over={<V sub={<mn>0</mn>}>σ</V>} under={<mi>σ</mi>} />
        )}
        <mo>[</mo>
        <mi>φ</mi>
        <mrow>
          <mo>(</mo>
          <V sub={i}>r</V>
          <mo>−</mo>
          <mn>1500</mn>
          <mo>)</mo>
        </mrow>
        <mo>−</mo>
        <mi>μ</mi>
        <mo>]</mo>
      </Formula>
      <Key
        entries={[
          ["t", "seconds played in the game"],
          ["τ", "career seconds before the game"],
          ["R opp", "the opponent’s minutes-weighted mean rating"],
          [
            "μ, σ",
            "the league’s mean offset and spread; σ₀ is the first season’s",
          ],
          ...constant(params?.k, "K", "learning rate"),
          ...constant(params?.home_edge, "H", "home edge, + at home, − away"),
          ...constant(
            params?.uncertainty_b,
            "b",
            "extra weight on new players",
          ),
          ...constant(params?.uncertainty_h, "h", "seconds until that halves"),
          ...constant(params?.carryover, "φ", "share kept between seasons"),
          ...constant(params?.r0, "r₀", "a new player’s first rating"),
        ]}
      />

      <h3>All-time rating</h3>
      <Formula title="All-time rating">
        <V sub={i} sup={<mo>∗</mo>}>
          r
        </V>
        <mo>=</mo>
        <Over
          operator="max"
          under={
            <>
              <mi>g</mi>
              <mo>:</mo>
              <mi>s</mi>
              <mo>(</mo>
              <mi>g</mi>
              <mo>)</mo>
              <mo>≥</mo>
              <mtext>1981-82</mtext>
            </>
          }
        />
        <V
          sub={
            <>
              <mi>i</mi>
              <mo>,</mo>
              <mi>g</mi>
            </>
          }
        >
          r
        </V>
      </Formula>
      <Key
        entries={[
          ["r", "the player’s current rating after game g"],
          ["s(g)", "the season of game g"],
        ]}
      />
    </>
  );
}

type Params = MethodOut["params"];
type Entry = [symbol: string, meaning: string];

/** A fitted constant's entry, or none while the method is not published. */
function constant(
  value: Params["k"] | undefined,
  symbol: string,
  meaning: string,
): Entry[] {
  return value === undefined ? [] : [[`${symbol} = ${figure(value)}`, meaning]];
}

/** Up to four places, without the float's tail, with a true minus sign. */
function figure(value: number): string {
  return value
    .toLocaleString("en-US", { maximumFractionDigits: 4 })
    .replace("-", "−");
}

/** The box score's own names for the API's stat keys. */
const STAT_LABELS: Record<string, string> = { tpm: "3PM", tpa: "3PA" };

function statLabel(stat: string): string {
  return STAT_LABELS[stat] ?? stat.toUpperCase();
}

/** What each symbol of the formula above stands for. */
function Key({ entries }: { entries: Entry[] }): ReactNode {
  return (
    <dl className={styles.key}>
      {entries.map(([symbol, meaning]) => (
        <div key={symbol}>
          <dt>{symbol}</dt>
          <dd>{meaning}</dd>
        </div>
      ))}
    </dl>
  );
}
