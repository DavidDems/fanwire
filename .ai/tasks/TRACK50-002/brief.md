# TRACK50-002

## Why this task exists

The audit found route tests across posts and media, but no single actor/object/field matrix showing the response, stored state and event result after denial. This unit consolidates evidence for sensitive post, report and media operations and adds only missing coverage.

## What done looks like

Use synthetic users and disposable PostgreSQL/Moto to exercise owner, unrelated user and anonymous calls through the API. Verify persisted rows/fields, emitted events, presign calls and media disclosure after both allowed and denied operations. Check current routes for a moderator/admin principal; record why that cell is or is not applicable. Add the matching module facts after test/code commits.

## Known constraints

Do not use deployed identities, production data, AWS, Cognito or paid services. Keep `.ai/`, `.github/`, `wiki/GeneralContext/`, standards and frontend UI paths outside this worker scope. Follow the repository's red-test-first commits and use the security-abuse-review skill.
