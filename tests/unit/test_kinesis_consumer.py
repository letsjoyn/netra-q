"""
Unit tests for Kinesis consumer Lambda function.
"""

import json
import base64
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

from src.lambdas.kinesis_consumer import (
    lambda_handler,
    process_netra_alert,
    fetch_incident_context,
    create_incident_input,
    trigger_incident_workflow,
    store_malformed_alert,
    generate_incident_id
)
from src.models import KinesisNetraEvent, AlertSummary


class TestKinesisConsumer:
    """Test cases for Kinesis consumer functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.sample_netra_event = KinesisNetraEvent(
            event_type="netra.alert.summary",
            incident_id="INC-2025-01-01-test123",
            summary_ts=datetime.utcnow().isoformat(),
            summary=AlertSummary(
                anomaly_score=0.95,
                top_ips=["192.168.1.100"],
                flows=10000,
                attack_vectors=["DDoS"],
                affected_services=["web-api"]
            ),
            model_results={
                "detector_name": "netra_ddos_v2",
                "threat_class": "volumetric_attack",
                "confidence": 0.92,
                "feature_contributions": {"packet_rate": 0.8}
            },
            s3_context_path="s3://netra-context/incidents/test.json"
        )

        self.sample_incident_data = {
            "alert_data": {
                "source_ip": "192.168.1.100",
                "dest_ip": "10.0.1.50",
                "source_port": 443,
                "dest_port": 80,
                "protocol": "TCP",
                "anomaly_score": 0.95,
                "attack_vector": "DDoS",
                "flow_stats": {
                    "packet_count": 10000,
                    "byte_count": 5000000,
                    "duration_ms": 30000
                }
            },
            "model_results": {
                "detector_name": "netra_ddos_v2",
                "threat_class": "volumetric_attack",
                "confidence": 0.92,
                "feature_contributions": {"packet_rate": 0.8}
            }
        }

    def create_kinesis_event(self, netra_event_data):
        """Create a mock Kinesis event."""
        encoded_data = base64.b64encode(
            json.dumps(netra_event_data).encode('utf-8')
        ).decode('utf-8')
        
        return {
            "Records": [
                {
                    "kinesis": {
                        "sequenceNumber": "12345",
                        "data": encoded_data
                    }
                }
            ]
        }

    @patch('src.lambdas.kinesis_consumer.process_netra_alert')
    def test_lambda_handler_success(self, mock_process):
        """Test successful processing of Kinesis records."""
        mock_process.return_value = True
        
        event = self.create_kinesis_event(self.sample_netra_event.to_dict())
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['processed'] == 1
        assert result['failed'] == 0
        assert len(result['errors']) == 0
        mock_process.assert_called_once()

    @patch('src.lambdas.kinesis_consumer.process_netra_alert')
    def test_lambda_handler_processing_failure(self, mock_process):
        """Test handling of processing failures."""
        mock_process.return_value = False
        
        event = self.create_kinesis_event(self.sample_netra_event.to_dict())
        context = Mock()
        
        result = lambda_handler(event, context)
        
        assert result['processed'] == 0
        assert result['failed'] == 1
        assert len(result['errors']) == 1

    def test_lambda_handler_malformed_data(self):
        """Test handling of malformed Kinesis data."""
        # Create event with invalid JSON
        encoded_data = base64.b64encode(b"invalid json").decode('utf-8')
        event = {
            "Records": [
                {
                    "kinesis": {
                        "sequenceNumber": "12345",
                        "data": encoded_data
                    }
                }
            ]
        }
        
        context = Mock()
        result = lambda_handler(event, context)
        
        assert result['processed'] == 0
        assert result['failed'] == 1
        assert len(result['errors']) == 1

    @patch('src.lambdas.kinesis_consumer.fetch_incident_context')
    @patch('src.lambdas.kinesis_consumer.trigger_incident_workflow')
    @patch('src.utils.validation.DataValidator.validate_incident_input')
    def test_process_netra_alert_success(self, mock_validate, mock_trigger, mock_fetch):
        """Test successful NETRA alert processing."""
        mock_fetch.return_value = self.sample_incident_data
        mock_validate.return_value = (True, [])
        mock_trigger.return_value = "arn:aws:states:us-east-1:123456789012:execution:test"
        
        result = process_netra_alert(self.sample_netra_event, {"sequenceNumber": "12345"})
        
        assert result is True
        mock_fetch.assert_called_once()
        mock_validate.assert_called_once()
        mock_trigger.assert_called_once()

    @patch('src.lambdas.kinesis_consumer.fetch_incident_context')
    def test_process_netra_alert_no_context(self, mock_fetch):
        """Test handling when incident context cannot be fetched."""
        mock_fetch.return_value = None
        
        result = process_netra_alert(self.sample_netra_event, {"sequenceNumber": "12345"})
        
        assert result is False

    @patch('src.lambdas.kinesis_consumer.fetch_incident_context')
    @patch('src.lambdas.kinesis_consumer.store_malformed_alert')
    @patch('src.utils.validation.DataValidator.validate_incident_input')
    def test_process_netra_alert_validation_failure(self, mock_validate, mock_store, mock_fetch):
        """Test handling of validation failures."""
        mock_fetch.return_value = self.sample_incident_data
        mock_validate.return_value = (False, ["Invalid IP address"])
        
        result = process_netra_alert(self.sample_netra_event, {"sequenceNumber": "12345"})
        
        assert result is False
        mock_store.assert_called_once()

    def test_process_netra_alert_wrong_event_type(self):
        """Test handling of unexpected event types."""
        wrong_event = KinesisNetraEvent(
            event_type="unknown.event.type",
            incident_id="test",
            summary_ts=datetime.utcnow().isoformat()
        )
        
        result = process_netra_alert(wrong_event, {"sequenceNumber": "12345"})
        
        assert result is False

    @patch('src.lambdas.kinesis_consumer.aws_client_manager')
    def test_fetch_incident_context_success(self, mock_client_manager):
        """Test successful fetching of incident context from S3."""
        mock_s3_client = Mock()
        mock_client_manager.get_client.return_value = mock_s3_client
        
        mock_response = {
            'Body': Mock()
        }
        mock_response['Body'].read.return_value = json.dumps(self.sample_incident_data).encode('utf-8')
        mock_s3_client.get_object.return_value = mock_response
        
        result = fetch_incident_context("s3://test-bucket/test-key.json", "test-incident")
        
        assert result == self.sample_incident_data
        mock_s3_client.get_object.assert_called_once_with(
            Bucket="test-bucket",
            Key="test-key.json"
        )

    @patch('src.lambdas.kinesis_consumer.aws_client_manager')
    def test_fetch_incident_context_s3_error(self, mock_client_manager):
        """Test handling of S3 errors when fetching context."""
        mock_s3_client = Mock()
        mock_client_manager.get_client.return_value = mock_s3_client
        
        from botocore.exceptions import ClientError
        mock_s3_client.get_object.side_effect = ClientError(
            {'Error': {'Code': 'NoSuchKey'}}, 'GetObject'
        )
        
        result = fetch_incident_context("s3://test-bucket/missing-key.json", "test-incident")
        
        assert result is None

    def test_fetch_incident_context_invalid_path(self):
        """Test handling of invalid S3 paths."""
        result = fetch_incident_context("invalid-path", "test-incident")
        assert result is None
        
        result = fetch_incident_context("", "test-incident")
        assert result is None

    def test_create_incident_input(self):
        """Test creation of IncidentInput from raw data."""
        incident_input = create_incident_input(self.sample_incident_data, self.sample_netra_event)
        
        assert incident_input.incident_id == self.sample_netra_event.incident_id
        assert incident_input.timestamp == self.sample_netra_event.summary_ts
        assert incident_input.alert_data is not None
        assert incident_input.alert_data.source_ip == "192.168.1.100"
        assert incident_input.model_results is not None
        assert incident_input.model_results.detector_name == "netra_ddos_v2"

    @patch('src.lambdas.kinesis_consumer.step_functions_helper')
    @patch.dict('os.environ', {'STEP_FUNCTION_ARN': 'arn:aws:states:us-east-1:123456789012:stateMachine:test'})
    def test_trigger_incident_workflow_success(self, mock_sf_helper):
        """Test successful triggering of Step Functions workflow."""
        mock_sf_helper.start_execution.return_value = "arn:aws:states:us-east-1:123456789012:execution:test"
        
        incident_input = create_incident_input(self.sample_incident_data, self.sample_netra_event)
        result = trigger_incident_workflow(incident_input)
        
        assert result == "arn:aws:states:us-east-1:123456789012:execution:test"
        mock_sf_helper.start_execution.assert_called_once()

    @patch.dict('os.environ', {}, clear=True)
    def test_trigger_incident_workflow_no_arn(self):
        """Test handling when Step Function ARN is not configured."""
        incident_input = create_incident_input(self.sample_incident_data, self.sample_netra_event)
        result = trigger_incident_workflow(incident_input)
        
        assert result is None

    @patch('src.lambdas.kinesis_consumer.aws_client_manager')
    @patch('src.lambdas.kinesis_consumer.send_admin_notification')
    @patch.dict('os.environ', {'S3_BUCKET_NAME': 'test-bucket'})
    def test_store_malformed_alert(self, mock_notify, mock_client_manager):
        """Test storing malformed alert data."""
        mock_s3_client = Mock()
        mock_client_manager.get_client.return_value = mock_s3_client
        
        validation_errors = ["Invalid IP address", "Missing required field"]
        
        store_malformed_alert(self.sample_netra_event, validation_errors)
        
        mock_s3_client.put_object.assert_called_once()
        mock_notify.assert_called_once_with(
            self.sample_netra_event.incident_id,
            validation_errors
        )

    def test_generate_incident_id(self):
        """Test incident ID generation."""
        incident_id = generate_incident_id()
        
        assert incident_id.startswith("INC-")
        assert len(incident_id.split('-')) == 4  # INC-YYYY-MM-DD-xxxxxxxx
        
        # Test uniqueness
        incident_id2 = generate_incident_id()
        assert incident_id != incident_id2


class TestKinesisEventParsing:
    """Test cases for Kinesis event parsing and validation."""

    def test_kinesis_netra_event_from_dict(self):
        """Test parsing KinesisNetraEvent from dictionary."""
        event_data = {
            "event_type": "netra.alert.summary",
            "incident_id": "INC-2025-01-01-test123",
            "summary_ts": "2025-01-01T12:00:00Z",
            "summary": {
                "anomaly_score": 0.95,
                "top_ips": ["192.168.1.100"],
                "flows": 10000
            },
            "model_results": {
                "detector_name": "test_detector",
                "threat_class": "ddos",
                "confidence": 0.9,
                "feature_contributions": {"rate": 0.8}
            },
            "s3_context_path": "s3://test-bucket/test.json"
        }
        
        event = KinesisNetraEvent.from_dict(event_data)
        
        assert event.event_type == "netra.alert.summary"
        assert event.incident_id == "INC-2025-01-01-test123"
        assert event.summary.anomaly_score == 0.95
        assert event.summary.top_ips == ["192.168.1.100"]
        assert event.model_results["detector_name"] == "test_detector"

    def test_kinesis_netra_event_to_dict(self):
        """Test converting KinesisNetraEvent to dictionary."""
        summary = AlertSummary(
            anomaly_score=0.95,
            top_ips=["192.168.1.100"],
            flows=10000
        )
        
        event = KinesisNetraEvent(
            incident_id="test-incident",
            summary=summary,
            model_results={"detector": "test"}
        )
        
        event_dict = event.to_dict()
        
        assert event_dict["event_type"] == "netra.alert.summary"
        assert event_dict["incident_id"] == "test-incident"
        assert event_dict["summary"]["anomaly_score"] == 0.95
        assert event_dict["model_results"]["detector"] == "test"


if __name__ == "__main__":
    pytest.main([__file__])