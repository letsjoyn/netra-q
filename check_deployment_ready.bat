@echo off
echo 🔍 NETRA Q System - Deployment Readiness Check
echo ===============================================

echo.
echo 📋 Checking prerequisites...

REM Check AWS CLI
aws --version >nul 2>&1
if errorlevel 1 (
    echo ❌ AWS CLI not found. Please install AWS CLI first.
    echo    Download from: https://aws.amazon.com/cli/
    goto :end
) else (
    echo ✅ AWS CLI found
)

REM Check AWS credentials
aws sts get-caller-identity >nul 2>&1
if errorlevel 1 (
    echo ❌ AWS credentials not configured.
    echo.
    echo 🔧 To configure AWS credentials:
    echo    1. Run: aws configure
    echo    2. Enter your AWS Access Key ID
    echo    3. Enter your AWS Secret Access Key  
    echo    4. Enter region (recommend: us-east-1)
    echo    5. Enter output format (recommend: json)
    echo.
    echo 📚 Need AWS credentials? Go to:
    echo    AWS Console → IAM → Users → Your User → Security Credentials → Create Access Key
    goto :end
) else (
    echo ✅ AWS credentials configured
    for /f "tokens=*" %%i in ('aws sts get-caller-identity --query Account --output text') do set ACCOUNT_ID=%%i
    for /f "tokens=*" %%i in ('aws configure get region') do set REGION=%%i
    echo    Account ID: %ACCOUNT_ID%
    echo    Region: %REGION%
)

REM Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.9+ first.
    echo    Download from: https://python.org
    goto :end
) else (
    echo ✅ Python found
    python --version
)

REM Check required files
if not exist "infrastructure\cloudformation\main.yaml" (
    echo ❌ CloudFormation template not found
    goto :end
) else (
    echo ✅ CloudFormation template found
)

if not exist "src\" (
    echo ❌ Source code directory not found
    goto :end
) else (
    echo ✅ Source code directory found
)

if not exist "requirements.txt" (
    echo ❌ Requirements file not found
    goto :end
) else (
    echo ✅ Requirements file found
)

echo.
echo 🎉 All prerequisites met! Ready to deploy.
echo.
echo 🚀 To deploy the NETRA Q system:
echo    quick_deploy.bat dev us-east-1
echo.
echo 📚 For detailed instructions, see:
echo    DEPLOYMENT_STEPS.md

:end
pause