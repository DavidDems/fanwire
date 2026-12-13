/**
 * The budgets `bundle-budget.test.ts` holds a production build to: a base
 * measured on `main`, plus what each unit in flight declares in its own file
 * under `bundle-budgets/` (Prompt 20, R12).
 *
 * **Why one file per unit.** The base pins every lazy output to its measured
 * size, and a unit's new sizes only exist after its implementation, when its
 * tests are frozen (`allow_test_edits_during_impl` is false). So a unit
 * declares, in its test commit, the outputs it changes, adds or removes and
 * the gzip ceiling of each. Two sibling units each add a file of their own,
 * so neither edits the other's lines and their PRs merge cleanly.
 *
 * **A merged unit is folded into the base.** Once a unit's PR has merged, the
 * next Director spec PR measures `main` again, writes the new sizes into
 * `BASE` and deletes the unit's file. So a later unit can re-declare an
 * output an earlier one changed, and two files in flight that declare the
 * same output are a real conflict, which `combine` refuses.
 *
 * **Names.** A JS chunk is its Rollup chunk name (no hash); a lazy stylesheet
 * is `css:` and its asset name, e.g. `css:ComposePage.css`. The entry and
 * the stylesheets it imports are budgeted on their own, and the entry is the
 * entry chunk plus its static imports (`entryClosure`), so no chunk of it is
 * ever a lazy output named here.
 *
 * Every number is in bytes, gzip by `zlib.gzipSync` at the default level;
 * 1 kB = 1000 bytes, as Vite reports it.
 */

const KB = 1000;

/** The fields of a Rollup output chunk `entryClosure` reads. */
export interface StaticImporter {
  fileName: string;
  /** Static imports only; Rollup keeps dynamic ones in `dynamicImports`. */
  imports: readonly string[];
}

/**
 * The entry chunk and every chunk it imports statically, transitively
 * (FRONTEND-046). Rolldown (vite 8) splits the entry into chunks
 * `index.html` preloads; they load with the entry, so they are the entry.
 * Rollup (vite 7) builds one entry chunk, so there it is the entry alone.
 * A chunk reached only through a dynamic import is lazy and not followed.
 * An import the output does not hold throws.
 */
export function entryClosure<C extends StaticImporter>(
  entry: C,
  chunks: readonly C[],
): C[] {
  const byName = new Map(chunks.map((chunk) => [chunk.fileName, chunk]));
  const seen = new Map<string, C>([[entry.fileName, entry]]);
  const pending = [entry];
  for (let next = pending.pop(); next !== undefined; next = pending.pop()) {
    for (const fileName of next.imports) {
      if (seen.has(fileName)) continue;
      const imported = byName.get(fileName);
      if (imported === undefined)
        throw new Error(
          `${next.fileName} imports ${fileName}, which is not in the output`,
        );
      seen.set(fileName, imported);
      pending.push(imported);
    }
  }
  return [...seen.values()];
}

/** What one unit changes in the bundle, in `bundle-budgets/<UNIT>.ts`. */
export interface UnitBudget {
  /** The unit's id, e.g. `FRONTEND-018`; the file is named after it. */
  unit: string;
  /**
   * How far the unit may grow the entry JS, gzip. At most 1000, unless the
   * unit lands a dependency major (`dependencyMajor`).
   */
  entryJsGzipGrowth?: number;
  /** How far the unit may grow the entry JS chunk, raw. */
  entryJsRawGrowth?: number;
  /** How far the unit may grow the entry CSS, gzip. */
  entryCssGzipGrowth?: number;
  /** Lazy outputs in the base whose size the unit changes → gzip ceiling. */
  changed?: Record<string, number>;
  /** New lazy outputs → gzip ceiling. Each must exist in the build. */
  added?: Record<string, number>;
  /** Lazy outputs in the base the unit removes. Each must be gone. */
  removed?: string[];
  /**
   * The dependency major this unit lands, and the decision that lets its
   * entry growth past 1 kB gzip and past the 480 kB raw cap (ADR 0041, after
   * ADR 0036). Only such a unit may; its raw growth lifts the cap by as much.
   */
  dependencyMajor?: { name: string; decision: string };
}

/**
 * The base, measured by this test's own build on the integration tip aee41a0
 * (`outstanding-track-42`), folding in FRONTEND-067, merged; FRONTEND-069 is folded in on `outstanding-track-51`; FRONTEND-068, FRONTEND-070 (with FRONTEND-080) and FRONTEND-071 are folded in at main c8e833a (their outputs and the entry measured there); FRONTEND-073 to FRONTEND-079 and FRONTEND-081 (track 51's rest) are folded in at main c036ffa (every output and the entry measured there, except PROFILE-POSTS's `ProfilePage` and its CSS, which keep their base values under that unit's own file) (its lazy outputs measured at that tip, the entry by its measured growth, +50 gzip, +176 raw, +46 CSS). It is measured
 * on Windows; CI's Linux build differs by a few bytes per chunk, inside the
 * 100 B tolerance. Earlier folds: 0ae5fc5 (FRONTEND-066), 696bdda (FRONTEND-064 and 065), 130c695 (FINAL-3, FINAL-4, FRONTEND-062 and 063), a85a525
 * (AUTH-001). The
 * entry is the entry chunk plus its static imports (`entryClosure`), eleven
 * chunks; its CSS is `index.css` plus `InlineAlert.css`. One tree, so every
 * number is its single measurement. Earlier folds: 8adcc35 (USERS-005), 40f18bf
 * (FRONTEND-056), 3084e22 (FRONTEND-054 and
 * 055, no bundle file; the entry had drifted 80 B raw under the base),
 * 86bf9e6 (FRONTEND-053), b8d1299 (FRONTEND-052), 9ff6767 (FRONTEND-051),
 * 028b493 (FRONTEND-050), 66fbb9b (FRONTEND-047, React 19, ADR 0041, and
 * FRONTEND-048), a777aae (vite 8; FRONTEND-046), 85e3527 (vite 7;
 * FRONTEND-037, 040, 043 and 044, USERS-008), 2e29dac (FRONTEND-031, 034,
 * 035, 036, 038 and 039, USERS-006 and 007, EVENTS-013), FRONTEND-030 at
 * 9d0012f, EVENTS-012 at 4d714ef, EVENTS-011 and POSTS-008 at b1dfa99,
 * USERS-004 and FRONTEND-023, 024, 026 and 027 at 4795f19. The entry, its
 * stylesheets, and every lazy output → gzip bytes. Measure with the test's
 * build, not `npm run build`: under Vitest the build inlines `test.env`'s
 * `VITE_*` values, which makes the entry about 0.2 kB larger raw.
 */
export const BASE = {
  entryJsGzip: 147_128,
  entryJsRaw: 469_767,
  entryCssGzip: 7_576,
  lazy: {
    AccountSettings: 2_619,
    api: 1_217,
    "AuthPage.module": 139,
    AuthService: 139,
    CognitoAuthService: 26_421,
    ComposePage: 4_103,
    ConfirmPage: 1_098,
    errors: 368,
    figures: 489,
    "Forecast.module": 174,
    ForgotPasswordPage: 1_542,
    format: 474,
    GameCard: 619,
    GamePage: 4_271,
    HistoryPage: 1_089,
    ModelRecordPage: 1_907,
    NotificationsPage: 2_159,
    PicksThisWeek: 1_165,
    PlayerPage: 3_182,
    PlayerResults: 936,
    PlayerShared: 1_093,
    PlayersTab: 604,
    PlayerStatsPage: 1_680,
    predictions: 216,
    ProfilePage: 4_626,
    ProfileSetupPage: 1_502,
    queryOptions: 58,
    rank: 597,
    RankingsPage: 2_980,
    RecentGames: 785,
    RecordsTab: 6_305,
    SchedulePage: 3_899,
    ScrollTable: 280,
    season: 417,
    SeasonsTab: 1_726,
    SegmentedTabs: 712,
    SignInPage: 1_033,
    SignUpPage: 1_061,
    StatRow: 478,
    stats: 717,
    "Stats.module": 492,
    "StatsNav.module": 600,
    StatsNavigator: 4_249,
    StatsPage: 418,
    StatsPicker: 2_310,
    useQueries: 1_508,
    VisuallyHidden: 153,
    "css:AccountSettings.css": 486,
    "css:AuthPage.css": 273,
    "css:ComposePage.css": 357,
    "css:Forecast.css": 463,
    "css:GameCard.css": 499,
    "css:GamePage.css": 957,
    "css:HistoryPage.css": 174,
    "css:ModelRecordPage.css": 721,
    "css:NotificationsPage.css": 403,
    "css:PicksThisWeek.css": 343,
    "css:PlayerPage.css": 1_292,
    "css:PlayerStatsPage.css": 607,
    "css:ProfilePage.css": 1_128,
    "css:RankingsPage.css": 713,
    "css:RecentGames.css": 243,
    "css:SchedulePage.css": 996,
    "css:SegmentedTabs.css": 443,
    "css:StatRow.css": 494,
    "css:Stats.css": 492,
    "css:StatsNav.css": 1_943,
    "css:StatsPage.css": 425,
    "css:StatsPicker.css": 467,
  } as Record<string, number>,
};

/**
 * How far the entry may move, gzip, with no unit declaring anything: the
 * noise of an unrelated change (a dependency's patch release, a comment the
 * minifier keeps). Lazy outputs get the same.
 */
export const TOLERANCE = 0.1 * KB;

/**
 * The most one unit may grow the entry JS, gzip (R13, as the skeptic revised
 * it), unless it lands a dependency major (ADR 0041).
 */
export const ENTRY_GROWTH_PER_UNIT_MAX = 1 * KB;

/** No output file may be this many bytes raw or more (Vite's warning). */
export const FILE_RAW_LIMIT = 500_000;

/**
 * The entry's raw ceiling (R1), whatever units declare, except that a
 * dependency major's raw growth lifts it by as much (ADR 0041). 480 kB until
 * React 19; its fold set it to the measured React 19 entry (554,736 raw)
 * plus about 1%, rounded up to 100 B.
 */
export const ENTRY_JS_RAW_HARD_MAX = 560_300;

/** What the build is held to once every unit's declarations are applied. */
export interface Budget {
  entryJsGzipMax: number;
  entryJsRawMax: number;
  entryCssGzipMax: number;
  /** Each lazy output the build must have → its gzip ceiling. */
  lazyMax: Record<string, number>;
  /** Which of `lazyMax` are undeclared base outputs, held within tolerance. */
  unchanged: Record<string, number>;
}

/**
 * The base with every unit's file applied. A declaration that contradicts
 * the base or another unit throws, so a wrong file fails loudly rather than
 * loosening the budget.
 */
export function combine(units: UnitBudget[]): Budget {
  const lazyMax: Record<string, number> = { ...BASE.lazy };
  const unchanged: Record<string, number> = { ...BASE.lazy };
  let entryJsGzipMax = BASE.entryJsGzip + TOLERANCE;
  let entryJsRawMax = BASE.entryJsRaw + TOLERANCE;
  let entryCssGzipMax = BASE.entryCssGzip + TOLERANCE;
  let rawCap = ENTRY_JS_RAW_HARD_MAX;
  const claimed = new Map<string, string>();

  function claim(output: string, unit: string): void {
    const other = claimed.get(output);
    if (other !== undefined)
      throw new Error(`${unit} and ${other} both declare ${output}`);
    claimed.set(output, unit);
  }

  for (const budget of units) {
    const major = budget.dependencyMajor;
    if (
      major !== undefined &&
      (major.name.trim() === "" || !/^ADR \d{4}$/.test(major.decision))
    )
      throw new Error(
        `${budget.unit}: a dependency major needs a name and its decision as "ADR NNNN"`,
      );
    const growth = budget.entryJsGzipGrowth ?? 0;
    if (
      growth < 0 ||
      (major === undefined && growth > ENTRY_GROWTH_PER_UNIT_MAX)
    )
      throw new Error(
        `${budget.unit}: entry growth ${growth} is outside 0..${ENTRY_GROWTH_PER_UNIT_MAX}`,
      );
    const rawGrowth = budget.entryJsRawGrowth ?? 0;
    entryJsGzipMax += growth;
    entryJsRawMax += rawGrowth;
    if (major !== undefined) rawCap += rawGrowth;
    entryCssGzipMax += budget.entryCssGzipGrowth ?? 0;

    for (const [output, max] of Object.entries(budget.changed ?? {})) {
      if (!(output in BASE.lazy))
        throw new Error(`${budget.unit}: changed ${output} is not in the base`);
      claim(output, budget.unit);
      lazyMax[output] = max;
      delete unchanged[output];
    }
    for (const [output, max] of Object.entries(budget.added ?? {})) {
      if (output in BASE.lazy)
        throw new Error(
          `${budget.unit}: added ${output} is already in the base`,
        );
      claim(output, budget.unit);
      lazyMax[output] = max;
    }
    for (const output of budget.removed ?? []) {
      if (!(output in BASE.lazy))
        throw new Error(`${budget.unit}: removed ${output} is not in the base`);
      claim(output, budget.unit);
      delete lazyMax[output];
      delete unchanged[output];
    }
  }

  return {
    entryJsGzipMax,
    entryJsRawMax: Math.min(entryJsRawMax, rawCap),
    entryCssGzipMax,
    lazyMax,
    unchanged,
  };
}
