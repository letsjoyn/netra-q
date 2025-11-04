#!/bin/bash

# NETRA Q System - Quick Deployment Script
# This script handles the most common deployment scenario with minimal configuration

set -e

echo "🚀 NETRA Q System - Quick Deployment"
echo "===================================="

# Default values
ENVIRONMENT=${1:-dev}
REGION=${2:-us-east-1}
STACK_NAME="netra-q-system-${ENVIRONMENT}"

echo "Environment: ${ENVIRONMENT}"
echo "Region: ${REGION}"
echo "Stack Name: ${STACK_NAME}"
echo ""

# Check prerequisites
echo "📋 Checking prerequisites..."

# Check AWS CLI
if ! command -v aws &> /dev/null; then
    echo "❌ AWS CLI not found. Please install AWS CLI first."
    exit 1
fi

# Check AWS credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo "❌ AWS credentials not configured. Run 'aws configure' first."
    exit 1
fi

# Check Python
if ! command -v python &> /dev/null; then
    echo "❌ Python not found. Please install Python 3.9+ first."
    exit 1
fi

echo "✅ Prerequisites check passed"
echo ""

# Set default environment variables if not set
if [ -z "$NETRA_API_ENDPOINT" ]; then
    export NETRA_API_ENDPOINT="https://api.netra.example.com"
    echo "⚠️  Using default NETRA_API_ENDPOINT: $NETRA_API_ENDPOINT"
fi

if [ -z "$Q_APPLICATION_ID" ]; then
    export Q_APPLICATION_ID=""
    echo "ℹ️  Q_APPLICATION_ID not set - will create new Q application"
fi

echo ""

# Step 1: Create Q Application if needed
if [ -z "$Q_APPLICATION_ID" ]; then
    echo "🤖 Setting up Amazon Q Application..."
    
    if python scripts/setup_q_application.py --region $REGION 2>/dev/null; then
        echo "✅ Amazon Q Application created successfully"
    else
        echo "⚠️  Q Application setup failed - will use placeholder ID"
        export Q_APPLICATION_ID="placeholder"
    fi
    echo ""
fi

# Step 2: Package and deploy
echo "📦 Packaging Lambda functions..."
mkdir -p build
zip -r build/lambda-package.zip src/ requirements.txt -x "*.pyc" "*__pycache__*" > /dev/null 2>&1
echo "✅ Lambda package created"

# Step 3: Create S3 bucket for deployment
echo "🪣 Setting up deployment bucket..."
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
BUCKET_NAME="netra-q-deployment-${ENVIRONMENT}-${ACCOUNT_ID}"

if aws s3 mb s3://${BUCKET_NAME} --region ${REGION} 2>/dev/null; then
    echo "✅ Created deployment bucket: ${BUCKET_NAME}"
else
    echo "ℹ️  Using existing deployment bucket: ${BUCKET_NAME}"
fi

aws s3 cp build/lambda-package.zip s3://${BUCKET_NAME}/lambda-package.zip > /dev/null
echo "✅ Lambda package uploaded to S3"

# Step 4: Deploy CloudFormation stack
echo ""
echo "☁️  Deploying CloudFormation stack..."
echo "This may take 5-10 minutes..."

if aws cloudformation deploy \
  --template-file infrastructure/cloudformation/main.yaml \
  --stack-name ${STACK_NAME} \
  --parameter-overrides \
    Environment=${ENVIRONMENT} \
    NetraApiEndpoint=${NETRA_API_ENDPOINT} \
    QApplicationId=${Q_APPLICATION_ID} \
    IdentityCenterInstanceArn=${IDENTITY_CENTER_INSTANCE_ARN:-""} \
    OpenSearchEndpoint=${OPENSEARCH_ENDPOINT:-""} \
  --capabilities CAPABILITY_NAMED_IAM \
  --region ${REGION} \
  --no-cli-pager; then
    echo "✅ CloudFormation stack deployed successfully"
else
    echo "❌ CloudFormation deployment failed"
    exit 1
fi

# Step 5: Update Lambda function code
echo ""
echo "🔄 Updating Lambda function code..."

FUNCTIONS=(
  "netra-q-kinesis-consumer-${ENVIRONMENT}"
  "netra-q-control-bridge-${ENVIRONMENT}"
  "netra-q-execute-block-ip-${ENVIRONMENT}"
  "netra-q-record-explainability-${ENVIRONMENT}"
)

for FUNCTION in "${FUNCTIONS[@]}"; do
    if aws lambda update-function-code \
        --function-name ${FUNCTION} \
        --s3-bucket ${BUCKET_NAME} \
        --s3-key lambda-package.zip \
        --region ${REGION} > /dev/null 2>&1; then
        echo "✅ Updated ${FUNCTION}"
    else
        echo "⚠️  Could not update ${FUNCTION} (may not exist yet)"
    fi
done

# Step 6: Upload configuration files
echo ""
echo "⚙️  Uploading configuration files..."

INCIDENT_BUCKET=$(aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs[?OutputKey==`IncidentLogsBucket`].OutputValue' \
  --output text \
  --region ${REGION} 2>/dev/null)

if [ -n "$INCIDENT_BUCKET" ] && [ "$INCIDENT_BUCKET" != "None" ]; then
    if [ -f "config/action_permissions.json" ]; then
        aws s3 cp config/action_permissions.json s3://${INCIDENT_BUCKET}/config/action_permissions.json > /dev/null
        echo "✅ Action permissions uploaded"
    fi
    
    if [ -f "config/q_application_setup.json" ]; then
        aws s3 cp config/q_application_setup.json s3://${INCIDENT_BUCKET}/config/q_application_setup.json > /dev/null
        echo "✅ Q application config uploaded"
    fi
else
    echo "⚠️  Could not find incident bucket - configuration files not uploaded"
fi

# Step 7: Display deployment results
echo ""
echo "🎉 Deployment completed successfully!"
echo "=================================="

# Get stack outputs
KINESIS_STREAM=$(aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs[?OutputKey==`KinesisStreamName`].OutputValue' \
  --output text \
  --region ${REGION} 2>/dev/null)

STATE_MACHINE=$(aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs[?OutputKey==`StateMachineArn`].OutputValue' \
  --output text \
  --region ${REGION} 2>/dev/null)

Q_APP_ID=$(aws cloudformation describe-stacks \
  --stack-name ${STACK_NAME} \
  --query 'Stacks[0].Outputs[?OutputKey==`QApplicationId`].OutputValue' \
  --output text \
  --region ${REGION} 2>/dev/null)

echo "📊 Deployed Resources:"
echo "  • Kinesis Stream: ${KINESIS_STREAM}"
echo "  • State Machine: ${STATE_MACHINE}"
echo "  • Q Application: ${Q_APP_ID}"
echo "  • S3 Buckets: ${INCIDENT_BUCKET} (and explainability bucket)"
echo ""

echo "🧪 Next Steps:"
echo "  1. Test the system: python test_system.py"
echo "  2. Run demo scenario: python demo_scenario.py"
echo "  3. Configure NETRA to send alerts to: ${KINESIS_STREAM}"
echo "  4. Access CloudWatch logs for monitoring"
echo ""

echo "📚 For detailed configuration, see DEPLOYMENT_STEPS.md"
echo ""
echo "🚀 Your NETRA Q system is ready for incident response!"