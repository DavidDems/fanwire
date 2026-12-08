import { Button } from "./Button";

/**
 * The one expand control (FRONTEND-070, UI review F2): "More stats" over the
 * standings, "Show all N games" under a team's games, and every later "more"
 * of the same kind. A ghost, small `Button` that names what it does in its
 * state's label and says which element it shows more of (`aria-controls`).
 *
 * It is controlled: `onToggle` is called on each press and the caller flips
 * its own state, so the state can outlive this control (the standings keep
 * theirs across All / East / West). A press moves neither focus nor scroll,
 * and nothing animates.
 */
export function ExpandToggle({
  expanded,
  onToggle,
  controls,
  collapsedLabel,
  expandedLabel,
}: {
  expanded: boolean;
  onToggle: () => void;
  /** The id of the element this shows more of. */
  controls: string;
  collapsedLabel: string;
  expandedLabel: string;
}) {
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      aria-expanded={expanded}
      aria-controls={controls}
      onClick={onToggle}
    >
      {expanded ? expandedLabel : collapsedLabel}
    </Button>
  );
}
