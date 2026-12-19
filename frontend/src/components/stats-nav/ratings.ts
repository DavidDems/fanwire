/**
 * The one rule for when a season's team ratings count as present on the stats
 * pages (FRONTEND-082): the Map is defined (the read answered) and holds at
 * least one team. An empty list (older seasons have no ratings) is treated
 * like a pending or failed read, so the rating column and row stay hidden.
 */
export function hasRatings(
  ratings: Map<number, number> | undefined,
): ratings is Map<number, number> {
  return ratings !== undefined && ratings.size > 0;
}
