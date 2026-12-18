import * as fs from 'fs';
import * as os from 'os';
import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import { Match } from 'aws-cdk-lib/assertions';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import { buildFanwire } from '../lib/app';
import { STACK_NAMES, cdkJsonContext, resourcesOfType, synthFanwire, CfnResource } from './helpers';

const tpl = () => synthFanwire().template(STACK_NAMES.messaging);
const raw = () => synthFanwire().json(STACK_NAMES.messaging);
const queues = () => resourcesOfType(raw(), 'AWS::SQS::Queue');

function queueId(purpose: string): string {
  const hit = Object.entries(queues()).find(([, q]) => JSON.stringify(q.Properties?.Tags ?? []).includes(`"Value":"${purpose}"`));
  if (!hit) throw new Error(`no queue tagged purpose=${purpose}`);
  return hit[0];
}

function ruleTargeting(qid: string): CfnResource {
  const rule = Object.values(resourcesOfType(raw(), 'AWS::Events::Rule')).find((r) =>
    JSON.stringify(r.Properties?.Targets).includes(`"${qid}","Arn"`),
  );
  if (!rule) throw new Error(`no rule targets ${qid}`);
  return rule;
}

describe('Messaging stack', () => {
  test('custom event bus PostEventBus (the Observer bus in gof-patterns.md)', () => {
    tpl().resourceCountIs('AWS::Events::EventBus', 1);
    tpl().hasResourceProperties('AWS::Events::EventBus', { Name: 'PostEventBus' });
  });

  // INFRA-011 (deliberate change): two -> three work queues, 4 -> 6 queues.
  test('three work queues, each with its own DLQ; everything CMK-encrypted', () => {
    expect(Object.keys(queues())).toHaveLength(6);
    for (const q of Object.values(queues())) expect(q.Properties?.KmsMasterKeyId).toBeDefined();
    for (const purpose of ['notifications', 'media-scan-results', 'predictions']) {
      const q = queues()[queueId(purpose)];
      const dlq = queueId(`${purpose}-dlq`);
      expect(q?.Properties?.RedrivePolicy).toEqual({
        deadLetterTargetArn: { 'Fn::GetAtt': [dlq, 'Arn'] },
        maxReceiveCount: expect.any(Number),
      });
      expect(queues()[dlq]?.Properties?.MessageRetentionPeriod).toBe(1209600);
    }
  });

  test('PostCreated / UserFollowed / PicksSettled / PostLiked on PostEventBus -> notification queue', () => {
    const rule = ruleTargeting(queueId('notifications'));
    expect(rule.Properties?.EventBusName).toEqual({ Ref: expect.stringMatching(/PostEventBus/) });
    // Exactly these four detail types and no source filter (NOTIFICATIONS-003, ADR 0037; PostLiked, ADR 0055).
    expect(rule.Properties?.EventPattern).toEqual({
      'detail-type': ['PostCreated', 'UserFollowed', 'PicksSettled', 'PostLiked'],
    });
  });

  test('GuardDuty malware scan results for the quarantine bucket (default bus) -> media queue', () => {
    const rule = ruleTargeting(queueId('media-scan-results'));
    expect(rule.Properties?.EventBusName).toBeUndefined(); // default bus: where GuardDuty publishes
    expect(rule.Properties?.EventPattern).toEqual({
      source: ['aws.guardduty'],
      'detail-type': ['GuardDuty Malware Protection Object Scan Result'],
      detail: { s3ObjectDetails: { bucketName: [expect.anything()] } },
    });
  });

  test('queue policies: EventBridge may SendMessage only from the one rule that targets that queue', () => {
    for (const purpose of ['notifications', 'media-scan-results']) {
      const qid = queueId(purpose);
      tpl().hasResourceProperties('AWS::SQS::QueuePolicy', {
        Queues: [{ Ref: qid }],
        PolicyDocument: {
          Statement: Match.arrayWith([
            Match.objectLike({
              Effect: 'Allow',
              Principal: { Service: 'events.amazonaws.com' },
              Action: 'sqs:SendMessage',
              Resource: { 'Fn::GetAtt': [qid, 'Arn'] },
              Condition: { ArnEquals: { 'aws:SourceArn': Match.anyValue() } },
            }),
          ]),
        },
      });
    }
  });

  test('every queue refuses non-TLS access', () => {
    const policies = Object.values(resourcesOfType(raw(), 'AWS::SQS::QueuePolicy'));
    const covered = new Set(
      policies
        .filter((p) => JSON.stringify(p.Properties?.PolicyDocument).includes('aws:SecureTransport'))
        .flatMap((p) => (p.Properties?.Queues as { Ref: string }[]).map((q) => q.Ref)),
    );
    expect([...covered].sort()).toEqual(Object.keys(queues()).sort());
  });

  test('no Lambda functions here (consumers live in the App stack)', () => {
    tpl().resourceCountIs('AWS::Lambda::Function', 0);
  });
});

/**
 * INFRA-005: the ingestion-retry queue, its DLQ, their policies, the DLQ's alarm
 * and the two exports are gone; the two remaining queues keep their logical ids.
 */
describe('Messaging stack: ingestion-retry queue and DLQ are gone (INFRA-005)', () => {
  const outputs = () => (raw().Outputs ?? {}) as Record<string, { Value?: unknown; Export?: { Name?: unknown } }>;

  test.each([
    'IngestionRetryQueueD528F9A2',
    'IngestionRetryDlqAD1363B6',
    'IngestionRetryQueuePolicy60151471',
    'IngestionRetryDlqPolicy72728599',
    'IngestionRetryDlqDepthAlarm7CDD189B',
  ])('%s no longer synthesizes', (logicalId) => {
    expect(Object.keys(raw().Resources ?? {})).not.toContain(logicalId);
  });

  test.each([
    'ExportsOutputFnGetAttIngestionRetryQueueD528F9A2Arn07FDF528',
    'ExportsOutputFnGetAttIngestionRetryDlqAD1363B6Arn3F8A5660',
  ])('output %s is gone', (outputId) => {
    expect(Object.keys(outputs())).not.toContain(outputId);
  });

  // INFRA-011: the predictions queue and its DLQ are the only other two.
  test('the notification and media-scan-result queues and DLQs keep their logical ids', () => {
    const ids = Object.keys(queues());
    expect(ids.filter((id) => !/^Predictions(Queue|Dlq)[0-9A-F]{8}$/.test(id)).sort()).toEqual(
      ['MediaScanResultDlqA8B08F5C', 'MediaScanResultQueue9CA01DAB', 'NotificationDlq467FCAE6', 'NotificationQueue36610CC1'].sort(),
    );
    expect(ids).toHaveLength(6);
    expect(queueId('notifications')).toBe('NotificationQueue36610CC1');
    expect(queueId('media-scan-results')).toBe('MediaScanResultQueue9CA01DAB');
  });
});

/**
 * INFRA-011 (ADR 0037, ADR 0040 item 5, ADR 0046 item 5): the predictions
 * queue, fed by two rules -- SportsDataLoaded on PostEventBus, and a daily
 * 15:00 UTC safety run on the default bus -- with a DLQ and its alarm. Found by
 * what they are (the purpose tag, the event pattern, the schedule), never by
 * generated logical id.
 */
describe('Messaging stack: predictions queue, rule and daily schedule (INFRA-011)', () => {
  type Statement = Record<string, unknown>;
  const rules = () => Object.entries(resourcesOfType(raw(), 'AWS::Events::Rule'));
  const DAILY_INPUT = { 'detail-type': 'PredictionsDailyRun', source: 'fanwire', detail: {} };

  function onlyRule(match: (r: CfnResource) => boolean, what: string): [string, CfnResource] {
    const hits = rules().filter(([, r]) => match(r));
    expect({ what, count: hits.length }).toEqual({ what, count: 1 });
    return hits[0]!;
  }
  const predictionsRule = () =>
    onlyRule((r) => JSON.stringify(r.Properties?.EventPattern ?? null).includes('"SportsDataLoaded"'), 'SportsDataLoaded rule');
  const dailySchedule = () =>
    onlyRule((r) => r.Properties?.ScheduleExpression === 'cron(0 15 * * ? *)', '15:00 UTC schedule');

  function policyStatementsFor(qid: string): Statement[] {
    const policies = Object.values(resourcesOfType(raw(), 'AWS::SQS::QueuePolicy')).filter((p) =>
      JSON.stringify(p.Properties?.Queues) === JSON.stringify([{ Ref: qid }]),
    );
    expect(policies).toHaveLength(1);
    return (policies[0]!.Properties?.PolicyDocument as { Statement: Statement[] }).Statement;
  }

  const tlsDeny = (qid: string) => ({
    Action: 'sqs:*',
    Condition: { Bool: { 'aws:SecureTransport': 'false' } },
    Effect: 'Deny',
    Principal: { AWS: '*' },
    Resource: { 'Fn::GetAtt': [qid, 'Arn'] },
  });
  const allowFromRule = (qid: string, ruleId: string, sid: string) => ({
    Action: 'sqs:SendMessage',
    Condition: { ArnEquals: { 'aws:SourceArn': { 'Fn::GetAtt': [ruleId, 'Arn'] } } },
    Effect: 'Allow',
    Principal: { Service: 'events.amazonaws.com' },
    Resource: { 'Fn::GetAtt': [qid, 'Arn'] },
    Sid: sid,
  });

  test('PredictionsQueue: tagged purpose=predictions, VisibilityTimeout 1800 (6 x 5 min), CMK-encrypted like the others', () => {
    const q = queues()[queueId('predictions')]!;
    expect(q.Properties?.VisibilityTimeout).toBe(1800);
    // The same CMK as the notification queue, not SQS-managed encryption.
    expect(q.Properties?.KmsMasterKeyId).toEqual(queues()[queueId('notifications')]!.Properties?.KmsMasterKeyId);
    expect(q.Properties?.SqsManagedSseEnabled).toBeUndefined();
  });

  test('PredictionsQueue redrives to its own DLQ after 5 receives', () => {
    const q = queues()[queueId('predictions')]!;
    expect(q.Properties?.RedrivePolicy).toEqual({
      deadLetterTargetArn: { 'Fn::GetAtt': [queueId('predictions-dlq'), 'Arn'] },
      maxReceiveCount: 5,
    });
  });

  test('the predictions DLQ keeps 14 days, is tagged purpose=predictions-dlq and CMK-encrypted', () => {
    const dlq = queues()[queueId('predictions-dlq')]!;
    expect(dlq.Properties?.MessageRetentionPeriod).toBe(1209600);
    expect(dlq.Properties?.Tags).toEqual(expect.arrayContaining([{ Key: 'purpose', Value: 'predictions-dlq' }]));
    expect(dlq.Properties?.KmsMasterKeyId).toEqual(queues()[queueId('notifications')]!.Properties?.KmsMasterKeyId);
  });

  test('the predictions DLQ has its depth alarm beside it', () => {
    const alarms = Object.values(resourcesOfType(raw(), 'AWS::CloudWatch::Alarm')).filter(
      (a) =>
        a.Properties?.MetricName === 'ApproximateNumberOfMessagesVisible' &&
        JSON.stringify(a.Properties?.Dimensions).includes(`"${queueId('predictions-dlq')}"`),
    );
    expect(alarms).toHaveLength(1);
    expect(alarms[0]!.Properties).toMatchObject({ Namespace: 'AWS/SQS', Statistic: 'Maximum', Threshold: 0 });
  });

  test('MessagingStack exposes predictionsQueue, the queue tagged purpose=predictions', () => {
    const outdir = fs.mkdtempSync(path.join(os.tmpdir(), 'fanwire-cdk-test-'));
    try {
      const app = new cdk.App({ outdir, context: cdkJsonContext() });
      buildFanwire(app);
      const messaging = app.node.findChild(STACK_NAMES.messaging) as cdk.Stack;
      // Read by name, not as a typed property, so this file compiles before the property exists.
      const queue = (messaging as unknown as { predictionsQueue?: unknown }).predictionsQueue;
      expect(queue).toBeInstanceOf(sqs.Queue);
      expect(messaging.resolve((queue as sqs.Queue).queueArn)).toEqual({ 'Fn::GetAtt': [queueId('predictions'), 'Arn'] });
    } finally {
      fs.rmSync(outdir, { recursive: true, force: true });
    }
  });

  test('PredictionsRule: on PostEventBus, EventPattern exactly {"detail-type": ["SportsDataLoaded"]}', () => {
    const [id, rule] = predictionsRule();
    expect(id).toMatch(/^PredictionsRule[0-9A-F]{8}$/);
    expect(rule.Properties?.EventBusName).toEqual({ Ref: expect.stringMatching(/^PostEventBus/) });
    expect(rule.Properties?.EventPattern).toEqual({ 'detail-type': ['SportsDataLoaded'] });
    expect(rule.Properties?.ScheduleExpression).toBeUndefined();
  });

  test('PredictionsRule has one target, the predictions queue, with no Input', () => {
    const [, rule] = predictionsRule();
    expect(rule.Properties?.Targets).toEqual([
      { Arn: { 'Fn::GetAtt': [queueId('predictions'), 'Arn'] }, Id: expect.any(String) },
    ]);
  });

  test('PredictionsDailyRunSchedule: default bus, cron(0 15 * * ? *), no event pattern', () => {
    const [id, rule] = dailySchedule();
    expect(id).toMatch(/^PredictionsDailyRunSchedule[0-9A-F]{8}$/);
    expect(rule.Properties?.EventBusName).toBeUndefined();
    expect(rule.Properties?.ScheduleExpression).toBe('cron(0 15 * * ? *)');
    expect(rule.Properties?.EventPattern).toBeUndefined();
  });

  test('PredictionsDailyRunSchedule targets the predictions queue with the EventBridge-shaped PredictionsDailyRun input', () => {
    const [, rule] = dailySchedule();
    const targets = rule.Properties?.Targets as { Arn: unknown; Id: unknown; Input?: unknown }[];
    expect(targets).toEqual([
      { Arn: { 'Fn::GetAtt': [queueId('predictions'), 'Arn'] }, Id: expect.any(String), Input: expect.any(String) },
    ]);
    expect(JSON.parse(targets[0]!.Input as string)).toEqual(DAILY_INPUT);
    expect(targets[0]!.Input).toBe(JSON.stringify(DAILY_INPUT));
  });

  test('no other rule targets the predictions queue', () => {
    const qid = queueId('predictions');
    const targeting = rules()
      .filter(([, r]) => JSON.stringify(r.Properties?.Targets).includes(`"${qid}","Arn"`))
      .map(([id]) => id)
      .sort();
    expect(targeting).toEqual([predictionsRule()[0], dailySchedule()[0]].sort());
  });

  test('predictions queue policy: the TLS-only deny plus one SendMessage allow per rule, each scoped to that rule', () => {
    const qid = queueId('predictions');
    const statements = policyStatementsFor(qid);
    expect(statements).toHaveLength(3);
    expect(statements).toContainEqual(tlsDeny(qid));
    const allows = statements.filter((st) => st.Effect === 'Allow');
    const bySid = (sid: string) => allows.find((st) => st.Sid === sid);
    expect(allows.map((st) => st.Sid).sort()).toEqual(['AllowEventBridgeRule', 'AllowPredictionsDailyRunSchedule']);
    expect(bySid('AllowEventBridgeRule')).toEqual(allowFromRule(qid, predictionsRule()[0], 'AllowEventBridgeRule'));
    expect(bySid('AllowPredictionsDailyRunSchedule')).toEqual(
      allowFromRule(qid, dailySchedule()[0], 'AllowPredictionsDailyRunSchedule'),
    );
  });

  test('the predictions DLQ policy is the TLS-only deny alone', () => {
    const dlq = queueId('predictions-dlq');
    expect(policyStatementsFor(dlq)).toEqual([tlsDeny(dlq)]);
  });

  /**
   * routeRuleToQueue gains optional `sid` and `input`. Its two older callers
   * must synthesize exactly as before: pinned in full so a regression shows.
   */
  describe('the notification and media-scan-result routes are unchanged', () => {
    const ruleIdTargeting = (qid: string) => {
      const hits = rules().filter(([, r]) => JSON.stringify(r.Properties?.Targets).includes(`"${qid}","Arn"`));
      expect(hits).toHaveLength(1);
      return hits[0]![0];
    };

    test.each(['notifications', 'media-scan-results'])('%s queue policy: exactly the TLS deny and AllowEventBridgeRule', (purpose) => {
      const qid = queueId(purpose);
      expect(policyStatementsFor(qid)).toEqual([tlsDeny(qid), allowFromRule(qid, ruleIdTargeting(qid), 'AllowEventBridgeRule')]);
    });

    test.each(['notifications', 'media-scan-results'])('%s rule: one target, the queue ARN, Id Target0, no Input', (purpose) => {
      const qid = queueId(purpose);
      const rule = rules().find(([id]) => id === ruleIdTargeting(qid))![1];
      expect(rule.Properties?.Targets).toEqual([{ Arn: { 'Fn::GetAtt': [qid, 'Arn'] }, Id: 'Target0' }]);
    });

    test('notification and media-scan-result redrive and visibility are unchanged', () => {
      const n = queues()[queueId('notifications')]!.Properties!;
      const m = queues()[queueId('media-scan-results')]!.Properties!;
      expect(n.VisibilityTimeout).toBe(180);
      expect((n.RedrivePolicy as { maxReceiveCount: number }).maxReceiveCount).toBe(5);
      expect(m.VisibilityTimeout).toBe(360);
      expect((m.RedrivePolicy as { maxReceiveCount: number }).maxReceiveCount).toBe(3);
    });
  });
});
