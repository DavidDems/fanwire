import { ORIGIN_VERIFY_HEADER } from '../lib/app-stack';
import { CfnResource, STACK_NAMES, resourcesOfType, synthFanwire } from './helpers';

/**
 * INFRA-013: the origin-verify authorizer reads its secret while the function
 * loads (Lambda init), not inside its first call, so a cold API call stops
 * waiting ~2 s on a 128 MB handler building a boto3 client
 * (wiki/GeneralContext/Architecture/cold-start-load-baseline.md cause 1).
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

/** The inline Python source, split at the `def handler(` line. */
function inlineCode(): { moduleLevel: string; handler: string } {
  const code = (props(authorizerFn).Code as { ZipFile?: unknown } | undefined)?.ZipFile;
  if (typeof code !== 'string') throw new Error('OriginVerifyAuthorizer has no inline Code.ZipFile string');
  const lines = code.split('\n');
  const at = lines.findIndex((l) => l.startsWith('def handler('));
  if (at < 0) throw new Error('inline code has no top-level `def handler(` line');
  return { moduleLevel: lines.slice(0, at).join('\n'), handler: lines.slice(at).join('\n') };
}

describe('origin-verify authorizer: secret read at init (INFRA-013)', () => {
  test('module level creates the Secrets Manager client before def handler', () => {
    const { moduleLevel } = inlineCode();
    expect(moduleLevel).toMatch(/boto3\.client\(\s*['"]secretsmanager['"]/);
  });

  test('module level calls get_secret_value with the ORIGIN_VERIFY_SECRET_ARN environment variable', () => {
    const { moduleLevel } = inlineCode();
    expect(moduleLevel).toMatch(
      /get_secret_value\(\s*SecretId\s*=\s*os\.environ\[\s*['"]ORIGIN_VERIFY_SECRET_ARN['"]\s*\]/,
    );
  });

  test('the module-level read is not hidden inside another function', () => {
    const { moduleLevel } = inlineCode();
    expect(moduleLevel).not.toMatch(/\bdef /);
  });

  test('the handler makes no AWS call', () => {
    const { handler } = inlineCode();
    expect(handler).not.toContain('boto3');
    expect(handler).not.toContain('get_secret_value');
  });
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
