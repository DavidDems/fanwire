// The page's own timings, read from the browser's performance entries.

const ENTRY_TYPES = ['paint', 'largest-contentful-paint', 'layout-shift', 'longtask'];
// The browser reports a paint a few frames after it happened, and has no event for "all reported".
// This wait comes after the measurement, so it is in no duration.
const REPORT_DELAY_MS = 200;
// The frame that shows the completing content starts just after the measurement ends.
const LAST_FRAME_MS = 50;
const READ_TIMEOUT_MS = 5000;

/** Makes every page of the context keep its performance entries from the start. */
export function observePages(context) {
  return context.addInitScript((types) => {
    // An array of its own: the browser's buffer of old entries is limited.
    window.__perfEntries = [];
    for (const type of types) {
      if (!PerformanceObserver.supportedEntryTypes.includes(type)) continue;
      new PerformanceObserver((list) => window.__perfEntries.push(...list.getEntries())).observe({
        type,
        buffered: true,
      });
    }
  }, ENTRY_TYPES);
}

/**
 * Layout shift and long tasks count from the start of the root span to its end. The load metrics
 * describe the page load, so they are null when the measurement did not include it (`loadsPage`).
 */
export async function readPageMetrics(page, { root, loadsPage }) {
  const span = { from: root.start_ns / 1e6, to: root.end_ns / 1e6 + LAST_FRAME_MS };
  await new Promise((resolve) => setTimeout(resolve, REPORT_DELAY_MS));
  // A page whose main thread is stuck never answers, and evaluate() has no timeout.
  const timeout = new Promise((resolve) => setTimeout(resolve, READ_TIMEOUT_MS, {}).unref());
  const read = await Promise.race([page.evaluate(collect, span).catch(() => ({})), timeout]);
  const metric = (value) => (value == null ? null : Math.round(value * 1e4) / 1e4);
  return {
    ttfb_ms: loadsPage ? metric(read.ttfb) : null,
    fcp_ms: loadsPage ? metric(read.fcp) : null,
    lcp_ms: loadsPage ? metric(read.lcp) : null,
    cls: metric(read.cls),
    long_task_ms: metric(read.longTasks),
  };
}

/** Runs in the page. `from` and `to` are milliseconds since 1970. */
function collect({ from, to }) {
  const entries = window.__perfEntries;
  const ofType = (type) => entries.filter((entry) => entry.entryType === type);
  const measured = (type) => {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) return null;
    return ofType(type).filter(({ startTime }) => {
      const at = performance.timeOrigin + startTime;
      return at >= from && at <= to;
    });
  };

  // Cumulative Layout Shift as web.dev defines it: the largest burst of shifts, where a burst
  // has no gap of a second and lasts at most five.
  const largestBurst = (shifts) => {
    let [largest, burst, start, last] = [0, 0, -Infinity, -Infinity];
    for (const { startTime, value, hadRecentInput } of shifts) {
      if (hadRecentInput) continue;
      if (startTime - last >= 1000 || startTime - start >= 5000) [burst, start] = [0, startTime];
      burst += value;
      last = startTime;
      largest = Math.max(largest, burst);
    }
    return largest;
  };

  return {
    // 0 means that there was no response.
    ttfb: performance.getEntriesByType('navigation')[0]?.responseStart || null,
    fcp: ofType('paint').find((entry) => entry.name === 'first-contentful-paint')?.startTime,
    lcp: ofType('largest-contentful-paint').at(-1)?.startTime,
    cls: measured('layout-shift') && largestBurst(measured('layout-shift')),
    longTasks: measured('longtask')?.reduce((total, task) => total + task.duration, 0),
  };
}
