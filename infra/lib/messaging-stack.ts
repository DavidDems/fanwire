import * as cdk from 'aws-cdk-lib';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as events from 'aws-cdk-lib/aws-events';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as kms from 'aws-cdk-lib/aws-kms';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as sns from 'aws-cdk-lib/aws-sns';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import { Construct } from 'constructs';

export interface MessagingStackProps extends cdk.StackProps {
  readonly key: kms.IKey;
  readonly quarantineBucket: s3.IBucket;
}

/** Visibility timeouts are 6x the consuming Lambda's timeout (AWS's SQS-trigger guidance). */
export const CONSUMER_TIMEOUTS = {
  notifications: cdk.Duration.seconds(30),
  media: cdk.Duration.seconds(60),
  /** Settlement plus, from PREDICTIONS-009, an Elo replay over about 30,000 games. */
  predictions: cdk.Duration.minutes(5),
} as const;

/** The period every fanwire alarm evaluates over. */
export const ALARM_PERIOD = cdk.Duration.minutes(5);

/** A message in a DLQ has failed every retry: the first one is worth an email. */
const DLQ_DEPTH_THRESHOLD = 0;

/**
 * Sends both ALARM and OK of `alarm` to `topic`. Without the OK action an
 * alarm goes quiet after its first email and nobody learns it recovered.
 */
export function notifyAlarmTopic(alarm: cloudwatch.Alarm, topic: sns.ITopic): void {
  const action = new cwActions.SnsAction(topic);
  alarm.addAlarmAction(action);
  alarm.addOkAction(action);
}

/**
 * Async plumbing: the PostEventBus (EventBridge custom bus = the Observer
 * bus), the SQS queues that must survive a downstream outage (aws-stack.md
 * "Async / decoupling"), each with a DLQ, and the rules feeding them.
 * Consumers (Lambdas + event source mappings) live in the App stack.
 */
export class MessagingStack extends cdk.Stack {
  readonly postEventBus: events.EventBus;
  readonly notificationQueue: sqs.Queue;
  readonly mediaScanResultQueue: sqs.Queue;
  readonly predictionsQueue: sqs.Queue;
  /** Where every fanwire alarm sends ALARM and OK; App's alarms import its ARN. */
  readonly alarmTopic: sns.Topic;

  private readonly keyRef: kms.IKey;

  constructor(scope: Construct, id: string, props: MessagingStackProps) {
    super(scope, id, props);
    // Imported handle: stops Queue/target helpers adding grants to the key policy.
    this.keyRef = kms.Key.fromKeyArn(this, 'KeyRef', props.key.keyArn);

    // --- the alarm topic. No CMK, deliberately: CloudWatch can publish to a
    // KMS-encrypted topic only if the key policy grants
    // cloudwatch.amazonaws.com, the one CMK's policy lives in Fanwire-Data,
    // and this stack uses an imported key reference precisely so that it
    // never edits that policy. Notifications carry alarm names, metrics and
    // thresholds, no user data. No subscription either: the address is the
    // human's, subscribed by hand and never committed.
    this.alarmTopic = new sns.Topic(this, 'AlarmTopic', {
      displayName: 'fanwire alarms',
      enforceSSL: true,
    });
    // A topic policy replaces SNS's default one, so CloudWatch needs its own
    // allow, scoped to this account's alarms (confused deputy).
    this.alarmTopic.addToResourcePolicy(
      new iam.PolicyStatement({
        sid: 'AllowCloudWatchAlarms',
        principals: [new iam.ServicePrincipal('cloudwatch.amazonaws.com')],
        actions: ['sns:Publish'],
        resources: [this.alarmTopic.topicArn],
        conditions: {
          StringEquals: { 'aws:SourceAccount': this.account },
          ArnLike: { 'aws:SourceArn': `arn:${this.partition}:cloudwatch:${this.region}:${this.account}:alarm:*` },
        },
      }),
    );

    this.postEventBus = new events.EventBus(this, 'PostEventBus', {
      eventBusName: 'PostEventBus',
      description:
        'fanwire domain events (PostCreated, PostMentionedEvent, PostReported, UserFollowed, SportsDataLoaded, PicksSettled, PostLiked)',
    });

    // --- notifications: PostCreated / UserFollowed / PicksSettled / PostLiked -> queue -> notifications consumer Lambda
    const notifications = this.queueWithDlq('Notification', 'notifications', CONSUMER_TIMEOUTS.notifications, 5);
    this.notificationQueue = notifications.queue;
    const notificationRule = new events.Rule(this, 'NotificationRule', {
      eventBus: this.postEventBus,
      description: 'Domain events that can produce a notification',
      eventPattern: { detailType: ['PostCreated', 'UserFollowed', 'PicksSettled', 'PostLiked'] },
    });
    this.routeRuleToQueue(notificationRule, this.notificationQueue);

    // --- media: GuardDuty scan result for a quarantine object -> queue -> media Lambda.
    // Triggered by the scan RESULT, not raw ObjectCreated, so processing can't
    // race the scan and never starts on an unscanned object.
    const media = this.queueWithDlq('MediaScanResult', 'media-scan-results', CONSUMER_TIMEOUTS.media, 3);
    this.mediaScanResultQueue = media.queue;
    const scanRule = new events.Rule(this, 'MalwareScanResultRule', {
      // GuardDuty publishes scan results to the account's default bus.
      description: 'GuardDuty Malware Protection scan results for the fanwire quarantine bucket',
      eventPattern: {
        source: ['aws.guardduty'],
        detailType: ['GuardDuty Malware Protection Object Scan Result'],
        detail: { s3ObjectDetails: { bucketName: [props.quarantineBucket.bucketName] } },
      },
    });
    this.routeRuleToQueue(scanRule, this.mediaScanResultQueue);

    // --- predictions: SportsDataLoaded on PostEventBus, and a daily safety run,
    // -> one queue -> the predictions batch Lambda (ADR 0037). One entry point,
    // one DLQ and one retry policy for both triggers. maxReceiveCount 5: a run
    // that found the settlement lock held retries every 30 min, ~2.5 h in all.
    const predictions = this.queueWithDlq('Predictions', 'predictions', CONSUMER_TIMEOUTS.predictions, 5);
    this.predictionsQueue = predictions.queue;
    const predictionsRule = new events.Rule(this, 'PredictionsRule', {
      eventBus: this.postEventBus,
      description: 'A finished sports data load: settle picks',
      eventPattern: { detailType: ['SportsDataLoaded'] },
    });
    this.routeRuleToQueue(predictionsRule, this.predictionsQueue);
    // 15:00 UTC (ADR 0040 item 5). Schedules run only on the default bus. The
    // input is EventBridge-shaped so the handler reads `detail-type` the same
    // way for both triggers; without it the body is AWS's "Scheduled Event".
    const dailyRun = new events.Rule(this, 'PredictionsDailyRunSchedule', {
      description: 'The daily predictions safety run, 15:00 UTC',
      schedule: events.Schedule.expression('cron(0 15 * * ? *)'),
    });
    this.routeRuleToQueue(
      dailyRun,
      this.predictionsQueue,
      'AllowPredictionsDailyRunSchedule',
      events.RuleTargetInput.fromObject({ 'detail-type': 'PredictionsDailyRun', source: 'fanwire', detail: {} }),
    );

    // --- GuardDuty findings, Medium and above -> the alarm topic's email (INFRA-009).
    // Same account, default bus; no cross-account forwarding. Severity: Medium
    // 4.0-6.9, High 7.0-8.9, Critical 9.0-10.0. A distinct detail-type from the
    // scan results above, so the two rules never match the same event.
    const findingRule = new events.Rule(this, 'GuardDutyFindingRule', {
      description: 'GuardDuty findings of severity 4 or more (Medium, High, Critical) to the alarm topic',
      eventPattern: {
        source: ['aws.guardduty'],
        detailType: ['GuardDuty Finding'],
        detail: { severity: events.Match.greaterThanOrEqual(4) },
      },
    });
    this.routeRuleToTopic(
      findingRule,
      this.alarmTopic,
      'AllowEventBridgeGuardDutyFindings',
      events.RuleTargetInput.fromMultilineText(
        [
          `fanwire GuardDuty finding, severity ${events.EventField.fromPath('$.detail.severity')}: ${events.EventField.fromPath('$.detail.type')}`,
          `${events.EventField.fromPath('$.detail.title')}`,
          `Account ${events.EventField.fromPath('$.account')}, region ${events.EventField.fromPath('$.region')}, finding id ${events.EventField.fromPath('$.detail.id')}`,
        ].join('\n'),
      ),
    );
  }

  /**
   * Rule -> topic, the routeRuleToQueue pattern: one sns:Publish statement
   * scoped to this rule's ARN. (The stock targets.SnsTopic grant has no
   * source condition: a confused-deputy gap.)
   */
  private routeRuleToTopic(rule: events.Rule, topic: sns.Topic, sid: string, input: events.RuleTargetInput): void {
    rule.addTarget({ bind: () => ({ arn: topic.topicArn, input }) });
    topic.addToResourcePolicy(
      new iam.PolicyStatement({
        sid,
        principals: [new iam.ServicePrincipal('events.amazonaws.com')],
        actions: ['sns:Publish'],
        resources: [topic.topicArn],
        conditions: { ArnEquals: { 'aws:SourceArn': rule.ruleArn } },
      }),
    );
  }

  private queueWithDlq(id: string, purpose: string, consumerTimeout: cdk.Duration, maxReceiveCount: number) {
    const dlq = new sqs.Queue(this, `${id}Dlq`, {
      encryption: sqs.QueueEncryption.KMS,
      encryptionMasterKey: this.keyRef,
      dataKeyReuse: cdk.Duration.hours(1),
      enforceSSL: true,
      retentionPeriod: cdk.Duration.days(14),
    });
    cdk.Tags.of(dlq).add('purpose', `${purpose}-dlq`);
    const queue = new sqs.Queue(this, `${id}Queue`, {
      encryption: sqs.QueueEncryption.KMS,
      encryptionMasterKey: this.keyRef,
      dataKeyReuse: cdk.Duration.hours(1),
      enforceSSL: true,
      visibilityTimeout: cdk.Duration.seconds(consumerTimeout.toSeconds() * 6),
      deadLetterQueue: { queue: dlq, maxReceiveCount },
    });
    cdk.Tags.of(queue).add('purpose', purpose);
    this.dlqDepthAlarm(id, dlq);
    return { queue, dlq };
  }

  /** Each DLQ alarms on its first message, beside the queue it watches. */
  private dlqDepthAlarm(id: string, dlq: sqs.Queue): void {
    const alarm = new cloudwatch.Alarm(this, `${id}DlqDepthAlarm`, {
      alarmDescription: `fanwire: a message reached the ${id} dead-letter queue`,
      metric: dlq.metricApproximateNumberOfMessagesVisible({ statistic: 'Maximum', period: ALARM_PERIOD }),
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
      threshold: DLQ_DEPTH_THRESHOLD,
      evaluationPeriods: 1,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    });
    notifyAlarmTopic(alarm, this.alarmTopic);
  }

  /**
   * Rule -> queue with an explicit, single-action queue policy statement
   * scoped to this rule's ARN. (The stock targets.SqsQueue helper also grants
   * GetQueueAttributes/GetQueueUrl, which EventBridge doesn't need.) A queue
   * fed by several rules needs a distinct `sid` per rule: SQS rejects a
   * policy with duplicate Sids.
   */
  private routeRuleToQueue(
    rule: events.Rule,
    queue: sqs.Queue,
    sid = 'AllowEventBridgeRule',
    input?: events.RuleTargetInput,
  ): void {
    rule.addTarget({ bind: () => ({ arn: queue.queueArn, input }) });
    queue.addToResourcePolicy(
      new iam.PolicyStatement({
        sid,
        principals: [new iam.ServicePrincipal('events.amazonaws.com')],
        actions: ['sqs:SendMessage'],
        resources: [queue.queueArn],
        conditions: { ArnEquals: { 'aws:SourceArn': rule.ruleArn } },
      }),
    );
  }
}
