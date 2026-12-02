/**
 * POSTS-011: the backend's fourth `data_link` member, `{ type: "pick",
 * ref_id }`, reaches `DataLink` through the regenerated schema. The compose
 * code only gains the smallest case in each exhaustive switch, and no pick
 * UI (that is FRONTEND-068):
 *
 * - `copyDataLink` copies `{ type, ref_id }` and nothing else;
 * - `describeBareLink` words it (FRONTEND-068 replaced the placeholder
 *   "Pick <ref_id>" with "Your pick", pinned in `pick-link.test.tsx`);
 * - `checkAddressLink` refuses it without a game id.
 *
 * Spec: `.ai/tasks/POSTS-011/task.json`. Written before the cases exist, when
 * each of the three falls off the end of its switch and returns `undefined`.
 */
import { describe, expect, it } from "vitest";

import { checkAddressLink, describeBareLink } from "./attachmentReads";
import { copyDataLink, type DataLink } from "./dataLink";

const PICK: DataLink = { type: "pick", ref_id: 42 };

describe("a pick link in the composer's switches", () => {
  it("copyDataLink copies only its type and ref_id, detached", () => {
    const held = { ...PICK, stray: "not sent" } as DataLink;

    const copy = copyDataLink(held);

    expect(copy).toEqual({ type: "pick", ref_id: 42 });
    expect(Object.keys(copy).sort()).toEqual(["ref_id", "type"]);
    expect(copy).not.toBe(held);
  });

  it("describeBareLink names it Your pick (FRONTEND-068)", () => {
    expect(describeBareLink(PICK)).toBe("Your pick");
  });

  it("checkAddressLink refuses it without a game id", async () => {
    const result = await checkAddressLink(PICK, null);

    expect(result.ok).toBe(false);
  });
});
