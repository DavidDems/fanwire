import { act } from "@testing-library/react";

/**
 * A recording `IntersectionObserver` for jsdom, which has none (FRONTEND-084).
 *
 * The home feed loads its next batch when a sentinel after the last card
 * intersects (ADR 0056 item 13). Without a global, every test that renders the
 * feed would throw the moment the sentinel mounted, so this module installs one
 * on import — **only when the global is absent**, so a jsdom that grows its own
 * wins and the harness stops carrying a patch it no longer needs.
 * `src/setupTests.ts` imports it, so every test has it.
 *
 * Nothing ever intersects by itself: a test that wants a batch loaded says so
 * with `intersect()`. A card's prepare window (`usePrepareWindow`) therefore
 * reads as "not in the window" under this stub, which only matters for a card
 * with pictures; a test about those installs `stubIntersectionObserver` from
 * `./card-ready` (which wins while that test runs, and restores this one after).
 */

interface Recorded {
  readonly callback: IntersectionObserverCallback;
  readonly observer: IntersectionObserver;
  readonly targets: Set<Element>;
}

/** Every observer this stub has built that is still observing something. */
const live = new Set<Recorded>();

class RecordingIntersectionObserver implements IntersectionObserver {
  readonly root: Element | Document | null;
  readonly rootMargin: string;
  readonly thresholds: ReadonlyArray<number>;
  readonly scrollMargin = "0px";
  private readonly record: Recorded;

  constructor(
    callback: IntersectionObserverCallback,
    init: IntersectionObserverInit = {},
  ) {
    this.root = init.root ?? null;
    this.rootMargin = init.rootMargin ?? "0px";
    const threshold = init.threshold ?? 0;
    this.thresholds = Array.isArray(threshold) ? threshold : [threshold];
    this.record = { callback, observer: this, targets: new Set() };
  }

  observe(target: Element): void {
    this.record.targets.add(target);
    live.add(this.record);
  }

  unobserve(target: Element): void {
    this.record.targets.delete(target);
    if (this.record.targets.size === 0) live.delete(this.record);
  }

  disconnect(): void {
    this.record.targets.clear();
    live.delete(this.record);
  }

  takeRecords(): IntersectionObserverEntry[] {
    return [];
  }
}

/** Whether this module's stub is the global right now. */
export function isRecordingObserverInstalled(): boolean {
  return (
    typeof window !== "undefined" &&
    window.IntersectionObserver === RecordingIntersectionObserver
  );
}

if (
  typeof window !== "undefined" &&
  typeof window.IntersectionObserver === "undefined"
) {
  Object.defineProperty(window, "IntersectionObserver", {
    configurable: true,
    writable: true,
    value: RecordingIntersectionObserver,
  });
}

/**
 * Every element some live observer of this stub watches and that is still in
 * the document, in document order.
 */
export function observedElements(): Element[] {
  const all = new Set<Element>();
  for (const record of live) {
    for (const target of record.targets) {
      if (target.isConnected) all.add(target);
    }
  }
  return [...all].sort((a, b) =>
    a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1,
  );
}

function entryFor(target: Element): IntersectionObserverEntry {
  const rect = target.getBoundingClientRect();
  return {
    target,
    isIntersecting: true,
    intersectionRatio: 1,
    boundingClientRect: rect,
    intersectionRect: rect,
    rootBounds: null,
    time: 0,
  };
}

/**
 * Fire an intersecting entry: at every observer watching `element`, or, with
 * no element, at every observer for every element it watches. Inside `act`, so
 * whatever the callback starts has rendered when the promise resolves.
 */
export async function intersect(element?: Element): Promise<void> {
  await act(async () => {
    for (const record of [...live]) {
      const targets = [...record.targets].filter(
        (target) => element === undefined || target === element,
      );
      if (targets.length > 0) {
        record.callback(targets.map(entryFor), record.observer);
      }
    }
    await Promise.resolve();
  });
}
