import type { ReactNode } from "react";

import { InfoHeading } from "./ui/InfoHeading";

/**
 * The "Fanwire Rating" heading (an `h2`) and its "i" to the model page (ADR
 * 0059), the same on the leaderboards and on a player's page.
 */
export function RatingHeading({
  id,
  end,
}: {
  /** The heading's id, for a section it labels. */
  id?: string;
  /** Something at the row's end. */
  end?: ReactNode;
}) {
  return (
    <InfoHeading
      heading={<h2 id={id}>Fanwire Rating</h2>}
      to="/predictions/model"
      label="How the Fanwire Rating works"
      tip="Every player rated from how his team does while he is on the floor. Click on 'i' to read more about the Fanwire Rating."
      end={end}
    />
  );
}
