---
type: reference
---

# Product scope and business rules

fanwire is an NBA discussion app: users post about games, mention real teams
and games, and read the games' data. Two daily games sit beside it:
predictions and Ball Knowledge ([ADR 0053](../Decisions/0053-ball-knowledge.md)). Why sports and not outdoor events, the
stack carried forward (and MySQL to Postgres), media uploads in v1 on an
AWS-native pipeline, and the single sports-data source are
[ADR 0032](../Decisions/0032-product-scope-nba-discussion-app.md). The
standards that apply on every change are listed in
[index.md](../index.md) "Standards".

## Business rules
**Accounts**:
- User registration using an email and password
- Email verification is optional: it never gates sign-in or use, and a user verifies later from Account settings ([[wiki/CodeContext/Modules/0x01b-users-auth|0x01b]], [ADR 0031](../Decisions/0031-launch-adjustments.md))
- User forgot password feature: native Cognito recovery to a verified address ([[wiki/CodeContext/Modules/0x01b-users-auth|0x01b]])
- Storing user data (DOB, description, username, preferred team, profile picture)
- Updating user data
- Deactivating an account (a soft delete, recoverable) and deleting one's data (a hard delete) ([ADR 0030](../Decisions/0030-post-deletion-deactivation-and-attachments.md), [ADR 0031](../Decisions/0031-launch-adjustments.md))
- Storing user relationships (following/followed join tables)
- Preventing any action that requires a data write to unregistered users (auth)
- Viewing other users' account pages
- Following and unfollowing other users'

**Posts**:
- Create a post
- Interact with a post (like, repost or hamburger button)
- Reply to a post (a post that is flagged as a reply in the db)
- Storing posts (reposts and replies are posts, but with flags)
- Have images as a part of a post/reply
- Attach sports data to a non-reply post: a game's final score, a player's line in one game, or a player's career averages ([[wiki/CodeContext/Modules/0x03b-posts-actions|0x03b]])
- Report a post (no justification feature, just a flag) through hamburger option
- Copy a posts' link through hamburger button
- Ensure code injections are impossible when creating a post

**Events**:
- Import an existing database of NBA game results (only this for now)
- Create an API to serve the data of these game from the database to the website
- Have a dedicated stats section of the website for viewing historical season stats (champions, team records during the regular season, stats leaders)
- Posts with a link to a game should be clickable to go to the stats page of that game

**Feed**:
- Some type of feed algorithm must be used for presenting posts to the user in the home page
- The feed should draw from user likes, user follows and things like preferred team
- There needs to be a guest feed, for users that have not yet registered, what the user sees when they land on the website for the first time
- The feed can be simple

**Notifications:**
- Create notifications when certain actions happen (follow, reply, repost, or a like on one of a post's first 10 likes; [ADR 0055](../Decisions/0055-likes-notify-the-first-ten.md) reversed the earlier rule that a like never notifies)
- Send a notification by email to a user if someone has followed them, replied to their post, or reposted their post. Built, but email is off in production ([[wiki/CodeContext/Modules/0x05-notifications|0x05]] "Email is off in production")
- When picks settle, one in-app summary per user per settlement run ("Your picks: 6 won, 4 lost · +68 points", plus "· 1 not counted" for a void); never email ([ADR 0040](../Decisions/0040-predictions-track-answers.md) items 6–7)
- Store notifications and display them in the website
- Allow the user to clear notifications (soft-delete)
- Allow the user to block email notifications but not the UI for the in-website notifications.

**Search:**
- Have a search bar in the home page and in a separate tab of the website
- The search bar searches for accounts first and posts secondly
- NBA game data can only be filtered by year, team or position, no search bar for anything sports data, that will be too complex. Two exceptions: the player search (Stats, Search's player preview) and Ball Knowledge's answer entry ([ADR 0053](../Decisions/0053-ball-knowledge.md) item 9)
- Ensure code injections are impossible in the search bar

**Images:**
- Media is allowed to be uploaded but only images, no videos
- Store the images and serve them in the website
- Sanitize all images for security, cost and sizing purposes
- Fortify the file upload/handler to ensure no malicious files can be processed

**Predictions** (live since 2026-12-02; [[wiki/CodeContext/Modules/0x09-predictions|0x09]], [ADR 0038](../Decisions/0038-picks-scoring-and-leaderboards.md)–[0040](../Decisions/0040-predictions-track-answers.md)):
- A signed-in user picks the winner of an upcoming NBA game, home or away, one pick per game, changeable or withdrawn until the lock
- A pick locks at the scheduled tip-off, enforced by the server against the database clock; a game with no start time yet locks at 00:00 US Eastern on its date
- A correct pick earns 10 points, plus an upset bonus of up to 10 when "Our prediction" gave the picked side under 50 %; a wrong pick earns 0. Its value is shown and fixed when the pick is saved
- Points are non-monetary: never bought, sold, transferred or redeemed, and there are no prizes
- Settlement decides each pick from the final score: won, lost, or void for a postponed, cancelled or changed game. Points are signed entries in a ledger, so a corrected score is a new entry, never an edit, and settlement is safe to rerun ([[wiki/CodeContext/Modules/0x09a-predictions-schema|0x09a]])
- An open pick is visible only to its owner; after the lock everyone sees the community split. A pick can be shared in a post
- "Our prediction" is written before tip-off and never changed after it, beside its honest record ([ADR 0039](../Decisions/0039-our-prediction-disclosure-and-immutability.md))
- Leaderboards rank points by calendar month and by season (a pick belongs to its game's US Eastern date), plus a season "Beat the model" board: the user's record beside our prediction's on the same picks, ranked by the difference in wins. One settled pick lists any active account, verified email or not ([ADR 0060](../Decisions/0060-open-rankings-and-beat-the-model.md))
- One switch, `PREDICTIONS_ENABLED`: off, every `/predictions` route answers 404 like an unknown path
- Picks settle by themselves after each sports-data load and daily at 15:00 UTC (track 40)
- One accepted gap in production ([ADR 0049](../Decisions/0049-predictions-ui-first.md)): until track 41, there are no forecasts ("Our prediction" is absent and every pick is worth 10)


**Ball Knowledge** (not yet built; [ADR 0053](../Decisions/0053-ball-knowledge.md), [brief 53](../Prompts/53-ball-knowledge.md)):
- A daily set of five basketball prompts, the same for everyone, reset at 00:00 US Eastern. Each prompt takes one answer within 30 seconds, timed by the server, and the rarer the correct answer, the more points (10–100). A wrong answer or a timeout scores 0
- Answers are picked from a search of every player in the game's data. The search never reveals which answers are valid; the full answer list shows only after the attempt
- Every prompt shows its counting rule ("How we count") and its data cut-off; a set is reviewed by the human before it is published and frozen when it is
- Rarity starts from a popularity estimate (Wikipedia pageviews first) and blends in real answers from signed-in accounts at least 7 days old with a verified email; points are provisional during the day and freeze at the reset
- Guests can play; their attempt and streak stay in their browser only. Signed-in users keep attempts and a daily streak, with one streak freeze earned per week and at most two held
- Points are non-monetary: never bought, sold, transferred or redeemed, and there are no prizes. No global leaderboard and no notification in v1
- A wrong key is fixed by a new version that regrades everyone; an answer added scores, an answer removed keeps its points, and a streak broken by the error is restored
- An endless training mode serves prompts by skill rating; its answers never count toward the daily's rarity

**There will be no moderation or reporting for now, only a reported flag on posts with a table for all reported cases**.
That means no moderation workflow: the pre-publish checks in
[[wiki/CodeContext/Modules/0x03-posts|0x03]] (profanity filter, rate limit,
spam score) are not one, and a report is a row in
[[wiki/CodeContext/Modules/0x03d-posts-reports|0x03d]].
