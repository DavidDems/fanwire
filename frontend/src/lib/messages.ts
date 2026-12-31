/**
 * What every posting path shows when the API answers 429: the composer, the
 * reply box and a card's Repost. It is one line in three places, so it lives
 * here, where compose and feed can both import it without importing each
 * other (FRONTEND-054). It names no duration, no number and nothing the
 * server said: either of two windows can trip it, and no `Retry-After` comes.
 */
export const RATE_LIMITED_MESSAGE =
  "You’re going a bit fast. Wait a moment and try again.";

/**
 * What stands where a post its author deleted would be (the human's wording,
 * ADR 0063): the thread's card, a repost's or a reply's box, and what a control
 * says when it reaches the server after the post is gone.
 */
export const POST_REMOVED_MESSAGE = "This post has been removed by the author";
