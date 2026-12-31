import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import * as agentcore from 'aws-cdk-lib/aws-bedrockagentcore';
import * as apigw from 'aws-cdk-lib/aws-apigatewayv2';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecrAssets from 'aws-cdk-lib/aws-ecr-assets';
import * as efs from 'aws-cdk-lib/aws-efs';
import * as events from 'aws-cdk-lib/aws-events';
import * as targets from 'aws-cdk-lib/aws-events-targets';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as logs from 'aws-cdk-lib/aws-logs';
import { Construct } from 'constructs';

const POOLS: Record<string, string[]> = { g6e: ['g6e.2xlarge', 'g6e.4xlarge'], g7: ['g7.2xlarge', 'g7e.2xlarge'], g5: ['g5.2xlarge', 'g5.4xlarge'], g6: ['g6.2xlarge', 'g6.4xlarge'] }; // tried in this order

/**
 * The director: an agent (Claude Agent SDK) that researches, models, films and cuts a video on its own and talks with the user meanwhile.
 *
 *   page -> HTTP API (Cognito JWT) -> Lambda -> AgentCore Runtime (microVM, one session per project) -> GPU runtimes (Instances, on demand)
 *
 * Projects live on EFS. The director mounts it through its runtime configuration; Instances runtimes cannot be given an EFS access point, so the GPU
 * containers run in PRIVILEGED mode and mount the same directories themselves. S3 and DynamoDB are limited to the session's own prefix and partition.
 * A stack of its own: it only refers to the network, pools, users and media bucket of the main stack. Deploy with infra/deploy-director.sh.
 */
export class DirectorStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);
    const parameter = (name: string, type = 'String') => new cdk.CfnParameter(this, name, { type }).valueAsString;
    const list = (name: string, type: string) => new cdk.CfnParameter(this, name, { type }).valueAsList;
    const vpcId = parameter('VpcId', 'AWS::EC2::VPC::Id');
    const subnetIds = list('SubnetIds', 'List<AWS::EC2::Subnet::Id>'); // two private subnets with a NAT route
    const renderGroupId = parameter('RenderSecurityGroupId', 'AWS::EC2::SecurityGroup::Id');
    const mediaBucket = parameter('MediaBucket');
    const seriesTable = parameter('SeriesTable'); // with the characters of the site's library
    const renderImage = parameter('RenderImageUri');
    const ttsPools = parameter('TtsPools');
    const userPoolId = parameter('UserPoolId');
    const clientId = parameter('UserPoolClientId');
    const siteUrl = parameter('SiteUrl');
    const renderSubnetIds = list('RenderSubnetIds', 'List<AWS::EC2::Subnet::Id>'); // the zones of the main stack's GPUs: types run out zone by zone
    const ttsRuntimes = `arn:aws:bedrock-agentcore:${this.region}:${this.account}:runtime/studiomaker_tts_*`;

    // ---------- Project storage ----------
    const directorGroup = new ec2.CfnSecurityGroup(this, 'DirectorGroup', { vpcId, groupDescription: 'StudioMaker director: outbound only',
      securityGroupEgress: [{ ipProtocol: '-1', cidrIp: '0.0.0.0/0' }] });
    const filesGroup = new ec2.CfnSecurityGroup(this, 'FilesGroup', { vpcId, groupDescription: 'StudioMaker director projects: NFS from the director and its GPUs',
      securityGroupIngress: [directorGroup.attrGroupId, renderGroupId].map((sourceSecurityGroupId) => ({ ipProtocol: 'tcp', fromPort: 2049, toPort: 2049, sourceSecurityGroupId })) });
    const files = new efs.CfnFileSystem(this, 'Files', { encrypted: true, throughputMode: 'elastic', performanceMode: 'generalPurpose',
      // Whoever mounts it, by IAM or plainly by NFS from a GPU machine, is never root: a project's files are open only to its own system user, and only for those who know
      // the secret name of its folder (director/agent/server.py). To fill /director/tools again, take the second statement away for that time.
      fileSystemPolicy: { Version: '2012-10-17', Statement: [
        { Sid: 'Mount', Effect: 'Allow', Principal: { AWS: '*' }, Action: ['elasticfilesystem:ClientMount', 'elasticfilesystem:ClientWrite'], Condition: { Bool: { 'elasticfilesystem:AccessedViaMountTarget': 'true' } } },
        { Sid: 'NobodyIsRoot', Effect: 'Deny', Principal: { AWS: '*' }, Action: 'elasticfilesystem:ClientRootAccess' },
      ] },
      backupPolicy: { status: 'ENABLED' }, lifecyclePolicies: [{ transitionToIa: 'AFTER_30_DAYS' }, { transitionToPrimaryStorageClass: 'AFTER_1_ACCESS' }],
      fileSystemTags: [{ key: 'Name', value: 'studiomaker-director' }] });
    files.applyRemovalPolicy(cdk.RemovalPolicy.RETAIN);
    const mounts = [0, 1].map((i) => new efs.CfnMountTarget(this, `Mount${i}`, { fileSystemId: files.ref, subnetId: cdk.Fn.select(i, subnetIds), securityGroups: [filesGroup.attrGroupId] }));
    // no fixed POSIX user: every project belongs to a system user of its own, see director/agent/server.py
    const access = new efs.CfnAccessPoint(this, 'Access', { fileSystemId: files.ref, rootDirectory: { path: '/director', creationInfo: { ownerUid: '0', ownerGid: '0', permissions: '755' } } });

    // pk = the project, which is also the id of its runtime session
    const table = new dynamodb.TableV2(this, 'Projects', {
      partitionKey: { name: 'pk', type: dynamodb.AttributeType.STRING }, sortKey: { name: 'sk', type: dynamodb.AttributeType.STRING },
      billing: dynamodb.Billing.onDemand(), removalPolicy: cdk.RemovalPolicy.RETAIN,
      globalSecondaryIndexes: [{ indexName: 'by_owner', partitionKey: { name: 'owner', type: dynamodb.AttributeType.STRING }, sortKey: { name: 'created', type: dynamodb.AttributeType.NUMBER } }],
    });

    // ---------- GPUs ----------
    const agentCore = new iam.ServicePrincipal('bedrock-agentcore.amazonaws.com', { conditions: { StringEquals: { 'aws:SourceAccount': this.account } } });
    const logging = [new iam.PolicyStatement({ actions: ['logs:CreateLogGroup', 'logs:CreateLogStream', 'logs:DescribeLogStreams', 'logs:PutLogEvents'], resources: [`arn:aws:logs:${this.region}:${this.account}:log-group:/aws/bedrock-agentcore/runtimes/*`] }),
      new iam.PolicyStatement({ actions: ['logs:DescribeLogGroups'], resources: ['*'] })];
    const pull = [new iam.PolicyStatement({ actions: ['ecr:GetAuthorizationToken'], resources: ['*'] }),
      new iam.PolicyStatement({ actions: ['ecr:BatchGetImage', 'ecr:GetDownloadUrlForLayer', 'ecr:BatchCheckLayerAvailability'], resources: [`arn:aws:ecr:${this.region}:${this.account}:repository/cdk-hnb659fds-container-assets-${this.account}-${this.region}`] })];
    const gpuRole = new iam.Role(this, 'GpuRole', { assumedBy: agentCore }); // the GPU container itself needs no AWS service
    [...logging, ...pull].forEach((s) => gpuRole.addToPolicy(s));
    // Machines of their own, with a larger disk than those of the main stack: models for pictures, sculptures and people (15-31 GB each) lie on it side by side.
    // A change of the disk replaces the provider and needs another name, because the old one goes last.
    const operatorRole = new iam.Role(this, 'GpuOperatorRole', { assumedBy: agentCore, managedPolicies: [iam.ManagedPolicy.fromAwsManagedPolicyName('BedrockAgentCoreRuntimeInstancesOperatorRolePolicy')] });
    const gpus = Object.entries(POOLS).map(([pool, allowedInstanceTypes]) => {
      const capacity = new agentcore.CfnCapacityProvider(this, `Capacity-${pool}`, {
        name: `studiomaker_director_${pool}_200`, permissionsConfiguration: { capacityProviderOperatorRoleArn: operatorRole.roleArn },
        computeConfiguration: { ec2Configuration: {
          launchTemplateSource: { launchParameters: { operatingSystem: 'LINUX_X86_64', instanceRequirements: { allowedInstanceTypes } } },
          vpcConfiguration: { subnets: renderSubnetIds, securityGroups: [renderGroupId] },
          rootVolume: { volumeType: 'gp3', freeSpaceGiB: 200, throughput: 500, iops: 6000, encrypted: true },
          lifecycleConfiguration: { idleInstanceTimeout: 900, maxLifetime: 28800 },
        } },
      });
      capacity.node.addDependency(operatorRole);
      const capacityArn = agentcore.CfnCapacityProvider.arnForCapacityProvider(capacity);
      const runtime = new agentcore.CfnRuntime(this, `Gpu-${pool}`, {
        agentRuntimeName: `studiomaker_director_gpu_${pool}`, roleArn: gpuRole.roleArn, protocolConfiguration: 'HTTP',
        agentRuntimeArtifact: { containerConfiguration: { containerUri: renderImage } },
        capacityProviderConfiguration: { capacityProviderArn: capacityArn },
        lifecycleConfiguration: { idleRuntimeSessionTimeout: 1200, maxLifetime: 28800 },
      });
      runtime.addPropertyOverride('CapacityProviderConfiguration.OperatingSystemConfiguration', { Linux: { PrivilegeMode: 'PRIVILEGED' } });
      runtime.node.addDependency(gpuRole);
      return `${pool}=${runtime.attrAgentRuntimeArn}=${capacityArn}`;
    });

    // ---------- The director ----------
    const image = new ecrAssets.DockerImageAsset(this, 'Image', { directory: path.join(__dirname, '../..'), file: 'director/Dockerfile', platform: ecrAssets.Platform.LINUX_ARM64,
      exclude: ['*', '!director', '!backend', 'director/**/__pycache__', 'backend/**/__pycache__', '!backend/studiomaker', '!backend/requirements.txt', 'backend/tests', 'backend/scripts'], ignoreMode: cdk.IgnoreMode.DOCKER });
    const role = new iam.Role(this, 'DirectorRole', { assumedBy: agentCore });
    const session = '${aws:AgentCoreRuntimeSourceSid}'; // resolved by IAM to the id of the calling session
    const bucket = `arn:aws:s3:::${mediaBucket}`;
    [...logging, ...pull,
      new iam.PolicyStatement({ actions: ['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream', 'bedrock:GetInferenceProfile'],
        resources: [`arn:aws:bedrock:*:${this.account}:inference-profile/us.anthropic.*`, 'arn:aws:bedrock:us-*::foundation-model/anthropic.*'] }),
      new iam.PolicyStatement({ actions: ['bedrock:ListInferenceProfiles'], resources: ['*'] }),
      new iam.PolicyStatement({ actions: ['bedrock-agentcore:InvokeWebSearch'], resources: [`arn:aws:bedrock-agentcore:${this.region}:aws:tool/web-search.v1`] }),
      new iam.PolicyStatement({ actions: ['bedrock-agentcore:InvokeAgentRuntime', 'bedrock-agentcore:InvokeAgentRuntimeCommand'],
        resources: [`arn:aws:bedrock-agentcore:${this.region}:${this.account}:runtime/studiomaker_director_gpu_*`, ttsRuntimes] }),
      new iam.PolicyStatement({ actions: ['bedrock-agentcore:DeleteCapacityProviderSession'], resources: [`arn:aws:bedrock-agentcore:${this.region}:${this.account}:capacity-provider/studiomaker_render_*`, `arn:aws:bedrock-agentcore:${this.region}:${this.account}:capacity-provider/studiomaker_director_*`] }),
      new iam.PolicyStatement({ actions: ['s3:GetObject', 's3:PutObject'], resources: [`${bucket}/media/director/${session}/*`, `${bucket}/work/director/${session}/*`] }),
      new iam.PolicyStatement({ actions: ['s3:GetObject'], resources: [`${bucket}/director-assets/*`, `${bucket}/media/models/*`] }), // library models: their random ids are only told to projects that may use them
      new iam.PolicyStatement({ actions: ['dynamodb:PutItem', 'dynamodb:GetItem', 'dynamodb:UpdateItem', 'dynamodb:Query'], resources: [table.tableArn],
        conditions: { 'ForAllValues:StringEquals': { 'dynamodb:LeadingKeys': [session] } } }),
      new iam.PolicyStatement({ actions: ['elasticfilesystem:DescribeAccessPoints', 'elasticfilesystem:DescribeMountTargets'], resources: ['*'] }),
      new iam.PolicyStatement({ actions: ['elasticfilesystem:ClientMount', 'elasticfilesystem:ClientWrite'], resources: [files.attrArn],
        conditions: { StringEquals: { 'elasticfilesystem:AccessPointArn': access.attrArn } } }),
    ].forEach((s) => role.addToPolicy(s));
    // Two agents, one image: the director works through fixed stages, the creator (mode "free", director/agent/creator.py) talks with the user and has a live line to the page.
    const agent = (id: string, agentRuntimeName: string) => {
      const runtime = new agentcore.CfnRuntime(this, id, {
        agentRuntimeName, roleArn: role.roleArn, protocolConfiguration: 'HTTP', platformVersion: 'V2',
        agentRuntimeArtifact: { containerConfiguration: { containerUri: image.imageUri } },
        networkConfiguration: { networkMode: 'VPC', networkModeConfig: { subnets: subnetIds, securityGroups: [directorGroup.attrGroupId] } },
        filesystemConfigurations: [{ efsAccessPoint: { accessPointArn: access.attrArn, mountPath: '/mnt/work' } }],
        lifecycleConfiguration: { idleRuntimeSessionTimeout: 3600, maxLifetime: 28800 }, // while it waits for the user it may go; the project continues from EFS
        environmentVariables: {
          TABLE: table.tableName, MEDIA_BUCKET: mediaBucket, GPU_RUNTIMES: gpus.join(','), TTS_POOLS: ttsPools, AWS_REGION: this.region,
          EFS_IPS: cdk.Fn.join(',', mounts.map((m) => m.attrIpAddress)), MODEL: 'us.anthropic.claude-opus-5-6', SMALL_MODEL: 'us.anthropic.claude-sonnet-5-6',
        },
      });
      runtime.addPropertyOverride('ResourceConfigurations', [{ MinimumMemoryInMiB: 8192 }]); // 2 vCPU, bursts to four times that
      runtime.node.addDependency(role, ...mounts);
      return runtime;
    };
    const director = agent('Director', 'studiomaker_director');
    const creator = agent('Creator', 'studiomaker_creator');

    // ---------- API ----------
    const code = { runtime: lambda.Runtime.PYTHON_3_13, architecture: lambda.Architecture.ARM_64, code: lambda.Code.fromAsset(path.join(__dirname, '../../director/api')), memorySize: 512, logRetention: logs.RetentionDays.ONE_MONTH };
    const environment = { TABLE: table.tableName, RUNTIME: director.attrAgentRuntimeArn, RUNTIME_FREE: creator.attrAgentRuntimeArn, MEDIA_BUCKET: mediaBucket, SERIES_TABLE: seriesTable };
    // talks to the sessions: starting one takes longer than the page's request may last
    const messenger = new lambda.Function(this, 'Session', { ...code, handler: 'handler.session', timeout: cdk.Duration.minutes(8), retryAttempts: 0, environment });
    const handler = new lambda.Function(this, 'Api', { ...code, handler: 'handler.main', timeout: cdk.Duration.seconds(29), environment: { ...environment, SESSION: messenger.functionName } });
    messenger.grantInvoke(handler);
    for (const f of [messenger, handler]) {
      table.grantReadWriteData(f);
      f.addToRolePolicy(new iam.PolicyStatement({ actions: ['bedrock-agentcore:InvokeAgentRuntime', 'bedrock-agentcore:StopRuntimeSession'], resources: [director, creator].flatMap((r) => [r.attrAgentRuntimeArn, `${r.attrAgentRuntimeArn}/*`]) }));
    }
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['s3:PutObject'], resources: [`${bucket}/media/director/*`] })); // reference pictures of the user
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['s3:GetObject'], resources: [`${bucket}/media/director/*`, `${bucket}/media/figures/*`] })); // a project's model goes into the library, a character into a project
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['dynamodb:GetItem', 'dynamodb:Query'], resources: [`arn:aws:dynamodb:${this.region}:${this.account}:table/${seriesTable}`] }));
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['s3:PutObject'], resources: [`${bucket}/media/models/*`] }));
    // the toolbox: its entries lie under kit/, copies for one project under the work folder of its session, where the agent also puts what it offers
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['s3:GetObject', 's3:PutObject'], resources: [`${bucket}/kit/*`, `${bucket}/work/director/*`] }));
    // the address of the live line is signed with this function's rights
    handler.addToRolePolicy(new iam.PolicyStatement({ actions: ['bedrock-agentcore:InvokeAgentRuntimeWithWebSocketStream'], resources: [creator.attrAgentRuntimeArn, `${creator.attrAgentRuntimeArn}/*`] }));
    new events.Rule(this, 'Watch', { schedule: events.Schedule.rate(cdk.Duration.minutes(5)), targets: [new targets.LambdaFunction(messenger)] }); // resumes projects whose session ended
    const api = new apigw.CfnApi(this, 'Http', { name: 'studiomaker-director', protocolType: 'HTTP',
      corsConfiguration: { allowOrigins: [siteUrl], allowHeaders: ['authorization', 'content-type'], allowMethods: ['GET', 'POST'], maxAge: 3600 } });
    const authorizer = new apigw.CfnAuthorizer(this, 'Users', { apiId: api.ref, name: 'cognito', authorizerType: 'JWT', identitySource: ['$request.header.Authorization'],
      jwtConfiguration: { issuer: `https://cognito-idp.${this.region}.amazonaws.com/${userPoolId}`, audience: [clientId] } });
    const integration = new apigw.CfnIntegration(this, 'Integration', { apiId: api.ref, integrationType: 'AWS_PROXY', integrationUri: handler.functionArn, payloadFormatVersion: '2.0' });
    ['GET', 'POST'].forEach((method) => new apigw.CfnRoute(this, method, { apiId: api.ref, routeKey: `${method} /{proxy+}`, target: `integrations/${integration.ref}`, authorizationType: 'JWT', authorizerId: authorizer.ref }));
    new apigw.CfnStage(this, 'Stage', { apiId: api.ref, stageName: '$default', autoDeploy: true, defaultRouteSettings: { throttlingRateLimit: 50, throttlingBurstLimit: 100 } });
    handler.addPermission('Http', { principal: new iam.ServicePrincipal('apigateway.amazonaws.com'), sourceArn: `arn:aws:execute-api:${this.region}:${this.account}:${api.ref}/*` });

    new cdk.CfnOutput(this, 'ApiUrl', { value: api.attrApiEndpoint });
    new cdk.CfnOutput(this, 'ApiFunction', { value: handler.functionName });
    new cdk.CfnOutput(this, 'RuntimeArn', { value: director.attrAgentRuntimeArn });
    new cdk.CfnOutput(this, 'CreatorArn', { value: creator.attrAgentRuntimeArn });
    new cdk.CfnOutput(this, 'Table', { value: table.tableName });
  }
}
