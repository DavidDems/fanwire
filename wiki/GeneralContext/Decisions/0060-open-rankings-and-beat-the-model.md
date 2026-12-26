---
type: decision
---

# 0060 - Rankings open to everyone, and Beat the model over every pick

Decision: 2026-12-25, the human.

## Context

The global boards listed only accounts with a verified email and at least 15 settled picks in the month, 50 in the season or 10 disagreements with the model ([ADR 0040](0040-predictions-track-answers.md) items 1 and 2), so they stayed nearly empty. "Beat the model" counted only the picks where the user took the side "Our prediction" rated below 50 % ([ADR 0038](0038-picks-scoring-and-leaderboards.md) item 4).

## Choice

1. **No minimum.** One settled (won or lost) pick in the period puts a user on every board, global or following. This replaces ADR 0040 item 1.
2. **No verified email.** Any active account is listed. This replaces ADR 0040 item 2.
3. **"Beat the model" compares every settled pick**, agreed or not: the user's record beside our prediction's on the same picks. This replaces that board's rule in ADR 0038 item 4. The profile's record line shows our prediction's record the same way.

How item 3 is built:

- The score, Net, is the user's wins minus the model's wins on the same picks. Won minus lost over every pick would not mention the model at all.
- A pick made while there was no prediction has nothing to be compared with, so it is not counted on that board. It counts on Points as before.
- The model's side is the one it rated above 50 % when the pick was saved, or the home team at exactly 50 % (the ghost row's rule).

## Consequences

- On an agreed pick the user and the model win or lose together, so it moves both records and the accuracy but never Net. Net still comes from the disagreements; what changes is who is listed, the records shown and the order inside a tie.
- A perfect record from one pick leads its ties on accuracy, and throwaway accounts can appear on a public board. Points are non-monetary, so nothing is won by it; if it becomes a nuisance, a rule against it is a new decision.
- `users.email_verified` is still synced, and no feature reads it until Ball Knowledge does ([ADR 0053](0053-ball-knowledge.md)).
