/**
 * The shell's own views — now only the not-found page.
 *
 * This file began as one placeholder per route, so that every route existed
 * from day one and each unit could land independently. Each unit then pointed
 * the route table at its own page and its placeholder went away with it;
 * `FRONTEND-007`'s `SearchView` was the last. What is left belongs to no
 * feature, and talks to no API.
 */

/**
 * The application's own catch-all. Without it react-router renders its built-in
 * error element, whose "404 Not Found" heading reads green to a test while the
 * app has no not-found page at all.
 */
export function NotFoundView() {
  return (
    <section>
      <h1>Not found</h1>
      <p>There is no page at this address.</p>
    </section>
  );
}
