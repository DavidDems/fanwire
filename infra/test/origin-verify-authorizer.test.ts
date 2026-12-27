import { spawnSync } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import { ORIGIN_VERIFY_HEADER } from '../lib/app-stack';
import { CfnResource, STACK_NAMES, resourcesOfType, synthFanwire } from './helpers';

/**
 * INFRA-013: the origin-verify authorizer reads its secret while the function
 * loads (Lambda init), not inside its first call, so a cold API call stops
 * waiting ~2 s on a 128 MB handler building a boto3 client
 * (wiki/GeneralContext/Architecture/cold-start-load-baseline.md cause 1).
 * It signs that one request itself, without boto3, so these tests run the
 * inline source from the synthesized template (origin-verify/harness.py)
 * against a fake Secrets Manager and compare its signature with botocore's
 * (origin-verify/vectors.json, written by make_vectors.py).
 * The rest of the file pins what must not change alongside it.
 */

let authorizerFn: CfnResource;
let httpAuthorizer: CfnResource;

beforeAll(() => {
  const raw = synthFanwire().json(STACK_NAMES.app);

  const fns = Object.entries(resourcesOfType(raw, 'AWS::Lambda::Function')).filter(([id]) =>
    id.startsWith('OriginVerifyAuthorizer'),
  );
  if (fns.length !== 1) {
    throw new Error(`expected exactly one OriginVerifyAuthorizer* Lambda function, found ${fns.length}`);
  }
  authorizerFn = fns[0][1];

  const auths = Object.values(resourcesOfType(raw, 'AWS::ApiGatewayV2::Authorizer'));
  if (auths.length !== 1) {
    throw new Error(`expected exactly one AWS::ApiGatewayV2::Authorizer, found ${auths.length}`);
  }
  httpAuthorizer = auths[0];
});

const props = (r: CfnResource): Record<string, unknown> => r.Properties ?? {};

/** The inline Python source that ships, from the synthesized template. */
function shippedSource(): string {
  const code = (props(authorizerFn).Code as { ZipFile?: unknown } | undefined)?.ZipFile;
  if (typeof code !== 'string') throw new Error('OriginVerifyAuthorizer has no inline Code.ZipFile string');
  return code;
}

/** The inline Python source, split at the `def handler(` line. */
function inlineCode(): { moduleLevel: string; handler: string } {
  const lines = shippedSource().split('\n');
  const at = lines.findIndex((l) => l.startsWith('def handler('));
  if (at < 0) throw new Error('inline code has no top-level `def handler(` line');
  return { moduleLevel: lines.slice(0, at).join('\n'), handler: lines.slice(at).join('\n') };
}

type Env = Record<string, string>;
type Vector = { name: string; now: string; env: Env; body: string; authorization: string };
type Answer = { status?: number; body?: string; raises?: string; at?: 'connect' | 'read'; times?: number };
type Run = {
  error: string | null;
  hasExpected: boolean;
  connections: {
    host: string;
    port: number | null;
    timeout: number;
    verifiesCertificate: boolean;
    verifiesHostName: boolean;
    requests: { method: string; url: string; body: string; headers: Record<string, string> }[];
  }[];
  requestsAtLoad: number;
  requestsAfterHandler: number;
  results: unknown[];
  importedSdk: string[];
};

const FIXTURES = path.join(__dirname, 'origin-verify');
const VECTORS = JSON.parse(fs.readFileSync(path.join(FIXTURES, 'vectors.json'), 'utf8')) as { cases: Vector[] };
const LAMBDA_CASE = VECTORS.cases[0];
const SECRET = 'fake-origin-verify-value';
const PYTHON = process.platform === 'win32' ? 'python' : 'python3';

const withHeader = (value: string) => ({ headers: { [ORIGIN_VERIFY_HEADER]: value } });

/** Loads the shipped source in Python against a fake Secrets Manager, then calls the handler per event. */
function load(opts: { env?: Env; now?: string; answer?: Answer; events?: unknown[] } = {}): Run {
  const job = {
    source: shippedSource(),
    env: LAMBDA_CASE.env,
    now: LAMBDA_CASE.now,
    answer: { status: 200, body: JSON.stringify({ SecretString: SECRET }) },
    events: [],
    ...opts,
  };
  const done = spawnSync(PYTHON, ['-I', path.join(FIXTURES, 'harness.py')], {
    input: JSON.stringify(job),
    encoding: 'utf8',
  });
  if (done.error) throw done.error;
  if (done.status !== 0) throw new Error(`harness.py failed: ${done.stderr}`);
  return JSON.parse(done.stdout) as Run;
}

describe('origin-verify authorizer: secret read at init (INFRA-013)', () => {
  test('loading the module reads the secret with exactly one request, and the handler sends none', () => {
    const run = load({ events: [withHeader(SECRET), withHeader('wrong'), withHeader(SECRET)] });
    expect(run.error).toBeNull();
    expect(run.requestsAtLoad).toBe(1);
    expect(run.requestsAfterHandler).toBe(1);
    const [request] = run.connections[0].requests;
    expect(request).toMatchObject({ method: 'POST', url: '/' });
    expect(request.headers['x-amz-target']).toBe('secretsmanager.GetSecretValue');
    expect(JSON.parse(request.body)).toEqual({ SecretId: LAMBDA_CASE.env.ORIGIN_VERIFY_SECRET_ARN });
  });

  test('the load imports neither boto3 nor botocore', () => {
    expect(load().importedSdk).toEqual([]);
    expect(shippedSource()).not.toMatch(/^\s*(import|from)\s+boto/m);
  });

  test('the module-level read is not hidden inside another function', () => {
    const { moduleLevel } = inlineCode();
    expect(moduleLevel).not.toMatch(/\bdef /);
  });

  test('the handler makes no AWS call', () => {
    const { handler } = inlineCode();
    expect(handler).not.toContain('boto3');
    expect(handler).not.toContain('get_secret_value');
    expect(handler).not.toContain('http.client');
  });
});

describe('origin-verify authorizer: the request it signs', () => {
  test.each(VECTORS.cases)('has the Authorization header botocore makes: $name', ({ env, now, body, authorization }) => {
    const run = load({ env, now });
    expect(run.error).toBeNull();
    const [request] = run.connections[0].requests;
    expect(request.body).toBe(body);
    expect(request.headers.authorization).toBe(authorization);
    expect(request.headers['x-amz-date']).toBe(now);
    expect(request.headers['x-amz-security-token']).toBe(env.AWS_SESSION_TOKEN);
  });

  test('goes to the regional endpoint, verifying certificate and host name, and two timeouts fit in the function\'s 5 s', () => {
    const { connections } = load();
    expect(connections).toHaveLength(1);
    expect(connections[0]).toMatchObject({
      host: 'secretsmanager.ca-central-1.amazonaws.com',
      port: null,
      verifiesCertificate: true,
      verifiesHostName: true,
    });
    expect(connections[0].timeout).toBeGreaterThan(0);
    expect(2 * connections[0].timeout).toBeLessThan(5);
  });

  test('the source never relaxes TLS verification', () => {
    expect(shippedSource()).not.toMatch(/CERT_NONE|CERT_OPTIONAL|check_hostname|_unverified|verify_mode/);
  });
});

describe('origin-verify authorizer: decisions', () => {
  test.each([
    ['the secret', withHeader(SECRET), true],
    ['a wrong value', withHeader('wrong'), false],
    ['an empty value', withHeader(''), false],
    ['a prefix of the secret', withHeader(SECRET.slice(0, -1)), false],
    ['a non-ASCII value', withHeader('é'), false],
    ['no such header', { headers: {} }, false],
    ['no headers at all', {}, false],
  ])('%s', (_name, event, isAuthorized) => {
    expect(load({ events: [event] }).results).toEqual([{ isAuthorized }]);
  });

  test('white space around the stored secret is part of it', () => {
    const answer = { status: 200, body: JSON.stringify({ SecretString: ` ${SECRET}` }) };
    const { results } = load({ answer, events: [withHeader(` ${SECRET}`), withHeader(SECRET)] });
    expect(results).toEqual([{ isAuthorized: true }, { isAuthorized: false }]);
  });
});

describe('origin-verify authorizer: one retry, for a network failure only', () => {
  const good = { status: 200, body: JSON.stringify({ SecretString: SECRET }) };

  test.each(['connect', 'read'] as const)('a first request that fails at %s is sent once more', (at) => {
    const run = load({ answer: { ...good, raises: 'reset', at, times: 1 }, events: [withHeader(SECRET), withHeader('x')] });
    expect(run.error).toBeNull();
    expect(run.requestsAtLoad).toBe(2);
    expect(run.results).toEqual([{ isAuthorized: true }, { isAuthorized: false }]);
  });

  test('a second failure is final', () => {
    const run = load({ answer: { ...good, raises: 'reset', at: 'connect' } });
    expect(run.requestsAtLoad).toBe(2);
    expect(run.hasExpected).toBe(false);
  });

  test.each([400, 500])('an HTTP %i answer is not retried', (status) => {
    const run = load({ answer: { status, body: '{}' } });
    expect(run.requestsAtLoad).toBe(1);
    expect(run.hasExpected).toBe(false);
  });
});

describe('origin-verify authorizer: fails closed', () => {
  const ok = (body: unknown) => ({ status: 200, body: JSON.stringify(body) });
  const FAILURES: [string, Answer][] = [
    ['400 (access denied)', { status: 400, body: `{"__type":"AccessDeniedException","SecretString":"${SECRET}"}` }],
    ['500', { status: 500, body: SECRET }],
    ['a 2xx that is not 200', { status: 204, body: JSON.stringify({ SecretString: SECRET }) }],
    ['a redirect', { status: 302, body: JSON.stringify({ SecretString: SECRET }) }],
    ['an answer that is not JSON', { status: 200, body: `<html>${SECRET}` }],
    ['a cut-off answer', { status: 200, body: `{"SecretString":"${SECRET}` }],
    ['an empty answer', { status: 200, body: '' }],
    ['a JSON answer that is no object', ok([SECRET])],
    ['no SecretString', ok({ SecretBinary: SECRET })],
    ['a null SecretString', ok({ SecretString: null })],
    ['a SecretString that is no string', ok({ SecretString: [SECRET] })],
    ['an empty SecretString', ok({ SecretString: '' })],
    ['a blank SecretString', ok({ SecretString: ' \n' })],
    ['a connection that fails', { raises: `timed out ${SECRET}`, at: 'connect' }],
    ['an answer that times out', { status: 200, raises: `timed out ${SECRET}`, at: 'read' }],
  ];

  test.each(FAILURES)('%s fails the load, leaves no expected value and logs no secret', (_name, answer) => {
    const run = load({ answer });
    expect(run.error).toContain('RuntimeError: origin-verify secret not read');
    expect(run.hasExpected).toBe(false);
    const signature = /Signature=([0-9a-f]{64})/.exec(run.connections[0].requests[0].headers.authorization)?.[1];
    for (const hidden of [
      SECRET,
      signature,
      LAMBDA_CASE.env.AWS_ACCESS_KEY_ID,
      LAMBDA_CASE.env.AWS_SECRET_ACCESS_KEY,
      LAMBDA_CASE.env.AWS_SESSION_TOKEN,
    ]) {
      expect(hidden).toBeTruthy();
      expect(run.error).not.toContain(hidden);
    }
  });

  test.each(['AWS_REGION', 'AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'ORIGIN_VERIFY_SECRET_ARN'])(
    'a missing %s fails the load before any request',
    (name) => {
      const env = Object.fromEntries(Object.entries(LAMBDA_CASE.env).filter(([key]) => key !== name));
      const run = load({ env });
      expect(run.error).toContain('RuntimeError: origin-verify secret not read');
      expect(run.hasExpected).toBe(false);
      expect(run.requestsAtLoad).toBe(0);
    },
  );
});

describe('origin-verify authorizer: unchanged properties', () => {
  test('the handler compares the origin-verify header with hmac.compare_digest', () => {
    const { handler } = inlineCode();
    expect(ORIGIN_VERIFY_HEADER).toBe('x-origin-verify');
    expect(handler).toMatch(new RegExp(`\\.get\\(\\s*['"]${ORIGIN_VERIFY_HEADER}['"]`));
    expect(handler).toContain('hmac.compare_digest(');
  });

  test('the handler returns a simple isAuthorized response', () => {
    const { handler } = inlineCode();
    expect(handler).toMatch(/return\s*\{\s*['"]isAuthorized['"]\s*:/);
  });

  test('runs on python3.15 with 128 MB, 5 s and handler index.handler', () => {
    const p = props(authorizerFn);
    expect(p.Runtime).toBe('python3.15');
    expect(p.MemorySize).toBe(128);
    expect(p.Timeout).toBe(5);
    expect(p.Handler).toBe('index.handler');
  });

  test('its source fits the 4,096 characters CloudFormation allows inline', () => {
    expect(shippedSource().length).toBeLessThanOrEqual(4096);
  });

  test('runs outside the VPC', () => {
    expect(props(authorizerFn).VpcConfig).toBeUndefined();
  });

  test('its environment carries ORIGIN_VERIFY_SECRET_ARN', () => {
    const env = (props(authorizerFn).Environment as { Variables?: Record<string, unknown> } | undefined)?.Variables;
    expect(env).toBeDefined();
    expect(env).toHaveProperty('ORIGIN_VERIFY_SECRET_ARN');
  });

  test('the HTTP API authorizer is a REQUEST authorizer on the origin-verify header', () => {
    const p = props(httpAuthorizer);
    expect(p.AuthorizerType).toBe('REQUEST');
    expect(p.IdentitySource).toEqual([`$request.header.${ORIGIN_VERIFY_HEADER}`]);
  });

  test('the HTTP API authorizer uses simple responses and a 5-minute results cache', () => {
    const p = props(httpAuthorizer);
    expect(p.EnableSimpleResponses).toBe(true);
    expect(p.AuthorizerResultTtlInSeconds).toBe(300);
  });
});
