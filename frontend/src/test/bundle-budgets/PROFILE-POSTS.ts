import type { UnitBudget } from "../bundle-budget";

/**
 * PROFILE-POSTS: a profile lists its user's posts (`ProfilePosts`, reading
 * `GET /feed/user/{user_id}`). Measured with this test's build on the finished
 * implementation (Windows; each ceiling keeps at least 50 B above the measure,
 * rounded up to the next 100 B).
 *
 * - `ProfilePage` 4,807 → 5,099 B: the list, its paging and its states. The
 *   post card itself is the feed's, already in the entry. This ceiling replaces
 *   FRONTEND-068's 4,900 for the chunk, which that file no longer declares: two
 *   unfolded files may not both declare one output.
 */
const budget: UnitBudget = {
  unit: "PROFILE-POSTS",
  changed: {
    ProfilePage: 5200,
  },
};

export default budget;
