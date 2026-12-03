# TRACK50-004

## Outcome

Characterize PredictionsBatch recovery after event bus construction or model hook failure.

## Evidence and disposition

Test-only. Preserve the existing commit-before-publish contract; owner disposition for lost publication belongs to TRACK50-008.

## Handoff

The source inventory is pinned to `635d5b0`. Merge the Director spec PR into `outstanding-track-50` first; do not start blocked ownership or owner-decision units. Run the documented hand loop for eligible units. Local verification is touched files plus lint/types; CI supplies full-suite evidence.
