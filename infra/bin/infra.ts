#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { DirectorStack } from '../lib/director-stack';
import { GpuStack } from '../lib/gpu-stack';
import { StudioMakerStack } from '../lib/studiomaker-stack';

const app = new cdk.App();
new StudioMakerStack(app, 'StudioMaker', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'us-east-1' },
});
new DirectorStack(app, 'StudioMaker-Director', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'us-east-1' },
});
new GpuStack(app, 'StudioMaker-Gpu', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'us-east-1' },
});
