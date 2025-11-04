#!/usr/bin/env python3
"""
Setup script for Amazon Q application with custom prompt templates.
"""

import json
import logging
import os
import sys
from typing import Dict, Any

import boto3
from botocore.exceptions import ClientError

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from services.q_application_config import QApplicationConfig, QPromptTemplateManager

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def load_config() -> Dict[str, Any]:
    """Load Q application configuration from JSON file."""
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config', 'q_application_setup.json')
    
    with open(config_path, 'r') as f:
        config = json.load(f)
    
    # Replace environment variables
    config_str = json.dumps(config)
    for env_var in ['IDENTITY_CENTER_INSTANCE_ARN']:
        if env_var in os.environ:
            config_str = config_str.replace(f'${{{env_var}}}', os.environ[env_var])
    
    return json.loads(config_str)

def setup_q_application(region: str = 'us-east-1') -> str:
    """Set up Amazon Q application with custom configuration."""
    try:
        config = load_config()
        q_config = QApplicationConfig(region)
        
        # Create Q application
        app_config = config['application_config']
        application_id = q_config.create_application(
            application_name=app_config['display_name'],
            description=app_config['description']
        )
        
        logger.info(f"Created Q application: {application_id}")
        
        # Configure prompt templates
        templates = q_config.configure_prompt_templates(application_id)
        logger.info(f"Configured {len(templates)} prompt templates")
        
        # Set up knowledge base if OpenSearch endpoint provided
        opensearch_endpoint = os.environ.get('OPENSEARCH_ENDPOINT')
        if opensearch_endpoint:
            kb_config = config['knowledge_base_config']
            retriever_id = q_config.create_knowledge_base(
                application_id, 
                kb_config['opensearch_index']
            )
            logger.info(f"Created knowledge base retriever: {retriever_id}")
        
        return application_id
        
    except Exception as e:
        logger.error(f"Failed to set up Q application: {e}")
        raise

def validate_q_application(application_id: str, region: str = 'us-east-1') -> bool:
    """Validate Q application setup."""
    try:
        q_client = boto3.client('qbusiness', region_name=region)
        
        # Check application exists and is active
        response = q_client.get_application(applicationId=application_id)
        status = response.get('status', 'UNKNOWN')
        
        if status != 'ACTIVE':
            logger.warning(f"Q application status: {status}")
            return False
        
        # Test prompt template manager
        template_manager = QPromptTemplateManager(application_id, region)
        test_template = template_manager.get_template('incident_analysis')
        
        if not test_template:
            logger.error("Failed to retrieve incident analysis template")
            return False
        
        logger.info("Q application validation successful")
        return True
        
    except Exception as e:
        logger.error(f"Q application validation failed: {e}")
        return False

def main():
    """Main setup function."""
    import argparse
    
    parser = argparse.ArgumentParser(description='Set up Amazon Q application for NETRA')
    parser.add_argument('--region', default='us-east-1', help='AWS region')
    parser.add_argument('--validate-only', action='store_true', help='Only validate existing application')
    parser.add_argument('--application-id', help='Existing application ID to validate')
    
    args = parser.parse_args()
    
    try:
        if args.validate_only:
            if not args.application_id:
                logger.error("Application ID required for validation")
                sys.exit(1)
            
            if validate_q_application(args.application_id, args.region):
                logger.info("Validation successful")
                sys.exit(0)
            else:
                logger.error("Validation failed")
                sys.exit(1)
        else:
            application_id = setup_q_application(args.region)
            
            # Validate the setup
            if validate_q_application(application_id, args.region):
                logger.info(f"Q application setup complete: {application_id}")
                print(f"Q_APPLICATION_ID={application_id}")
            else:
                logger.error("Setup validation failed")
                sys.exit(1)
                
    except Exception as e:
        logger.error(f"Setup failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()