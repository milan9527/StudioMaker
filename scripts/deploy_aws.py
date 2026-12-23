"""Deploy StudioMaker directly with AWS APIs in us-east-1, from an ARM64 Docker host."""
import json
import mimetypes
import subprocess
import tempfile
import time
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

REGION = "us-east-1"
ROOT = Path(__file__).resolve().parents[1]
session = boto3.Session(region_name=REGION)
client = session.client
account = client("sts").get_caller_identity()["Account"]
name = "studiomaker"
prefix = f"{name}-{account}"
cf = client("cloudfront")
ec2 = client("ec2")
elb = client("elbv2")


def optional(fn, code, **kwargs):
    try:
        return fn(**kwargs)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != code:
            raise
        return {}


def network():
    vpc = ec2.describe_vpcs(Filters=[dict(Name="is-default", Values=["true"])])["Vpcs"][0]["VpcId"]
    subnets = [s["SubnetId"] for s in ec2.describe_subnets(Filters=[
        dict(Name="default-for-az", Values=["true"]),
        dict(Name="availability-zone", Values=["us-east-1a", "us-east-1b"])])["Subnets"]]

    def group(suffix):
        label = f"{name}-{suffix}"
        groups = ec2.describe_security_groups(Filters=[
            dict(Name="vpc-id", Values=[vpc]), dict(Name="group-name", Values=[label])])["SecurityGroups"]
        if groups:
            return groups[0]["GroupId"]
        return ec2.create_security_group(GroupName=label, Description=label, VpcId=vpc)["GroupId"]

    lb_group, api_group, worker_group = map(group, ["alb", "api", "worker"])
    pl = ec2.describe_managed_prefix_lists(Filters=[dict(Name="prefix-list-name",
        Values=["com.amazonaws.global.cloudfront.origin-facing"])])["PrefixLists"][0]["PrefixListId"]
    for sg, port, source in [(lb_group, 80, dict(PrefixListIds=[dict(PrefixListId=pl)])),
                             (api_group, 8000, dict(UserIdGroupPairs=[dict(GroupId=lb_group)]))]:
        optional(ec2.authorize_security_group_ingress, "InvalidPermission.Duplicate", GroupId=sg,
                 IpPermissions=[dict(IpProtocol="tcp", FromPort=port, ToPort=port, **source)])
    lb = elb.create_load_balancer(Name=name, Scheme="internal", Subnets=subnets,
                                  SecurityGroups=[lb_group], Type="application")["LoadBalancers"][0]
    arn = lb["LoadBalancerArn"]
    target = elb.create_target_group(Name=name, Protocol="HTTP", Port=8000, VpcId=vpc,
        TargetType="ip", HealthCheckPath="/api/health", HealthCheckIntervalSeconds=10,
        HealthyThresholdCount=2)["TargetGroups"][0]["TargetGroupArn"]
    elb.modify_load_balancer_attributes(LoadBalancerArn=arn, Attributes=[
        dict(Key="idle_timeout.timeout_seconds", Value="125")])
    elb.modify_target_group_attributes(TargetGroupArn=target, Attributes=[
        dict(Key="deregistration_delay.timeout_seconds", Value="30")])
    elb.create_listener(LoadBalancerArn=arn, Protocol="HTTP", Port=80,
                        DefaultActions=[dict(Type="forward", TargetGroupArn=target)])
    print("Waiting for internal ALB", lb["DNSName"])
    elb.get_waiter("load_balancer_available").wait(LoadBalancerArns=[arn])
    origins = cf.list_vpc_origins()["VpcOriginList"].get("Items", [])
    origin = next((x for x in origins if x["Name"] == name), None)
    if not origin:
        origin = cf.create_vpc_origin(VpcOriginEndpointConfig=dict(Name=name, Arn=arn,
            HTTPPort=80, HTTPSPort=443, OriginProtocolPolicy="http-only",
            OriginSslProtocols=dict(Quantity=1, Items=["TLSv1.2"])))["VpcOrigin"]
    print("CloudFront VPC origin", origin["Id"], origin["Status"])
    return subnets, api_group, worker_group, target, lb["DNSName"], origin["Id"]


def image(component):
    repo = client("ecr")
    registry = f"{account}.dkr.ecr.{REGION}.amazonaws.com"
    optional(repo.create_repository, "RepositoryAlreadyExistsException", repositoryName=name)
    with tempfile.TemporaryDirectory() as tmp:
        docker = ["sudo", "docker", "--config", tmp]
        file = "Dockerfile.agent" if component == "agent" else "Dockerfile"
        tag = f"{registry}/{name}:{component}-{time.time_ns()}"
        subprocess.run(["sudo", "docker", "build", "--platform", "linux/arm64", "-t", tag, "-f", file, "."],
                       cwd=ROOT / "backend", check=True)
        import base64
        token = repo.get_authorization_token()["authorizationData"][0]["authorizationToken"]
        subprocess.run([*docker, "login", "-u", "AWS", "--password-stdin", registry],
                       input=base64.b64decode(token).split(b":", 1)[1], check=True)
        subprocess.run([*docker, "push", tag], check=True)
        return tag


def allow(actions, resources):
    return dict(Effect="Allow", Action=actions.split(), Resource=resources)


def policy(statements):
    return json.dumps(dict(Version="2012-10-17", Statement=statements))


def role(suffix, statements, agent=False):
    iam = client("iam")
    label = name + "-" + suffix
    trust = dict(Effect="Allow", Action="sts:AssumeRole",
        Principal=dict(Service="bedrock-agentcore.amazonaws.com" if agent else "ecs-tasks.amazonaws.com"),
        Condition={"StringEquals": {"aws:SourceAccount": account}, "ArnLike": {
            "aws:SourceArn": f"arn:aws:{'bedrock-agentcore' if agent else 'ecs'}:{REGION}:{account}:*"}})
    result = optional(iam.create_role, "EntityAlreadyExists", RoleName=label,
                      AssumeRolePolicyDocument=policy([trust]))
    if not result:
        result = iam.get_role(RoleName=label)
    iam.put_role_policy(RoleName=label, PolicyName=name, PolicyDocument=policy(statements))
    return result["Role"]["Arn"]


def ecr_permissions():
    return [allow("ecr:GetAuthorizationToken", "*"),
            allow("ecr:BatchGetImage ecr:GetDownloadUrlForLayer ecr:BatchCheckLayerAvailability",
                  f"arn:aws:ecr:{REGION}:{account}:repository/{name}")]


def agent_runtime(uri):
    control = client("bedrock-agentcore-control")
    label = name + "_models"
    arn = role("models", ecr_permissions() + [
        allow("logs:CreateLogGroup logs:CreateLogStream logs:DescribeLogStreams logs:PutLogEvents",
              f"arn:aws:logs:{REGION}:{account}:log-group:/aws/bedrock-agentcore/runtimes/*"),
        allow("logs:DescribeLogGroups", "*"),
        allow("bedrock:InvokeModel bedrock:InvokeModelWithResponseStream", f"arn:aws:bedrock:{REGION}:{account}:project/default"),
        allow("bedrock:InvokeModel bedrock:InvokeModelWithResponseStream bedrock:GetInferenceProfile", [
            arn for model in ("openai.gpt-6.2-astra", "anthropic.claude-opus-5-6", "anthropic.claude-opus-5")
            for arn in (f"arn:aws:bedrock:{REGION}:{account}:inference-profile/us.{model}",
                        f"arn:aws:bedrock:us-*::foundation-model/{model}")])], agent=True)
    args = dict(agentRuntimeArtifact=dict(containerConfiguration=dict(containerUri=uri)),
                roleArn=arn, networkConfiguration=dict(networkMode="PUBLIC"),
                lifecycleConfiguration=dict(idleRuntimeSessionTimeout=60, maxLifetime=3600))
    existing = next((x for x in control.list_agent_runtimes()["agentRuntimes"]
                     if x["agentRuntimeName"] == label), None)
    time.sleep(10)
    if existing:
        runtime = control.update_agent_runtime(agentRuntimeId=existing["agentRuntimeId"], **args)
    else:
        runtime = control.create_agent_runtime(agentRuntimeName=label, **args)
    print(runtime["agentRuntimeArn"], runtime["status"])
    while runtime["status"] in ("CREATING", "UPDATING"):
        time.sleep(10)
        runtime = control.get_agent_runtime(agentRuntimeId=runtime["agentRuntimeId"])
    if runtime["status"] != "READY":
        raise RuntimeError(runtime.get("failureReason", runtime["status"]))
    print("Runtime ready", runtime["agentRuntimeArn"])
    return runtime["agentRuntimeArn"]


site, media = prefix + "-site", prefix + "-media"
s3 = client("s3")


def distribution(alb_dns, origin_id):
    buckets = {b["Name"] for b in s3.list_buckets()["Buckets"]}
    for bucket in (site, media):
        if bucket not in buckets:
            s3.create_bucket(Bucket=bucket)
        s3.put_public_access_block(Bucket=bucket, PublicAccessBlockConfiguration=dict(
            BlockPublicAcls=True, IgnorePublicAcls=True, BlockPublicPolicy=True, RestrictPublicBuckets=True))
    s3.put_bucket_lifecycle_configuration(Bucket=media, LifecycleConfiguration={"Rules": [
        dict(ID="Expire-render-work", Status="Enabled", Filter=dict(Prefix="work/"), Expiration=dict(Days=7))]})
    controls = cf.list_origin_access_controls()["OriginAccessControlList"].get("Items", [])
    oac = next((c["Id"] for c in controls if c["Name"] == name), None)
    if not oac:
        oac = cf.create_origin_access_control(OriginAccessControlConfig=dict(
            Name=name, SigningProtocol="sigv4", SigningBehavior="always",
            OriginAccessControlOriginType="s3"))["OriginAccessControl"]["Id"]
    origins = [dict(Id=b, DomainName=f"{b}.s3.{REGION}.amazonaws.com", OriginAccessControlId=oac,
                    S3OriginConfig=dict(OriginAccessIdentity="")) for b in (site, media)]
    origins.append(dict(Id="api", DomainName=alb_dns, VpcOriginConfig=dict(
        VpcOriginId=origin_id, OriginReadTimeout=120, OriginKeepaliveTimeout=5)))
    uncached = "4135ea2d-6df8-44a3-9df3-4b5a84be39ad"
    default = dict(TargetOriginId=site, ViewerProtocolPolicy="redirect-to-https", Compress=True,
                   CachePolicyId=uncached)
    behaviors = [dict(PathPattern="/media/*", TargetOriginId=media, ViewerProtocolPolicy="redirect-to-https",
        CachePolicyId="658327ea-f89d-4fab-a63d-7e88639e58f6"),
        dict(PathPattern="/api/*", TargetOriginId="api", ViewerProtocolPolicy="https-only", Compress=True,
             CachePolicyId=uncached, OriginRequestPolicyId="b689b0a8-53d0-40ab-baf2-68738e2966ac",
             AllowedMethods=dict(Quantity=7, Items=["HEAD", "GET", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"],
                                 CachedMethods=dict(Quantity=2, Items=["HEAD", "GET"])))]
    config = dict(CallerReference=prefix, Comment=prefix, Enabled=True, DefaultRootObject="index.html",
                  Origins=dict(Quantity=len(origins), Items=origins), DefaultCacheBehavior=default,
                  CacheBehaviors=dict(Quantity=2, Items=behaviors), HttpVersion="http2and3", IsIPV6Enabled=True)
    print("Waiting for VPC origin", origin_id)
    while cf.get_vpc_origin(Id=origin_id)["VpcOrigin"]["Status"] == "Deploying":
        time.sleep(10)
    existing = next((d for d in cf.list_distributions()["DistributionList"].get("Items", [])
                     if d["Comment"] == prefix), None)
    if existing:
        old = cf.get_distribution_config(Id=existing["Id"])
        dist = cf.update_distribution(Id=existing["Id"], IfMatch=old["ETag"],
                                      DistributionConfig=config)["Distribution"]
    else:
        dist = cf.create_distribution(DistributionConfig=config)["Distribution"]
    for b, path in [(site, "*"), (media, "media/*")]:
        s3.put_bucket_policy(Bucket=b, Policy=policy([dict(Effect="Allow",
            Principal=dict(Service="cloudfront.amazonaws.com"), Action="s3:GetObject",
            Resource=f"arn:aws:s3:::{b}/{path}", Condition={"StringEquals": {"AWS:SourceArn": dist["ARN"]}})]))
    print("CloudFront", dist["Id"], dist["DomainName"])
    return dist


def frontend(domain):
    cognito = client("cognito-idp")
    pool = next((p for p in cognito.list_user_pools(MaxResults=60)["UserPools"] if p["Name"] == name), None)
    if not pool:
        pool = cognito.create_user_pool(PoolName=name, UsernameAttributes=["email"],
            UsernameConfiguration=dict(CaseSensitive=False), AutoVerifiedAttributes=["email"],
            AdminCreateUserConfig=dict(AllowAdminCreateUserOnly=True))["UserPool"]
    pid = pool["Id"]
    if not cognito.describe_user_pool_domain(Domain=prefix)["DomainDescription"]:
        cognito.create_user_pool_domain(Domain=prefix, UserPoolId=pid)
    redirect = f"https://{domain}/"
    app = next((c for c in cognito.list_user_pool_clients(UserPoolId=pid)["UserPoolClients"]
                if c["ClientName"] == name), None)
    args = dict(ClientName=name, UserPoolId=pid, SupportedIdentityProviders=["COGNITO"],
                AllowedOAuthFlows=["code"], AllowedOAuthScopes=["openid", "email", "profile"],
                CallbackURLs=[redirect], LogoutURLs=[redirect], AllowedOAuthFlowsUserPoolClient=True,
                ExplicitAuthFlows=["ALLOW_ADMIN_USER_PASSWORD_AUTH", "ALLOW_REFRESH_TOKEN_AUTH"],
                PreventUserExistenceErrors="ENABLED")
    if app:
        cognito.update_user_pool_client(ClientId=app["ClientId"], **args)
    else:
        app = cognito.create_user_pool_client(GenerateSecret=False, **args)["UserPoolClient"]
    config = dict(authDomain=f"https://{prefix}.auth.{REGION}.amazoncognito.com",
                  clientId=app["ClientId"], redirectUri=redirect, androidEnabled=False)
    for file in (ROOT / "frontend").iterdir():
        if file.suffix in {".js", ".css", ".html", ".svg", ".jpg", ".mp3"}:
            s3.put_object(Bucket=site, Key=file.name, Body=file.read_bytes(),
                          ContentType=mimetypes.guess_type(file.name)[0], CacheControl="no-cache")
    s3.put_object(Bucket=site, Key="config.json", Body=json.dumps(config).encode(),
                  ContentType="application/json", CacheControl="no-store")
    print("Frontend", redirect, "Cognito", pid)
    return pid, app["ClientId"]


def storage():
    db, sqs = client("dynamodb"), client("sqs")
    table = name + "-jobs"
    optional(db.create_table, "ResourceInUseException", TableName=table, BillingMode="PAY_PER_REQUEST",
        AttributeDefinitions=[dict(AttributeName=k, AttributeType=t)
                              for k, t in [("id", "S"), ("owner", "S"), ("created_at", "N")]],
        KeySchema=[dict(AttributeName="id", KeyType="HASH")],
        GlobalSecondaryIndexes=[dict(IndexName="by_owner", Projection=dict(ProjectionType="ALL"),
            KeySchema=[dict(AttributeName="owner", KeyType="HASH"), dict(AttributeName="created_at", KeyType="RANGE")])])
    dlq = sqs.create_queue(QueueName=table + "-dlq")["QueueUrl"]
    dead = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    queue = sqs.create_queue(QueueName=table, Attributes={"VisibilityTimeout": "900",
        "RedrivePolicy": json.dumps(dict(deadLetterTargetArn=dead, maxReceiveCount=4))})["QueueUrl"]
    db.get_waiter("table_exists").wait(TableName=table)
    return table, queue


def services(net, auth, runtime_arn, uri):
    subnets, api_group, worker_group, target, *_ = net
    table, queue = storage()
    ecs, logs = client("ecs"), client("logs")
    ecs.create_cluster(clusterName=name)
    group = "/ecs/" + name
    optional(logs.create_log_group, "ResourceAlreadyExistsException", logGroupName=group)
    logs.put_retention_policy(logGroupName=group, retentionInDays=14)
    execution = role("execution", ecr_permissions() + [
        allow("logs:CreateLogStream logs:PutLogEvents", f"arn:aws:logs:{REGION}:{account}:log-group:{group}:*")])
    db = f"arn:aws:dynamodb:{REGION}:{account}:table/{table}"
    bucket = "arn:aws:s3:::" + media
    queue_arn = f"arn:aws:sqs:{REGION}:{account}:{table}"
    shared = [
        allow("dynamodb:GetItem dynamodb:PutItem dynamodb:UpdateItem", db),
        allow("s3:ListBucket", bucket),
        allow("bedrock-agentcore:InvokeAgentRuntime", [runtime_arn, runtime_arn + "/*"])]
    roles = {"api": role("api", shared + [
        allow("dynamodb:Query", db + "/index/by_owner"), allow("dynamodb:DeleteItem", db),
        allow("s3:DeleteObject", bucket + "/*"), allow("sqs:SendMessage", queue_arn)]),
        "worker": role("worker", shared + [
            allow("s3:GetObject s3:PutObject s3:DeleteObject s3:AbortMultipartUpload", bucket + "/*"),
            allow("sqs:ReceiveMessage sqs:DeleteMessage sqs:ChangeMessageVisibility", queue_arn),
            allow("polly:SynthesizeSpeech", "*"),
            allow("ecs:GetTaskProtection ecs:UpdateTaskProtection", f"arn:aws:ecs:{REGION}:{account}:task/{name}/*")])}
    env = dict(MEDIA_BUCKET=media, JOBS_TABLE=table, JOBS_QUEUE_URL=queue,
               COGNITO_USER_POOL_ID=auth[0], COGNITO_CLIENT_ID=auth[1], AGENT_RUNTIME_ARN=runtime_arn,
               MAX_PARALLEL_SHOTS="2")
    time.sleep(10)
    for service, sg in [("api", api_group), ("worker", worker_group)]:
        api = service == "api"
        container = dict(name=service, image=uri, essential=True, stopTimeout=120,
            environment=[dict(name=k, value=v) for k, v in env.items()],
            logConfiguration=dict(logDriver="awslogs", options={
                "awslogs-group": group, "awslogs-region": REGION, "awslogs-stream-prefix": name}))
        if api:
            container.update(portMappings=[dict(containerPort=8000)])
        else:
            container.update(command=["python", "worker.py"])
        task = ecs.register_task_definition(family=name + "-" + service, requiresCompatibilities=["FARGATE"],
            cpu="512" if api else "2048", memory="1024" if api else "4096", networkMode="awsvpc",
            runtimePlatform=dict(cpuArchitecture="ARM64", operatingSystemFamily="LINUX"),
            containerDefinitions=[container], taskRoleArn=roles[service], executionRoleArn=execution)
        args = dict(cluster=name, taskDefinition=task["taskDefinition"]["taskDefinitionArn"],
            networkConfiguration=dict(awsvpcConfiguration=dict(subnets=subnets, securityGroups=[sg],
                                                                assignPublicIp="ENABLED")))
        if api:
            args.update(loadBalancers=[dict(targetGroupArn=target, containerName=service, containerPort=8000)],
                        healthCheckGracePeriodSeconds=60)
        current = ecs.describe_services(cluster=name, services=[service])["services"]
        if current and current[0]["status"] == "ACTIVE":
            ecs.update_service(service=service, **args)
        else:
            ecs.create_service(serviceName=service, desiredCount=1, launchType="FARGATE", **args)
        print("Started", service, args["taskDefinition"])


def queue_metrics(direction):
    # Once a worker receives a message it is invisible until completion.
    # Only queued jobs should trigger scale-out. Scale to zero only when
    # both the queue and the set of in-flight jobs have been empty.
    def metric(key, suffix):
        return dict(Id=key, ReturnData=direction == "up", MetricStat=dict(
            Metric=dict(Namespace="AWS/SQS", MetricName="ApproximateNumberOfMessages" + suffix,
                        Dimensions=[dict(Name="QueueName", Value=name + "-jobs")]),
            Period=60, Stat="Maximum"))

    waiting = metric("waiting", "Visible")
    if direction == "up":
        return [waiting]
    return [waiting, metric("inflight", "NotVisible"),
            dict(Id="total", Expression="waiting + inflight", ReturnData=True)]


def autoscaling():
    scale, cw = client("application-autoscaling"), client("cloudwatch")
    target = dict(ServiceNamespace="ecs", ResourceId=f"service/{name}/worker",
                  ScalableDimension="ecs:service:DesiredCount")
    scale.register_scalable_target(**target, MinCapacity=0, MaxCapacity=3)
    for direction, adjustment, bound, comparison, periods in [
        ("up", "ChangeInCapacity", dict(MetricIntervalLowerBound=0, ScalingAdjustment=1),
         "GreaterThanOrEqualToThreshold", 1),
        ("down", "ExactCapacity", dict(MetricIntervalUpperBound=0, ScalingAdjustment=0),
         "LessThanOrEqualToThreshold", 5)]:
        label = f"{name}-worker-{direction}"
        rule = scale.put_scaling_policy(**target, PolicyName=label, PolicyType="StepScaling",
            StepScalingPolicyConfiguration=dict(AdjustmentType=adjustment, Cooldown=90, StepAdjustments=[bound]))
        cw.put_metric_alarm(AlarmName=label, AlarmActions=[rule["PolicyARN"]],
            Metrics=queue_metrics(direction), EvaluationPeriods=periods, TreatMissingData="notBreaching",
            ComparisonOperator=comparison, Threshold=1 if direction == "up" else 0)


def main():
    net = network()
    runtime = agent_runtime(image("agent"))
    uri = image("ecs")
    dist = distribution(*net[-2:])
    auth = frontend(dist["DomainName"])
    services(net, auth, runtime, uri)
    autoscaling()
    client("ecs").get_waiter("services_stable").wait(cluster=name, services=["api", "worker"],
        WaiterConfig=dict(Delay=15, MaxAttempts=60))
    cf.get_waiter("distribution_deployed").wait(Id=dist["Id"])
    print("StudioMaker", "https://" + dist["DomainName"], "Cognito", auth[0])


if __name__ == "__main__":
    main()
