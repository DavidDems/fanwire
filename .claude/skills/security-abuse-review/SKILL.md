---
name: security-abuse-review
description: Review Fanwire trust boundaries when a change or audit involves user-controlled data, authorization, privileged tools, uploads or costly side effects.
---

# Security and abuse review

1. Pin the revision and follow the operation from its public or event entry through persistence and side effects. Record actor, object, server-owned fields, credential and downstream actions. Check authorization at the server boundary for both the object and its parent. For a rejected write, require evidence from stored state and emitted events as well as the response. Exercise the owner and a different synthetic account.
2. Trace effective authority through IAM **and** the principal selected by the database credential. Separate runtime, migration and deploy callers in the evidence. For an access change, pair a synth assertion about reachable secrets with a disposable Postgres test of allowed application operations and denied privileged operations.
3. Follow user text into rendering, URLs, SQL, process arguments and agent tools where those consumers exist. Check encoding or binding at the actual sink. When an agent reads issues, logs or repository content, inventory the tools and credentials available in that session and identify what independently authorizes a write. Consult the [worker threat model](../../../.ai/docs/threat-model.md) before extending a conclusion to the interactive Director.
4. For metered or memory-intensive operations, locate the first allocation or paid call. Identify limits on encoded bytes, decoded size, rows, recipients and attempts as applicable. Determine whether concurrent requests and duplicate deliveries preserve each hard bound. Use ordinary boundary fixtures, isolated services and existing synthetic accounts. Record deliberate soft limits and their maximum supported exposure or the measurement still needed.
5. Return one finding per affected operation with a source location, consequence, existing controls and an observable acceptance check. Label source observations, isolated test results and production observations separately. Route sensitive details through the [security reporting policy](../../../.github/SECURITY.md). Use the [application security standard](../../../wiki/CodeContext/Standards/security.md) for existing controls.
