"""
Serialization utilities for data models and API responses.
"""

import json
import pickle
from typing import Any, Dict, Optional
from datetime import datetime
from decimal import Decimal


class CustomJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder for handling special data types."""
    
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, Decimal):
            return float(obj)
        elif hasattr(obj, 'to_dict'):
            return obj.to_dict()
        return super().default(obj)


class SerializationUtils:
    """Utilities for serializing and deserializing data structures."""

    @staticmethod
    def to_json(data: Any, indent: Optional[int] = None) -> str:
        """
        Convert data to JSON string with custom encoder.
        
        Args:
            data: Data to serialize
            indent: JSON indentation for pretty printing
            
        Returns:
            JSON string representation
        """
        return json.dumps(data, cls=CustomJSONEncoder, indent=indent, ensure_ascii=False)

    @staticmethod
    def from_json(json_str: str) -> Any:
        """
        Parse JSON string to Python object.
        
        Args:
            json_str: JSON string to parse
            
        Returns:
            Parsed Python object
        """
        return json.loads(json_str)

    @staticmethod
    def to_pretty_json(data: Any) -> str:
        """
        Convert data to pretty-printed JSON string.
        
        Args:
            data: Data to serialize
            
        Returns:
            Pretty-printed JSON string
        """
        return SerializationUtils.to_json(data, indent=2)

    @staticmethod
    def safe_serialize(data: Any) -> Dict[str, Any]:
        """
        Safely serialize data, handling potential serialization errors.
        
        Args:
            data: Data to serialize
            
        Returns:
            Serializable dictionary
        """
        try:
            # First attempt: direct serialization
            json.dumps(data, cls=CustomJSONEncoder)
            return data
        except (TypeError, ValueError):
            # Fallback: convert to string representation
            if hasattr(data, '__dict__'):
                return {
                    'type': type(data).__name__,
                    'data': str(data),
                    'attributes': {k: SerializationUtils.safe_serialize(v) 
                                 for k, v in data.__dict__.items()}
                }
            else:
                return {
                    'type': type(data).__name__,
                    'data': str(data)
                }

    @staticmethod
    def serialize_for_s3(data: Any) -> bytes:
        """
        Serialize data for S3 storage.
        
        Args:
            data: Data to serialize
            
        Returns:
            Serialized bytes
        """
        json_str = SerializationUtils.to_json(data)
        return json_str.encode('utf-8')

    @staticmethod
    def deserialize_from_s3(data_bytes: bytes) -> Any:
        """
        Deserialize data from S3 storage.
        
        Args:
            data_bytes: Serialized bytes from S3
            
        Returns:
            Deserialized Python object
        """
        json_str = data_bytes.decode('utf-8')
        return SerializationUtils.from_json(json_str)

    @staticmethod
    def serialize_for_kinesis(data: Any) -> str:
        """
        Serialize data for Kinesis Data Stream.
        
        Args:
            data: Data to serialize
            
        Returns:
            JSON string for Kinesis
        """
        return SerializationUtils.to_json(data)

    @staticmethod
    def deserialize_from_kinesis(record_data: str) -> Any:
        """
        Deserialize data from Kinesis record.
        
        Args:
            record_data: JSON string from Kinesis record
            
        Returns:
            Deserialized Python object
        """
        return SerializationUtils.from_json(record_data)

    @staticmethod
    def serialize_for_opensearch(data: Any) -> Dict[str, Any]:
        """
        Serialize data for OpenSearch indexing.
        
        Args:
            data: Data to serialize
            
        Returns:
            Dictionary suitable for OpenSearch
        """
        if hasattr(data, 'to_dict'):
            return data.to_dict()
        elif isinstance(data, dict):
            return data
        else:
            return SerializationUtils.safe_serialize(data)

    @staticmethod
    def create_kinesis_record(partition_key: str, data: Any) -> Dict[str, Any]:
        """
        Create a Kinesis record structure.
        
        Args:
            partition_key: Partition key for the record
            data: Data to include in the record
            
        Returns:
            Kinesis record structure
        """
        return {
            'Data': SerializationUtils.serialize_for_kinesis(data),
            'PartitionKey': partition_key
        }

    @staticmethod
    def create_sns_message(subject: str, message: Any) -> Dict[str, str]:
        """
        Create an SNS message structure.
        
        Args:
            subject: Message subject
            message: Message content
            
        Returns:
            SNS message structure
        """
        return {
            'Subject': subject,
            'Message': SerializationUtils.to_json(message) if not isinstance(message, str) else message
        }

    @staticmethod
    def extract_lambda_event_data(event: Dict[str, Any]) -> Any:
        """
        Extract data from Lambda event structure.
        
        Args:
            event: Lambda event dictionary
            
        Returns:
            Extracted event data
        """
        # Handle different event sources
        if 'Records' in event:
            # Kinesis, SQS, or SNS event
            records = []
            for record in event['Records']:
                if 'kinesis' in record:
                    # Kinesis record
                    import base64
                    data = base64.b64decode(record['kinesis']['data']).decode('utf-8')
                    records.append(SerializationUtils.from_json(data))
                elif 'Sns' in record:
                    # SNS record
                    message = record['Sns']['Message']
                    try:
                        records.append(SerializationUtils.from_json(message))
                    except json.JSONDecodeError:
                        records.append(message)
                elif 'body' in record:
                    # SQS record
                    try:
                        records.append(SerializationUtils.from_json(record['body']))
                    except json.JSONDecodeError:
                        records.append(record['body'])
            return records if len(records) > 1 else (records[0] if records else None)
        else:
            # Direct invocation or API Gateway
            return event