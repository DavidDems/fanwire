# USERS-012: a stored email-verified flag, synced from the ID token

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 39 deliverable 2b. The human decided that global leaderboards list only
accounts with a verified email (ADR 0040 item 2): it gates a public listing,
not use, so ADR 0031 (sign-up without verification) stands. A board ranks
thousands of users, so it cannot ask Cognito per row. ADR 0046 item 6 chose
how: the API already verifies only Cognito **ID** tokens
(`app/users/auth.py:91`, `token_use == "id"`), and those carry
`email_verified`; store it, and write it only when the claim differs. That
covers sign-in and a later verification, once the SPA refreshes its token.

`inactive_user_ids` is here too because predictions needs it and this is the
track's one users unit: the community split ("64 % of fans picked BOS")
leaves deactivated accounts' picks out (`39-predictions-design.md` "Who
appears"), and predictions cannot join `users`.

## Design

### The claim

`app/users/auth.py:101` builds the identity today:
`VerifiedIdentity(sub=claims["sub"], email=claims.get("email"), auth_time=auth_time)`.
Add `email_verified=claims.get("email_verified") is True`. Cognito puts a
JSON boolean in its ID tokens; anything else, including the string
`"true"` some federated IdPs send, fails closed to false. The field has a
default, so `FakeTokenVerifier` callers and `VerifiedIdentity(...)` literals
in tests keep working.

### Where the write happens

```python
def sync_email_verified(session: Session, user: User, email_verified: bool) -> None:
    if user.email_verified == email_verified:
        return
    session.execute(
        update(User)
        .where(User.id == user.id, User.email_verified.is_distinct_from(email_verified))
        .values(email_verified=email_verified, updated_at=User.updated_at)
    )
    session.commit()
    user.email_verified = email_verified
```

- `updated_at=User.updated_at` stops the column's `onupdate=func.now()`
  firing: a verification is not a profile edit.
- **It commits inside a dependency.** The route's own work then starts a new
  transaction on the same session, which is safe: `make_session_factory`
  sets `expire_on_commit=False`, so `user` stays loaded. The write is one
  row, idempotent, and its own transaction, so a later failure in the route
  never loses it and never depends on it.
- **Called from two places**: `get_own_account`
  (`app/users/dependencies.py`, after `session.scalar(select(User)...)`), which
  `get_current_user` builds on; and `get_optional_current_user`, after its
  active-row `scalar`. Both need the identity, which they already have
  (`get_own_account` depends on `get_current_identity`).
- **Not on the identity-only paths.** `DELETE /users/me/data` and
  `GET /users/me/data-operation` resolve only `get_current_identity`
  (`narrow_retry`), and must not write `users` during a deletion.
- A `SQLAlchemyError` in the sync is mapped to 503 by `get_session`, as any
  other database failure.

### The reads

```python
def verified_user_ids(session, user_ids: Collection[int]) -> set[int]:
    if not user_ids:
        return set()
    return set(session.scalars(select(User.id).where(
        User.id.in_(user_ids), User.deleted_at.is_(None), User.email_verified.is_(True))))

def inactive_user_ids(session) -> set[int]:
    return set(session.scalars(select(User.id).where(User.deleted_at.is_not(None))))
```

`verified_user_ids` also requires an active row, so the global board needs
one users call for both rules. A board may pass ~10,000 ids; SQLAlchemy 2
expands `IN` with one bound parameter per id, which psycopg handles, and
`PREDICTIONS-005` measures it.

## Traps

- `0x01a-users-schema.md` says `User` is "never a copy of password/verification
  state", and `0x01b` says "The local User row does not store Cognito
  verification state". Both become false: the docs commit replaces them.
- The new column must be in the model (`create_all` builds the test schema),
  with `server_default=false()` so raw inserts in other modules' tests (e.g.
  `seed_perf.py`, migration tests inserting `users`) still work.
- Migration: down_revision is whatever single head `main` has when the unit
  starts. `PREDICTIONS-002` adds a migration in the same track, possibly in
  parallel; the second to merge re-points its down_revision.
- Don't confuse the sync with the notification sender's check: the email
  sender asks Cognito (`AdminGetUser`) at send time and stays as it is.
- Roles: tests `test_agent`; `app/users/*`, the migration `code_agent`; the
  three module docs `context_maintainer`.

## Director follow-ups

None (`business-rules.md` "Predictions" in the track's Director PR mentions
the verified-email rule for global boards).
