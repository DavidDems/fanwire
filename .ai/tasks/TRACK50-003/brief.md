# TRACK50-003

## Outcome

Isolate failed notification transactions within an SQS batch.

## Evidence and disposition

Low-risk candidate. Reproduce the source observation before editing the owning per-record boundary. Preserve original failure reporting; do not add retries or redesign delivery.

## Handoff

The source inventory is pinned to `635d5b0`. Merge the Director spec PR into `outstanding-track-50` first; do not start blocked ownership or owner-decision units. Run the documented hand loop for eligible units. Local verification is touched files plus lint/types; CI supplies full-suite evidence.
