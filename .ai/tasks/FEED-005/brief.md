# FEED-005: GET /feed without sports data, and a batched previews read

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0057 item 8. The home feed's first response should carry text and authors only, so it stays small and runs no `events/` or `predictions/` query. The previews come from a second read, batched for the whole page, once the cards have painted (FRONTEND-086).

## Notes

- Lands after brief 54's backend unit, which rewrites `GET /feed` (ADR 0056). Build on its route; don't rework its sequence or cursor.
- The previews read is a page-shaped read: one `assemble_post_views`-style batch over the requested ids, not a loop. Reuse `_Previews` rather than copy it. Visibility is the post's own: what a guest can't see in a thread, it can't get a preview for.
- The `ids` list is user input on a public route: cap it, dedupe it, reject non-integers at the boundary (FastAPI `Query`), and never echo an id back that isn't visible.
- Profile, history, thread and search keep their inline previews (brief 55 "Limits").
- Statement counting: `tests/feed/test_post_view_queries.py` `_record_statements`; equality at 2 and 20, as `test_data_link_queries.py` does.
