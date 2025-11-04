"""
Unit tests for Amazon Q service.
"""

import pytest
from unittest.mock import Mock, patch
from src.services.amazon_q_service import AmazonQService
from src.models import IncidentInput, AlertData, ModelResults, FlowStats

class TestAmazonQService:
    def setup_method(self):
        self.q_service = AmazonQService("test-app-id")
        
    @patch('boto3.client')
    def test_analyze_incident_success(self, mock_boto_client):
        mock_client = Mock()
        mock_client.chat_sync.return_value = {
            'systemMessage': '{"recommended_actions": [{"action": "block_ip", "params": {"ip": "1.2.3.4"}, "justification": "High threat"}], "confidence": 0.9}'
        }
        mock_boto_client.return_value = mock_client
        
        incident = IncidentInput(
            incident_id="test-incident",
            alert_data=AlertData(
                source_ip="1.2.3.4",
                dest_ip="5.6.7.8", 
                source_port=80,
                dest_port=443,
                protocol="TCP",
                anomaly_score=0.95,
                attack_vector="DDoS",
                flow_stats=FlowStats(packet_count=1000, byte_count=50000, duration_ms=5000)
            )
        )
        
        result = self.q_service.analyze_incident(incident)
        assert result is not None
        assert result.incident_id == "test-incident"