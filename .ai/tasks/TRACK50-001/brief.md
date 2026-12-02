# TRACK50-001

## Why this task exists

Track 50 found count-then-write limits on expensive actions. `POSTS-010` explicitly documents report and upload limits as non-atomic. The audit needs evidence about concurrent outcomes before anyone calls these limits hard or accepts their exposure. Prediction picks (`PUT /predictions/picks/{nba_game_id}`) and post creation are included because they also perform bounded writes. The prediction test lowers only its test-local hourly threshold to 5 so the 20-request burst exercises the configured boundary; shipped defaults stay unchanged. This is characterization of existing behavior, so its tests should pass against current code. If a required behavior gap appears, a separate implementation spec restores the red-test-first gate.

## What done looks like

Run the four same-user workloads against disposable PostgreSQL with a barrier, capture each HTTP result and count stored side effects, then label each configured limit hard or approximate from the observed result. Record the result in the named module references. If a hard bound is a product requirement and the observed limit can be exceeded, ask the Director for a separate owner-reviewed code spec.

## Known constraints

Do not call AWS, Cognito, S3, deployed APIs or paid services. Do not change limits or accept risk. Review the existing limiter and lifecycle-fence code before writing tests; preserve a test-first commit if implementation is separately authorized.
