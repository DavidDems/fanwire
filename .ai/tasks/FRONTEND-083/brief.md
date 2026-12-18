# FRONTEND-083: the Fanwire Rating on the site

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The rating is meant to be the site's centrepiece (ADR 0056). This is where
users see it. The human has not listed the features they want beyond the
rating itself; this unit is the minimum surface (a leaderboard, the profile
and the standings), and later features get their own units.

## Notes

- Use the `ui-dev` skill's rules (tall, whole-row clickable entries, no link
  underlines) and the human's layout answer. This unit may split in two
  (ratings page; player page and standings) if the sketch grows.
- If `features/players/**` overlaps EVENTS-028's merged changes, build on
  them; don't rework them.
