"""
Kinesis Data Stream consumer Lambda for NETRA alert ingestion.

This Lambda function processes NETRA alerts from Kinesis Data Stream,
validates the data, and triggers the incident analysis workflow.
"""

import json
import logging
import os
import base64
from typing import Dict, Any, List, Optional
from datetime import datetime

import boto3
from botocore.exceptions import ClientError

from src.models import KinesisNetraEvent, IncidentInput, AlertData, ModelResults, FlowStats
from src.utils import DataValidator, SerializationUtils, AWSClientManager, StepFunctionsHelper
from src.utils.validation import ValidationError

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Environment variables
STEP_FUNCTION_ARN = os.environ.get('STEP_FUNCTION_ARN')
S3_BUCKET = os.environ.get('S3_BUCKET_NAME', 'netra-incident-logs')
REGION = os.environ.get('AWS_REGION', 'us-east-1')

# Initialize AWS clients
aws_client_manager = AWSClientManager(region_name=REGION)
step_functions_helper = StepFunctionsHelper(aws_client_manager)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Lambda handler for processing Kinesis records from NETRA.
    
    Args:
        event: Lambda event containing Kinesis records
        context: Lambda context object
        
    Returns:
        Processing results summary
    """
    logger.info(f"Processing {len(event.get('Records', []))} Kinesis records")
    
    results = {
        'processed': 0,
        'failed': 0,
        'errors': []
    }
    
    try:
        # Process each Kinesis record
        for record in event.get('Records', []):
            try:
                # Extract and decode Kinesis data
                kinesis_data = record['kinesis']
                encoded_data = kinesis_data['data']
                decoded_data = base64.b64decode(encoded_data).decode('utf-8')
                
                logger.info(f"Processing record with sequence number: {kinesis_data['sequenceNumber']}")
                
                # Parse NETRA event
                netra_event_data = json.loads(decoded_data)
                netra_event = KinesisNetraEvent.from_dict(netra_event_data)
                
                # Process the alert
                success = process_netra_alert(netra_event, kinesis_data)
                
                if success:
                    results['processed'] += 1
                    logger.info(f"Successfully processed incident: {netra_event.incident_id}")
                else:
                    results['failed'] += 1
                    results['errors'].append(f"Failed to process incident: {netra_event.incident_id}")
                    
            except Exception as e:
                results['failed'] += 1
                error_msg = f"Error processing record: {str(e)}"
                results['errors'].append(error_msg)
                logger.error(error_msg, exc_info=True)
                
    except Exception as e:
        logger.error(f"Critical error in lambda_handler: {str(e)}", exc_info=True)
        results['errors'].append(f"Critical error: {str(e)}")
        
    logger.info(f"Processing complete. Processed: {results['processed']}, Failed: {results['failed']}")
    return results


def process_netra_alert(netra_event: KinesisNetraEvent, kinesis_metadata: Dict[str, Any]) -> bool:
    """
    Process a single NETRA alert event.
    
    Args:
        netra_event: Parsed NETRA event from Kinesis
        kinesis_metadata: Kinesis record metadata
        
    Returns:
        True if processing succeeded, False otherwise
    """
    try:
        # Validate event type
        if netra_event.event_type != "netra.alert.summary":
            logger.warning(f"Unexpected event type: {netra_event.event_type}")
            return False
            
        # Generate incident ID if not present
        if not netra_event.incident_id:
            netra_event.incident_id = generate_incident_id()
            
        # Fetch detailed incident data from S3 context path
        incident_data = fetch_incident_context(netra_event.s3_context_path, netra_event.incident_id)
        
        if not incident_data:
            logger.error(f"Failed to fetch incident context for {netra_event.incident_id}")
            return False
            
        # Validate incident data
        is_valid, validation_errors = DataValidator.validate_incident_input(incident_data)
        if not is_valid:
            logger.error(f"Incident data validation failed: {validation_errors}")
            # Store malformed alert for analysis
            store_malformed_alert(netra_event, validation_errors)
            return False
            
        # Create incident input structure
        incident_input = create_incident_input(incident_data, netra_event)
        
        # Trigger Step Functions workflow
        execution_arn = trigger_incident_workflow(incident_input)
        
        if execution_arn:
            logger.info(f"Triggered workflow for incident {incident_input.incident_id}: {execution_arn}")
            return True
        else:
            logger.error(f"Failed to trigger workflow for incident {incident_input.incident_id}")
            return False
            
    except Exception as e:
        logger.error(f"Error processing NETRA alert: {str(e)}", exc_info=True)
        return False


def fetch_incident_context(s3_context_path: str, incident_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetch detailed incident context from S3.
    
    Args:
        s3_context_path: S3 path to incident context data
        incident_id: Incident identifier
        
    Returns:
        Incident context data or None if failed
    """
    try:
        if not s3_context_path:
            logger.warning(f"No S3 context path provided for incident {incident_id}")
            return None
            
        # Parse S3 path
        if s3_context_path.startswith('s3://'):
            path_parts = s3_context_path[5:].split('/', 1)
            bucket = path_parts[0]
            key = path_parts[1] if len(path_parts) > 1 else f"incidents/{incident_id}.json"
        else:
            logger.error(f"Invalid S3 path format: {s3_context_path}")
            return None
            
        # Fetch from S3
        s3_helper = aws_client_manager.get_client('s3')
        response = s3_helper.get_object(Bucket=bucket, Key=key)
        data = response['Body'].read()
        
        return json.loads(data.decode('utf-8'))
        
    except ClientError as e:
        logger.error(f"S3 error fetching context for {incident_id}: {e}")
        return None
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error for incident context {incident_id}: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error fetching context for {incident_id}: {e}")
        return None


def create_incident_input(incident_data: Dict[str, Any], netra_event: KinesisNetraEvent) -> IncidentInput:
    """
    Create IncidentInput object from raw incident data and NETRA event.
    
    Args:
        incident_data: Raw incident data from S3
        netra_event: NETRA event from Kinesis
        
    Returns:
        Structured IncidentInput object
    """
    # Extract alert data
    alert_data = None
    if incident_data.get('alert_data'):
        flow_stats = FlowStats(**incident_data['alert_data']['flow_stats'])
        alert_data = AlertData(
            source_ip=incident_data['alert_data']['source_ip'],
            dest_ip=incident_data['alert_data']['dest_ip'],
            source_port=incident_data['alert_data']['source_port'],
            dest_port=incident_data['alert_data']['dest_port'],
            protocol=incident_data['alert_data']['protocol'],
            anomaly_score=incident_data['alert_data']['anomaly_score'],
            attack_vector=incident_data['alert_data']['attack_vector'],
            flow_stats=flow_stats
        )
    
    # Extract model results (prefer from incident_data, fallback to netra_event)
    model_results = None
    model_data = incident_data.get('model_results') or netra_event.model_results
    if model_data:
        model_results = ModelResults(
            detector_name=model_data['detector_name'],
            threat_class=model_data['threat_class'],
            confidence=model_data['confidence'],
            feature_contributions=model_data['feature_contributions']
        )
    
    # Create incident input
    incident_input = IncidentInput(
        incident_id=netra_event.incident_id,
        timestamp=netra_event.summary_ts,
        alert_data=alert_data,
        model_results=model_results,
        context_logs_path=netra_event.s3_context_path,
        system_state=incident_data.get('system_state'),
        requestor=incident_data.get('requestor')
    )
    
    return incident_input


def trigger_incident_workflow(incident_input: IncidentInput) -> Optional[str]:
    """
    Trigger Step Functions workflow for incident analysis.
    
    Args:
        incident_input: Structured incident input data
        
    Returns:
        Execution ARN if successful, None otherwise
    """
    try:
        if not STEP_FUNCTION_ARN:
            logger.error("STEP_FUNCTION_ARN environment variable not set")
            return None
            
        # Create execution name (must be unique)
        execution_name = f"incident-{incident_input.incident_id}-{int(datetime.now().timestamp())}"
        
        # Start execution
        execution_arn = step_functions_helper.start_execution(
            state_machine_arn=STEP_FUNCTION_ARN,
            execution_name=execution_name,
            input_data=incident_input.to_dict()
        )
        
        return execution_arn
        
    except Exception as e:
        logger.error(f"Error triggering workflow: {str(e)}", exc_info=True)
        return None


def store_malformed_alert(netra_event: KinesisNetraEvent, validation_errors: List[str]) -> None:
    """
    Store malformed alert data for analysis and debugging.
    
    Args:
        netra_event: NETRA event with validation issues
        validation_errors: List of validation error messages
    """
    try:
        s3_client = aws_client_manager.get_client('s3')
        
        # Create error report
        error_report = {
            'incident_id': netra_event.incident_id,
            'timestamp': datetime.utcnow().isoformat(),
            'event_data': netra_event.to_dict(),
            'validation_errors': validation_errors,
            'error_type': 'malformed_alert'
        }
        
        # Store in S3 error bucket
        key = f"errors/malformed_alerts/{netra_event.incident_id}-{int(datetime.now().timestamp())}.json"
        
        s3_client.put_object(
            Bucket=S3_BUCKET,
            Key=key,
            Body=SerializationUtils.serialize_for_s3(error_report),
            ContentType='application/json'
        )
        
        logger.info(f"Stored malformed alert report: s3://{S3_BUCKET}/{key}")
        
        # Send notification to administrators
        send_admin_notification(netra_event.incident_id, validation_errors)
        
    except Exception as e:
        logger.error(f"Failed to store malformed alert: {str(e)}", exc_info=True)


def send_admin_notification(incident_id: str, validation_errors: List[str]) -> None:
    """
    Send notification to administrators about malformed alerts.
    
    Args:
        incident_id: Incident identifier
        validation_errors: List of validation errors
    """
    try:
        sns_topic_arn = os.environ.get('ADMIN_NOTIFICATION_TOPIC_ARN')
        if not sns_topic_arn:
            logger.warning("ADMIN_NOTIFICATION_TOPIC_ARN not configured")
            return
            
        sns_client = aws_client_manager.get_client('sns')
        
        message = {
            'alert_type': 'malformed_incident_data',
            'incident_id': incident_id,
            'timestamp': datetime.utcnow().isoformat(),
            'validation_errors': validation_errors,
            'action_required': 'Review NETRA alert format and data quality'
        }
        
        sns_client.publish(
            TopicArn=sns_topic_arn,
            Subject=f"NETRA Q Alert: Malformed Incident Data - {incident_id}",
            Message=SerializationUtils.to_pretty_json(message)
        )
        
        logger.info(f"Sent admin notification for malformed alert: {incident_id}")
        
    except Exception as e:
        logger.error(f"Failed to send admin notification: {str(e)}", exc_info=True)


def generate_incident_id() -> str:
    """
    Generate a unique incident ID.
    
    Returns:
        Formatted incident ID
    """
    from uuid import uuid4
    timestamp = datetime.now().strftime('%Y-%m-%d')
    unique_id = str(uuid4())[:8]
    return f"INC-{timestamp}-{unique_id}"


# For local testing
if __name__ == "__main__":
    # Sample test event
    test_event = {
        "Records": [
            {
                "kinesis": {
                    "sequenceNumber": "12345",
                    "data": base64.b64encode(json.dumps({
                        "event_type": "netra.alert.summary",
                        "incident_id": "INC-2025-01-01-test123",
                        "summary_ts": datetime.utcnow().isoformat(),
                        "summary": {
                            "anomaly_score": 0.95,
                            "top_ips": ["192.168.1.100"],
                            "flows": 10000
                        },
                        "s3_context_path": "s3://netra-context/incidents/test.json"
                    }).encode('utf-8')).decode('utf-8')
                }
            }
        ]
    }
    
    # Mock context
    class MockContext:
        def __init__(self):
            self.function_name = "kinesis_consumer"
            self.aws_request_id = "test-request-id"
    
    result = lambda_handler(test_event, MockContext())
    print(f"Test result: {result}")