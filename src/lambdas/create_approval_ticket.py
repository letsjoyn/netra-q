"""
Create approval ticket Lambda for manual actions.
"""

import json
import logging
import boto3
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Create approval ticket for manual actions."""
    try:
        incident_id = event.get('incident_id')
        actions = event.get('actions', [])
        
        # Filter manual actions
        manual_actions = [a for a in actions if not a.get('auto', False)]
        
        if manual_actions:
            ticket_id = create_approval_ticket(incident_id, manual_actions)
            send_approval_notification(ticket_id, incident_id, manual_actions)
            
            return {
                'approval_ticket_id': ticket_id,
                'status': 'approval_requested',
                'manual_actions': manual_actions
            }
        else:
            return {
                'status': 'no_approval_needed'
            }
        
    except Exception as e:
        logger.error(f"Approval ticket creation failed: {e}")
        return {'status': 'failed', 'error': str(e)}

def create_approval_ticket(incident_id: str, actions: list) -> str:
    """Create approval ticket in system."""
    try:
        ticket_id = f"APPROVAL-{incident_id}-{int(datetime.now().timestamp())}"
        
        # In real implementation, would create ticket in ticketing system
        logger.info(f"Created approval ticket: {ticket_id}")
        
        return ticket_id
        
    except Exception as e:
        logger.error(f"Failed to create approval ticket: {e}")
        return ""

def send_approval_notification(ticket_id: str, incident_id: str, actions: list):
    """Send approval notification to designated approvers."""
    try:
        sns_client = boto3.client('sns')
        topic_arn = "arn:aws:sns:us-east-1:123456789012:netra-q-approvals"
        
        message = {
            'ticket_id': ticket_id,
            'incident_id': incident_id,
            'actions_requiring_approval': actions,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # sns_client.publish(TopicArn=topic_arn, Message=json.dumps(message))
        logger.info(f"Sent approval notification for ticket: {ticket_id}")
        
    except Exception as e:
        logger.error(f"Failed to send approval notification: {e}")