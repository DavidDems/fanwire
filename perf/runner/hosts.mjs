// The runner sends a token with its requests, so it only ever talks to this machine.

const LOCAL_HOSTS = ['localhost', '127.0.0.1', 'backend-perf'];

export function assertLocal(url) {
  if (!URL.canParse(url)) throw new Error('the base URL is not a complete URL');
  const { protocol, hostname } = new URL(url);
  if (!['http:', 'https:'].includes(protocol) || !LOCAL_HOSTS.includes(hostname)) {
    // The host only: the rest of a URL can hold an id.
    throw new Error(`the host "${hostname}" is not one of ${LOCAL_HOSTS.join(', ')}`);
  }
}

/** The address of `path` on the base URL's server, and never on another one. */
export function localUrl(baseUrl, path) {
  assertLocal(baseUrl);
  const url = new URL(baseUrl).origin + path;
  assertLocal(url);
  return url;
}
