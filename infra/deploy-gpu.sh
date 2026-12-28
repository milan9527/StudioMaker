#!/bin/bash
# Build and deploy the modelling GPU (AgentCore Runtime Instances). Its parameters come from the main stack, which is not touched. A running instance keeps the old
# program until it goes. Never change the capacity provider in gpu-stack.ts without need: that creates a new one with an empty volume.
set -euo pipefail
cd "$(dirname "$0")"
R=us-east-1; A=$(aws sts get-caller-identity --query Account --output text)
REPOSITORY=$A.dkr.ecr.$R.amazonaws.com/cdk-hnb659fds-container-assets-$A-$R
ids() { aws cloudformation list-stack-resources --region $R --stack-name StudioMaker --query "StackResourceSummaries[?ResourceType=='$1' && starts_with(LogicalResourceId,'$2')].PhysicalResourceId" --output text; }

# The image is the base in the registry plus our files. A builder of its own can add them without downloading the base.
IMAGE=$REPOSITORY:studiomaker-gpu-$(cd ../backend && find gpu_lab worker.py studiomaker -type f -not -path '*/__pycache__/*' -not -name '*.flac' -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)
if ! aws ecr describe-images --region $R --repository-name "${REPOSITORY#*/}" --image-ids imageTag="${IMAGE##*:}" >/dev/null 2>&1; then
  export DOCKER_CONFIG=$(mktemp -d); trap 'docker buildx rm studiomaker-gpu >/dev/null 2>&1 || true; rm -rf "$DOCKER_CONFIG"' EXIT
  mkdir -p "$DOCKER_CONFIG/cli-plugins"; for f in ~/.docker/cli-plugins/* /usr/libexec/docker/cli-plugins/* /usr/lib/docker/cli-plugins/*; do [ -e "$f" ] && ln -sf "$f" "$DOCKER_CONFIG/cli-plugins/"; done
  aws ecr get-login-password --region $R | docker login -u AWS --password-stdin "${REPOSITORY%%/*}" >/dev/null 2>&1
  docker buildx create --name studiomaker-gpu --driver docker-container >/dev/null
  docker buildx build --builder studiomaker-gpu --platform linux/amd64 --provenance=false -f ../backend/gpu_lab/Dockerfile --build-arg BASE=$REPOSITORY:studiomaker-gpu-base -t "$IMAGE" --push ../backend
fi

SUBNETS=$( (ids AWS::EC2::Subnet VpcprivateSubnet; ids AWS::EC2::Subnet RenderSubnet) | tr '\t' '\n' | paste -sd, )
npx cdk deploy StudioMaker-Gpu --exclusively --require-approval never --parameters VpcId=$(ids AWS::EC2::VPC Vpc) --parameters SubnetIds="$SUBNETS" \
  --parameters MediaBucket=$(ids AWS::S3::Bucket MediaBucket) --parameters SeriesTable=$(ids AWS::DynamoDB::GlobalTable SeriesTable) --parameters ImageUri="$IMAGE" "$@"
