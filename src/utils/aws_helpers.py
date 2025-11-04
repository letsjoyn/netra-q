"""
AWS service helper utilities for NETRA Q system.
"""

import boto3
import json
from typing import Dict, Any, Optional, List
from botocore.exceptions import ClientError, BotoCoreError
import logging

logger = logging.getLogger(__name__)


class AWSClientManager:
    """Manages AWS service clients with error handling and retry logic."""
    
    def __init__(self, region_name: Optional[str] = None):
        self.region_name = region_name or 'us-east-1'
        self._clients = {}

    def get_client(self, service_name: str) -> Any:
        """Get or create AWS service client."""
        if service_name not in self._clients:
            self._clients[service_name] = boto3.client(
                service_name, 
                region_name=self.region_name
            )
        return self._clients[service_name]

    def get_resource(self, service_name: str) -> Any:
        """Get or create AWS service resource."""
        return boto3.resource(service_name, region_name=self.region_name)


class S3Helper:
    """Helper class for S3 operations."""
    
    def __init__(self, client_manager: AWSClientManager):
        self.client_manager = client_manager
        self.s3_client = client_manager.get_client('s3')

    def put_object(self, bucket: str, key: str, data: bytes, 
                   content_type: str = 'application/json') -> bool:
        """
        Upload object to S3.
        
        Args:
            bucket: S3 bucket name
            key: Object key
            data: Data to upload
            content_type: Content type header
            
        Returns:
            True if successful, False otherwise
        """
        try:
            self.s3_client.put_object(
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ServerSideEncryption='AES256'
            )
            logger.info(f"Successfully uploaded object to s3://{bucket}/{key}")
            return True
        except ClientError as e:
            logger.error(f"Failed to upload object to S3: {e}")
            return False

    def get_object(self, bucket: str, key: str) -> Optional[bytes]:
        """
        Download object from S3.
        
        Args:
            bucket: S3 bucket name
            key: Object key
            
        Returns:
            Object data as bytes, or None if failed
        """
        try:
            response = self.s3_client.get_object(Bucket=bucket, Key=key)
            return response['Body'].read()
        except ClientError as e:
            logger.error(f"Failed to get object from S3: {e}")
            return None

    def object_exists(self, bucket: str, key: str) -> bool:
        """Check if object exists in S3."""
        try:
            self.s3_client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError:
            return False

    def list_objects(self, bucket: str, prefix: str = '') -> List[str]:
        """List objects in S3 bucket with optional prefix."""
        try:
            response = self.s3_client.list_objects_v2(
                Bucket=bucket,
                Prefix=prefix
            )
            return [obj['Key'] for obj in response.get('Contents', [])]
        except ClientError as e:
            logger.error(f"Failed to list objects in S3: {e}")
            return []


class KinesisHelper:
    """Helper class for Kinesis operations."""
    
    def __init__(self, client_manager: AWSClientManager):
        self.client_manager = client_manager
        self.kinesis_client = client_manager.get_client('kinesis')

    def put_record(self, stream_name: str, partition_key: str, data: str) -> bool:
        """
        Put record to Kinesis stream.
        
        Args:
            stream_name: Kinesis stream name
            partition_key: Partition key for the record
            data: Data to send
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.kinesis_client.put_record(
                StreamName=stream_name,
                Data=data,
                PartitionKey=partition_key
            )
            logger.info(f"Successfully put record to stream {stream_name}: {response['SequenceNumber']}")
            return True
        except ClientError as e:
            logger.error(f"Failed to put record to Kinesis: {e}")
            return False

    def put_records(self, stream_name: str, records: List[Dict[str, str]]) -> int:
        """
        Put multiple records to Kinesis stream.
        
        Args:
            stream_name: Kinesis stream name
            records: List of records with 'Data' and 'PartitionKey'
            
        Returns:
            Number of successfully sent records
        """
        try:
            response = self.kinesis_client.put_records(
                StreamName=stream_name,
                Records=records
            )
            failed_count = response['FailedRecordCount']
            success_count = len(records) - failed_count
            logger.info(f"Successfully put {success_count}/{len(records)} records to stream {stream_name}")
            return success_count
        except ClientError as e:
            logger.error(f"Failed to put records to Kinesis: {e}")
            return 0


class StepFunctionsHelper:
    """Helper class for Step Functions operations."""
    
    def __init__(self, client_manager: AWSClientManager):
        self.client_manager = client_manager
        self.sfn_client = client_manager.get_client('stepfunctions')

    def start_execution(self, state_machine_arn: str, execution_name: str, 
                       input_data: Dict[str, Any]) -> Optional[str]:
        """
        Start Step Functions execution.
        
        Args:
            state_machine_arn: State machine ARN
            execution_name: Unique execution name
            input_data: Input data for the execution
            
        Returns:
            Execution ARN if successful, None otherwise
        """
        try:
            response = self.sfn_client.start_execution(
                stateMachineArn=state_machine_arn,
                name=execution_name,
                input=json.dumps(input_data)
            )
            execution_arn = response['executionArn']
            logger.info(f"Started Step Functions execution: {execution_arn}")
            return execution_arn
        except ClientError as e:
            logger.error(f"Failed to start Step Functions execution: {e}")
            return None

    def describe_execution(self, execution_arn: str) -> Optional[Dict[str, Any]]:
        """Get execution details."""
        try:
            response = self.sfn_client.describe_execution(executionArn=execution_arn)
            return response
        except ClientError as e:
            logger.error(f"Failed to describe execution: {e}")
            return None


class SNSHelper:
    """Helper class for SNS operations."""
    
    def __init__(self, client_manager: AWSClientManager):
        self.client_manager = client_manager
        self.sns_client = client_manager.get_client('sns')

    def publish_message(self, topic_arn: str, subject: str, message: str) -> bool:
        """
        Publish message to SNS topic.
        
        Args:
            topic_arn: SNS topic ARN
            subject: Message subject
            message: Message content
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.sns_client.publish(
                TopicArn=topic_arn,
                Subject=subject,
                Message=message
            )
            logger.info(f"Published message to SNS: {response['MessageId']}")
            return True
        except ClientError as e:
            logger.error(f"Failed to publish SNS message: {e}")
            return False


class OpenSearchHelper:
    """Helper class for OpenSearch operations."""
    
    def __init__(self, client_manager: AWSClientManager, endpoint: str):
        self.client_manager = client_manager
        self.endpoint = endpoint
        # Note: For production, use opensearch-py client with AWS auth
        # This is a simplified version for the hackathon

    def index_document(self, index_name: str, doc_id: str, document: Dict[str, Any]) -> bool:
        """
        Index document in OpenSearch.
        
        Args:
            index_name: Index name
            doc_id: Document ID
            document: Document to index
            
        Returns:
            True if successful, False otherwise
        """
        # Placeholder implementation - in production, use opensearch-py
        try:
            logger.info(f"Would index document {doc_id} in index {index_name}")
            # Implementation would use opensearch-py client here
            return True
        except Exception as e:
            logger.error(f"Failed to index document: {e}")
            return False

    def search_documents(self, index_name: str, query: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Search documents in OpenSearch.
        
        Args:
            index_name: Index name
            query: Search query
            
        Returns:
            List of matching documents
        """
        # Placeholder implementation - in production, use opensearch-py
        try:
            logger.info(f"Would search index {index_name} with query: {query}")
            # Implementation would use opensearch-py client here
            return []
        except Exception as e:
            logger.error(f"Failed to search documents: {e}")
            return []