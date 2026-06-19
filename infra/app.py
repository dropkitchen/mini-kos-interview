#!/usr/bin/env python3
"""CDK entrypoint for mini-KitchenOS.

    cd infra && cdk synth        # render CloudFormation
    cd infra && cdk deploy --all # deploy to a sandbox AWS account

Requires Node + the AWS CDK CLI, Docker (for Lambda bundling), and AWS creds.
Deploy is optional -- the local harness (scripts/local_harness.py) runs everything
with no AWS account.
"""

import aws_cdk as cdk
from kitchenos_stack import KitchenOsStack

app = cdk.App()
KitchenOsStack(app, "KitchenOsStack")
app.synth()
