import * as cdk from 'aws-cdk-lib';
import * as agentcore from 'aws-cdk-lib/aws-bedrockagentcore';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import { Construct } from 'constructs';

const IDLE = 900;            // seconds without work until the GPU goes away
const LIFETIME = 86400;      // a long film may take hours
const DATA_GIB = 500;
/** Everybody calls with this session id, because the data volume belongs to it: another id gets an empty volume. */
export const GPU_SESSION = 'studiomaker-film-lab-gpu-session-000001';

/**
 * The modelling GPU on AgentCore Runtime Instances: characters of the web page (3D 角色) and the film lab. It starts with the first job and goes 15 minutes after the
 * last one. The web page puts its jobs into a queue and calls the runtime, which works through the queue (backend/gpu_lab/server.py).
 *
 * Lasting data (model weights, sets) is on a 500 GB EBS volume that belongs to the *session*: whoever calls with the same session id gets the same volume.
 * Temporary files are on the NVMe disk of the instance, which the container mounts itself; that needs PRIVILEGED mode.
 *
 * Deleting the capacity provider or the session deletes the volume, and any change to the capacity provider replaces it. AgentCore offers no snapshot of
 * the volume, so a copy of the data is kept in the media bucket under gpu-data/. Deploy with infra/deploy-gpu.sh.
 */
export class GpuStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);
    const parameter = (name: string, description: string, type = 'String') => new cdk.CfnParameter(this, name, { type, description });
    const vpcId = parameter('VpcId', 'VPC of the main stack', 'AWS::EC2::VPC::Id').valueAsString;
    const subnetIds = parameter('SubnetIds', 'Private subnets with a NAT route, one per zone: GPUs run out zone by zone', 'List<AWS::EC2::Subnet::Id>').valueAsList;
    const mediaBucket = parameter('MediaBucket', 'Media bucket of the main stack').valueAsString;
    const seriesTable = parameter('SeriesTable', 'Table of dramas and characters of the main stack').valueAsString;
    const imageUri = parameter('ImageUri', 'Image of backend/gpu_lab in the asset repository').valueAsString;

    const agentCore = new iam.ServicePrincipal('bedrock-agentcore.amazonaws.com', { conditions: { StringEquals: { 'aws:SourceAccount': this.account } } });
    const operatorRole = new iam.Role(this, 'OperatorRole', {
      assumedBy: agentCore,
      managedPolicies: [iam.ManagedPolicy.fromAwsManagedPolicyName('BedrockAgentCoreRuntimeInstancesOperatorRolePolicy')],
    });
    const role = new iam.Role(this, 'Role', { assumedBy: agentCore });
    const allow = (actions: string[], resources: string[], conditions?: Record<string, unknown>) => role.addToPolicy(new iam.PolicyStatement({ actions, resources, conditions }));
    const bucketArn = `arn:aws:s3:::${mediaBucket}`;
    allow(['s3:GetObject', 's3:PutObject'], ['work/lab/*', 'gpu-data/*'].map((path) => `${bucketArn}/${path}`));
    allow(['s3:ListBucket'], [bucketArn], { StringLike: { 's3:prefix': ['work/lab/*', 'gpu-data/*'] } });
    // the characters of the web page: queue, records, files, and the models that design and judge
    const queue = new sqs.Queue(this, 'Jobs', {
      visibilityTimeout: cdk.Duration.minutes(15), // the worker keeps extending it while a job runs
      deadLetterQueue: { queue: new sqs.Queue(this, 'Failed', { retentionPeriod: cdk.Duration.days(14), enforceSSL: true }), maxReceiveCount: 4 }, // figure_studio.py gives up earlier
      enforceSSL: true,
    });
    queue.grantConsumeMessages(role);
    allow(['s3:GetObject', 's3:PutObject'], [`${bucketArn}/media/figures/*`]);
    allow(['dynamodb:GetItem', 'dynamodb:PutItem', 'dynamodb:UpdateItem', 'dynamodb:Query'], [`arn:aws:dynamodb:${this.region}:${this.account}:table/${seriesTable}`]);
    allow(['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream'], [
      `arn:aws:bedrock:${this.region}:${this.account}:project/default`,
      ...['anthropic.claude-opus-5-6', 'anthropic.claude-opus-5', 'openai.gpt-6.2-astra'].flatMap((model) => [
        `arn:aws:bedrock:${this.region}:${this.account}:inference-profile/us.${model}`, `arn:aws:bedrock:us-*::foundation-model/${model}`]),
    ]);
    allow(['ecr:GetAuthorizationToken'], ['*']);
    allow(['ecr:BatchGetImage', 'ecr:GetDownloadUrlForLayer', 'ecr:BatchCheckLayerAvailability'],
      [`arn:aws:ecr:${this.region}:${this.account}:repository/cdk-hnb659fds-container-assets-${this.account}-${this.region}`]);
    allow(['logs:CreateLogGroup', 'logs:CreateLogStream', 'logs:DescribeLogStreams', 'logs:PutLogEvents'],
      [`arn:aws:logs:${this.region}:${this.account}:log-group:/aws/bedrock-agentcore/runtimes/*`]);
    allow(['logs:DescribeLogGroups'], ['*']);

    const group = new ec2.CfnSecurityGroup(this, 'SecurityGroup', {
      vpcId, groupDescription: 'StudioMaker film lab GPU: outbound only', securityGroupEgress: [{ ipProtocol: '-1', cidrIp: '0.0.0.0/0' }],
    });
    const capacity = new agentcore.CfnCapacityProvider(this, 'Capacity', {
      name: 'studiomaker_lab',
      permissionsConfiguration: { capacityProviderOperatorRoleArn: operatorRole.roleArn },
      computeConfiguration: {
        ec2Configuration: {
          // all have one L40S with 48 GB and an NVMe disk. The volume ties the session to one zone, so there must be a choice of sizes
          launchTemplateSource: { launchParameters: { operatingSystem: 'LINUX_X86_64', instanceRequirements: { allowedInstanceTypes: ['g6e.2xlarge', 'g6e.4xlarge', 'g6e.8xlarge'] } } },
          vpcConfiguration: { subnets: subnetIds, securityGroups: [group.attrGroupId] },
          volumes: [{ ebsConfiguration: { name: 'data', sizeGiB: DATA_GIB, volumeType: 'gp3', iops: 3000, throughput: 400, encrypted: true } }],
          rootVolume: { volumeType: 'gp3', freeSpaceGiB: 40, throughput: 500, iops: 6000, encrypted: true },
          lifecycleConfiguration: { idleInstanceTimeout: IDLE, maxLifetime: LIFETIME },
        },
      },
    });
    capacity.applyRemovalPolicy(cdk.RemovalPolicy.RETAIN); // it owns the volume
    capacity.node.addDependency(operatorRole);
    const runtime = new agentcore.CfnRuntime(this, 'Runtime', {
      agentRuntimeName: 'studiomaker_lab_gpu',
      roleArn: role.roleArn,
      agentRuntimeArtifact: { containerConfiguration: { containerUri: imageUri } },
      protocolConfiguration: 'HTTP',
      capacityProviderConfiguration: { capacityProviderArn: agentcore.CfnCapacityProvider.arnForCapacityProvider(capacity) },
      filesystemConfigurations: [{ capacityProviderVolume: { volumeName: 'data', mountPath: '/mnt/data' } }],
      lifecycleConfiguration: { idleRuntimeSessionTimeout: IDLE, maxLifetime: LIFETIME },
      environmentVariables: { BUCKET: mediaBucket, DATA: '/mnt/data', MODEL_QUEUE_URL: queue.queueUrl, SERIES_TABLE: seriesTable },
    });
    runtime.addPropertyOverride('CapacityProviderConfiguration.OperatingSystemConfiguration', { Linux: { PrivilegeMode: 'PRIVILEGED' } });
    runtime.node.addDependency(role);

    // The main stack finds the service here
    new ssm.StringParameter(this, 'RuntimeArn', { parameterName: '/studiomaker/gpu/runtime-arn', stringValue: runtime.attrAgentRuntimeArn });
    new ssm.StringParameter(this, 'QueueUrl', { parameterName: '/studiomaker/gpu/queue-url', stringValue: queue.queueUrl });
    new cdk.CfnOutput(this, 'Arn', { value: runtime.attrAgentRuntimeArn });
    new cdk.CfnOutput(this, 'CapacityProviderId', { value: capacity.attrCapacityProviderId });
  }
}
