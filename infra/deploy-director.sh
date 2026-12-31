#!/bin/bash
# Deploy the director stack. Its parameters come from the deployed main stack, which is not touched.
set -euo pipefail
cd "$(dirname "$0")"
R=us-east-1
ids() { aws cloudformation list-stack-resources --region $R --stack-name StudioMaker --query "StackResourceSummaries[?ResourceType=='$1' && starts_with(LogicalResourceId,'$2')].PhysicalResourceId" --output text; }
CAPS=$(ids AWS::BedrockAgentCore::CapacityProvider RenderCapacity); TTS=""; IMAGE=""
A=$(aws sts get-caller-identity --query Account --output text)
for p in g6 g5 g7 g6e; do
  c=$(tr '\t' '\n' <<< "$CAPS" | grep "render_$p-"); t=$(ids AWS::BedrockAgentCore::Runtime TtsRuntime$p | tr '\t' '\n' | grep "tts_$p-")
  TTS="$TTS,arn:aws:bedrock-agentcore:$R:$A:runtime/$t=${c##*/}"; declare "C_$p=$c"
done
ZONES=$(echo $(ids AWS::EC2::Subnet VpcprivateSubnet) $(ids AWS::EC2::Subnet RenderSubnet) | tr ' ' ',')
r=$(ids AWS::BedrockAgentCore::Runtime RenderRuntimeg6e | tr '\t' '\n' | grep g6e-)
IMAGE=$(aws bedrock-agentcore-control get-agent-runtime --region $R --agent-runtime-id "$r" --query agentRuntimeArtifact.containerConfiguration.containerUri --output text)
DOMAIN=$(aws cloudfront get-distribution --id "$(ids AWS::CloudFront::Distribution Distribution)" --query Distribution.DomainName --output text)
npx cdk deploy StudioMaker-Director --exclusively --require-approval never \
  --parameters VpcId=$(ids AWS::EC2::VPC Vpc) --parameters SubnetIds="$(ids AWS::EC2::Subnet VpcprivateSubnet1),$(ids AWS::EC2::Subnet VpcprivateSubnet2)" \
  --parameters RenderSecurityGroupId=$(ids AWS::EC2::SecurityGroup RenderSecurityGroup) --parameters MediaBucket=$(ids AWS::S3::Bucket MediaBucket) --parameters SeriesTable=$(ids AWS::DynamoDB::GlobalTable SeriesTable) \
  --parameters RenderImageUri=$IMAGE --parameters TtsPools="${TTS#,}" --parameters SiteUrl=https://$DOMAIN \
  --parameters UserPoolId=$(ids AWS::Cognito::UserPool UserPool) --parameters UserPoolClientId=$(ids AWS::Cognito::UserPoolClient UserPool) --parameters RenderSubnetIds=$ZONES "$@"
# the page (part of the frontend of the main stack; put there now without deploying that stack)
API=$(aws cloudformation describe-stacks --region $R --stack-name StudioMaker-Director --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue | [0]" --output text)
SITE=$(ids AWS::S3::Bucket SiteBucket)
for f in director.html director.js create.html create.css create.js create-stage.js create-kit.js feed.css skills.json conversation.js board.js viewer.js; do aws s3 cp --region $R --cache-control no-cache ../frontend/$f s3://$SITE/$f; done
printf '{"api":"%s"}' "$API" | aws s3 cp --region $R --cache-control no-cache --content-type application/json - s3://$SITE/director.json
aws cloudfront create-invalidation --distribution-id "$(ids AWS::CloudFront::Distribution Distribution)" --paths "/director*" "/create*" "/feed.css" "/skills.json" "/conversation.js" "/board.js" "/viewer.js" --query Invalidation.Status --output text
echo "https://$DOMAIN/director.html"
