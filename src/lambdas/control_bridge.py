"""
Control Bridge Lambda for policy enforcement and action routing.
"""

import json
import logging
import os
from typing import Dict, Any, List
import boto3

from src.utils import SerializationUtils, S3Helper, AWSClientManager

logger = logging.getLogger()
logger.setLevel(logging.INFO)

S3_BUCKET = os.environ.get('S3_BUCKET_NAME', 'netra-config')
POLICY_KEY = 'config/action_permissions.json'

aws_client_manager = AWSClientManager()
s3_helper = S3Helper(aws_client_manager)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Control Bridge Lambda handler."""
    try:
        recommended_actions = event.get('recommended_actions', [])
        
        # Load policy matrix
        policy_matrix = load_policy_matrix()
        if not policy_matrix:
            return {"policy_allowed": False, "error": "Policy matrix unavailable"}
        
        # Check each action against policy
        processed_actions = []
        all_auto = True
        
        for action in recommended_actions:
            action_name = action.get('action')
            permission = policy_matrix.get(action_name, 'manual')
            
            action['auto'] = (permission == 'auto')
            if permission != 'auto':
                all_auto = False
                
            processed_actions.append(action)
        
        return {
            "policy_allowed": all_auto,
            "actions": processed_actions,
            "policy_matrix_loaded": True
        }
        
    except Exception as e:
        logger.error(f"Control bridge error: {e}")
        return {"policy_allowed": False, "error": str(e)}

def load_policy_matrix() -> Dict[str, str]:
    """Load action permission matrix from S3."""
    try:
        data = s3_helper.get_object(S3_BUCKET, POLICY_KEY)
        if data:
            return json.loads(data.decode('utf-8'))
        return {}
    except Exception as e:
        logger.error(f"Failed to load policy matrix: {e}")
        return {}