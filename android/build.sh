#!/bin/bash
# Package this directory, build and sign the APK on CodeBuild, and publish it to /media/app/.
# usage: android/build.sh            (needs AWS credentials; stack StudioMaker must be deployed)
set -euo pipefail
cd "$(dirname "$0")"
REGION=us-east-1
out() { aws cloudformation describe-stacks --region $REGION --stack-name StudioMaker \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
res() { aws cloudformation describe-stack-resources --region $REGION --stack-name StudioMaker --query "StackResources[?ResourceType=='$1' && starts_with(LogicalResourceId, '$2')].PhysicalResourceId" --output text; }
PROJECT=$(res AWS::CodeBuild::Project AndroidBuild); BUCKET=$(res AWS::S3::Bucket BuildBucket); URL=$(out Url)

ZIP=$(mktemp -d)/source.zip
zip -qr "$ZIP" . -x '.gradle/*' 'build/*' 'app/build/*' '*.jks' 'local.properties'
aws s3 cp --region $REGION "$ZIP" "s3://$BUCKET/android/source.zip" >/dev/null
ID=$(aws codebuild start-build --region $REGION --project-name "$PROJECT" --query build.id --output text)
echo "build $ID started"
while true; do
  read -r STATUS PHASE < <(aws codebuild batch-get-builds --region $REGION --ids "$ID" --query "builds[0].[buildStatus,currentPhase]" --output text)
  echo "$(date +%T) $STATUS $PHASE"
  [ "$STATUS" != "IN_PROGRESS" ] && break
  sleep 20
done
if [ "$STATUS" = "SUCCEEDED" ]; then
  echo "APK: $URL/media/app/StudioMaker.apk"
else
  GROUP=$(aws codebuild batch-get-builds --region $REGION --ids "$ID" --query "builds[0].logs.groupName" --output text)
  STREAM=$(aws codebuild batch-get-builds --region $REGION --ids "$ID" --query "builds[0].logs.streamName" --output text)
  aws logs get-log-events --region $REGION --log-group-name "$GROUP" --log-stream-name "$STREAM" --limit 120 \
    --query "events[].message" --output text | tr '\t' '\n' | grep -E "^e: |error:|FAILURE|What went wrong|BUILD FAILED|> " | head -60
  exit 1
fi
