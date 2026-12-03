import type { PostView } from "../api";
import { GamePreview } from "./GamePreview";
import { PickPreview } from "./PickPreview";
import { PlayerCareerPreview } from "./PlayerCareerPreview";
import { PlayerGamePreview } from "./PlayerGamePreview";
import styles from "./Previews.module.css";

/**
 * A post's data link, as its card shows it (`FRONTEND-014`): one of the four
 * previews, picked by the preview's `type` (a pick's since `FRONTEND-068`). A
 * link whose target has no preview (`data_link` set, `data_link_preview` null)
 * is a neutral "Stats unavailable", or "Pick unavailable" for a pick, never an
 * empty box; a post with no link shows nothing.
 */
export function LinkPreview({ post }: { post: PostView }) {
  const preview = post.data_link_preview ?? null;
  if (preview === null) {
    const link = post.data_link ?? null;
    return link === null ? null : (
      <p className={styles.unavailable}>
        {link.type === "pick" ? "Pick unavailable" : "Stats unavailable"}
      </p>
    );
  }
  switch (preview.type) {
    case "game_final":
      return <GamePreview preview={preview} />;
    case "player_game":
      return <PlayerGamePreview preview={preview} />;
    case "player_career":
      return <PlayerCareerPreview preview={preview} />;
    case "pick":
      return <PickPreview preview={preview} />;
  }
}
