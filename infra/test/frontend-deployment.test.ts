/**
 * INFRA-002: the frontend bucket gets a deployment path.
 *
 * `CdnStack` serves `frontendBucket` through CloudFront but nothing ever puts
 * a file in it, so a deploy produces a correct, empty site. The fix is an
 * `aws-s3-deployment` `BucketDeployment` of `frontend/dist`, gated behind a
 * CDK context flag that defaults OFF -- `frontend/dist` is gitignored, and CI
 * synthesizes on a clean checkout where `Source.asset()` would throw.
 *
 * Everything here asserts against the synthesized template, never the
 * construct objects.
 */
import * as fs from 'fs';
import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import { loadConfig } from '../lib/config';
import {
  DOMAIN_MODES,
  DOMAIN_MODES_DEPLOYING,
  FRONTEND_DIST,
  STACK_NAMES,
  cdkJsonContext,
  cleanupFrontendDist,
  ensureFrontendDist,
  resourcesOfType,
  synthFanwire,
  CfnResource,
} from './helpers';

const DEPLOYMENT_TYPE = 'Custom::CDKBucketDeployment';

const cdn = (overrides: Record<string, unknown> = {}) => synthFanwire(overrides).json(STACK_NAMES.cdn);
const deployments = (overrides: Record<string, unknown> = {}) =>
  resourcesOfType(cdn(overrides), DEPLOYMENT_TYPE);

/** The deployment that uploads `file`, or a failed expectation naming what was found instead. */
function deploymentOf(file: string, overrides: Record<string, unknown>): [id: string, resource: CfnResource] {
  const found = Object.entries(deployments(overrides)).filter(([, r]) => selects(r, file));
  expect({ file, uploadedBy: found.length }).toEqual({ file, uploadedBy: 1 });
  return found[0]!;
}

/** `aws s3 sync`'s filters as the handler passes them: excludes, then includes, and the last match wins. */
function selects(deployment: CfnResource, file: string): boolean {
  const { Exclude = [], Include = [] } = (deployment.Properties ?? {}) as { Exclude?: string[]; Include?: string[] };
  const matches = (pattern: string) =>
    new RegExp(`^${pattern.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*')}$`).test(file);
  return Include.some(matches) || !Exclude.some(matches);
}

const cacheControl = (r: CfnResource) =>
  (r.Properties?.SystemMetadata as Record<string, string> | undefined)?.['cache-control'];

const HASHED = 'assets/index-DKkEEKG5.js';
const FIXED_NAMES = ['favicon.ico', 'favicon.svg', 'apple-touch-icon.png', 'manifest.webmanifest', 'og-image.png'];

beforeAll(() => {
  ensureFrontendDist();
});
afterAll(() => {
  cleanupFrontendDist();
});

describe('the deployFrontend flag is off unless asked for (criterion 1)', () => {
  test('cdk.json does not carry deployFrontend, so a bare `cdk synth` leaves it unset', () => {
    // The whole design rests on this: CI synthesizes with no frontend build,
    // and `Source.asset('frontend/dist')` would throw at synth time.
    expect(Object.keys(cdkJsonContext())).not.toContain('deployFrontend');
  });

  test('with the context key unset, Fanwire-Cdn has no bucket deployment', () => {
    expect(Object.keys(deployments({}))).toEqual([]);
  });

  test.each(Object.entries(DOMAIN_MODES))(
    'with the context key unset (%s): no bucket deployment',
    (_mode, overrides) => {
      expect(overrides.deployFrontend).toBeUndefined();
      expect(Object.keys(deployments(overrides))).toEqual([]);
    },
  );

  test.each(Object.entries(DOMAIN_MODES))(
    'with the context key unset (%s): still synthesizes clean, no lookups, no errors',
    (_mode, overrides) => {
      const synth = synthFanwire(overrides);
      expect(synth.assembly.manifest.missing ?? []).toEqual([]);
      const errors = synth.assembly.stacks.flatMap((s) =>
        s.messages.filter((m) => m.level === 'error').map((m) => `${s.stackName} ${m.id}: ${String(m.entry.data)}`),
      );
      expect(errors).toEqual([]);
    },
  );

  test('no bucket deployment resource exists in ANY stack while the flag is off', () => {
    const synth = synthFanwire({});
    const found = synth
      .stackNames()
      .flatMap((name) => Object.keys(resourcesOfType(synth.json(name), DEPLOYMENT_TYPE)).map((id) => `${name}/${id}`));
    expect(found).toEqual([]);
  });
});

describe.each(Object.entries(DOMAIN_MODES_DEPLOYING))('deployFrontend=true (%s)', (_mode, overrides) => {
  const all = () => Object.values(deployments(overrides));

  test('it deploys the built SPA, not an empty asset (criterion 2)', () => {
    expect(all().length).toBeGreaterThan(0);
    for (const { Properties: props = {} } of all()) {
      expect(props.SourceObjectKeys).toEqual([expect.stringMatching(/^[0-9a-f]{64}\.zip$/)]);
      expect(props.SourceBucketNames).toEqual([expect.stringContaining('cdk-')]);
    }
  });

  test('its destination is the frontend bucket, never the public-media bucket (criterion 3)', () => {
    for (const { Properties: props = {} } of all()) {
      // The frontend bucket is imported into CdnStack, so the destination name
      // renders as an Fn::Select/Fn::Split over Fanwire-Storage's exported ARN
      // rather than a Ref to a local bucket.
      const destination = JSON.stringify(props.DestinationBucketName);
      expect(destination).toContain('FrontendBucket');
      expect(destination).not.toContain('PublicMediaBucket');
      expect(destination).not.toContain('QuarantineBucket');
    }
  });

  test('a browser keeps a hashed file for a year without asking again', () => {
    const [, assets] = deploymentOf(HASHED, overrides);
    expect(cacheControl(assets)).toBe('public, max-age=31536000, immutable');
  });

  test('a browser asks for index.html on every visit; the edge keeps it for a day, as without the header', () => {
    const [, index] = deploymentOf('index.html', overrides);
    expect(cacheControl(index)).toBe('public, max-age=0, s-maxage=86400, must-revalidate');
  });

  test.each(FIXED_NAMES)('a browser keeps %s, whose name never changes, for a day', (file) => {
    expect(cacheControl(deploymentOf(file, overrides)[1])).toBe('public, max-age=86400');
  });

  test('index.html is uploaded last, so it never names a file that is not there yet', () => {
    const [indexId, index] = deploymentOf('index.html', overrides);
    const others = Object.keys(deployments(overrides)).filter((id) => id !== indexId);
    expect(others.length).toBeGreaterThan(0);
    expect(index.DependsOn).toEqual(expect.arrayContaining(others));
  });

  test('no deployment deletes a hashed file: a page opened before the deploy still loads its chunks', () => {
    const pruning = all().filter((r) => r.Properties?.Prune !== false);
    expect(pruning.filter((r) => selects(r, HASHED))).toEqual([]);
    // A file with a fixed name that left the build is still removed.
    expect(pruning.some((r) => selects(r, 'retired.txt'))).toBe(true);
  });

  test('the last deployment invalidates this distribution at /*, so a redeploy is not served from cache (criterion 4)', () => {
    const distributionIds = Object.keys(resourcesOfType(cdn(overrides), 'AWS::CloudFront::Distribution'));
    expect(distributionIds).toHaveLength(1);
    const [indexId, index] = deploymentOf('index.html', overrides);
    expect(index.Properties?.DistributionPaths).toEqual(['/*']);
    expect(index.Properties?.DistributionId).toEqual({ Ref: distributionIds[0] });
    // Earlier, it would refill the edge with the old index.html.
    for (const [id, r] of Object.entries(deployments(overrides))) {
      if (id !== indexId) expect(r.Properties?.DistributionId).toBeUndefined();
    }
  });

  test('it still synthesizes clean: no lookups, no error annotations', () => {
    const synth = synthFanwire(overrides);
    expect(synth.assembly.manifest.missing ?? []).toEqual([]);
    const errors = synth.assembly.stacks.flatMap((s) =>
      s.messages.filter((m) => m.level === 'error').map((m) => `${s.stackName} ${m.id}: ${String(m.entry.data)}`),
    );
    expect(errors).toEqual([]);
  });
});

describe('loadConfig exposes the flag (criterion 5)', () => {
  const configWith = (overrides: Record<string, unknown>) =>
    loadConfig(new cdk.App({ context: { ...cdkJsonContext(), ...overrides } }).node);

  test('absent means false, and it is a boolean, not a truthy string', () => {
    const value: unknown = configWith({ deployFrontend: undefined }).deployFrontend;
    expect(typeof value).toBe('boolean');
    expect(value).toBe(false);
  });

  test('a real boolean true is accepted', () => {
    expect(configWith({ deployFrontend: true }).deployFrontend).toBe(true);
  });

  test('`-c deployFrontend=true` arrives as the string "true" and must still turn it on', () => {
    // This is the documented deploy command; a boolean-only reader would make
    // it silently do nothing.
    expect(configWith({ deployFrontend: 'true' }).deployFrontend).toBe(true);
  });

  test.each([['false'], [''], ['0'], ['no']])('%p does not turn it on', (raw) => {
    expect(configWith({ deployFrontend: raw }).deployFrontend).toBe(false);
  });
});

describe('the frontend/dist fixture', () => {
  test('exists while these tests run (otherwise Source.asset would throw at synth)', () => {
    expect(FRONTEND_DIST).toBe(path.resolve(__dirname, '..', '..', 'frontend', 'dist'));
    expect(fs.existsSync(FRONTEND_DIST)).toBe(true);
    expect(fs.readdirSync(FRONTEND_DIST).length).toBeGreaterThan(0);
  });
});
