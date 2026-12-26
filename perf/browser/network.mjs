// Records a page's requests over the Chrome DevTools Protocol, and gives each its trace header.
// Playwright's own request interception would switch the browser cache off.

import { assertLocal } from '../runner/hosts.mjs';
import { traceparent } from '../runner/spans.mjs';

// Lighthouse's slow 4G, in milliseconds and bytes per second.
const SLOW_MOBILE = {
  offline: false,
  latency: 150,
  downloadThroughput: (1.6 * 1024 * 1024) / 8,
  uploadThroughput: (750 * 1024) / 8,
};

/**
 * `bytes` counts what the measured requests took from the network, headers included, so a file
 * from the browser cache counts 0.
 */
export async function recordRequests(page, recording, network) {
  const cdp = await page.context().newCDPSession(page);
  const open = new Map();
  const documents = new Map();
  const bytes = { js_bytes: 0, total_bytes: 0 };
  let refused = null;

  // The page may be gone by the time an answer is sent; then nobody waits for it.
  const send = (method, params) => cdp.send(method, params).catch(() => {});

  cdp.on('Fetch.requestPaused', ({ requestId, networkId, resourceType, request }) => {
    const { method, url, headers } = request;
    try {
      assertLocal(url);
    } catch (error) {
      refused = error;
      return void send('Fetch.failRequest', { requestId, errorReason: 'BlockedByClient' });
    }
    const { pathname } = new URL(url);
    // A page's own address can look like an API route: /posts/12 is also /posts/{post_id}.
    const file = pathname.startsWith('/api/') ? undefined : `static:${resourceType.toLowerCase()}`;
    const recorded = recording.startRequest(method, pathname, file);
    if (!recorded) return void send('Fetch.continueRequest', { requestId });
    open.set(networkId, { recorded, status: null, isScript: false, body: 0 });
    const sent = { ...headers, traceparent: traceparent(recorded.span) };
    send('Fetch.continueRequest', {
      requestId,
      headers: Object.entries(sent).map(([name, value]) => ({ name, value })),
    });
  });

  const finish = (requestId, wireBytes, body) => {
    const entry = open.get(requestId);
    if (!entry) return;
    open.delete(requestId);
    if (entry.recorded.measured) {
      bytes.total_bytes += wireBytes;
      if (entry.isScript) bytes.js_bytes += wireBytes;
    }
    recording.endRequest(entry.recorded, { status: entry.status, bytes: body(entry) });
  };
  const answer = (requestId, response) => {
    const entry = open.get(requestId);
    if (!entry) return;
    entry.status = response.status;
    entry.isScript = response.mimeType.includes('javascript');
  };

  cdp.on('Network.requestWillBeSent', ({ requestId, loaderId, redirectResponse }) => {
    documents.set(requestId, loaderId);
    // The next hop has the same id, and is paused after this event.
    if (!redirectResponse) return;
    answer(requestId, redirectResponse);
    finish(requestId, redirectResponse.encodedDataLength, () => 0);
  });
  cdp.on('Network.responseReceived', ({ requestId, response }) => answer(requestId, response));
  cdp.on('Network.dataReceived', ({ requestId, dataLength }) => {
    const entry = open.get(requestId);
    if (entry) entry.body += dataLength;
  });
  cdp.on('Network.loadingFinished', ({ requestId, encodedDataLength }) =>
    finish(requestId, encodedDataLength, (entry) => entry.body),
  );
  cdp.on('Network.loadingFailed', ({ requestId }) => finish(requestId, 0, () => null));

  // Chrome reports no end for the requests of a page that was left.
  cdp.on('Page.frameNavigated', ({ frame }) => {
    if (frame.parentId) return;
    for (const requestId of [...open.keys()]) {
      if (documents.get(requestId) !== frame.loaderId) finish(requestId, 0, () => null);
    }
  });

  await cdp.send('Page.enable');
  await cdp.send('Network.enable');
  if (network === 'slow-mobile') {
    await cdp.send('Network.emulateNetworkConditions', SLOW_MOBILE);
  }
  await cdp.send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });

  return {
    bytes,
    assertStayedLocal() {
      if (refused) throw new Error(`a request of the page was blocked: ${refused.message}`);
    },
  };
}
