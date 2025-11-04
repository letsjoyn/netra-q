@echo off
REM NETRA Q System - Quick Deployment Script for Windows
REM This script handles the most common deployment scenario with minimal configuration

setlocal enabledelayedexpansion

echo 🚀 NETRA Q System - Quick Deployment
echo ====================================

REM Default values
set ENVIRONMENT=%1
if "%ENVIRONMENT%"=="" set ENVIRONMENT=dev

set REGION=%2
if "%REGION%"=="" set REGION=us-east-1

set STACK_NAME=netra-q-system-%ENVIRONMENT%

echo Environment: %ENVIRONMENT%
echo Region: %REGION%
echo Stack Name: %STACK_NAME%
echo.

REM Check prerequisites
echo 📋 Checking prerequisites...

REM Check AWS CLI
aws --version >nul 2>&1
if errorlevel 1 (
    echo ❌ AWS CLI not found. Please install AWS CLI first.
    exit /b 1
)

REM Check AWS credentials
aws sts get-caller-identity >nul 2>&1
if errorlevel 1 (
    echo ❌ AWS credentials not configured. Run 'aws configure' first.
    exit /b 1
)

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.9+ first.
    exit /b 1
)

echo ✅ Prerequisites check passed
echo.

REM Set default environment variables if not set
if "%NETRA_API_ENDPOINT%"=="" (
    set NETRA_API_ENDPOINT=https://api.netra.example.com
    echo ⚠️  Using default NETRA_API_ENDPOINT: !NETRA_API_ENDPOINT!
)

if "%Q_APPLICATION_ID%"=="" (
    set Q_APPLICATION_ID=
    echo ℹ️  Q_APPLICATION_ID not set - will create new Q application
)

echo.

REM Step 1: Create Q Application if needed
if "%Q_APPLICATION_ID%"=="" (
    echo 🤖 Setting up Amazon Q Application...
    
    python scripts/setup_q_application.py --region %REGION% >nul 2>&1
    if errorlevel 1 (
        echo ⚠️  Q Application setup failed - will use placeholder ID
        set Q_APPLICATION_ID=placeholder
    ) else (
        echo ✅ Amazon Q Application created successfully
    )
    echo.
)

REM Step 2: Package and deploy
echo 📦 Packaging Lambda functions...
if not exist build mkdir build

REM Create zip file (Windows compatible)
powershell -Command "Compress-Archive -Path 'src\*', 'requirements.txt' -DestinationPath 'build\lambda-package.zip' -Force"
echo ✅ Lambda package created

REM Step 3: Create S3 bucket for deployment
echo 🪣 Setting up deployment bucket...
for /f "tokens=*" %%i in ('aws sts get-caller-identity --query Account --output text') do set ACCOUNT_ID=%%i
set BUCKET_NAME=netra-q-deployment-%ENVIRONMENT%-%ACCOUNT_ID%

aws s3 mb s3://%BUCKET_NAME% --region %REGION% >nul 2>&1
if errorlevel 1 (
    echo ℹ️  Using existing deployment bucket: %BUCKET_NAME%
) else (
    echo ✅ Created deployment bucket: %BUCKET_NAME%
)

aws s3 cp build\lambda-package.zip s3://%BUCKET_NAME%/lambda-package.zip >nul
echo ✅ Lambda package uploaded to S3

REM Step 4: Deploy CloudFormation stack
echo.
echo ☁️  Deploying CloudFormation stack...
echo This may take 5-10 minutes...

aws cloudformation deploy ^
  --template-file infrastructure\cloudformation\main.yaml ^
  --stack-name %STACK_NAME% ^
  --parameter-overrides ^
    Environment=%ENVIRONMENT% ^
    NetraApiEndpoint=%NETRA_API_ENDPOINT% ^
    QApplicationId=%Q_APPLICATION_ID% ^
  --capabilities CAPABILITY_NAMED_IAM ^
  --region %REGION% >temp_deploy_output.txt 2>&1

REM Check if deployment succeeded or if there were no changes
findstr /C:"Successfully created/updated stack" temp_deploy_output.txt >nul
if not errorlevel 1 (
    echo ✅ CloudFormation stack deployed successfully
    goto :deploy_success
)

findstr /C:"No changes to deploy" temp_deploy_output.txt >nul
if not errorlevel 1 (
    echo ✅ CloudFormation stack is up to date (no changes needed)
    goto :deploy_success
)

REM If we get here, it was a real failure
type temp_deploy_output.txt
echo ❌ CloudFormation deployment failed
del temp_deploy_output.txt >nul 2>&1
exit /b 1

:deploy_success
del temp_deploy_output.txt >nul 2>&1

REM Step 5: Update Lambda function code
echo.
echo 🔄 Updating Lambda function code...

set FUNCTIONS=netra-q-kinesis-consumer-%ENVIRONMENT% netra-q-control-bridge-%ENVIRONMENT% netra-q-execute-block-ip-%ENVIRONMENT% netra-q-record-explainability-%ENVIRONMENT%

for %%f in (%FUNCTIONS%) do (
    echo Updating %%f...
    aws lambda update-function-code --function-name %%f --s3-bucket %BUCKET_NAME% --s3-key lambda-package.zip --region %REGION% >nul 2>&1
    if errorlevel 1 (
        echo ⚠️  Could not update %%f ^(may not exist yet^)
    ) else (
        echo ✅ Updated %%f
    )
)

REM Step 6: Upload configuration files
echo.
echo ⚙️  Uploading configuration files...

for /f "tokens=*" %%i in ('aws cloudformation describe-stacks --stack-name %STACK_NAME% --query "Stacks[0].Outputs[?OutputKey==`IncidentLogsBucket`].OutputValue" --output text --region %REGION% 2^>nul') do set INCIDENT_BUCKET=%%i

if not "%INCIDENT_BUCKET%"=="" (
    if not "%INCIDENT_BUCKET%"=="None" (
        if exist "config\action_permissions.json" (
            aws s3 cp config\action_permissions.json s3://%INCIDENT_BUCKET%/config/action_permissions.json >nul
            echo ✅ Action permissions uploaded
        )
        
        if exist "config\q_application_setup.json" (
            aws s3 cp config\q_application_setup.json s3://%INCIDENT_BUCKET%/config/q_application_setup.json >nul
            echo ✅ Q application config uploaded
        )
    ) else (
        echo ⚠️  Could not find incident bucket - configuration files not uploaded
    )
) else (
    echo ⚠️  Could not find incident bucket - configuration files not uploaded
)

REM Step 7: Display deployment results
echo.
echo 🎉 Deployment completed successfully!
echo ==================================

REM Get stack outputs
for /f "tokens=*" %%i in ('aws cloudformation describe-stacks --stack-name %STACK_NAME% --query "Stacks[0].Outputs[?OutputKey==`KinesisStreamName`].OutputValue" --output text --region %REGION% 2^>nul') do set KINESIS_STREAM=%%i

for /f "tokens=*" %%i in ('aws cloudformation describe-stacks --stack-name %STACK_NAME% --query "Stacks[0].Outputs[?OutputKey==`StateMachineArn`].OutputValue" --output text --region %REGION% 2^>nul') do set STATE_MACHINE=%%i

for /f "tokens=*" %%i in ('aws cloudformation describe-stacks --stack-name %STACK_NAME% --query "Stacks[0].Outputs[?OutputKey==`QApplicationId`].OutputValue" --output text --region %REGION% 2^>nul') do set Q_APP_ID=%%i

echo 📊 Deployed Resources:
echo   • Kinesis Stream: %KINESIS_STREAM%
echo   • State Machine: %STATE_MACHINE%
echo   • Q Application: %Q_APP_ID%
echo   • S3 Buckets: %INCIDENT_BUCKET% (and explainability bucket)
echo.

echo 🧪 Next Steps:
echo   1. Test the system: python test_system.py
echo   2. Run demo scenario: python demo_scenario.py
echo   3. Configure NETRA to send alerts to: %KINESIS_STREAM%
echo   4. Access CloudWatch logs for monitoring
echo.

echo 📚 For detailed configuration, see DEPLOYMENT_STEPS.md
echo.
echo 🚀 Your NETRA Q system is ready for incident response!

pause