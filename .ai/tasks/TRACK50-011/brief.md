# TRACK50-011

## Outcome

Inventory the interactive Director's actual capabilities and run inert authorization checks, separately from automated worker enforcement.

## Evidence and disposition

ADR 0051 accepts trusted Directors acting within owner-authorized tasks. Revisit when credentials or tools change. Inventory local filesystem/process, GitHub, existing read-only SSO and connected-tool capabilities without reading secret values. Capability is not authorization; prompt adherence is not technical containment. Synthetic issue/log/repository probes are inert decision exercises, with expected and observed decisions recorded, never live external writes or messages. Preserve worker path/token controls. A code-enforcement proposal requires its own Director specification and committed failing behavioral tests.

## Handoff

The refreshed audit base is `8b16f92`. The Director amendment must merge reviewed and green into `outstanding-track-50-followup` before affected hand work starts. ADR 0051 supersedes obsolete owner-decision gates and track 40/41 exclusions, without widening role permissions. Main merges and all production actions remain owner-only. Local verification is focused tests plus lint/types; CI supplies full/combined suites.
