# NETRA Q System - Step-by-Step Deployment Guide

## 🚀 Complete Deployment Process

Follow these steps to deploy the NETRA Q Incident Analysis and Response System to AWS.

## Prerequisites

### 1. AWS Setup
```bash
# Install AWS CLI (if not already installed)
curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
unzip awscliv2.zip
sudo ./aws/install

# Configure AWS credentials
aws configure
# Enter your AWS Access Key ID, Secret Access Key, Region (us-east-1), and output format (json)

# Verify AWS access
aws sts get-caller-identity
```

### 2. Required Permissions
Your AWS user/role needs these permissions:
- CloudFormation full access
- Lambda full access
- IAM role creation
- S3 bucket creation and management
- Kinesis stream management
- Step Functions management
- Amazon Q Business access

### 3. Environment Variables
```bash
# Required environment variables
export NETRA_API_ENDPOINT="https://your-netra-api-endpoint.com"
export Q_APPLICATION_ID=""  # Leave empty to create new Q application
export IDENTITY_CENTER_INSTANCE_ARN="arn:aws:sso:::instance/ssoins-xxxxxxxxx"  # Optional
export OPENSEARCH_ENDPOINT="https://your-opensearch-domain.us-east-1.es.amazonaws.com"  # Optional
```

## 🏗️ Deployment Steps

### Step 1: Prepare the Environment
```bash
# Clone or navigate to your project directory
cd /path/to/netra-q-system

# Install Python dependencies (for local testing)
pip install -r requirements.txt

# Make deployment script executable
chmod +x deploy.sh
```

### Step 2: Set Up Amazon Q Application (Optional)
If you don't have an existing Q application:

```bash
# Run Q application setup script
python scripts/setup_q_application.py --region us-east-1

# This will output: Q_APPLICATION_ID=your-new-app-id
# Copy this ID for the next step
export Q_APPLICATION_ID="your-new-app-id"
```

### Step 3: Deploy Infrastructure
```bash
# Deploy to development environment
./deploy.sh dev us-east-1

# Or deploy to production
./deploy.sh prod us-east-1
```

### Step 4: Verify Deployment
```bash
# Check CloudFormation stack status
aws cloudformation describe-stacks --stack-name netra-q-system-dev --region us-east-1

# List created resources
aws cloudformation list-stack-resources --stack-name netra-q-system-dev --region us-east-1
```

### Step 5: Configure Action Permissions
```bash
# The deployment script automatically uploads the default action permissions
# To customize, edit config/action_permissions.json and re-run:
aws s3 cp config/action_permissions.json s3://your-incident-bucket/config/action_permissions.json
```

### Step 6: Test the System
```bash
# Run system tests
python test_system.py

# Run demo scenario
python demo_scenario.py
```

## 🔧 Manual Configuration Steps

### 1. Amazon Q Application Setup (if not automated)
If the automated Q setup didn't work:

1. Go to AWS Console → Amazon Q Business
2. Create new application: "NETRA Q Incident Orchestration Agent"
3. Configure with your Identity Center instance
4. Note the Application ID
5. Update environment variable: `export Q_APPLICATION_ID="your-app-id"`

### 2. NETRA API Integration
1. Update `NETRA_API_ENDPOINT` with your actual NETRA API URL
2. Ensure API authentication is configured in the Lambda environment variables
3. Test connectivity: `curl -X GET $NETRA_API_ENDPOINT/health`

### 3. OpenSearch Configuration (Optional)
For historical incident context:
1. Create OpenSearch domain in AWS Console
2. Configure index template for `netra-incidents`
3. Update `OPENSEARCH_ENDPOINT` environment variable
4. Re-deploy to update Lambda configurations

## 📊 Post-Deployment Verification

### 1. Check Lambda Functions
```bash
# List all NETRA Q Lambda functions
aws lambda list-functions --query 'Functions[?contains(FunctionName, `netra-q`)].FunctionName' --output table

# Test a function
aws lambda invoke --function-name netra-q-kinesis-consumer-dev --payload '{}' response.json
```

### 2. Verify Kinesis Stream
```bash
# Check stream status
aws kinesis describe-stream --stream-name netra-q-alerts-dev

# Send test record
aws kinesis put-record \
  --stream-name netra-q-alerts-dev \
  --data '{"test": "data"}' \
  --partition-key "test"
```

### 3. Test Step Functions
```bash
# List state machines
aws stepfunctions list-state-machines --query 'stateMachines[?contains(name, `netra-q`)].name'

# Start test execution
aws stepfunctions start-execution \
  --state-machine-arn "arn:aws:states:us-east-1:123456789012:stateMachine:netra-q-incident-response-dev" \
  --input '{"test": "execution"}'
```

### 4. Access Dashboard
The dashboard is deployed as a Lambda function. Get the function URL:
```bash
aws lambda get-function-url-config --function-name netra-q-dashboard-dev
```

## 🚨 Troubleshooting

### Common Issues

1. **CloudFormation Stack Creation Failed**
   ```bash
   # Check stack events for errors
   aws cloudformation describe-stack-events --stack-name netra-q-system-dev
   
   # Delete failed stack and retry
   aws cloudformation delete-stack --stack-name netra-q-system-dev
   ```

2. **Lambda Function Update Failed**
   ```bash
   # Check function exists
   aws lambda get-function --function-name netra-q-kinesis-consumer-dev
   
   # Manual update if needed
   aws lambda update-function-code \
     --function-name netra-q-kinesis-consumer-dev \
     --zip-file fileb://build/lambda-package.zip
   ```

3. **Q Application Not Found**
   ```bash
   # List Q applications
   aws qbusiness list-applications
   
   # Create manually if needed
   python scripts/setup_q_application.py
   ```

4. **Permission Denied Errors**
   - Verify AWS credentials have required permissions
   - Check IAM roles created by CloudFormation
   - Ensure resource-based policies are correct

### Logs and Monitoring
```bash
# View Lambda logs
aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/netra-q"

# Stream logs in real-time
aws logs tail /aws/lambda/netra-q-kinesis-consumer-dev --follow

# Check CloudWatch metrics
aws cloudwatch get-metric-statistics \
  --namespace AWS/Lambda \
  --metric-name Invocations \
  --dimensions Name=FunctionName,Value=netra-q-kinesis-consumer-dev \
  --start-time 2024-01-01T00:00:00Z \
  --end-time 2024-01-01T23:59:59Z \
  --period 3600 \
  --statistics Sum
```

## 🎯 Environment-Specific Configurations

### Development Environment
```bash
export ENVIRONMENT=dev
export LOG_LEVEL=DEBUG
export ENABLE_DETAILED_MONITORING=true
./deploy.sh dev us-east-1
```

### Production Environment
```bash
export ENVIRONMENT=prod
export LOG_LEVEL=INFO
export ENABLE_DETAILED_MONITORING=false
export BACKUP_RETENTION_DAYS=90
./deploy.sh prod us-east-1
```

## 📈 Scaling Considerations

### For High-Volume Environments
1. **Increase Kinesis Shards**
   ```bash
   aws kinesis update-shard-count \
     --stream-name netra-q-alerts-prod \
     --target-shard-count 10 \
     --scaling-type UNIFORM_SCALING
   ```

2. **Configure Lambda Concurrency**
   ```bash
   aws lambda put-provisioned-concurrency-config \
     --function-name netra-q-kinesis-consumer-prod \
     --provisioned-concurrency-config ProvisionedConcurrencyConfig=100
   ```

3. **Enable Auto Scaling for OpenSearch**
   - Configure in AWS Console or via CloudFormation updates

## ✅ Deployment Checklist

- [ ] AWS CLI configured and tested
- [ ] Environment variables set
- [ ] Q Application created (if needed)
- [ ] CloudFormation stack deployed successfully
- [ ] Lambda functions updated with latest code
- [ ] Configuration files uploaded to S3
- [ ] Kinesis stream receiving test data
- [ ] Step Functions executing successfully
- [ ] Dashboard accessible
- [ ] Monitoring and alerting configured
- [ ] Demo scenarios tested
- [ ] Production readiness verified

## 🎉 Success!

Your NETRA Q Incident Analysis and Response System is now deployed and ready to:
- Automatically analyze security incidents
- Recommend and execute mitigation actions
- Provide complete explainability and audit trails
- Scale to handle high-volume threat detection

**Next Steps:**
1. Configure your NETRA system to send alerts to the Kinesis stream
2. Customize the Action Permission Matrix for your organization
3. Set up monitoring dashboards and alerts
4. Train your security team on the new system

---

**🚀 The system is production-ready and will significantly improve your incident response capabilities!**