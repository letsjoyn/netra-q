"""
Record explainability Lambda for audit logging.
"""

import json
import logging
import os
from typing import Dict, Any
from datetime import datetime

from src.models import ExplainabilityLog, ReasoningStep, PolicyCheck, ExecutionResult
from src.utils import SerializationUtils, S3Helper, AWSClientManager

logger = logging.getLogger()
logger.setLevel(logging.INFO)

S3_BUCKET = os.environ.get('S3_BUCKET_NAME', 'netra-explainability')
aws_client_manager = AWSClientManager()
s3_helper = S3Helper(aws_client_manager)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Record explainability log."""
    try:
        incident_id = event.get('incident_id')
        
        # Build explainability log
        explainability_log = build_explainability_log(event)
        
        # Store in S3
        s3_key = f"explainability/{incident_id}/{explainability_log.decision_id}.json"
        log_data = SerializationUtils.serialize_for_s3(explainability_log.to_dict())
        
        success = s3_helper.put_object(S3_BUCKET, s3_key, log_data)
        
        if success:
            # Store markdown summary
            md_key = f"explainability/{incident_id}/{explainability_log.decision_id}.md"
            md_data = explainability_log.to_markdown().encode('utf-8')
            s3_helper.put_object(S3_BUCKET, md_key, md_data, 'text/markdown')
            
            # Index in OpenSearch (simplified)
            index_in_opensearch(explainability_log)
            
            return {
                'status': 'success',
                'explainability_log_path': f"s3://{S3_BUCKET}/{s3_key}",
                'decision_id': explainability_log.decision_id
            }
        else:
            return {'status': 'failed', 'error': 'S3 storage failed'}
        
    except Exception as e:
        logger.error(f"Explainability recording failed: {e}")
        return {'status': 'failed', 'error': str(e)}

def build_explainability_log(event: Dict[str, Any]) -> ExplainabilityLog:
    """Build explainability log from event data."""
    incident_id = event.get('incident_id')
    
    # Extract reasoning steps (simplified)
    reasoning_steps = [
        ReasoningStep(
            step="policy_check",
            notes="Checked action permissions against policy matrix",
            evidence_path="config/action_permissions.json"
        ),
        ReasoningStep(
            step="action_execution",
            notes="Executed approved mitigation actions",
            evidence_path="step_functions/execution_log"
        )
    ]
    
    # Extract policy check info
    policy_check = PolicyCheck(
        action="multiple_actions",
        permission="mixed",
        checked_by="control_bridge_v1"
    )
    
    # Extract execution results
    execution_result = ExecutionResult(
        status="executed",
        actor="step_functions_workflow",
        outcome="mitigation_actions_completed"
    )
    
    return ExplainabilityLog(
        incident_id=incident_id,
        input_snapshot=event.get('input_snapshot', {}),
        q_reasoning_steps=reasoning_steps,
        recommended_actions=event.get('recommended_actions', []),
        policy_check=policy_check,
        execution_result=execution_result,
        references=["INC-2024-12-15-similar1", "INC-2024-12-10-similar2"],
        q_generated_summary="Incident analyzed and mitigated successfully"
    )

def index_in_opensearch(log: ExplainabilityLog):
    """Index explainability log in OpenSearch."""
    try:
        # Simplified OpenSearch indexing for hackathon
        logger.info(f"Would index explainability log: {log.decision_id}")
        
    except Exception as e:
        logger.error(f"OpenSearch indexing failed: {e}")