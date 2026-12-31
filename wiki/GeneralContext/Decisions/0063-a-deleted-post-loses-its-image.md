---
type: decision
---

# 0063 - A deleted post loses its image, and a card says its author removed it

Decision: 2026-12-30, the owner. Amends [0030](0030-post-deletion-deactivation-and-attachments.md): the placeholder's words, and "nothing cascades" for the image. The rest of it stands.

## Context

Deleting a post hid it everywhere, but its image files stayed in storage, so a direct link kept working until the whole account was deleted. The placeholder read "Post deleted".

## Choice

1. **The post stays hidden, the image is deleted for good.** `DELETE /posts/{id}` hides the post, then deletes the image's files in the same request. The post's row, text, likes, reports and replies stay, unseen.
2. **Storage failing never brings the post back.** The five-minute account-deletion job deletes what is left. It also deletes the images of posts deleted before this decision.
3. **"This post has been removed by the author"** is a card where the post was: at its own address, from a notification, in a repost, a quote or a reply. The surviving replies stay under it.
4. **Nothing more can be done with the post.** Like, unlike, repost, report, reply and quote stay refused by the server, the card offers none, and a control pressed on a page loaded earlier says the post was removed. Undoing one's own repost of it still works: that removes the reader's own content.
5. **A post can carry only its author's own uploads.** Until now any processed image could be attached by its id. With item 1, that would have let one member delete another's image.

## Consequences

- The `media` row stays without its keys, because the upload limit counts rows: deleting it would hand the upload back.
- An image that is also its author's profile picture is kept until that changes.
- CloudFront can still answer a direct link for a while after the file is gone. The owner has accepted this delay, and users are told.
- A reported post's image can no longer be looked at once its author deletes the post.
- Reply and repost notifications about a deleted post stay out of the list (ADR 0030). A like's stays, and opens the card.
