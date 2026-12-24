import { Navigate, useLocation } from "react-router-dom";

/** `/ratings` → the Players tab, with the leaderboard's query kept (ADR 0059). */
export function RatingsRedirect() {
  const { search } = useLocation();
  return <Navigate to={{ pathname: "/stats/players", search }} replace />;
}
