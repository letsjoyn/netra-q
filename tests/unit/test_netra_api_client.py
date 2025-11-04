"""
Unit tests for NETRA API client.
"""

import pytest
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timedelta
import requests

from src.clients.netra_api_client import (
    NetraAPIClient,
    ModelUpdateRequest,
    MitigationHistoryEntry,
    CircuitBreakerState,
    create_netra_client
)


class TestNetraAPIClient:
    """Test cases for NETRA API client functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.base_url = "https://api.netra.example.com"
        self.api_key = "test-api-key"
        self.client = NetraAPIClient(self.base_url, self.api_key, timeout=30)

    def test_client_initialization(self):
        """Test client initialization and configuration."""
        assert self.client.base_url == self.base_url
        assert self.client.api_key == self.api_key
        assert self.client.timeout == 30
        assert self.client.circuit_breaker.state == "CLOSED"
        assert 'Authorization' in self.client.session.headers
        assert self.client.session.headers['Authorization'] == f'Bearer {self.api_key}'

    @patch('requests.Session.get')
    def test_get_incident_details_success(self, mock_get):
        """Test successful incident details retrieval."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "incident_id": "INC-2025-01-01-test123",
            "alert_data": {"source_ip": "192.168.1.100"},
            "model_results": {"confidence": 0.95}
        }
        mock_get.return_value = mock_response

        result = self.client.get_incident_details("INC-2025-01-01-test123")

        assert result is not None
        assert result["incident_id"] == "INC-2025-01-01-test123"
        mock_get.assert_called_once_with(
            f"{self.base_url}/api/v1/incidents/INC-2025-01-01-test123",
            timeout=30
        )

    @patch('requests.Session.get')
    def test_get_incident_details_http_error(self, mock_get):
        """Test handling of HTTP errors."""
        mock_response = Mock()
        mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError("404 Not Found")
        mock_get.return_value = mock_response

        result = self.client.get_incident_details("nonexistent-incident")

        assert result is None
        assert self.client.circuit_breaker.failure_count == 1

    @patch('requests.Session.get')
    def test_get_incident_details_json_error(self, mock_get):
        """Test handling of JSON decode errors."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.side_effect = json.JSONDecodeError("Invalid JSON", "", 0)
        mock_get.return_value = mock_response

        result = self.client.get_incident_details("test-incident")

        assert result is None
        assert self.client.circuit_breaker.failure_count == 1

    @patch('requests.Session.post')
    def test_update_model_parameters_success(self, mock_post):
        """Test successful model parameter update."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        update_request = ModelUpdateRequest(
            detector_name="test_detector",
            parameter_updates={"threshold": 0.8},
            reason="Test update",
            confidence_threshold=0.9,
            feature_weights={"feature1": 0.7}
        )

        result = self.client.update_model_parameters(update_request)

        assert result is True
        mock_post.assert_called_once()
        
        # Verify the payload structure
        call_args = mock_post.call_args
        assert call_args[1]['json']['detector_name'] == "test_detector"
        assert call_args[1]['json']['parameter_updates'] == {"threshold": 0.8}
        assert call_args[1]['json']['confidence_threshold'] == 0.9

    @patch('requests.Session.post')
    def test_update_model_parameters_failure(self, mock_post):
        """Test handling of model parameter update failures."""
        mock_post.side_effect = requests.exceptions.RequestException("Connection error")

        update_request = ModelUpdateRequest(
            detector_name="test_detector",
            parameter_updates={"threshold": 0.8},
            reason="Test update"
        )

        result = self.client.update_model_parameters(update_request)

        assert result is False
        assert self.client.circuit_breaker.failure_count == 1

    @patch('requests.Session.post')
    def test_post_mitigation_history_success(self, mock_post):
        """Test successful mitigation history posting."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_post.return_value = mock_response

        history_entry = MitigationHistoryEntry(
            incident_id="INC-2025-01-01-test123",
            mitigation_actions=[{"action": "block_ip", "params": {"ip": "192.168.1.100"}}],
            effectiveness_score=0.85,
            false_positive=False,
            execution_time_ms=1500,
            post_mitigation_metrics={"latency_ms": 200}
        )

        result = self.client.post_mitigation_history(history_entry)

        assert result is True
        mock_post.assert_called_once()
        
        # Verify the payload structure
        call_args = mock_post.call_args
        assert call_args[1]['json']['incident_id'] == "INC-2025-01-01-test123"
        assert call_args[1]['json']['effectiveness_score'] == 0.85
        assert call_args[1]['json']['false_positive'] is False

    @patch('requests.Session.get')
    def test_get_model_status_success(self, mock_get):
        """Test successful model status retrieval."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            "detector_name": "test_detector",
            "status": "active",
            "last_updated": "2025-01-01T12:00:00Z",
            "parameters": {"threshold": 0.8}
        }
        mock_get.return_value = mock_response

        result = self.client.get_model_status("test_detector")

        assert result is not None
        assert result["detector_name"] == "test_detector"
        assert result["status"] == "active"

    @patch('requests.Session.get')
    def test_health_check_success(self, mock_get):
        """Test successful health check."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {"status": "healthy"}
        mock_get.return_value = mock_response

        result = self.client.health_check()

        assert result is True
        mock_get.assert_called_once_with(
            f"{self.base_url}/api/v1/health",
            timeout=10
        )

    @patch('requests.Session.get')
    def test_health_check_unhealthy(self, mock_get):
        """Test health check with unhealthy status."""
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {"status": "degraded", "issues": ["high_latency"]}
        mock_get.return_value = mock_response

        result = self.client.health_check()

        assert result is False
        assert self.client.circuit_breaker.failure_count == 1

    def test_circuit_breaker_closed_state(self):
        """Test circuit breaker in CLOSED state allows requests."""
        self.client.circuit_breaker.state = "CLOSED"
        assert self.client._can_make_request() is True

    def test_circuit_breaker_open_state(self):
        """Test circuit breaker in OPEN state blocks requests."""
        self.client.circuit_breaker.state = "OPEN"
        self.client.circuit_breaker.last_failure_time = datetime.utcnow()
        assert self.client._can_make_request() is False

    def test_circuit_breaker_open_to_half_open(self):
        """Test circuit breaker transition from OPEN to HALF_OPEN after timeout."""
        self.client.circuit_breaker.state = "OPEN"
        self.client.circuit_breaker.last_failure_time = datetime.utcnow() - timedelta(seconds=70)
        self.client.circuit_breaker.timeout_duration = 60

        result = self.client._can_make_request()

        assert result is True
        assert self.client.circuit_breaker.state == "HALF_OPEN"

    def test_circuit_breaker_half_open_state(self):
        """Test circuit breaker in HALF_OPEN state allows requests."""
        self.client.circuit_breaker.state = "HALF_OPEN"
        assert self.client._can_make_request() is True

    def test_record_success_from_half_open(self):
        """Test successful request resets circuit breaker from HALF_OPEN to CLOSED."""
        self.client.circuit_breaker.state = "HALF_OPEN"
        self.client.circuit_breaker.failure_count = 3

        self.client._record_success()

        assert self.client.circuit_breaker.state == "CLOSED"
        assert self.client.circuit_breaker.failure_count == 0
        assert self.client.circuit_breaker.last_failure_time is None

    def test_record_failure_opens_circuit_breaker(self):
        """Test that multiple failures open the circuit breaker."""
        # Set failure threshold to 3 for testing
        self.client.circuit_breaker.failure_threshold = 3

        # Record failures
        for i in range(3):
            self.client._record_failure()

        assert self.client.circuit_breaker.state == "OPEN"
        assert self.client.circuit_breaker.failure_count == 3
        assert self.client.circuit_breaker.last_failure_time is not None

    def test_get_circuit_breaker_status(self):
        """Test getting circuit breaker status information."""
        self.client.circuit_breaker.state = "OPEN"
        self.client.circuit_breaker.failure_count = 5
        self.client.circuit_breaker.last_failure_time = datetime.utcnow()

        status = self.client.get_circuit_breaker_status()

        assert status['state'] == "OPEN"
        assert status['failure_count'] == 5
        assert status['last_failure_time'] is not None
        assert status['failure_threshold'] == 5
        assert status['timeout_duration'] == 60

    def test_reset_circuit_breaker(self):
        """Test manual circuit breaker reset."""
        self.client.circuit_breaker.state = "OPEN"
        self.client.circuit_breaker.failure_count = 10
        self.client.circuit_breaker.last_failure_time = datetime.utcnow()

        self.client.reset_circuit_breaker()

        assert self.client.circuit_breaker.state == "CLOSED"
        assert self.client.circuit_breaker.failure_count == 0
        assert self.client.circuit_breaker.last_failure_time is None

    @patch('requests.Session.get')
    def test_circuit_breaker_blocks_requests_when_open(self, mock_get):
        """Test that circuit breaker blocks requests when OPEN."""
        self.client.circuit_breaker.state = "OPEN"
        self.client.circuit_breaker.last_failure_time = datetime.utcnow()

        result = self.client.get_incident_details("test-incident")

        assert result is None
        mock_get.assert_not_called()


class TestModelUpdateRequest:
    """Test cases for ModelUpdateRequest data class."""

    def test_model_update_request_creation(self):
        """Test creating ModelUpdateRequest with all parameters."""
        request = ModelUpdateRequest(
            detector_name="test_detector",
            parameter_updates={"threshold": 0.8},
            reason="Performance improvement",
            confidence_threshold=0.9,
            feature_weights={"feature1": 0.7, "feature2": 0.3},
            detection_thresholds={"anomaly": 0.85}
        )

        assert request.detector_name == "test_detector"
        assert request.parameter_updates == {"threshold": 0.8}
        assert request.reason == "Performance improvement"
        assert request.confidence_threshold == 0.9
        assert request.feature_weights == {"feature1": 0.7, "feature2": 0.3}
        assert request.detection_thresholds == {"anomaly": 0.85}

    def test_model_update_request_minimal(self):
        """Test creating ModelUpdateRequest with minimal parameters."""
        request = ModelUpdateRequest(
            detector_name="test_detector",
            parameter_updates={"threshold": 0.8},
            reason="Test update"
        )

        assert request.detector_name == "test_detector"
        assert request.parameter_updates == {"threshold": 0.8}
        assert request.reason == "Test update"
        assert request.confidence_threshold is None
        assert request.feature_weights is None
        assert request.detection_thresholds is None


class TestMitigationHistoryEntry:
    """Test cases for MitigationHistoryEntry data class."""

    def test_mitigation_history_entry_creation(self):
        """Test creating MitigationHistoryEntry."""
        entry = MitigationHistoryEntry(
            incident_id="INC-2025-01-01-test123",
            mitigation_actions=[
                {"action": "block_ip", "params": {"ip": "192.168.1.100"}},
                {"action": "rate_limit", "params": {"limit": 100}}
            ],
            effectiveness_score=0.85,
            false_positive=False,
            execution_time_ms=1500,
            post_mitigation_metrics={
                "latency_ms": 200,
                "requests_per_min": 1000,
                "error_rate": 0.01
            }
        )

        assert entry.incident_id == "INC-2025-01-01-test123"
        assert len(entry.mitigation_actions) == 2
        assert entry.effectiveness_score == 0.85
        assert entry.false_positive is False
        assert entry.execution_time_ms == 1500
        assert entry.post_mitigation_metrics["latency_ms"] == 200


class TestFactoryFunction:
    """Test cases for factory function."""

    def test_create_netra_client(self):
        """Test factory function for creating NETRA client."""
        client = create_netra_client(
            "https://api.netra.example.com",
            "test-key",
            timeout=60
        )

        assert isinstance(client, NetraAPIClient)
        assert client.base_url == "https://api.netra.example.com"
        assert client.api_key == "test-key"
        assert client.timeout == 60


if __name__ == "__main__":
    pytest.main([__file__])