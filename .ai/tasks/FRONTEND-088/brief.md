# FRONTEND-088: skeleton pages for the rest of the route inventory

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0057 item 4: every navigation page shows a skeleton of its real shape while it loads, not only the three FRONTEND-087 builds.

## Route inventory (routes.tsx, 2026-12-18)

Each lazy page, to check for a status-line-only loading state: notifications, history, settings, profile, games/:gameId, players/:playerId, players/:playerId/stats, predictions/model, search. Forms (sign-in, sign-up, confirm, forgot-password, create-profile) are out of scope. The thread, game and player modals follow their pages.

## Notes

- Reuse FRONTEND-087's pattern and its parity test helper; don't invent a second one.
- The profile already has `ProfileLoading`; keep it unless it no longer matches the page.
- One PR per two or three pages.
