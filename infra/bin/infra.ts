#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { StudioMakerStack } from '../lib/studiomaker-stack';

const app = new cdk.App();
new StudioMakerStack(app, 'StudioMaker', {
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: 'us-east-1' },
});
