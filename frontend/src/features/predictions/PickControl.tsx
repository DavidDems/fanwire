import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, type KeyboardEvent } from "react";
import { Link, useLocation } from "react-router-dom";

import type { components } from "../../api/schema";
import { useAuth } from "../../auth/AuthContext";
import { Badge } from "../../components/ui/Badge";
import { Button } from "../../components/ui/Button";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { RATE_LIMITED_MESSAGE } from "../../lib/messages";
import {
  LOCKED_TEXT,
  POSTPONED_TEXT,
  lockText,
  settledText,
} from "../../lib/pickState";
import {
  PickRefused,
  invalidateAfterPick,
  removePick,
  savePick,
  type PickSide,
  type PredictionGame,
  type PredictionPick,
} from "./api";
import { communityText } from "./figures";
import forecastStyles from "./Forecast.module.css";
import styles from "./PickControl.module.css";

/**
 * The pick (FRONTEND-064, ADR 0040 items 13 and 14, ADR 0048): the control in
 * an upcoming card, the guest's way to sign in, and the lines a final or void
 * card carries. Every state comes from the API's `state` and `my_pick`, never
 * from the clock: the lock is the server's (ADR 0039 item 2), and a 409 is
 * its answer to a stale screen.
 */

type TeamRefOut = components["schemas"]["TeamRefOut"];
type CommunitySplit = components["schemas"]["CommunitySplitOut"];

/** Away then home, as the card reads away over home. */
const SIDES = ["away", "home"] as const satisfies readonly PickSide[];

/** Arrow keys and the step each moves (the ARIA APG radio group). */
const STEPS: Record<string, number> = {
  ArrowRight: 1,
  ArrowDown: 1,
  ArrowLeft: -1,
  ArrowUp: -1,
};

/** One write: a side to pick, or `null` to take the pick back. */
interface PickChoice {
  side: PickSide | null;
  isCurrentSession: () => boolean;
}

/** The UI's own copy for a refused write; the server's text is never shown. */
function refusalText(error: Error): string {
  const reason = error instanceof PickRefused ? error.reason : "failed";
  if (reason === "started") return "This game has started";
  if (reason === "rate_limited") return RATE_LIMITED_MESSAGE;
  return "Your pick could not be saved. Try again.";
}

interface PickProps {
  prediction: PredictionGame;
  home: TeamRefOut;
  away: TeamRefOut;
}

/**
 * The radio group for an active member, open or locked. The checked side is
 * the pending write's while one runs (optimistic, so `aria-checked` says what
 * the eye sees), else `my_pick`'s: a failure ends the pending state, so the
 * pick from before comes back with no snapshot. `onSettled` returns the
 * refetch, so the pending side holds until the new answer lands, and one
 * game's writes share a `scope`, so they run one after another and the last
 * choice is the one the server keeps.
 */
export function PickControl({ prediction, home, away }: PickProps) {
  const queryClient = useQueryClient();
  const { captureSession } = useAuth();
  const nbaGameId = prediction.nba_game_id;
  const radios = useRef<(HTMLButtonElement | null)[]>([]);
  const mutation = useMutation({
    mutationFn: async ({
      side,
      isCurrentSession,
    }: PickChoice): Promise<void> => {
      if (!isCurrentSession()) return;
      if (side === null) await removePick(nbaGameId);
      else await savePick(nbaGameId, side);
    },
    scope: { id: `pick-${nbaGameId}` },
    onSettled: (_data, _error, choice) => {
      if (choice.isCurrentSession()) return invalidateAfterPick(queryClient);
    },
  });
  const open = prediction.state === "open";
  const checked = mutation.isPending
    ? mutation.variables.side
    : (prediction.my_pick?.side ?? null);
  const tabStop = checked ?? SIDES[0];

  function choose(side: PickSide | null) {
    if (!open || side === checked) return;
    mutation.mutate({ side, isCurrentSession: captureSession() });
  }

  function onKeyDown(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const step = STEPS[event.key];
    if (step === undefined) return;
    event.preventDefault();
    const next = (index + step + SIDES.length) % SIDES.length;
    radios.current[next]?.focus();
    choose(SIDES[next]);
  }

  function remove() {
    choose(null);
    // The button is about to go: focus lands on the group, not on `body`.
    radios.current[0]?.focus();
  }

  return (
    <div className={styles.control}>
      <div
        role="radiogroup"
        aria-label="Pick the winner"
        className={styles.radios}
      >
        {SIDES.map((side, index) => {
          const team = side === "home" ? home : away;
          const points = prediction.points_if_correct[side];
          const text = `${team.abbreviation} +${points}`;
          return (
            <button
              key={side}
              ref={(element) => {
                radios.current[index] = element;
              }}
              type="button"
              role="radio"
              aria-checked={checked === side}
              aria-label={`${text}: pick ${team.name}, ${points} points if correct`}
              tabIndex={side === tabStop ? 0 : -1}
              disabled={!open}
              className={styles.radio}
              onClick={() => choose(side)}
              onKeyDown={(event) => onKeyDown(event, index)}
            >
              {text}
            </button>
          );
        })}
      </div>
      <div className={styles.meta}>
        {open ? (
          <>
            <span>{lockText(prediction.lock_at)}</span>
            {checked === null ? null : (
              <Button variant="ghost" size="sm" onClick={remove}>
                Remove pick
              </Button>
            )}
          </>
        ) : (
          <Badge variant="neutral">{LOCKED_TEXT}</Badge>
        )}
      </div>
      {mutation.isError ? (
        <InlineAlert>{refusalText(mutation.error)}</InlineAlert>
      ) : null}
    </div>
  );
}

/** A guest's way in: sign in, then back to this page (`routes/guards.tsx`'s `from`). */
export function SignInToPick() {
  const location = useLocation();
  return (
    <Link to="/sign-in" state={{ from: location }} className={styles.signIn}>
      Sign in to pick
      <LinkChevron />
    </Link>
  );
}

/**
 * A final card's pick, text only (it sits inside the card's one link): "You
 * picked NYK" and its badge. A pick still open after the result is in has
 * not been settled yet (ADR 0049 item 4): "Locked".
 */
export function PickOutcome({
  pick,
  home,
  away,
}: {
  pick: PredictionPick;
  home: TeamRefOut;
  away: TeamRefOut;
}) {
  if (pick.status === "void") return null;
  const text =
    pick.status === "open"
      ? LOCKED_TEXT
      : settledText(pick.status, pick.points_if_correct);
  const badge =
    pick.status === "won" ? (
      <Badge variant="outline">{text}</Badge>
    ) : (
      <Badge variant="neutral">{text}</Badge>
    );
  return (
    <span className={styles.outcome}>
      <span>
        You picked {(pick.side === "home" ? home : away).abbreviation}
      </span>{" "}
      {badge}
    </span>
  );
}

/** A void game the viewer picked: the pick will not count. */
export function PostponedPick() {
  return (
    <span className={styles.outcome}>
      <Badge variant="neutral">{POSTPONED_TEXT}</Badge>
    </span>
  );
}

/**
 * What fans picked, once the game is locked or settled (ADR 0040 item 4, ADR
 * 0048 item 2): `communityText`'s words, "64 % of 52 fans picked BOS" or "2
 * fans picked BOS" under 10 picks. Nothing with no community or no picks.
 * Plain text, never colour.
 */
export function CommunityLine({
  community,
  home,
  away,
}: {
  community: CommunitySplit | null;
  home: TeamRefOut;
  away: TeamRefOut;
}) {
  const text = communityText(community, home, away);
  if (text === null) return null;
  return <span className={forecastStyles.cardLine}>{text}</span>;
}
