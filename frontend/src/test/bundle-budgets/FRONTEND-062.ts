import type { UnitBudget } from "../bundle-budget";

/**
 * FRONTEND-062: "Our prediction" on the Schedule page's cards and the game
 * page. Both pages are lazy and now import `features/predictions` (the
 * day and game reads, the figures, the line and the block), which Rolldown
 * puts in one new shared chunk, named after its first module,
 * `Forecast.module`, with its stylesheet `Forecast.css`. Measured with this
 * test's build on the finished implementation, each ceiling rounded up to the
 * next 100 B: `GamePage` 4,301 B gzip (base 3,882), `SchedulePage` 2,704 B
 * (base 2,284), `Forecast.module` 768 B and `css:Forecast.css` 478 B, both
 * new. `GameCard` grows 9 B, inside the 100 B tolerance. The entry and its
 * CSS are unchanged: nothing predictions reaches `src/main.tsx` statically
 * (`routes/schedule-lazy.test.ts`).
 */
const budget: UnitBudget = {
  unit: "FRONTEND-062",
  changed: {
    GamePage: 4400,
    SchedulePage: 2800,
  },
  added: {
    "Forecast.module": 800,
    "css:Forecast.css": 500,
  },
};

export default budget;
