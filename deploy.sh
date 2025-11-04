#!/bin/bash

# NETRA Q System Deployment Script

set -e

ENVIRONMENT=${1:-dev}
REGION=${2:-us-east-1}
STACK_NAME="netra-q-system-${ENVIRONMENT}"

echo "Deploying NETRA Q System to ${ENVIRONMENT} environment in ${REGION}"

# Package Lambda functions
echo "Packaging Lambda functions..."
mkdir -p build
zip -r build/lambda-package.zip src/ requirements.txt -x "*.pyc" "*__pycache__*"

# Upload Lambda package to S3
BUCKET_NAME="netra-q-deployment-${ENVIRONMENT}-$(aws sts get-caller-identity --query Account --output text)"
aws s3 mb s3://${BUCKET_NAME} --region ${REGION} || true
aws s3 cp build/lambda-package.zip s3://${BUCKET_NAME}/lambda-package.zip

# Deploy CloudFormation stack
echo "Deploying CloudFormation stack..."
aws cloudformation deploy \
  --template-file infrastructure/cloudformation/main.yaml \
  --stack-name ${STACK_NAME} \
  --parameter-overrides \
    Environment=${ENVIRONMENT} \
    NetraApiEndpoint=${NETRA_API_ENDPOINT:-https://api.netra.example.com} \
    QApplicationId=${Q_APPLICATION_ID:-placeholder} \
  --capabilities CAPABILITY_NAMED_IAM \
  --region ${REGION}

# Update Lambda function code
echo "Updating Lambda function code..."
FUNCTIONS=(
  "netra-q-kinesis-consumer-${ENVIRONMENT}"
  "netra-q-control-bridge-${ENVIRONMENT}"
  "netra-q-execute-block-ip-${ENVIRONMENT}"
  "netra-q-record-explainability-${ENVIRONMENT}"
)

for FUNCTION in "${FUNCTIONS[@]}"; do
  echo "Updating ${FUNCTION}..."
  aws lambda update-function-code \
    --function-name ${FUNCTION} \
    --s3-bucket ${BUCKET_NAME} \
    --s3-key lambda-package.zip \
    --region ${REGION} || echo "Function ${FUNCTION} not found, skipping..."
done

# Upload configuration files
echo "Uploading configuration files..."
INCIDENT_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs[?OutputKey==`IncidentLogsBucket`].OutputValue' \
  --output text \
  --region ${REGION})

aws s3 cp config/action_permissions.json s3://${INCIDENT_BUCKET}/config/action_permissions.json

echo "Deployment completed successfully!"
echo "Kinesis Stream: $(aws cloudformation describe-stacks --stack-name ${STACK_NAME} --query 'Stacks[0].Outputs[?OutputKey==`KinesisStreamName`].OutputValue' --output text --region ${REGION})"
echo "State Machine: $(aws cloudformation describe-stacks --stack-name ${STACK_NAME} --query 'Stacks[0].Outputs[?OutputKey==`StateMachineArn`].OutputValue' --output text --region ${REGION})"