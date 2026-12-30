import * as fs from 'fs';
import * as path from 'path';
import { Match } from 'aws-cdk-lib/assertions';
import * as cxapi from 'aws-cdk-lib/cx-api';
import { DOMAIN_MODES, STACK_NAMES, resourcesOfType, synthFanwire, CfnResource } from './helpers';

const synth = () => synthFanwire();
const tpl = () => synth().template(STACK_NAMES.app);
const raw = () => synth().json(STACK_NAMES.app);
const functions = () => resourcesOfType(raw(), 'AWS::Lambda::Function');
const imageFunctions = () =>
  Object.entries(functions()).filter(([, f]) => f.Properties?.PackageType === 'Image');

const HANDLERS = {
  api: 'app.main.handler',
  media: 'app.media.lambda_handler.handler',
  notifications: 'app.notifications.lambda_handler.handler',
  // INFRA-003: the migration runner is one more command override on the same
  // image, not another image. See `App stack: migration runner` below.
  migration: 'app.migrate.handler',
  // EVENTS-002: the hand-invoked NBA dataset load, the same pattern again.
  sportsDataLoad: 'app.events.load_handler.handler',
  // EVENTS-008: the daily Kaggle download, outside the VPC; it invokes the load.
  sportsDataRefresh: 'app.events.refresh_handler.handler',
  accountDeletion: 'app.account_deletion_handler.handler',
  // INFRA-011: the predictions batch consumer (PREDICTIONS-006), behind its SQS queue.
  predictionsBatch: 'app.predictions.batch_handler.handler',
} as const;

/**
 * EVENTS-003 retired API-SPORTS: the ingestion function is gone, and with it
 * every consumer of the resources below. INFRA-005 then deleted the resources
 * themselves from the Data and Messaging stacks (see data-stack.test.ts,
 * messaging-stack.test.ts and api-sports-retired.test.ts). Matched as
 * fragments of their logical ids, which is how both a same-stack Ref and a
 * cross-stack Fn::ImportValue name them.
 */
const RETIRED_INGESTION_HANDLER = 'app.events.lambda_handler.handler';
const RETIRED_RESOURCE_IDS = ['ApiSportsKey', 'LiveScoreCacheTable', 'IdempotencyTable', 'IngestionRetry'] as const;
const RETIRED_ENV_VARS = [
  'API_SPORTS_KEY',
  'API_SPORTS_SECRET_ARN',
  'API_SPORTS_BASE_URL',
  'IDEMPOTENCY_TABLE_NAME',
  'LIVE_SCORE_CACHE_TABLE_NAME',
] as const;

/** The functions that connect to RDS: everything on the image but the refresh (EVENTS-008). */
const DATABASE_FUNCTIONS = [
  'api',
  'media',
  'notifications',
  'accountDeletion',
  'migration',
  'sportsDataLoad',
  'predictionsBatch',
] as const;

function fn(kind: keyof typeof HANDLERS): [string, CfnResource] {
  const hit = imageFunctions().find(([, f]) =>
    JSON.stringify((f.Properties?.ImageConfig as { Command?: string[] })?.Command) === JSON.stringify([HANDLERS[kind]]),
  );
  if (!hit) throw new Error(`no function for ${kind}`);
  return hit;
}

const roleOf = (f: CfnResource) => (f.Properties?.Role as { 'Fn::GetAtt': [string, string] })['Fn::GetAtt'][0];

/** Every AWS::IAM::Policy statement attached to a role, flattened. */
function statementsForRole(roleId: string): Record<string, unknown>[] {
  const inline = (resourcesOfType(raw(), 'AWS::IAM::Role')[roleId]?.Properties?.Policies ?? []) as
    { PolicyDocument: { Statement: Record<string, unknown>[] } }[];
  const attached = Object.values(resourcesOfType(raw(), 'AWS::IAM::Policy'))
    .filter((p) => ((p.Properties?.Roles ?? []) as { Ref?: string }[]).some((role) => role.Ref === roleId))
    .flatMap((p) => (p.Properties?.PolicyDocument as { Statement: Record<string, unknown>[] }).Statement);
  return [...inline.flatMap((policy) => policy.PolicyDocument.Statement), ...attached];
}
const actionsForRole = (roleId: string) =>
  statementsForRole(roleId).flatMap((s) => (Array.isArray(s.Action) ? s.Action : [s.Action]) as string[]);
const envOf = (f: CfnResource) => (f.Properties?.Environment as { Variables: Record<string, unknown> }).Variables;

/** How Fanwire-App names a Fanwire-Messaging value: an import of the export whose Value is `value`. */
function messagingImport(value: unknown): { 'Fn::ImportValue': unknown } {
  const outputs = Object.values(synth().json(STACK_NAMES.messaging).Outputs ?? {}) as {
    Value: unknown;
    Export?: { Name: unknown };
  }[];
  const out = outputs.find((o) => JSON.stringify(o.Value) === JSON.stringify(value) && o.Export?.Name !== undefined);
  if (!out) throw new Error(`Fanwire-Messaging exports no ${JSON.stringify(value)}`);
  return { 'Fn::ImportValue': out.Export!.Name };
}

/** A Fanwire-Messaging queue's logical id, by its `purpose` tag. */
function messagingQueueId(purpose: string): string {
  const hit = Object.entries(resourcesOfType(synth().json(STACK_NAMES.messaging), 'AWS::SQS::Queue')).find(([, q]) =>
    JSON.stringify(q.Properties?.Tags ?? []).includes(`"Value":"${purpose}"`),
  );
  if (!hit) throw new Error(`no queue tagged purpose=${purpose}`);
  return hit[0];
}

const queueArnImport = (purpose: string) => messagingImport({ 'Fn::GetAtt': [messagingQueueId(purpose), 'Arn'] });

function postEventBusId(): string {
  const ids = Object.keys(resourcesOfType(synth().json(STACK_NAMES.messaging), 'AWS::Events::EventBus'));
  expect(ids).toHaveLength(1);
  return ids[0]!;
}
const postEventBusNameImport = () => messagingImport({ Ref: postEventBusId() });
const postEventBusArnImport = () => messagingImport({ 'Fn::GetAtt': [postEventBusId(), 'Arn'] });

/** The one PublishDomainEvents statement every publisher holds: events:PutEvents on PostEventBus. */
const publishDomainEvents = () => ({
  Sid: 'PublishDomainEvents',
  Effect: 'Allow',
  Action: 'events:PutEvents',
  Resource: postEventBusArnImport(),
});

describe('App stack: one shared Lambda image', () => {
  test('exactly one Docker image asset in the whole app', () => {
    const images = synth()
      .assembly.artifacts.filter((a): a is cxapi.AssetManifestArtifact => a instanceof cxapi.AssetManifestArtifact)
      .flatMap((a) => Object.keys(a.contents.dockerImages ?? {}));
    expect(new Set(images).size).toBe(1);
  });

  test('built from the repo root with docker/backend.Dockerfile, target `lambda`', () => {
    const [manifest] = synth()
      .assembly.artifacts.filter((a): a is cxapi.AssetManifestArtifact => a instanceof cxapi.AssetManifestArtifact)
      .filter((a) => Object.keys(a.contents.dockerImages ?? {}).length > 0);
    const [image] = Object.values(manifest!.contents.dockerImages ?? {});
    expect(image?.source.dockerFile).toBe('docker/backend.Dockerfile');
    expect(image?.source.dockerBuildTarget).toBe('lambda');
    expect(image?.source.platform).toBe('linux/amd64');
  });

  test('staged build context is only what the Dockerfile needs (no node_modules, .git, frontend, infra)', () => {
    const [manifest] = synth()
      .assembly.artifacts.filter((a): a is cxapi.AssetManifestArtifact => a instanceof cxapi.AssetManifestArtifact)
      .filter((a) => Object.keys(a.contents.dockerImages ?? {}).length > 0);
    const [image] = Object.values(manifest!.contents.dockerImages ?? {});
    const dir = path.join(synth().assembly.directory, image!.source.directory!);
    // CDK always stages .dockerignore alongside the context (Docker reads it at build time)
    expect(fs.readdirSync(dir).sort()).toEqual(['.dockerignore', 'backend', 'docker']);
    expect(fs.readdirSync(path.join(dir, 'docker'))).toEqual(['backend.Dockerfile']);
    for (const entry of fs.readdirSync(path.join(dir, 'backend'))) {
      expect(['alembic', 'alembic.ini', 'app', 'pyproject.toml', 'tests']).toContain(entry);
    }
    const walk = (d: string): string[] =>
      fs.readdirSync(d, { withFileTypes: true }).flatMap((e) =>
        e.isDirectory() ? [e.name, ...walk(path.join(d, e.name))] : [e.name],
      );
    const names = walk(dir);
    for (const banned of ['node_modules', '.git', '__pycache__', '.venv', 'cdk.out']) expect(names).not.toContain(banned);
  });

  // INFRA-011 (deliberate change): seven -> eight, PredictionsBatch.
  test('eight image functions share one image URI; each overrides only its command', () => {
    expect(imageFunctions()).toHaveLength(8);
    const uris = new Set(imageFunctions().map(([, f]) => JSON.stringify((f.Properties?.Code as { ImageUri: unknown }).ImageUri)));
    expect(uris.size).toBe(1);
    for (const kind of Object.keys(HANDLERS) as (keyof typeof HANDLERS)[]) expect(fn(kind)).toBeDefined();
  });
});

describe('App stack: functions', () => {
  test('every function has its own role (security.md: no shared app role)', () => {
    const roles = Object.values(functions()).map(roleOf);
    expect(new Set(roles).size).toBe(roles.length);
  });

  test('every function logs to an explicit log group with finite retention (no logRetention custom resource)', () => {
    const groups = resourcesOfType(raw(), 'AWS::Logs::LogGroup');
    for (const f of Object.values(functions())) {
      const ref = JSON.stringify((f.Properties?.LoggingConfig as { LogGroup: unknown })?.LogGroup);
      const id = Object.keys(groups).find((g) => ref.includes(`"${g}"`));
      expect(id).toBeDefined();
      // The Migration group never expires (ADR 0044); every other keeps 30 days.
      if (f === fn('migration')[1]) continue;
      expect(groups[id!]?.Properties?.RetentionInDays).toBe(30);
    }
    tpl().resourceCountIs('Custom::LogRetention', 0);
  });

  test('the Migration log group never expires and is retained; it answers "which revisions ran?" (ADR 0044)', () => {
    const groups = resourcesOfType(raw(), 'AWS::Logs::LogGroup');
    const [, migration] = fn('migration');
    const ref = JSON.stringify((migration.Properties?.LoggingConfig as { LogGroup: unknown }).LogGroup);
    const id = Object.keys(groups).find((g) => ref.includes(`"${g}"`));
    expect(id).toBeDefined();
    expect(groups[id!]?.Properties?.RetentionInDays).toBeUndefined();
    expect(groups[id!]?.DeletionPolicy).toBe('Retain');
    expect(groups[id!]?.UpdateReplacePolicy).toBe('Retain');
  });

  test('the Migration function has a fixed name, so the deploy role can be granted lambda:InvokeFunction on exactly it', () => {
    expect(fn('migration')[1].Properties?.FunctionName).toBe('Fanwire-App-Migration');
  });

  test('every backend function but the refresh runs in the app subnets with the Lambda SG; env encrypted with the CMK', () => {
    for (const [id, f] of imageFunctions()) {
      expect(f.Properties?.KmsKeyArn).toBeDefined();
      if (id === fn('sportsDataRefresh')[0]) continue; // EVENTS-008: outside the VPC, pinned below
      const vpc = f.Properties?.VpcConfig as { SubnetIds: unknown[]; SecurityGroupIds: unknown[] };
      expect(vpc.SubnetIds).toHaveLength(2);
      expect(vpc.SecurityGroupIds).toHaveLength(1);
      expect(f.Properties?.KmsKeyArn).toBeDefined();
    }
  });

  test('no function environment holds a database URL, a password or a secret dynamic reference (ADR 0045)', () => {
    for (const [id, f] of Object.entries(functions())) {
      const env = (f.Properties?.Environment as { Variables?: Record<string, unknown> } | undefined)?.Variables ?? {};
      const text = JSON.stringify(env);
      expect({ id, names: Object.keys(env) }).toEqual({ id, names: expect.not.arrayContaining(['DATABASE_URL']) });
      expect({ id, text }).toEqual({ id, text: expect.not.stringMatching(/resolve:secretsmanager|postgresql|password/i) });
    }
  });

  test('every database function is told where the credentials are, never what they are (ADR 0045)', () => {
    for (const kind of DATABASE_FUNCTIONS) {
      const env = envOf(fn(kind)[1]);
      expect({ kind, arn: JSON.stringify(env.DATABASE_SECRET_ARN) }).toEqual({
        kind,
        arn: expect.stringContaining('Fn::ImportValue'),
      });
      expect(env.DATABASE_HOST).toBeDefined();
      expect(env.DATABASE_PORT).toBeDefined();
      expect(env.DATABASE_NAME).toBe('fanwire');
    }
  });

  test('API function env lines up with app.settings.Settings and the Cognito verifier', () => {
    const env = envOf(fn('api')[1]);
    expect(env).toEqual(
      expect.objectContaining({
        COGNITO_REGION: 'ca-central-1',
        COGNITO_USER_POOL_ID: expect.anything(),
        COGNITO_APP_CLIENT_ID: expect.anything(),
        MEDIA_QUARANTINE_BUCKET: expect.anything(),
        MEDIA_PUBLIC_BUCKET: expect.anything(),
        POST_EVENT_BUS_NAME: expect.anything(),
      }),
    );
  });

  test('origin-verify authorizer: small zip function outside the VPC', () => {
    const others = Object.values(functions()).filter((f) => f.Properties?.PackageType !== 'Image');
    expect(others).toHaveLength(1);
    expect(others[0]?.Properties?.Runtime).toBe('python3.15');
    expect(others[0]?.Properties?.VpcConfig).toBeUndefined();
  });
});

describe('App stack: least privilege', () => {
  test.each(RETIRED_RESOURCE_IDS)('no IAM policy or role in this stack references %s (EVENTS-003)', (id) => {
    const iam = [
      ...Object.entries(resourcesOfType(raw(), 'AWS::IAM::Policy')),
      ...Object.entries(resourcesOfType(raw(), 'AWS::IAM::Role')),
    ];
    // Guard against a vacuous pass: the stack does have policies to look through.
    expect(iam.length).toBeGreaterThan(0);
    const offenders = iam.filter(([, r]) => JSON.stringify(r.Properties).includes(id)).map(([logicalId]) => logicalId);
    expect(offenders).toEqual([]);
  });

  test.each(RETIRED_RESOURCE_IDS)('nothing in the App stack template names %s any more (EVENTS-003)', (id) => {
    expect(JSON.stringify(raw())).not.toContain(id);
  });

  test('API role: presign quarantine uploads, delete account media, PutEvents; no live-score cache', () => {
    const actions = actionsForRole(roleOf(fn('api')[1]));
    expect(actions).toEqual(expect.arrayContaining(['s3:PutObject', 's3:DeleteObject', 'cognito-idp:AdminDeleteUser', 'events:PutEvents']));
    expect(actions.filter((a) => a.startsWith('dynamodb:'))).toEqual([]);
    expect(statementsForRole(roleOf(fn('api')[1])).map((st) => st.Sid)).not.toContain('LiveScoreCache');
  });

  test('account deletion and recovery grants are scoped to the two media buckets and this user pool', () => {
    const statements = statementsForRole(roleOf(fn('api')[1]));
    const exportedArn = (stackName: string, resourceType: string, prefix: string) => {
      const template = synth().json(stackName);
      const ids = Object.keys(resourcesOfType(template, resourceType)).filter((id) => id.startsWith(prefix));
      expect(ids).toHaveLength(1);
      const outputs = Object.values(template.Outputs ?? {}) as { Value: unknown; Export?: { Name: unknown } }[];
      const output = outputs.find((item) =>
        JSON.stringify(item.Value) === JSON.stringify({ 'Fn::GetAtt': [ids[0], 'Arn'] }),
      );
      expect(output?.Export?.Name).toBeDefined();
      return { 'Fn::ImportValue': output!.Export!.Name };
    };
    // Compare complete resource sets; a correct ARN beside an unrelated ARN
    // must fail. Permit grouping actions or splitting equivalent statements.
    const resourcesFor = (action: string) => statements
      .filter((st) => (Array.isArray(st.Action) ? st.Action : [st.Action]).includes(action))
      .flatMap((st) => Array.isArray(st.Resource) ? st.Resource : [st.Resource])
      .map((resource) => JSON.stringify(resource))
      .sort();
    const bucketObjects = ['QuarantineBucket', 'PublicMediaBucket'].map((prefix) => ({
      'Fn::Join': ['', [exportedArn(STACK_NAMES.storage, 'AWS::S3::Bucket', prefix), '/*']],
    }));
    expect(resourcesFor('s3:DeleteObject')).toEqual(bucketObjects.map((arn) => JSON.stringify(arn)).sort());
    expect(resourcesFor('cognito-idp:AdminDeleteUser')).toEqual([
      JSON.stringify(exportedArn(STACK_NAMES.auth, 'AWS::Cognito::UserPool', 'UserPool')),
    ]);
    // Recovery resolves the verified account and revokes refresh sessions.
    // Each action must have exactly the pool ARN, with no extra resource or
    // duplicate grant hidden beside it; deletion and media grants stay pinned.
    for (const action of ['cognito-idp:AdminGetUser', 'cognito-idp:AdminUserGlobalSignOut']) {
      const grants = statements.filter((st) => (Array.isArray(st.Action) ? st.Action : [st.Action]).includes(action));
      expect(grants.length).toBeGreaterThan(0);
      for (const grant of grants) expect(grant.Effect).toBe('Allow');
      expect(resourcesFor(action)).toEqual([
        JSON.stringify(exportedArn(STACK_NAMES.auth, 'AWS::Cognito::UserPool', 'UserPool')),
      ]);
    }
  });

  test('no function sets an API-SPORTS, idempotency or live-score-cache variable (EVENTS-003)', () => {
    expect(envOf(fn('api')[1])).not.toHaveProperty('LIVE_SCORE_CACHE_TABLE_NAME');
    for (const [id, f] of imageFunctions()) {
      const names = Object.keys(envOf(f));
      expect({ id, names }).toEqual({ id, names: names.filter((n) => !(RETIRED_ENV_VARS as readonly string[]).includes(n)) });
    }
  });

  test('media role: read/delete quarantine, write public media, consume the scan-result queue', () => {
    const actions = actionsForRole(roleOf(fn('media')[1]));
    expect(actions).toEqual(
      expect.arrayContaining(['s3:GetObject', 's3:DeleteObject', 's3:PutObject', 'sqs:ReceiveMessage', 'sqs:DeleteMessage']),
    );
  });

  test('notifications role: consume its queue and look up the recipient in Cognito', () => {
    const actions = actionsForRole(roleOf(fn('notifications')[1]));
    expect(actions).toEqual(expect.arrayContaining(['sqs:ReceiveMessage', 'cognito-idp:AdminGetUser']));
    expect(actions).not.toContain('s3:PutObject');
  });

  test('no role in this stack has a managed policy', () => {
    for (const r of Object.values(resourcesOfType(raw(), 'AWS::IAM::Role'))) {
      expect(r.Properties?.ManagedPolicyArns).toBeUndefined();
    }
  });
});

/**
 * ADR 0045: the database functions read the RDS secret from Secrets Manager
 * at cold start, so each holds exactly one narrow read of exactly that secret
 * (and decrypts it with the CMK its environment already uses). Nothing else
 * in the stack may read it.
 */
describe('App stack: database credentials from Secrets Manager (ADR 0045)', () => {
  const asList = (v: unknown): unknown[] => (Array.isArray(v) ? v : [v]);
  const grantsOn = (roleId: string, action: string) =>
    statementsForRole(roleId).filter((st) => (asList(st.Action) as string[]).includes(action));

  test.each(DATABASE_FUNCTIONS)('%s: exactly one GetSecretValue, on exactly the database secret, nothing else in it', (kind) => {
    const f = fn(kind)[1];
    const grants = grantsOn(roleOf(f), 'secretsmanager:GetSecretValue');
    expect(grants).toHaveLength(1);
    const [grant] = grants;
    expect(grant!.Effect).toBe('Allow');
    expect(grant!.Action).toBe('secretsmanager:GetSecretValue');
    expect(grant!.Condition).toBeUndefined();
    // The same ARN the function is told to read, and nothing beside it.
    expect(asList(grant!.Resource)).toEqual([envOf(f).DATABASE_SECRET_ARN]);
    expect(JSON.stringify(grant!.Resource)).not.toContain('*');
  });

  test.each(DATABASE_FUNCTIONS)('%s: kms:Decrypt on the CMK that encrypts the secret, and on nothing else', (kind) => {
    const f = fn(kind)[1];
    const resources = grantsOn(roleOf(f), 'kms:Decrypt').flatMap((st) => asList(st.Resource));
    expect(resources.length).toBeGreaterThan(0);
    for (const r of resources) expect(r).toEqual(f.Properties?.KmsKeyArn);
  });

  test('runtime logins and their IAM readers are separate from migration', () => {
    const data = synth().json(STACK_NAMES.data);
    const entries = Object.entries(resourcesOfType(data, 'AWS::SecretsManager::Secret'));
    const runtime = entries.filter(([, secret]) => {
      const spec = secret.Properties?.GenerateSecretString as { SecretStringTemplate?: string } | undefined;
      return JSON.parse(spec?.SecretStringTemplate ?? '{}').username === 'fanwire_runtime';
    });
    expect(runtime).toHaveLength(1);
    const outputs = Object.values(data.Outputs ?? {}) as { Value: unknown; Export?: { Name: unknown } }[];
    const runtimeExport = outputs.find((output) =>
      JSON.stringify(output.Value) === JSON.stringify({ Ref: runtime[0]![0] }),
    );
    expect(runtimeExport?.Export?.Name).toBeDefined();
    const runtimeArn = { 'Fn::ImportValue': runtimeExport!.Export!.Name };
    const migrationArn = envOf(fn('migration')[1]).DATABASE_SECRET_ARN;
    expect(runtimeArn).not.toEqual(migrationArn);
    for (const kind of DATABASE_FUNCTIONS.filter((kind) => kind !== 'migration')) {
      expect(envOf(fn(kind)[1]).DATABASE_SECRET_ARN).toEqual(runtimeArn);
    }
    const runtimeRoles = DATABASE_FUNCTIONS.filter((kind) => kind !== 'migration').map((kind) => roleOf(fn(kind)[1]));
    for (const [arn, expected] of [[runtimeArn, runtimeRoles], [migrationArn, [roleOf(fn('migration')[1])]]] as const) {
      const readers = Object.keys(resourcesOfType(raw(), 'AWS::IAM::Role')).filter((role) =>
        grantsOn(role, 'secretsmanager:GetSecretValue').some((grant) =>
          asList(grant.Resource).some((resource) => JSON.stringify(resource) === JSON.stringify(arn)),
        ),
      );
      expect(readers.sort()).toEqual([...expected].sort());
    }
  });
});

describe('App stack: triggers', () => {
  test('HTTP API with a throttled $default stage', () => {
    tpl().hasResourceProperties('AWS::ApiGatewayV2::Api', { ProtocolType: 'HTTP' });
    tpl().hasResourceProperties('AWS::ApiGatewayV2::Stage', {
      StageName: '$default',
      AutoDeploy: true,
      DefaultRouteSettings: Match.objectLike({ ThrottlingBurstLimit: Match.anyValue(), ThrottlingRateLimit: Match.anyValue() }),
      AccessLogSettings: Match.objectLike({ DestinationArn: Match.anyValue() }),
    });
  });

  test('the access log holds times and a request id, never an address or a caller (ADR 0062)', () => {
    const [stage] = Object.values(resourcesOfType(raw(), 'AWS::ApiGatewayV2::Stage'));
    const settings = stage!.Properties?.AccessLogSettings as { Format: string };
    expect(JSON.parse(settings.Format)).toEqual({
      request_id: '$context.requestId',
      status: '$context.status',
      total_ms: '$context.responseLatency',
      lambda_ms: '$context.integrationLatency',
      bytes: '$context.responseLength',
    });
  });

  test('one rule keeps an Api container warm: GET /health every five minutes, no retries (ADR 0062)', () => {
    const [apiId] = fn('api');
    const rules = Object.values(resourcesOfType(raw(), 'AWS::Events::Rule')).filter((r) =>
      JSON.stringify(r.Properties?.Targets).includes(`"${apiId}"`),
    );
    expect(rules).toHaveLength(1);
    expect(rules[0]!.Properties?.ScheduleExpression).toBe('rate(5 minutes)');
    const targets = rules[0]!.Properties?.Targets as { Arn: unknown; Input: string; RetryPolicy: unknown }[];
    expect(targets).toHaveLength(1);
    expect(targets[0]!.Arn).toEqual({ 'Fn::GetAtt': [apiId, 'Arn'] });
    expect(targets[0]!.RetryPolicy).toEqual({ MaximumRetryAttempts: 0 });
    // The shape of an HTTP API event, which Mangum needs to answer it. It carries no
    // gateway request id and no credentials.
    expect(JSON.parse(targets[0]!.Input)).toEqual({
      version: '2.0',
      rawPath: '/health',
      rawQueryString: '',
      headers: {},
      requestContext: {
        http: { method: 'GET', path: '/health', protocol: 'HTTP/1.1', sourceIp: '127.0.0.1' },
        stage: '$default',
      },
      isBase64Encoded: false,
    });
  });

  test('every route requires the origin-verify Lambda authorizer (header identity source, cached)', () => {
    tpl().hasResourceProperties('AWS::ApiGatewayV2::Authorizer', {
      AuthorizerType: 'REQUEST',
      IdentitySource: ['$request.header.x-origin-verify'],
      EnableSimpleResponses: true,
      AuthorizerPayloadFormatVersion: '2.0',
      AuthorizerResultTtlInSeconds: 3600,
    });
    const routes = Object.values(resourcesOfType(raw(), 'AWS::ApiGatewayV2::Route'));
    expect(routes.length).toBeGreaterThan(0);
    for (const r of routes) expect(r.Properties?.AuthorizationType).toBe('CUSTOM');
  });

  test('no ingestion function: nothing runs app.events.lambda_handler (EVENTS-003)', () => {
    const commands = imageFunctions().map(([, f]) => JSON.stringify(f.Properties?.ImageConfig));
    expect(commands.length).toBeGreaterThan(0);
    for (const command of commands) expect(command).not.toContain(RETIRED_INGESTION_HANDLER);
    expect(Object.keys(functions()).filter((id) => id.startsWith('Ingestion'))).toEqual([]);
  });

  test('no ingestion schedule, and no role or policy for one (EVENTS-003)', () => {
    tpl().resourceCountIs('AWS::Scheduler::Schedule', 0);
    const schedulerRoles = Object.entries(resourcesOfType(raw(), 'AWS::IAM::Role'))
      .filter(([, r]) => JSON.stringify(r.Properties?.AssumeRolePolicyDocument).includes('scheduler.amazonaws.com'))
      .map(([id]) => id);
    expect(schedulerRoles).toEqual([]);
    const scheduleIam = [
      ...Object.keys(resourcesOfType(raw(), 'AWS::IAM::Role')),
      ...Object.keys(resourcesOfType(raw(), 'AWS::IAM::Policy')),
    ].filter((id) => id.startsWith('IngestionSchedule'));
    expect(scheduleIam).toEqual([]);
  });

  test('one async invoke config, on the sports data load, no retries; none sends failed runs to a queue (EVENTS-003, EVENTS-008)', () => {
    tpl().resourceCountIs('AWS::Lambda::EventInvokeConfig', 1);
    const [config] = Object.values(resourcesOfType(raw(), 'AWS::Lambda::EventInvokeConfig'));
    expect(config?.Properties?.FunctionName).toEqual({ Ref: fn('sportsDataLoad')[0] });
    expect(config?.Properties?.MaximumRetryAttempts).toBe(0);
    expect(config?.Properties?.DestinationConfig).toBeUndefined();
  });

  // INFRA-011 (deliberate change): 2 -> 3, the predictions mapping.
  test('SQS event source mappings: notifications, media scan results and predictions only', () => {
    const esms = Object.entries(resourcesOfType(raw(), 'AWS::Lambda::EventSourceMapping'));
    expect(esms).toHaveLength(3);
    const targets = esms.map(([, e]) => (e.Properties?.FunctionName as { Ref: string }).Ref).sort();
    expect(targets).toEqual([fn('media')[0], fn('notifications')[0], fn('predictionsBatch')[0]].sort());
    for (const [, e] of esms) expect(e.Properties?.FunctionResponseTypes).toEqual(['ReportBatchItemFailures']);
    expect(esms.map(([id]) => id).filter((id) => id.startsWith('IngestionRetry'))).toEqual([]);
  });
});

/**
 * INFRA-003: the on-demand migration runner.
 *
 * Two things are load-bearing and easy to get wrong, so they are asserted
 * rather than described:
 *
 *  1. It is the SAME image as the api function with a different `cmd`. A
 *     second `DockerImageAsset` is the easy wrong answer -- it doubles the
 *     build, the ECR footprint and the ways the migration code can differ
 *     from the code it migrates for.
 *  2. NOTHING invokes it. Not a rule, not a schedule, not a CloudFormation
 *     custom resource. DDL inside a stack update makes every deploy a schema
 *     change, makes rollback ambiguous, and puts `alembic upgrade head`
 *     inside CloudFormation's timeout semantics. A human runs it once, after
 *     `cdk deploy`. The sweep below is written so that a later "improvement"
 *     wiring it to a trigger fails the build instead of shipping quietly.
 */
describe('App stack: migration runner', () => {
  /** Resource types that can cause a Lambda to be invoked without a human. */
  const INVOKER_TYPES = [
    'AWS::Events::Rule',
    'AWS::Events::Target',
    'AWS::Lambda::EventSourceMapping',
    'AWS::Scheduler::Schedule',
    'AWS::Lambda::Permission',
  ];
  const isInvoker = (type: string) =>
    INVOKER_TYPES.includes(type) ||
    type.startsWith('Custom::') ||
    type === 'AWS::CloudFormation::CustomResource';

  /**
   * Every way a template can name a function declared in the app stack: a
   * same-stack `Ref`/`Fn::GetAtt` quotes the logical id, and a cross-stack
   * reference goes through an auto-generated export whose name embeds it.
   */
  const namesFunction = (resource: CfnResource, logicalId: string) => {
    const s = JSON.stringify(resource);
    return (
      s.includes(`"${logicalId}"`) ||
      s.includes(`ExportsOutputFnGetAtt${logicalId}`) ||
      s.includes(`ExportsOutputRef${logicalId}`)
    );
  };

  /** Every automatic invoker of `logicalId`, across every stack in the assembly. */
  const invokersOf = (logicalId: string): string[] => {
    const s = synth();
    const hits: string[] = [];
    for (const stack of s.stackNames()) {
      for (const [id, r] of Object.entries(s.json(stack).Resources ?? {})) {
        if (isInvoker(r.Type) && namesFunction(r, logicalId)) hits.push(`${stack}/${id} (${r.Type})`);
      }
    }
    return hits;
  };

  const uriOf = (f: CfnResource) => JSON.stringify((f.Properties?.Code as { ImageUri: unknown }).ImageUri);

  test('runs the api function\'s image, byte for byte -- no second image asset', () => {
    const [, migration] = fn('migration');
    const [, api] = fn('api');

    expect(uriOf(migration)).toBe(uriOf(api));
    // and nothing else in the app stack introduced a second one either
    expect(new Set(imageFunctions().map(([, f]) => uriOf(f))).size).toBe(1);
    // asset-manifest level: one docker image in the whole assembly, still
    const images = synth()
      .assembly.artifacts.filter((a): a is cxapi.AssetManifestArtifact => a instanceof cxapi.AssetManifestArtifact)
      .flatMap((a) => Object.keys(a.contents.dockerImages ?? {}));
    expect(new Set(images).size).toBe(1);
  });

  test('overrides the command to the migration handler, not app.main.handler', () => {
    const [, migration] = fn('migration');
    expect(migration.Properties?.PackageType).toBe('Image');
    expect((migration.Properties?.ImageConfig as { Command: string[] }).Command).toEqual([
      'app.migrate.handler',
    ]);
    expect(JSON.stringify(migration.Properties?.ImageConfig)).not.toContain(HANDLERS.api);
  });

  test('nothing in any stack invokes it: no rule, mapping, schedule, permission or custom resource', () => {
    // Positive control FIRST: a negative sweep that cannot see a real invoker
    // proves nothing, so prove it can before trusting the empty result below.
    // Media is invoked by an event source mapping. (Ingestion, which a schedule
    // invoked as well, went with API-SPORTS in EVENTS-003.)
    const mediaInvokers = invokersOf(fn('media')[0]);
    expect(mediaInvokers.join('\n')).toContain('AWS::Lambda::EventSourceMapping');
    // ...and that it does not match a function that simply is not there
    expect(invokersOf('NoSuchFunctionLogicalId')).toEqual([]);

    expect(invokersOf(fn('migration')[0])).toEqual([]);
    // Belt and braces: the app stack has no custom resource at all, so no
    // deploy-time DDL can hide in one.
    expect(Object.values(raw().Resources ?? {}).filter((r) => r.Type.startsWith('Custom::'))).toEqual([]);
  });

  test('nothing in any stack invokes the sports data load either (EVENTS-002)', () => {
    // Same positive control as above, so an empty result means something.
    expect(invokersOf(fn('media')[0]).join('\n')).toContain('AWS::Lambda::EventSourceMapping');
    expect(invokersOf(fn('sportsDataLoad')[0])).toEqual([]);
    // EVENTS-008: the one async invoke config is the load's own, retries off;
    // the refresh's role (an IAM grant, not a trigger) is its only invoker.
    tpl().resourceCountIs('AWS::Lambda::EventInvokeConfig', 1);
  });

  test('the refresh is invoked by exactly one rule, cron(0 9 * * ? *), no retries (EVENTS-008)', () => {
    // Positive control again, so the sweep below can see a rule.
    expect(invokersOf(fn('media')[0]).join('\n')).toContain('AWS::Lambda::EventSourceMapping');
    const [refreshId] = fn('sportsDataRefresh');
    const hits = invokersOf(refreshId).filter((h) => h.includes('AWS::Events::Rule'));
    expect(hits).toHaveLength(1);
    const rules = Object.values(resourcesOfType(raw(), 'AWS::Events::Rule'));
    // AccountDeletionSchedule, the Api's keep-warm rule and the refresh schedule, nothing else
    expect(rules).toHaveLength(3);
    const refreshRules = rules.filter((r) => r.Properties?.ScheduleExpression === 'cron(0 9 * * ? *)');
    expect(refreshRules).toHaveLength(1);
    const targets = refreshRules[0]!.Properties?.Targets as { Arn: unknown; RetryPolicy?: unknown }[];
    expect(targets).toHaveLength(1);
    expect(targets[0]!.Arn).toEqual({ 'Fn::GetAtt': [refreshId, 'Arn'] });
    expect(targets[0]!.RetryPolicy).toEqual({ MaximumRetryAttempts: 0 });
    // the other rules do not target it
    for (const other of rules.filter((r) => r !== refreshRules[0])) {
      expect(JSON.stringify(other.Properties?.Targets)).not.toContain(refreshId);
    }
    // and nothing schedules the load or the migration
    expect(invokersOf(fn('sportsDataLoad')[0])).toEqual([]);
    expect(invokersOf(fn('migration')[0])).toEqual([]);
  });

  test('PredictionsBatch is invoked by its event source mapping and nothing else (INFRA-011)', () => {
    const hits = invokersOf(fn('predictionsBatch')[0]);
    expect(hits).toHaveLength(1);
    expect(hits[0]).toMatch(/^Fanwire-App\/PredictionsTrigger[0-9A-F]{8} \(AWS::Lambda::EventSourceMapping\)$/);
  });

  test('same VPC, app subnets and Lambda security group as the api function (so it can reach RDS)', () => {
    const [, migration] = fn('migration');
    const [, api] = fn('api');

    expect(migration.Properties?.VpcConfig).toBeDefined();
    // equality with the api function, not a hardcoded subnet list: the point
    // is "wherever the api function is", which is where RDS lets it connect from
    expect(migration.Properties?.VpcConfig).toEqual(api.Properties?.VpcConfig);
  });

  test('timeout of at least 300s', () => {
    const [, migration] = fn('migration');

    expect(typeof migration.Properties?.Timeout).toBe('number');
    expect(migration.Properties?.Timeout as number).toBeGreaterThanOrEqual(300);
  });

  /**
   * This asserted `ReservedConcurrentExecutions === 1` until 2026-09-30, when
   * the first real `cdk deploy` failed on it and took the whole App stack to
   * ROLLBACK_COMPLETE:
   *
   *   CREATE_FAILED AWS::Lambda::Function Migration
   *   "Resource of type 'AWS::Lambda::Function' ... is not updatable with
   *    parameters provided." (HandlerErrorCode: NotUpdatable)
   *
   * AWS caps reservable concurrency at the account's limit minus 100 (the
   * mandatory unreserved floor). The workload account's limit was the
   * new-account default of 10, so `10 - 100` is negative and **no** function
   * there could reserve any concurrency at all. CloudFormation surfaced that
   * as an unrelated-looking `NotUpdatable`.
   *
   * It is now asserted absent, deliberately rather than merely dropped. Two
   * reasons, and the second outlives the quota:
   *
   *   1. A reservation couples this stack to an account-level quota, so the
   *      same template is undeployable in any account or region under 101 --
   *      a fresh sandbox, a new region, a reviewer's own account.
   *   2. It was always the weaker guarantee. It constrained only this Lambda,
   *      while `alembic upgrade head` also runs from the `dev` image's CMD and
   *      from any laptop holding a DATABASE_URL. The real guarantee now lives
   *      in Postgres: `app.migrate` takes a session-level advisory lock, which
   *      binds every caller. See `backend/tests/test_migrate.py`.
   *
   * Re-adding a reservation should therefore fail the build and make someone
   * read this first, which is what the assertion below is for.
   */
  test('no reserved concurrency: the lock lives in Postgres, not in a quota', () => {
    const [, migration] = fn('migration');

    expect(migration.Properties?.ReservedConcurrentExecutions).toBeUndefined();
    // ...and no other function quietly acquired one either.
    for (const [, f] of imageFunctions()) {
      expect(f.Properties?.ReservedConcurrentExecutions).toBeUndefined();
    }
  });
});

/**
 * SES email notifications are OFF until AWS grants SES production access
 * (refused 2026-10-03: the account stays in the sandbox, where every send to
 * an unverified recipient is rejected). The durable `sendEmailNotifications`
 * context flag -- `false` in cdk.json -- gates both halves of sending:
 *
 *   - the `ses:SendEmail` grant on the site-domain identity, and
 *   - `NOTIFICATION_FROM_ADDRESS`, without which the backend's SesEmailSender
 *     skips sending without calling AWS at all.
 *
 * Both exist only with a domain AND the flag on. The SES identity and its DKIM
 * records are independent of the flag (see ses-identity.test.ts).
 */
const EMAIL_FLAG_STATES: Array<[string, Record<string, unknown>, boolean]> = [
  ['sendEmailNotifications on', { sendEmailNotifications: true }, true],
  ['sendEmailNotifications false', { sendEmailNotifications: false }, false],
  // `undefined` still wins the spread over cdk.json, so this is genuinely absent.
  ['sendEmailNotifications absent', { sendEmailNotifications: undefined }, false],
];

/** A function (by its image command) in an arbitrary synthesized App template. */
function functionIn(t: { Resources?: Record<string, CfnResource> }, kind: keyof typeof HANDLERS): CfnResource {
  const hit = Object.values(resourcesOfType(t, 'AWS::Lambda::Function')).find(
    (f) =>
      JSON.stringify((f.Properties?.ImageConfig as { Command?: string[] })?.Command) ===
      JSON.stringify([HANDLERS[kind]]),
  );
  if (!hit) throw new Error(`no ${kind} function`);
  return hit;
}

const notificationsFunctionIn = (t: { Resources?: Record<string, CfnResource> }) => functionIn(t, 'notifications');

/** Every `ses:` action on the policies attached to a function's own role. */
function sesActionsOn(t: { Resources?: Record<string, CfnResource> }, f: CfnResource): string[] {
  const roleId = roleOf(f);
  return Object.values(resourcesOfType(t, 'AWS::IAM::Policy'))
    .filter((p) => JSON.stringify(p.Properties?.Roles).includes(`"${roleId}"`))
    .flatMap((p) => (p.Properties?.PolicyDocument as { Statement: Record<string, unknown>[] }).Statement)
    .flatMap((s) => (Array.isArray(s.Action) ? s.Action : [s.Action]) as string[])
    .filter((action) => action.startsWith('ses:'));
}

describe.each(Object.entries(DOMAIN_MODES))('App stack SES email sending (%s)', (mode, domainOverrides) => {
  const hasDomain = mode !== 'no domain';

  describe.each(EMAIL_FLAG_STATES)('%s', (_flagLabel, flagOverrides, flagOn) => {
    const t = () => synthFanwire({ ...domainOverrides, ...flagOverrides }).json(STACK_NAMES.app);
    const sends = hasDomain && flagOn;

    test(`ses:SendEmail on the site domain identity ${sends ? 'IS' : 'is NOT'} granted`, () => {
      const policies = JSON.stringify(resourcesOfType(t(), 'AWS::IAM::Policy'));
      if (sends) {
        expect(policies).toContain('ses:SendEmail');
        expect(policies).toContain(':identity/fanwire.daviddems.com');
      } else {
        // no SES action of any kind, on any policy in the App stack
        expect(policies.match(/"ses:[A-Za-z*]+"/g) ?? []).toEqual([]);
      }
    });

    test(`NOTIFICATION_FROM_ADDRESS ${sends ? 'IS' : 'is NOT'} set on the notifications function`, () => {
      const env = envOf(notificationsFunctionIn(t()));
      if (sends) {
        expect(env.NOTIFICATION_FROM_ADDRESS).toBe('notifications@fanwire.daviddems.com');
      } else {
        expect(Object.keys(env)).not.toContain('NOTIFICATION_FROM_ADDRESS');
      }
    });

    // NOTIFICATIONS-002: `email_available` reads this on the API. Without it the
    // answer stays false after the flag is turned on, and every backend test passes.
    test(`NOTIFICATION_FROM_ADDRESS ${sends ? 'IS' : 'is NOT'} set on the api function, the same value`, () => {
      const template = t();
      const env = envOf(functionIn(template, 'api'));
      if (sends) {
        expect(env.NOTIFICATION_FROM_ADDRESS).toBe('notifications@fanwire.daviddems.com');
        expect(env.NOTIFICATION_FROM_ADDRESS).toBe(envOf(notificationsFunctionIn(template)).NOTIFICATION_FROM_ADDRESS);
      } else {
        expect(Object.keys(env)).not.toContain('NOTIFICATION_FROM_ADDRESS');
      }
    });

    test(`the api role has no ses: action, and the notifications role ${sends ? 'has' : 'has no'} ses:SendEmail`, () => {
      const template = t();
      expect(sesActionsOn(template, functionIn(template, 'api'))).toEqual([]);
      expect(sesActionsOn(template, notificationsFunctionIn(template))).toEqual(sends ? ['ses:SendEmail'] : []);
    });
  });

  test('the committed cdk.json flag leaves the api function without a from-address', () => {
    const env = envOf(functionIn(synthFanwire(domainOverrides).json(STACK_NAMES.app), 'api'));
    expect(Object.keys(env)).not.toContain('NOTIFICATION_FROM_ADDRESS');
  });
});

/**
 * EVENTS-002: the hand-invoked NBA dataset load. The same shape as the
 * migration runner (one more command on the one image, nothing invokes it;
 * the sweep is in `App stack: migration runner` above), sized for the
 * dataset, and with one grant beyond what every function has: reading the
 * four CSVs under the sports-data bucket's nba-eoin/ prefix.
 */
describe('App stack: sports data load (EVENTS-002)', () => {
  const load = () => fn('sportsDataLoad')[1];

  test('15-minute timeout, 2048 MB of memory, 1024 MB of ephemeral storage', () => {
    expect(load().Properties?.Timeout).toBe(900);
    expect(load().Properties?.MemorySize).toBe(2048);
    expect(load().Properties?.EphemeralStorage).toEqual({ Size: 1024 });
  });

  test('same VPC, app subnets and security group as the api function (so it can reach RDS)', () => {
    expect(load().Properties?.VpcConfig).toEqual(fn('api')[1].Properties?.VpcConfig);
  });

  // INFRA-011 (deliberate change): plus POST_EVENT_BUS_NAME, so SportsDataLoaded reaches the bus.
  test('environment: the common variables plus SPORTS_DATA_BUCKET and POST_EVENT_BUS_NAME (PostEventBus)', () => {
    const env = envOf(load());
    expect(JSON.stringify(env.SPORTS_DATA_BUCKET)).toContain('SportsDataBucket');
    expect(env.POST_EVENT_BUS_NAME).toEqual(postEventBusNameImport());
    expect(env.POST_EVENT_BUS_NAME).toEqual(envOf(fn('api')[1]).POST_EVENT_BUS_NAME);
    const rest = { ...env };
    delete rest.SPORTS_DATA_BUCKET;
    delete rest.POST_EVENT_BUS_NAME;
    // The migration runner gets exactly the common variables.
    expect(rest).toEqual({ ...envOf(fn('migration')[1]), DATABASE_SECRET_ARN: envOf(fn('api')[1]).DATABASE_SECRET_ARN });
  });

  test('no other function is told about the bucket', () => {
    for (const [id, f] of imageFunctions()) {
      if (id === fn('sportsDataLoad')[0] || id === fn('sportsDataRefresh')[0]) continue; // the refresh: EVENTS-008
      expect({ id, env: JSON.stringify(envOf(f)) }).toEqual({ id, env: expect.not.stringContaining('SportsDataBucket') });
    }
  });

  // INFRA-008: four, with the ENI self-deny beside the ENI allow.
  // INFRA-010 (deliberate change): 6 -> 7, ReadScraperResults after ReadSportsDataset.
  // INFRA-011 (deliberate change): 7 -> 8, PublishDomainEvents (asserted by Sid).
  // Brief 56 (deliberate change): 8 -> 9, ListSportsDatasetKeys after ReadScraperResults: without
  // s3:ListBucket S3 answers 403, not 404, for a schedule file that does not exist, and the
  // load's "no schedule file for that season" path never ran in production.
  test('its policy is the five every database function has plus ReadSportsDataset, ReadScraperResults, ListSportsDatasetKeys and PublishDomainEvents', () => {
    const statements = statementsForRole(roleOf(load()));
    const common = statementsForRole(roleOf(fn('migration')[1]));
    // ADR 0045: the four, plus reading the database secret.
    expect(common).toHaveLength(5);
    expect(statements).toHaveLength(9);
    expect(statements.filter((st) => st.Sid === 'PublishDomainEvents')).toEqual([publishDomainEvents()]);
    expect(statements.map((st) => st.Sid).filter((sid) => sid !== 'PublishDomainEvents')).toEqual([
      ...common.map((st) => st.Sid),
      'ReadSportsDataset',
      'ReadScraperResults',
      'ListSportsDatasetKeys',
    ]);

    const extra = statements.find((st) => st.Sid === 'ReadSportsDataset')!;
    expect(extra.Effect).toBe('Allow');
    expect(extra.Action).toBe('s3:GetObject');
    const resource = JSON.stringify(extra.Resource);
    expect(resource).toContain('SportsDataBucket');
    expect(resource).toContain('/nba-eoin/*');
    expect(Array.isArray(extra.Resource)).toBe(false);
  });

  // INFRA-010 (deliberate change): two statements now carry s3:GetObject, and
  // actionsForRole flattens without deduplicating, so compare the set.
  test('it can read objects and list keys, and cannot write or delete anything', () => {
    const actions = actionsForRole(roleOf(load()));
    expect(new Set(actions.filter((a) => a.startsWith('s3:')))).toEqual(new Set(['s3:GetObject', 's3:ListBucket']));
    expect(actions.filter((a) => a.includes('*'))).toEqual([]);
  });

  // INFRA-010 (ADR 0047): the load reads the results scraper's nba-scraper/ prefix.
  test('ReadScraperResults: s3:GetObject on nba-scraper/* of the bucket only, no condition', () => {
    const st = statementsForRole(roleOf(load())).find((s) => s.Sid === 'ReadScraperResults');
    expect(st).toBeDefined();
    expect(st!.Effect).toBe('Allow');
    expect(st!.Action).toBe('s3:GetObject');
    expect(Array.isArray(st!.Resource)).toBe(false);
    const resource = JSON.stringify(st!.Resource);
    expect(resource).toContain('SportsDataBucket');
    expect(resource).toContain('/nba-scraper/*');
    expect(st!.Condition).toBeUndefined();
  });

  // Brief 56: S3 returns 404 for a missing key only to a caller that may list the bucket.
  // No s3:prefix condition: HeadObject carries no prefix, so a condition would leave the 403.
  test('ListSportsDatasetKeys: s3:ListBucket on the sports data bucket itself, no condition', () => {
    const st = statementsForRole(roleOf(load())).find((s) => s.Sid === 'ListSportsDatasetKeys');
    expect(st).toBeDefined();
    expect(st!.Effect).toBe('Allow');
    expect(st!.Action).toBe('s3:ListBucket');
    expect(Array.isArray(st!.Resource)).toBe(false);
    const resource = JSON.stringify(st!.Resource);
    expect(resource).toContain('SportsDataBucket');
    expect(resource).not.toContain('/*');
    expect(st!.Condition).toBeUndefined();
  });

  test('no role but the load function names nba-scraper in the App stack', () => {
    const loadRole = roleOf(load());
    const naming = Object.values(resourcesOfType(raw(), 'AWS::IAM::Policy'))
      .filter((p) => JSON.stringify(p.Properties?.PolicyDocument).includes('nba-scraper'))
      .map((p) => p.Properties?.Roles);
    expect(naming).toEqual([[{ Ref: loadRole }]]);
  });

  test('App outputs SportsDataLoadFunctionArn, the load function ARN', () => {
    const outputs = (raw().Outputs ?? {}) as Record<string, { Value?: unknown }>;
    expect(Object.keys(outputs)).toContain('SportsDataLoadFunctionArn');
    expect(outputs.SportsDataLoadFunctionArn?.Value).toEqual({ 'Fn::GetAtt': [fn('sportsDataLoad')[0], 'Arn'] });
  });

  test('no other role in the App stack is granted anything on the bucket', () => {
    const loadRole = roleOf(load());
    const refreshRole = roleOf(fn('sportsDataRefresh')[1]); // EVENTS-008: pinned in its own block below
    const offenders = Object.entries(resourcesOfType(raw(), 'AWS::IAM::Policy'))
      .filter(([, p]) => !JSON.stringify(p.Properties?.Roles).includes(`"${loadRole}"`))
      .filter(([, p]) => !JSON.stringify(p.Properties?.Roles).includes(`"${refreshRole}"`))
      .filter(([, p]) => JSON.stringify(p.Properties?.PolicyDocument).includes('SportsDataBucket'))
      .map(([id]) => id);
    expect(offenders).toEqual([]);
  });
});

/**
 * EVENTS-008: the daily Kaggle refresh. One more command on the one image, but
 * outside the VPC (it needs Kaggle and AWS APIs, never the database), with its
 * own five grants, none wider than the nba-eoin/* object prefix.
 */
describe('App stack: sports data refresh (EVENTS-008)', () => {
  const refresh = () => fn('sportsDataRefresh')[1];
  const statementsOf = () => statementsForRole(roleOf(refresh()));
  const asList = (v: unknown): unknown[] => (Array.isArray(v) ? v : [v]);
  /** Statements that grant `action`, flattened to their resources. */
  const grants = (action: string) =>
    statementsOf().filter((st) => (asList(st.Action) as string[]).includes(action));
  const resourcesFor = (action: string) => grants(action).flatMap((st) => asList(st.Resource));

  test('image function: 10-minute timeout, 1024 MB of memory, 2048 MB of ephemeral storage', () => {
    expect(refresh().Properties?.PackageType).toBe('Image');
    expect((refresh().Properties?.ImageConfig as { Command: string[] }).Command).toEqual([
      'app.events.refresh_handler.handler',
    ]);
    expect(refresh().Properties?.Timeout).toBe(600);
    expect(refresh().Properties?.MemorySize).toBe(1024);
    expect(refresh().Properties?.EphemeralStorage).toEqual({ Size: 2048 });
    expect(refresh().Properties?.ReservedConcurrentExecutions).toBeUndefined();
  });

  test('outside the VPC: no VpcConfig, and no network-interface statement on its role', () => {
    expect(refresh().Properties?.VpcConfig).toBeUndefined();
    const actions = actionsForRole(roleOf(refresh()));
    expect(actions.filter((a) => a.startsWith('ec2:'))).toEqual([]);
    expect(statementsOf().map((st) => st.Sid)).not.toContain('VpcNetworkInterfaces');
  });

  test('every other image function keeps its VpcConfig and a DATABASE_SECRET_ARN', () => {
    const others = imageFunctions().filter(([id]) => id !== fn('sportsDataRefresh')[0]);
    expect(others).toHaveLength(7); // INFRA-011 (deliberate change): 6 -> 7, PredictionsBatch
    for (const [, f] of others) {
      expect(f.Properties?.VpcConfig).toBeDefined();
      expect(Object.keys(envOf(f))).toContain('DATABASE_SECRET_ARN');
    }
  });

  test('environment is exactly SPORTS_DATA_BUCKET, KAGGLE_SECRET_ARN and LOAD_FUNCTION_NAME', () => {
    const env = envOf(refresh());
    expect(Object.keys(env).sort()).toEqual(['KAGGLE_SECRET_ARN', 'LOAD_FUNCTION_NAME', 'SPORTS_DATA_BUCKET']);
    expect(JSON.stringify(env.SPORTS_DATA_BUCKET)).toContain('SportsDataBucket');
    expect(JSON.stringify(env.KAGGLE_SECRET_ARN)).toContain('KaggleApiToken');
    expect(env.LOAD_FUNCTION_NAME).toEqual({ Ref: fn('sportsDataLoad')[0] });
    expect(JSON.stringify(env)).not.toMatch(/KAGGLE_API_TOKEN|KAGGLE_KEY|KAGGLE_USERNAME|resolve:secretsmanager/);
  });

  test('secretsmanager:GetSecretValue on exactly the Kaggle secret ARN', () => {
    const resources = resourcesFor('secretsmanager:GetSecretValue');
    expect(resources).toHaveLength(1);
    expect(JSON.stringify(resources[0])).toContain('KaggleApiToken');
    expect(JSON.stringify(resources[0])).not.toContain('*');
  });

  test('s3:GetObject and s3:PutObject on the bucket objects under nba-eoin/*, nothing else on S3 objects', () => {
    for (const action of ['s3:GetObject', 's3:PutObject']) {
      const resources = resourcesFor(action);
      expect(resources).toHaveLength(1);
      expect(JSON.stringify(resources[0])).toContain('SportsDataBucket');
      expect(JSON.stringify(resources[0])).toContain('/nba-eoin/*');
    }
    const s3 = actionsForRole(roleOf(refresh())).filter((a) => a.startsWith('s3:'));
    expect(s3.sort()).toEqual(['s3:GetObject', 's3:ListBucket', 's3:PutObject']);
  });

  test('s3:ListBucket on the bucket itself, only with an s3:prefix condition of nba-eoin/*', () => {
    const [st, ...rest] = grants('s3:ListBucket');
    expect(rest).toEqual([]);
    expect(st).toBeDefined();
    expect(st!.Effect).toBe('Allow');
    expect(JSON.stringify(st!.Resource)).toContain('SportsDataBucket');
    expect(JSON.stringify(st!.Resource)).not.toContain('/*');
    expect(st!.Condition).toEqual({ StringLike: { 's3:prefix': 'nba-eoin/*' } });
  });

  test('kms:GenerateDataKey on the Data CMK, the key the function already decrypts with', () => {
    const decrypt = resourcesFor('kms:Decrypt');
    expect(decrypt).toHaveLength(1);
    expect(resourcesFor('kms:GenerateDataKey')).toEqual(decrypt);
  });

  test('lambda:InvokeFunction on the sports data load ARN only', () => {
    expect(resourcesFor('lambda:InvokeFunction')).toEqual([{ 'Fn::GetAtt': [fn('sportsDataLoad')[0], 'Arn'] }]);
  });

  test('no other role in the App stack may invoke the load or read the Kaggle secret', () => {
    const refreshRole = roleOf(refresh());
    const offenders = Object.entries(resourcesOfType(raw(), 'AWS::IAM::Policy'))
      .filter(([, p]) => !JSON.stringify(p.Properties?.Roles).includes(`"${refreshRole}"`))
      .filter(([, p]) => /lambda:InvokeFunction|KaggleApiToken/.test(JSON.stringify(p.Properties?.PolicyDocument)))
      .map(([id]) => id);
    expect(offenders).toEqual([]);
  });

  test('no statement on its role has a wildcard action, and the only wildcard resources are nba-eoin/* objects', () => {
    for (const st of statementsOf()) {
      for (const a of asList(st.Action) as string[]) expect(a).not.toContain('*');
      for (const r of asList(st.Resource)) {
        const text = JSON.stringify(r);
        if (text.includes('*')) expect(text).toContain('/nba-eoin/*');
      }
    }
  });
});

/**
 * INFRA-008: AWS's Lambda VPC guide recommends denying the six ENI actions to
 * the function's own code. `lambda:SourceFunctionArn` is present only on calls
 * that code makes, so the Lambda service keeps managing the ENIs.
 */
describe('App stack: ENI self-deny (INFRA-008)', () => {
  const ENI_ACTIONS = [
    'ec2:CreateNetworkInterface',
    'ec2:DescribeNetworkInterfaces',
    'ec2:DescribeSubnets',
    'ec2:DeleteNetworkInterface',
    'ec2:AssignPrivateIpAddresses',
    'ec2:UnassignPrivateIpAddresses',
  ];
  const IN_VPC = ['api', 'media', 'notifications', 'accountDeletion', 'migration', 'sportsDataLoad', 'predictionsBatch'] as const;
  const bySid = (statements: Record<string, unknown>[], sid: string) => statements.filter((st) => st.Sid === sid);
  /** Renders an Fn::Join / Ref value as one string, `${Ref}` for each reference. */
  const flatten = (v: unknown): string => {
    if (typeof v === 'string') return v;
    const o = v as Record<string, unknown>;
    if (o && typeof o.Ref === 'string') return `\${${o.Ref}}`;
    if (o && Array.isArray(o['Fn::Join'])) {
      const [sep, parts] = o['Fn::Join'] as [string, unknown[]];
      return parts.map(flatten).join(sep);
    }
    throw new Error(`unexpected value ${JSON.stringify(v)}`);
  };
  const denyOf = (template: ReturnType<typeof raw>, kind: (typeof IN_VPC)[number]) => {
    const hit = Object.entries(resourcesOfType(template, 'AWS::Lambda::Function')).find(([, r]) =>
      JSON.stringify((r.Properties?.ImageConfig as { Command?: string[] })?.Command) === JSON.stringify([HANDLERS[kind]]),
    );
    if (!hit) throw new Error(`no function for ${kind}`);
    const [, f] = hit;
    const roleId = roleOf(f);
    return Object.values(resourcesOfType(template, 'AWS::IAM::Policy'))
      .filter((p) => ((p.Properties?.Roles ?? []) as { Ref?: string }[]).some((r) => r.Ref === roleId))
      .flatMap((p) => (p.Properties?.PolicyDocument as { Statement: Record<string, unknown>[] }).Statement)
      .filter((st) => st.Sid === 'DenyVpcNetworkInterfacesFromFunctionCode');
  };
  const conditionValue = (deny: Record<string, unknown>) =>
    flatten((deny.Condition as { ArnLike: Record<string, unknown> }).ArnLike['lambda:SourceFunctionArn']);

  test.each(IN_VPC)('%s policy: the VpcNetworkInterfaces Allow is unchanged', (kind) => {
    const allow = bySid(statementsForRole(roleOf(fn(kind)[1])), 'VpcNetworkInterfaces');
    expect(allow).toEqual([
      { Sid: 'VpcNetworkInterfaces', Effect: 'Allow', Action: expect.arrayContaining(ENI_ACTIONS), Resource: '*' },
    ]);
    expect(allow[0]!.Action).toHaveLength(ENI_ACTIONS.length);
  });

  test.each(IN_VPC)('%s policy: denies the same six actions to calls from its own code', (kind) => {
    const deny = bySid(statementsForRole(roleOf(fn(kind)[1])), 'DenyVpcNetworkInterfacesFromFunctionCode');
    expect(deny).toHaveLength(1);
    expect(deny[0]).toEqual({
      Sid: 'DenyVpcNetworkInterfacesFromFunctionCode',
      Effect: 'Deny',
      Action: expect.arrayContaining(ENI_ACTIONS),
      Resource: '*',
      Condition: { ArnLike: { 'lambda:SourceFunctionArn': expect.anything() } },
    });
    expect(deny[0]!.Action).toHaveLength(ENI_ACTIONS.length);
    expect(conditionValue(deny[0]!)).toBe(
      'arn:${AWS::Partition}:lambda:ca-central-1:294321867941:function:Fanwire-App-*',
    );
  });

  test('the condition follows the stack account and region, never a literal', () => {
    const other = synthFanwire({ account: '111122223333', region: 'eu-west-1' }).json(STACK_NAMES.app);
    for (const kind of IN_VPC) {
      const deny = denyOf(other, kind);
      expect(deny).toHaveLength(1);
      expect(conditionValue(deny[0]!)).toBe(
        'arn:${AWS::Partition}:lambda:eu-west-1:111122223333:function:Fanwire-App-*',
      );
    }
  });

  test('the sports data refresh (outside the VPC) and the origin-verify authorizer hold neither statement', () => {
    const authorizerPolicies = Object.entries(resourcesOfType(raw(), 'AWS::IAM::Policy'))
      .filter(([id]) => id.startsWith('OriginVerifyPolicy'));
    expect(authorizerPolicies).toHaveLength(1);
    const authorizer = authorizerPolicies.flatMap(
      ([, p]) => (p.Properties?.PolicyDocument as { Statement: Record<string, unknown>[] }).Statement,
    );
    for (const statements of [statementsForRole(roleOf(fn('sportsDataRefresh')[1])), authorizer]) {
      const sids = statements.map((st) => st.Sid);
      expect(sids).not.toContain('VpcNetworkInterfaces');
      expect(sids).not.toContain('DenyVpcNetworkInterfacesFromFunctionCode');
      expect(JSON.stringify(statements)).not.toContain('ec2:');
    }
  });

  test('only the Migration function sets FunctionName (ADR 0044), and it keeps the Fanwire-App- prefix the deny matches', () => {
    const fns = Object.entries(functions());
    expect(fns.length).toBe(9); // INFRA-011 (deliberate change): 8 -> 9, PredictionsBatch
    const named = fns.filter(([, f]) => f.Properties?.FunctionName !== undefined);
    expect(named.map(([id]) => id)).toEqual([fn('migration')[0]]);
    expect(named[0]![1].Properties?.FunctionName).toMatch(/^Fanwire-App-/);
  });
});

/**
 * INFRA-011 (ADR 0037, ADR 0046 item 5): PredictionsBatch, one more command on
 * the one image, in the VPC, consuming the predictions queue (fed by the
 * SportsDataLoaded rule and the daily schedule in Fanwire-Messaging) through
 * an SQS mapping capped at two concurrent invocations, and publishing
 * PicksSettled to PostEventBus.
 */
describe('App stack: predictions batch (INFRA-011)', () => {
  const batch = () => fn('predictionsBatch')[1];
  const esms = () => Object.entries(resourcesOfType(raw(), 'AWS::Lambda::EventSourceMapping'));
  const mappingFor = (kind: keyof typeof HANDLERS): [string, CfnResource] => {
    const hits = esms().filter(([, e]) => JSON.stringify(e.Properties?.FunctionName) === JSON.stringify({ Ref: fn(kind)[0] }));
    expect({ kind, count: hits.length }).toEqual({ kind, count: 1 });
    return hits[0]!;
  };
  const TAGS = [{ Key: 'project', Value: 'fanwire' }];

  test('image function: command app.predictions.batch_handler.handler, 300 s timeout, 1024 MB', () => {
    expect(batch().Properties?.PackageType).toBe('Image');
    expect((batch().Properties?.ImageConfig as { Command: string[] }).Command).toEqual([
      'app.predictions.batch_handler.handler',
    ]);
    expect(batch().Properties?.Timeout).toBe(300);
    expect(batch().Properties?.MemorySize).toBe(1024);
  });

  test('same VPC, app subnets and security group as the api function', () => {
    expect(batch().Properties?.VpcConfig).toBeDefined();
    expect(batch().Properties?.VpcConfig).toEqual(fn('api')[1].Properties?.VpcConfig);
  });

  test('no FunctionName and no reserved concurrency (ADR 0046 item 5)', () => {
    expect(batch().Properties?.FunctionName).toBeUndefined();
    expect(batch().Properties?.ReservedConcurrentExecutions).toBeUndefined();
  });

  test('environment: the common variables, POST_EVENT_BUS_NAME and the database variables; no ENVIRONMENT', () => {
    const env = envOf(batch());
    expect(env).not.toHaveProperty('ENVIRONMENT');
    expect(env.POST_EVENT_BUS_NAME).toEqual(postEventBusNameImport());
    // The migration runner gets exactly the common and database variables; the
    // batch reads the runtime secret, as every database function but migration does.
    expect(env).toEqual({
      ...envOf(fn('migration')[1]),
      DATABASE_SECRET_ARN: envOf(fn('api')[1]).DATABASE_SECRET_ARN,
      POST_EVENT_BUS_NAME: postEventBusNameImport(),
    });
  });

  test('its policy is the five every database function has plus ConsumePredictions and PublishDomainEvents, nothing else', () => {
    const statements = statementsForRole(roleOf(batch()));
    const common = statementsForRole(roleOf(fn('migration')[1]));
    expect(common).toHaveLength(5);
    expect(statements).toHaveLength(7);
    expect(statements.map((st) => st.Sid).sort()).toEqual(
      [...common.map((st) => st.Sid), 'ConsumePredictions', 'PublishDomainEvents'].sort(),
    );
    // The five common statements are the migration runner's, but for the secret it reads.
    const commonSids = new Set(common.map((st) => st.Sid));
    const mine = statements.filter((st) => commonSids.has(st.Sid) && st.Sid !== 'ReadDatabaseSecret' && st.Sid !== 'OwnLogGroup');
    const theirs = common.filter((st) => st.Sid !== 'ReadDatabaseSecret' && st.Sid !== 'OwnLogGroup');
    expect(mine).toEqual(theirs);
  });

  test('ConsumePredictions: the four SQS consumer actions on the predictions queue ARN only', () => {
    const st = statementsForRole(roleOf(batch())).filter((s) => s.Sid === 'ConsumePredictions');
    expect(st).toEqual([
      {
        Sid: 'ConsumePredictions',
        Effect: 'Allow',
        // Sorted: cdk.json's @aws-cdk/aws-iam:minimizePolicies sorts each statement's actions at synth.
        Action: ['sqs:ChangeMessageVisibility', 'sqs:DeleteMessage', 'sqs:GetQueueAttributes', 'sqs:ReceiveMessage'],
        Resource: queueArnImport('predictions'),
      },
    ]);
  });

  test('PublishDomainEvents: events:PutEvents on PostEventBus ARN only', () => {
    const st = statementsForRole(roleOf(batch())).filter((s) => s.Sid === 'PublishDomainEvents');
    expect(st).toEqual([publishDomainEvents()]);
  });

  test('PredictionsTrigger: predictions queue -> PredictionsBatch, batch 10, partial batch failures, MaximumConcurrency 2', () => {
    const [id, mapping] = mappingFor('predictionsBatch');
    expect(id).toMatch(/^PredictionsTrigger[0-9A-F]{8}$/);
    expect(mapping.Properties).toEqual({
      BatchSize: 10,
      EventSourceArn: queueArnImport('predictions'),
      FunctionName: { Ref: fn('predictionsBatch')[0] },
      FunctionResponseTypes: ['ReportBatchItemFailures'],
      ScalingConfig: { MaximumConcurrency: 2 },
      Tags: TAGS,
    });
  });

  test('the notification and media-scan-result mappings are unchanged: no ScalingConfig', () => {
    expect(mappingFor('notifications')[1].Properties).toEqual({
      BatchSize: 10,
      EventSourceArn: queueArnImport('notifications'),
      FunctionName: { Ref: fn('notifications')[0] },
      FunctionResponseTypes: ['ReportBatchItemFailures'],
      Tags: TAGS,
    });
    expect(mappingFor('media')[1].Properties).toEqual({
      BatchSize: 1,
      EventSourceArn: queueArnImport('media-scan-results'),
      FunctionName: { Ref: fn('media')[0] },
      FunctionResponseTypes: ['ReportBatchItemFailures'],
      Tags: TAGS,
    });
  });

  test('the sports data load holds PublishDomainEvents, the same statement as the api', () => {
    expect(statementsForRole(roleOf(fn('sportsDataLoad')[1])).filter((s) => s.Sid === 'PublishDomainEvents')).toEqual([
      publishDomainEvents(),
    ]);
    expect(statementsForRole(roleOf(fn('api')[1])).filter((s) => s.Sid === 'PublishDomainEvents')).toEqual([
      publishDomainEvents(),
    ]);
  });

  test('exactly Api, SportsDataLoad and PredictionsBatch hold events:PutEvents', () => {
    const asList = (v: unknown): string[] => (Array.isArray(v) ? v : [v]) as string[];
    const grantsPutEvents = (roleId: string) =>
      statementsForRole(roleId).some(
        (st) => st.Effect === 'Allow' && asList(st.Action).some((a) => a === 'events:PutEvents' || a === 'events:*' || a === '*'),
      );
    const holders = Object.entries(functions())
      .filter(([, f]) => grantsPutEvents(roleOf(f)))
      .map(([id]) => id)
      .sort();
    expect(holders).toEqual([fn('api')[0], fn('sportsDataLoad')[0], fn('predictionsBatch')[0]].sort());
  });

  test('no other stack grants events:PutEvents', () => {
    const s = synth();
    const offenders = s
      .stackNames()
      .filter((stack) => stack !== STACK_NAMES.app)
      .flatMap((stack) =>
        Object.entries(s.json(stack).Resources ?? {})
          .filter(([, r]) => r.Type === 'AWS::IAM::Policy' || r.Type === 'AWS::IAM::Role' || r.Type === 'AWS::IAM::ManagedPolicy')
          .filter(([, r]) => JSON.stringify(r.Properties).includes('"events:PutEvents"'))
          .map(([id]) => `${stack}/${id}`),
      );
    expect(offenders).toEqual([]);
  });
});
