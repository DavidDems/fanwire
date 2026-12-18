---
type: decision
---

# 0055 - A like notifies the post's author, for the first 10 likes

Decision: 2026-12-16 (the human's brief 52 decision 2); details settled 2026-12-18. **Reverses** the business rule that a like never notifies (`business-rules.md` "Notifications"; [0x05-notifications](../../CodeContext/Modules/0x05-notifications.md)). Every other item of the notification rules stands.

## Context

The notifications dropdown links each notification to the thing it is about. A like had nothing to show. The human chose to notify likes, capped so a popular post does not flood its author.

## Choice

1. **A like notifies the post's author for the post's first 10 likes only.** A new `like` notification type: recipient the author, actor the liker, `reference_id` the liked post's id. In-app only, like `picks_settled`; no email.
2. **A new `PostLiked` event** (`{post_id, liker_user_id}`) on `PostEventBus`, published by `posts.service.like_post` after the commit, and routed by the `NotificationRule` (`infra/lib/messaging-stack.ts`) to the notifications queue. Without that rule entry a like never reaches production's consumer.
3. **The producer sends only the first 10.** A like publishes when its rank, by `(created_at, user_id)` among the post's current likes, is 10 or less, so a popular post puts nothing on the bus after its tenth like.
4. **The consumer decides.** It creates no row for: a self-like; a missing or deleted post; a gone author or liker; a (post, liker) pair that already has a `like` row (unlike then like again, or a redelivered event); or a post that already has 10 `like` rows. Cleared rows count in both checks, so neither clearing nor re-liking frees anything. An early liker who unlikes keeps their notice, and frees a rank in the producer only.
5. **Idempotency is the pair check, made exact by a row lock.** The consumer locks the post row `FOR NO KEY UPDATE` until its commit, so concurrent consumers (SQS is at-least-once) cannot both pass the checks. That lock does not block a like or a reply (they take `FOR KEY SHARE`). No unique index: one on `(actor, reference_id)` would also bind follow and repost rows; one limited to the type must name the `LIKE` label, which the migration that adds it cannot use ([0054](0054-picks-notifications-per-game-day.md)); a column repeating `reference_id` only to carry an index is not worth it.

## Consequences

- A self-like takes one of the post's first 10 likes but notifies nobody, so an author's own like can leave 9 notices for other people.
- A like that is published but whose consumer fails reaches the DLQ like any other event; a failed publish after the commit shows the liker an error on a like that was stored (as for `UserFollowed`).
- The producer's `LIKE_EVENT_LIMIT` and the consumer's `LIKE_NOTIFICATION_LIMIT` are both 10 and must stay equal.
- The frontend `like` row and its `/posts/<reference_id>` link are a later change (brief 52 deliverable 4).

See [0x05-notifications](../../CodeContext/Modules/0x05-notifications.md) and [0x03c-posts-likes-mentions](../../CodeContext/Modules/0x03c-posts-likes-mentions.md).
