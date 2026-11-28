# POSTS-011: shared picks (the pick data_link)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 40 deliverable 5 (`wiki/GeneralContext/Prompts/40-predictions-2-batch-integrations.md`).
ADR 0037 says a shared pick is a post with a new attachment type. ADR 0046
item 7 fixes the storage: the ADR 0030 way, a real nullable FK inside the two
data-link CHECKs, never a generic type-and-id pair. The unit has a posts half
and a small predictions half (`validate_pick_link`, `pick_previews`), so that
`posts/` and `feed/` reach `predictions/` through its service only.
FRONTEND-068 builds the share button and the preview card on top.

## Design (settled here)

- **Follow the existing link types exactly.** `app/posts/data_link.py` is the
  one mapping (`columns`, `from_columns`, `validate_target`, lines 59-116).
  `app/posts/schemas.py:31-80` has one class per union member. `Post.data_link`
  is at `backend/app/posts/models.py:178-187`. The facade checks post-level rules, then the target
  (`facade.py:159-167`). The feed batches previews in `_Previews`
  (`app/feed/views.py:239-277`). Add `pick` in each place, the same way.
- **`validate_target` needs the author.** Pick ownership is the first
  validator that depends on who posts. Add an `author_id` parameter. The three
  events/ validators ignore it, and the facade passes `request.author_id`.
- **Refusal codes.** `link_target_not_found` (reused, so the frontend's
  existing message covers it), and the new `pick_not_yours` and `pick_void`.
  The errors live in `app.predictions.service`, beside the function, and
  `data_link.py` maps them the way it maps `app.events.errors` (`_TARGET_REFUSAL_CODES`).
- **Which picks.** The author's own, not void (`39-predictions-data.md`
  "Events"): open, won or lost. Sharing an open pick shows its side before
  tip-off. That is the owner's choice, and ADR 0040 item 4 hides open picks
  only from *others'* reads. The preview is computed live, so a shared open
  pick later shows won/lost/void.
- **`ON DELETE SET NULL`.** PREDICTIONS-003's `DELETE /predictions/picks/{nba_game_id}`
  removes an open pick before tip-off. With a plain FK, withdrawing a shared
  pick would fail on the post's reference (500). With SET NULL, the post stays
  and its link goes, and the card shows "Stats unavailable" as a missing
  preview already does (`frontend/src/features/feed/previews/LinkPreview.tsx:15-18`).
  Check how PREDICTIONS-003 landed the withdrawal (`0x09`). If it never
  hard-deletes a pick, keep SET NULL anyway: account deletion deletes picks too.
- **Account deletion order** (ADR 0046 items 4 and 7): `_cleanup`
  (`backend/app/account_deletion.py:73-78`) already calls
  `remove_account_predictions` after `remove_account_posts` (PREDICTIONS-002).
  The gap is in `remove_account_posts`
  (`backend/app/posts/service.py:686-699`). Posts other users depend on are
  kept as tombstones with every `linked_*` nulled, and `linked_pick_id` must
  join that list. SET NULL would cover it, but the explicit null keeps the
  tombstone rule in one place.
- **The preview.** `PickPreview` (frozen dataclass) has `pick_id`,
  `user_id`, `nba_game_id`, `season`, `game_date`, `picked_side`,
  `picked_team_id`, `home_team`, `away_team` (`TeamRef | None`),
  `points_if_correct` and `status`. That is enough for "game, picked team,
  value, state" (brief 43 deliverable 3). `picked_team_id` is kept as an id
  because a "final with other teams" void can name teams that don't include
  it. Teams come from **one** `app.events.service.game_outcomes` call
  (EVENTS-023). If its landed result has no `TeamRef` for a scheduled or final
  game, stop and ask the Director; don't add an events/ function in this unit.
- **Preferred-team relevance** ignores pick links (as it ignores career links,
  `0x03b`). No change to `query_feed_posts`.

## Tests

- `backend/tests/posts/test_data_link.py` (extend): the pick member's 201 and
  422s, the reply and plain-repost rules first, coexistence with an image, the
  direct-insert CHECKs, the import scan.
- `backend/tests/predictions/test_pick_link.py` (new): `validate_pick_link`'s three errors and its passes; `pick_previews`' fields, missing ids, live status and statement count.
- `backend/tests/feed/test_data_link_views.py` and `test_data_link_queries.py` (extend): the view and the 2-vs-20 count with pick links. Helpers in `tests/feed/data_link_support.py`.
- `backend/tests/test_migrations_post_pick_link.py` (new): copy the shape of `backend/tests/test_migrations_post_data_link.py`, but look the parent up from `ScriptDirectory`.
- The deletion cases: beside the existing account-deletion tests (`backend/tests/users/test_account_deletion_contract.py`, `backend/tests/test_account_deletion_handler.py`).

## Traps

- **The frontend typecheck breaks on regeneration.** `DataLink` is derived from
  the generated `CreatePostRequest.data_link`
  (`frontend/src/features/compose/dataLink.ts:19-21`). With a fourth member,
  `copyDataLink` (`dataLink.ts:34-43`) and `describeBareLink`
  (`frontend/src/features/compose/attachmentReads.ts:177-186`) no longer return
  on every path (TS2366 under `strict`), and `checkAddressLink`'s switch
  (`attachmentReads.ts:213-…`) may too. Add the smallest `pick` case to each
  and nothing else. `dataLinkIn` (`ComposePage.tsx`) already returns `null` for
  an unknown `link` value, so no address can carry a pick. `LinkPreview`'s
  switch falls through to nothing for `pick` until FRONTEND-068.
- **Circular imports.** `app.posts.models` → `app.predictions.models` (FK
  registration) and `app.posts.data_link` → `app.predictions.service`. If
  `app.predictions` ever imports `app.posts`, this cycles. The import-scan
  criterion pins the direction. `ForeignKey("picks.id")` by string needs
  `picks` on `Base.metadata`, hence the `models.py` import (the `app.events.models`
  precedent, `backend/app/posts/models.py:48`).
- **Revision ids.** The new revision is `a9c2f5e8b1d4`, fixed so the test
  finds it. Its `down_revision` is main's single head at the start: tracks 38
  and 39 and NOTIFICATIONS-003 add revisions in parallel.
- **The CHECK names stay the same.** Drop and recreate with the same names, so
  `test_migrations_post_data_link.py`'s name checks still hold. That test
  pins the old revision's text at its own revision, not at head. Check it
  still passes.
- **`openapi-drift`**: commit both `backend/openapi.json` and `frontend/src/api/schema.d.ts`.
- **search/** reuses `assemble_post_views`, so search results get the preview
  for free. Run the search tests.
- Roles: tests are `test_agent` (including `frontend/src/**/*.test.ts(x)` if a
  frontend fixture needs the new member). Code, the migration, `openapi.json`,
  `schema.d.ts` and the frontend cases are `code_agent`. Docs are `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/Architecture/business-rules.md`: a post may carry one of four attachments, the fourth being the author's own pick.
