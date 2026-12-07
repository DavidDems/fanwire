# TRACK50-012

## Private gate and target

ADR 0051 retains Low priority and the December 17, 2026 remediation target. The detailed contract, reproduction and review stay in private advisory GHSA-3hc5-96j9-3jpg, following `.github/SECURITY.md`. Keep tests and implementation private through fix deployment and verification. Publication is owner-only; a CVE request is not permission to publish.

## Delivery

Use an authorized private fix/review channel. If none is available, record a dated blocker and leave public implementation unstarted. Do not copy the private contract, reproduction, regression or code into public PRs or CI logs. Within the authorized private channel use separate red-test, implementation and module commits, synthetic actors, role guards and private CI evidence. No production action, secret value or dependency change. Coordinate frontend paths with the open UI review. This public specification neither authorizes disclosure nor marks the finding resolved.

## Handoff

The refreshed audit base is `8b16f92`. The Director amendment must merge reviewed and green into `outstanding-track-50-followup` before affected hand work starts. ADR 0051 supersedes obsolete owner-decision gates and track 40/41 exclusions, without widening role permissions. Main merges and all production actions remain owner-only. Local verification is focused tests plus lint/types; CI supplies full/combined suites.
