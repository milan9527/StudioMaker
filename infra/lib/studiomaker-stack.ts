import * as path from 'path';
import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import * as appscaling from 'aws-cdk-lib/aws-applicationautoscaling';
import * as agentcore from 'aws-cdk-lib/aws-bedrockagentcore';
import * as cloudfront from 'aws-cdk-lib/aws-cloudfront';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as cwActions from 'aws-cdk-lib/aws-cloudwatch-actions';
import * as codebuild from 'aws-cdk-lib/aws-codebuild';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as origins from 'aws-cdk-lib/aws-cloudfront-origins';
import * as ecrAssets from 'aws-cdk-lib/aws-ecr-assets';
import * as dynamodb from 'aws-cdk-lib/aws-dynamodb';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as ecsPatterns from 'aws-cdk-lib/aws-ecs-patterns';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as logs from 'aws-cdk-lib/aws-logs';
import * as s3 from 'aws-cdk-lib/aws-s3';
import * as s3deploy from 'aws-cdk-lib/aws-s3-deployment';
import * as sqs from 'aws-cdk-lib/aws-sqs';
import * as ssm from 'aws-cdk-lib/aws-ssm';
import { GPU_SESSION } from './gpu-stack';


/**
 * CloudFront (single domain)
 *   /*        -> S3 frontend bucket (OAC)
 *   /media/*  -> S3 media bucket (OAC)
 *   /api/*    -> VPC origin -> internal ALB -> ECS Fargate API service
 * SQS -> ECS Fargate worker service (scales on queue depth, 0..N): the selected model writes each shot as an
 *        HTML animation, headless Chromium renders it, ffmpeg adds voice-over and subtitles
 * Photorealistic shots are path-traced by Blender on GPU instances that AgentCore Runtime starts per video.
 * DynamoDB job table shared by API and worker. Cognito user pool for sign-in (managed login, PKCE).
 */
export class StudioMakerStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props: cdk.StackProps) {
    super(scope, id, props);

    // ---------- Storage ----------
    const siteBucket = new s3.Bucket(this, 'SiteBucket', {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: true,
    });

    const mediaBucket = new s3.Bucket(this, 'MediaBucket', {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      lifecycleRules: [{ prefix: 'work/', expiration: cdk.Duration.days(7) }],
      cors: [{ allowedMethods: [s3.HttpMethods.POST], allowedOrigins: ['*'], allowedHeaders: ['*'], maxAge: 3600 }], // large files of the user go here directly, each with a signed form (director/api)
      removalPolicy: cdk.RemovalPolicy.RETAIN, // finished videos outlive the stack
    });

    const jobsTable = new dynamodb.TableV2(this, 'JobsTable', {
      partitionKey: { name: 'id', type: dynamodb.AttributeType.STRING },
      billing: dynamodb.Billing.onDemand(),
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
      globalSecondaryIndexes: [
        {
          indexName: 'by_created',
          partitionKey: { name: 'kind', type: dynamodb.AttributeType.STRING },
          sortKey: { name: 'created_at', type: dynamodb.AttributeType.NUMBER },
        },
        {
          // per-user job history
          indexName: 'by_owner',
          partitionKey: { name: 'owner', type: dynamodb.AttributeType.STRING },
          sortKey: { name: 'created_at', type: dynamodb.AttributeType.NUMBER },
        },
      ],
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });

    // Short-drama studio: one partition per series (series, episodes and every candidate), see backend/studiomaker/series.py
    const seriesTable = new dynamodb.TableV2(this, 'SeriesTable', {
      partitionKey: { name: 'id', type: dynamodb.AttributeType.STRING },
      sortKey: { name: 'sk', type: dynamodb.AttributeType.STRING },
      globalSecondaryIndexes: [{
        indexName: 'by_owner',
        partitionKey: { name: 'owner', type: dynamodb.AttributeType.STRING },
        sortKey: { name: 'created_at', type: dynamodb.AttributeType.NUMBER },
      }],
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });

    const dlq = new sqs.Queue(this, 'JobsDlq', { retentionPeriod: cdk.Duration.days(14), enforceSSL: true });
    const jobsQueue = new sqs.Queue(this, 'JobsQueue', {
      // Default only: the worker takes a shorter lease and keeps extending it while a job runs
      visibilityTimeout: cdk.Duration.minutes(60),
      deadLetterQueue: { queue: dlq, maxReceiveCount: 2 },
      enforceSSL: true,
    });

    // ---------- Users ----------
    const userPool = new cognito.UserPool(this, 'UserPool', {
      userPoolName: 'studiomaker-users',
      // Every job spends model tokens: accounts are created by an admin unless sign-up is enabled
      selfSignUpEnabled: this.node.tryGetContext('selfSignUp') === 'true',
      signInAliases: { email: true },
      autoVerify: { email: true },
      standardAttributes: { email: { required: true, mutable: true } },
      passwordPolicy: { minLength: 10, requireSymbols: false },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      mfa: cognito.Mfa.OPTIONAL,
      mfaSecondFactor: { otp: true, sms: false },
      featurePlan: cognito.FeaturePlan.ESSENTIALS,
      deletionProtection: true,
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    const userPoolDomain = userPool.addDomain('Domain', {
      cognitoDomain: { domainPrefix: `studiomaker-${this.account}` },
      managedLoginVersion: cognito.ManagedLoginVersion.NEWER_MANAGED_LOGIN,
    });

    // ---------- Network ----------
    const vpc = new ec2.Vpc(this, 'Vpc', {
      maxAzs: 2,
      natGateways: 1,
      subnetConfiguration: [
        { name: 'public', subnetType: ec2.SubnetType.PUBLIC, cidrMask: 24 },
        { name: 'private', subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS, cidrMask: 22 },
      ],
    });
    vpc.addGatewayEndpoint('S3Endpoint', { service: ec2.GatewayVpcEndpointAwsService.S3 });
    vpc.addGatewayEndpoint('DynamoEndpoint', { service: ec2.GatewayVpcEndpointAwsService.DYNAMODB });

    const cluster = new ecs.Cluster(this, 'Cluster', { vpc, containerInsightsV2: ecs.ContainerInsights.ENABLED });

    // One image for both services (API by default, worker overrides the command)
    const image = ecs.ContainerImage.fromAsset(path.join(__dirname, '../../backend'), {
      platform: cdk.aws_ecr_assets.Platform.LINUX_ARM64,
    });
    const runtimePlatform = {
      cpuArchitecture: ecs.CpuArchitecture.ARM64,
      operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
    };

    // ---------- GPU renderer (AgentCore Runtime on EC2 instances) ----------
    // The worker opens one session per photorealistic video and deletes it when done, which terminates the
    // instance. The idle timeouts only matter if a worker dies halfway.
    const renderImage = new ecrAssets.DockerImageAsset(this, 'RenderImage', {
      directory: path.join(__dirname, '../../backend'),
      file: 'Dockerfile.render',
      platform: ecrAssets.Platform.LINUX_AMD64,
    });
    const ttsImage = new ecrAssets.DockerImageAsset(this, 'TtsImage', {     // Qwen3-TTS narration
      directory: path.join(__dirname, '../../backend'),
      file: 'Dockerfile.tts',
      platform: ecrAssets.Platform.LINUX_AMD64,
    });
    const agentCore = new iam.ServicePrincipal('bedrock-agentcore.amazonaws.com', {
      conditions: { StringEquals: { 'aws:SourceAccount': this.account } },
    });
    const operatorRole = new iam.Role(this, 'RenderOperatorRole', {
      assumedBy: agentCore,
      managedPolicies: [iam.ManagedPolicy.fromAwsManagedPolicyName('BedrockAgentCoreRuntimeInstancesOperatorRolePolicy')],
    });
    const renderRole = new iam.Role(this, 'RenderRole', { assumedBy: agentCore });
    renderImage.repository.grantPull(renderRole);
    ttsImage.repository.grantPull(renderRole);
    mediaBucket.grantPut(renderRole, 'work/*');
    renderRole.addToPolicy(new iam.PolicyStatement({
      actions: ['logs:CreateLogGroup', 'logs:CreateLogStream', 'logs:DescribeLogStreams', 'logs:PutLogEvents'],
      resources: [`arn:aws:logs:${this.region}:${this.account}:log-group:/aws/bedrock-agentcore/runtimes/*`],
    }));
    renderRole.addToPolicy(new iam.PolicyStatement({ actions: ['logs:DescribeLogGroups'], resources: ['*'] }));
    const renderSecurityGroup = new ec2.SecurityGroup(this, 'RenderSecurityGroup', {
      vpc, description: 'StudioMaker GPU renderer: outbound only',
    });
    // GPU types regularly run out per Availability Zone, so use more zones than the services do...
    const renderSubnets = vpc.selectSubnets({ subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS }).subnets;
    const nat = vpc.publicSubnets[0].node.findChild('NATGateway') as ec2.CfnNatGateway;
    const extraSubnets = ['c', 'd', 'f'].map((zone, index) => {
      const subnet = new ec2.PrivateSubnet(this, `RenderSubnet${zone.toUpperCase()}`, {
        vpcId: vpc.vpcId, availabilityZone: `${this.region}${zone}`, cidrBlock: `10.0.${64 + index * 4}.0/22`,
      });
      subnet.addDefaultNatRoute(nat.ref);
      return subnet;
    });
    vpc.addGatewayEndpoint('RenderS3Endpoint', {   // container layers come from S3; keep them off the NAT gateway
      service: ec2.GatewayVpcEndpointAwsService.S3, subnets: [{ subnets: extraSubnets }],
    });
    // ...and several pools, which the worker tries in this order.
    const renderPools = Object.entries({
      g6e: ['g6e.2xlarge', 'g6e.4xlarge'],
      g7: ['g7.2xlarge', 'g7e.2xlarge'],
      g5: ['g5.2xlarge', 'g5.4xlarge'],
      g6: ['g6.2xlarge', 'g6.4xlarge'],
    }).map(([pool, allowedInstanceTypes]) => {
      const capacity = new agentcore.CfnCapacityProvider(this, `RenderCapacity-${pool}`, {
        name: `studiomaker_render_${pool}`,
        permissionsConfiguration: { capacityProviderOperatorRoleArn: operatorRole.roleArn },
        computeConfiguration: {
          ec2Configuration: {
            launchTemplateSource: {
              launchParameters: { operatingSystem: 'LINUX_X86_64', instanceRequirements: { allowedInstanceTypes } },
            },
            vpcConfiguration: {
              subnets: [...renderSubnets, ...extraSubnets].map((subnet) => subnet.subnetId),
              securityGroups: [renderSecurityGroup.securityGroupId],
            },
            rootVolume: { volumeType: 'gp3', freeSpaceGiB: 60, throughput: 500, iops: 6000, encrypted: true },
            lifecycleConfiguration: { idleInstanceTimeout: 900, maxLifetime: 28800 },
          },
        },
      });
      capacity.node.addDependency(operatorRole);
      const capacityArn = agentcore.CfnCapacityProvider.arnForCapacityProvider(capacity);
      const runtime = new agentcore.CfnRuntime(this, `RenderRuntime-${pool}`, {
        agentRuntimeName: `studiomaker_render_${pool}`,
        roleArn: renderRole.roleArn,
        agentRuntimeArtifact: { containerConfiguration: { containerUri: renderImage.imageUri } },
        protocolConfiguration: 'HTTP',
        capacityProviderConfiguration: { capacityProviderArn: capacityArn },
        lifecycleConfiguration: { idleRuntimeSessionTimeout: 900, maxLifetime: 28800 },
      });
      runtime.node.addDependency(renderRole);
      const ttsRuntime = new agentcore.CfnRuntime(this, `TtsRuntime-${pool}`, {
        agentRuntimeName: `studiomaker_tts_${pool}`,
        roleArn: renderRole.roleArn,
        agentRuntimeArtifact: { containerConfiguration: { containerUri: ttsImage.imageUri } },
        protocolConfiguration: 'HTTP',
        capacityProviderConfiguration: { capacityProviderArn: capacityArn },
        lifecycleConfiguration: { idleRuntimeSessionTimeout: 900, maxLifetime: 3600 },
      });
      ttsRuntime.node.addDependency(renderRole);
      return { pool, ttsArn: ttsRuntime.attrAgentRuntimeArn, runtimeArn: runtime.attrAgentRuntimeArn, capacityArn, capacityId: capacity.attrCapacityProviderId };
    });

    const environment = {
      CLAUDE_REGION: 'us-east-1',
      CLAUDE_MODEL: 'us.anthropic.claude-opus-5-6',
      POLLY_REGION: 'us-east-1',
      MAX_PARALLEL_SHOTS: '6',
      MEDIA_BUCKET: mediaBucket.bucketName,
      JOBS_TABLE: jobsTable.tableName,
      SERIES_TABLE: seriesTable.tableName,
      JOBS_QUEUE_URL: jobsQueue.queueUrl,
      RENDER_POOLS: renderPools.map((pool) => `${pool.runtimeArn}=${pool.capacityId}`).join(','),
      // speech needs little GPU power, so the cheaper types come first
      TTS_POOLS: ['g6', 'g5', 'g7', 'g6e'].map((name) => renderPools.find((pool) => pool.pool === name)!)
        .map((pool) => `${pool.ttsArn}=${pool.capacityId}`).join(','),
    };

    // The GPU for 3D modelling is a stack of its own (gpu-stack.ts) that leaves its addresses here. It needs the network and bucket of this stack, so the very first
    // deployment of this one runs with -c modelling=off, which hides the character library.
    const modelling = this.node.tryGetContext('modelling') === 'off' ? undefined : {
      runtime: ssm.StringParameter.valueForStringParameter(this, '/studiomaker/gpu/runtime-arn'), queue: ssm.StringParameter.valueForStringParameter(this, '/studiomaker/gpu/queue-url'),
    };

    // ---------- API service (internal ALB) ----------
    const api = new ecsPatterns.ApplicationLoadBalancedFargateService(this, 'Api', {
      cluster,
      publicLoadBalancer: false,
      openListener: false,
      taskSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      cpu: 512,
      memoryLimitMiB: 1024,
      desiredCount: 1,
      runtimePlatform,
      minHealthyPercent: 100,
      circuitBreaker: { rollback: true },
      idleTimeout: cdk.Duration.seconds(90),
      taskImageOptions: {
        image,
        containerPort: 8000,
        environment: { ...environment, ...(modelling && { MODEL_QUEUE_URL: modelling.queue, GPU_RUNTIME_ARN: modelling.runtime, GPU_SESSION }) },
        logDriver: ecs.LogDrivers.awsLogs({ streamPrefix: 'api', logRetention: logs.RetentionDays.ONE_MONTH }),
      },
    });
    api.targetGroup.configureHealthCheck({ path: '/api/health', healthyHttpCodes: '200' });
    api.targetGroup.setAttribute('deregistration_delay.timeout_seconds', '30');
    const apiScaling = api.service.autoScaleTaskCount({ minCapacity: 1, maxCapacity: 4 });
    apiScaling.scaleOnCpuUtilization('Cpu', { targetUtilizationPercent: 60 });

    // Only CloudFront (VPC origin ENIs) may reach the internal ALB
    const cloudfrontPrefixList = ec2.PrefixList.fromLookup(this, 'CloudFrontOriginFacing', {
      prefixListName: 'com.amazonaws.global.cloudfront.origin-facing',
    });
    api.loadBalancer.connections.allowFrom(
      ec2.Peer.prefixList(cloudfrontPrefixList.prefixListId), ec2.Port.tcp(80), 'CloudFront VPC origin');

    // ---------- Worker service (SQS consumer) ----------
    const worker = new ecsPatterns.QueueProcessingFargateService(this, 'Worker', {
      cluster,
      queue: jobsQueue,
      image,
      command: ['python', 'worker.py'],
      cpu: 4096,
      memoryLimitMiB: 16384, // several headless Chromium renders run at once; drama sets are detailed
      ephemeralStorageGiB: 30,
      runtimePlatform,
      environment,
      minScalingCapacity: 0,
      maxScalingCapacity: 3,
      // scale out by one task per waiting job; scaling in is handled below. CPU says nothing about
      // load here: workers sit idle while the model writes.
      disableCpuBasedScaling: true,
      scalingSteps: [
        { lower: 1, change: +1 },
        { lower: 3, change: +2 },
      ],
      taskSubnets: { subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS },
      minHealthyPercent: 0,
      circuitBreaker: { rollback: true },
      logDriver: ecs.LogDrivers.awsLogs({ streamPrefix: 'worker', logRetention: logs.RetentionDays.ONE_MONTH }),
    });
    // A job is invisible in the queue while it renders, so only scale to zero once no job has been
    // waiting or in flight for 5 minutes.
    const scaleToZero = new appscaling.StepScalingAction(this, 'WorkerScaleToZero', {
      scalingTarget: worker.service.node.findChild('TaskCount').node.findChild('Target') as appscaling.ScalableTarget,
      adjustmentType: appscaling.AdjustmentType.EXACT_CAPACITY,
      metricAggregationType: appscaling.MetricAggregationType.MAXIMUM,
      cooldown: cdk.Duration.seconds(90),
    });
    scaleToZero.addAdjustment({ adjustment: 0, upperBound: 0 });
    const queueMetric = { period: cdk.Duration.minutes(1), statistic: 'Maximum' };
    new cloudwatch.Alarm(this, 'WorkerIdle', {
      metric: new cloudwatch.MathExpression({
        expression: 'waiting + inflight',
        usingMetrics: {
          waiting: jobsQueue.metricApproximateNumberOfMessagesVisible(queueMetric),
          inflight: jobsQueue.metricApproximateNumberOfMessagesNotVisible(queueMetric),
        },
        period: cdk.Duration.minutes(1),
      }),
      threshold: 0,
      comparisonOperator: cloudwatch.ComparisonOperator.LESS_THAN_OR_EQUAL_TO_THRESHOLD,
      evaluationPeriods: 5,
      treatMissingData: cloudwatch.TreatMissingData.NOT_BREACHING,
    }).addAlarmAction(new cwActions.ApplicationScalingAction(scaleToZero));
    worker.taskDefinition.defaultContainer!.addEnvironment('WORK_DIR', '/tmp/studiomaker');
    // give the worker the maximum grace period after SIGTERM
    const workerTaskDef = worker.taskDefinition.node.defaultChild as ecs.CfnTaskDefinition;
    workerTaskDef.addPropertyOverride('ContainerDefinitions.0.StopTimeout', 120);

    // ---------- Permissions ----------
    for (const role of [api.taskDefinition.taskRole, worker.taskDefinition.taskRole]) {
      jobsTable.grantReadWriteData(role);
      seriesTable.grantReadWriteData(role);
      jobsQueue.grantSendMessages(role);
      // Claude Opus 5.6 (and its Opus 5 refusal fallback) and GPT-6.2 Astra via bedrock-runtime. The US
      // inference profiles route across US regions, so the foundation models are allowed in any of them.
      role.addToPrincipalPolicy(new iam.PolicyStatement({
        actions: ['bedrock:InvokeModel', 'bedrock:InvokeModelWithResponseStream'],
        resources: [
          `arn:aws:bedrock:us-east-1:${this.account}:project/default`, // Responses API
          ...['anthropic.claude-opus-5-6', 'anthropic.claude-opus-5', 'openai.gpt-6.2-astra'].flatMap((model) => [
            `arn:aws:bedrock:us-east-1:${this.account}:inference-profile/us.${model}`,
            `arn:aws:bedrock:us-*::foundation-model/${model}`,
          ]),
        ],
      }));
    }
    mediaBucket.grantReadWrite(worker.taskDefinition.taskRole);
    worker.taskDefinition.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ['bedrock-agentcore:InvokeAgentRuntime'],
      resources: renderPools.flatMap((pool) => [pool.runtimeArn, pool.ttsArn]).flatMap((arn) => [arn, `${arn}/*`]),
    }));
    worker.taskDefinition.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ['bedrock-agentcore:DeleteCapacityProviderSession'],
      resources: renderPools.flatMap((pool) => [pool.capacityArn, `${pool.capacityArn}/*`]),
    }));
    // API deletes a user's finished videos and copies library characters into dramas and videos
    mediaBucket.grantRead(api.taskDefinition.taskRole);
    mediaBucket.grantDelete(api.taskDefinition.taskRole);
    for (const folder of ['series', 'figures', 'jobs']) mediaBucket.grantPut(api.taskDefinition.taskRole, `media/${folder}/*`);
    // and hands characters to the modelling GPU, which it starts when needed
    if (modelling) for (const [actions, resources] of [
      [['sqs:SendMessage'], [`arn:aws:sqs:${this.region}:${this.account}:StudioMaker-Gpu-Jobs*`]],
      [['bedrock-agentcore:InvokeAgentRuntime'], [modelling.runtime, `${modelling.runtime}/*`]],
    ]) api.taskDefinition.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({ actions, resources }));
    worker.taskDefinition.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ['polly:SynthesizeSpeech'],
      resources: ['*'],
    }));
    worker.taskDefinition.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ['ecs:UpdateTaskProtection', 'ecs:GetTaskProtection'],
      resources: ['*'],
    }));

    // ---------- CloudFront ----------
    const apiOrigin = origins.VpcOrigin.withApplicationLoadBalancer(api.loadBalancer, {
      httpPort: 80,
      protocolPolicy: cloudfront.OriginProtocolPolicy.HTTP_ONLY,
      readTimeout: cdk.Duration.seconds(60), // storyboard generation can take ~30s
      keepaliveTimeout: cdk.Duration.seconds(60),
    });

    const distribution = new cloudfront.Distribution(this, 'Distribution', {
      comment: 'StudioMaker',
      defaultRootObject: 'index.html',
      priceClass: cloudfront.PriceClass.PRICE_CLASS_ALL,
      httpVersion: cloudfront.HttpVersion.HTTP2_AND_3,
      defaultBehavior: {
        origin: origins.S3BucketOrigin.withOriginAccessControl(siteBucket),
        viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
        cachePolicy: cloudfront.CachePolicy.CACHING_OPTIMIZED,
        responseHeadersPolicy: cloudfront.ResponseHeadersPolicy.SECURITY_HEADERS,
      },
      additionalBehaviors: {
        '/api/*': {
          origin: apiOrigin,
          viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.HTTPS_ONLY,
          allowedMethods: cloudfront.AllowedMethods.ALLOW_ALL,
          cachePolicy: cloudfront.CachePolicy.CACHING_DISABLED,
          originRequestPolicy: cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
        },
        '/media/*': {
          origin: origins.S3BucketOrigin.withOriginAccessControl(mediaBucket),
          viewerProtocolPolicy: cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
          cachePolicy: cloudfront.CachePolicy.CACHING_OPTIMIZED,
        },
      },
    });

    const appUrl = `https://${distribution.distributionDomainName}`;
    const userPoolClient = userPool.addClient('WebClient', {
      generateSecret: false, // public SPA client: authorization code + PKCE
      authFlows: { user: false, userSrp: false, userPassword: false },
      oAuth: {
        flows: { authorizationCodeGrant: true },
        scopes: [cognito.OAuthScope.OPENID, cognito.OAuthScope.EMAIL, cognito.OAuthScope.PROFILE],
        // web app + Android app (custom scheme handled by AppAuth)
        callbackUrls: [`${appUrl}/`, 'com.studiomaker.app://callback'],
        logoutUrls: [`${appUrl}/`, 'com.studiomaker.app://signout'],
      },
      supportedIdentityProviders: [cognito.UserPoolClientIdentityProvider.COGNITO],
      accessTokenValidity: cdk.Duration.hours(1),
      idTokenValidity: cdk.Duration.hours(1),
      refreshTokenValidity: cdk.Duration.days(30),
      preventUserExistenceErrors: true,
      enableTokenRevocation: true,
    });
    new cognito.CfnManagedLoginBranding(this, 'LoginBranding', {
      userPoolId: userPool.userPoolId,
      clientId: userPoolClient.userPoolClientId,
      useCognitoProvidedValues: true,
    }).node.addDependency(userPoolDomain);

    const apiContainer = api.taskDefinition.defaultContainer!;
    apiContainer.addEnvironment('COGNITO_USER_POOL_ID', userPool.userPoolId);
    apiContainer.addEnvironment('COGNITO_CLIENT_ID', userPoolClient.userPoolClientId);

    new s3deploy.BucketDeployment(this, 'DeployFrontend', {
      sources: [
        s3deploy.Source.asset(path.join(__dirname, '../../frontend'), { exclude: ['director.*'] }),
        s3deploy.Source.asset(path.join(__dirname, '../../backend/studiomaker/figures'), { exclude: ['*.py', '*.json'] }), // pictures of the ready-made characters
        s3deploy.Source.jsonData('config.json', {
          authDomain: `https://${userPoolDomain.domainName}.auth.${this.region}.amazoncognito.com`,
          clientId: userPoolClient.userPoolClientId,
          redirectUri: `${appUrl}/`,
          kizilEnabled: false, // the cave tour's media is not published to this stack's bucket
        }),
      ],
      destinationBucket: siteBucket,
      exclude: ['director.*'], // published by deploy-director.sh; without this they would be deleted as unknown files
      distribution,
      distributionPaths: ['/*'],
      cacheControl: [s3deploy.CacheControl.noCache()],
    });

    // ---------- Android client build (x86 CodeBuild; Android build tools have no arm64 Linux build) ----------
    const buildBucket = new s3.Bucket(this, 'BuildBucket', {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      lifecycleRules: [{ expiration: cdk.Duration.days(30) }],
      removalPolicy: cdk.RemovalPolicy.DESTROY,
      autoDeleteObjects: true,
    });
    const androidBuild = new codebuild.Project(this, 'AndroidBuild', {
      description: 'Builds, signs and publishes the StudioMaker Android APK',
      source: codebuild.Source.s3({ bucket: buildBucket, path: 'android/source.zip' }),
      environment: { buildImage: codebuild.LinuxBuildImage.STANDARD_7_0, computeType: codebuild.ComputeType.LARGE },
      environmentVariables: {
        SM_KEYSTORE_B64: { type: codebuild.BuildEnvironmentVariableType.PARAMETER_STORE, value: '/studiomaker/android/keystore' },
        SM_KEYSTORE_PASSWORD: { type: codebuild.BuildEnvironmentVariableType.PARAMETER_STORE, value: '/studiomaker/android/keystore-password' },
        MEDIA_BUCKET: { value: mediaBucket.bucketName },
        DISTRIBUTION_ID: { value: distribution.distributionId },
      },
      timeout: cdk.Duration.minutes(45),
      logging: { cloudWatch: { logGroup: new logs.LogGroup(this, 'AndroidBuildLogs', { retention: logs.RetentionDays.ONE_MONTH, removalPolicy: cdk.RemovalPolicy.DESTROY }) } },
    });
    mediaBucket.grantPut(androidBuild, 'media/app/*');
    androidBuild.addToRolePolicy(new iam.PolicyStatement({
      actions: ['cloudfront:CreateInvalidation'],
      resources: [`arn:aws:cloudfront::${this.account}:distribution/${distribution.distributionId}`],
    }));

    new cdk.CfnOutput(this, 'Url', { value: appUrl });
    new cdk.CfnOutput(this, 'AndroidBuildProject', { value: androidBuild.projectName });
    new cdk.CfnOutput(this, 'BuildBucketName', { value: buildBucket.bucketName });
    new cdk.CfnOutput(this, 'UserPoolId', { value: userPool.userPoolId });
    new cdk.CfnOutput(this, 'JobsQueueUrl', { value: jobsQueue.queueUrl });
    new cdk.CfnOutput(this, 'MediaBucketName', { value: mediaBucket.bucketName });
  }
}
