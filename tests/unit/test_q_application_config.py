"""
Unit tests for Amazon Q application configuration.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

from services.q_application_config import QApplicationConfig, QPromptTemplateManager
from models.incident import IncidentInput, AlertData, ModelResults, FlowStats


class TestQApplicationConfig:
    """Test Q application configuration."""
    
    @patch('boto3.client')
    def test_create_application(self, mock_boto_client):
        """Test Q application creation."""
        # Mock Q client
        mock_q_client = Mock()
        mock_q_client.create_application.return_value = {
            'applicationId': 'test-app-123'
        }
        mock_boto_client.return_value = mock_q_client
        
        # Mock STS client for account ID
        mock_sts_client = Mock()
        mock_sts_client.get_caller_identity.return_value = {
            'Account': '123456789012'
        }
        
        with patch('boto3.client') as mock_client:
            mock_client.side_effect = lambda service, **kwargs: {
                'qbusiness': mock_q_client,
                'sts': mock_sts_client,
                'opensearchserverless': Mock()
            }[service]
            
            config = QApplicationConfig()
            app_id = config.create_application("Test App", "Test Description")
            
            assert app_id == 'test-app-123'
            mock_q_client.create_application.assert_called_once()
    
    @patch('boto3.client')
    def test_configure_prompt_templates(self, mock_boto_client):
        """Test prompt template configuration."""
        mock_q_client = Mock()
        mock_boto_client.return_value = mock_q_client
        
        config = QApplicationConfig()
        templates = config.configure_prompt_templates('test-app-123')
        
        assert 'incident_analysis' in templates
        assert 'action_recommendation' in templates
        assert 'explainability_summary' in templates
        
        # Verify templates contain expected content
        incident_template = templates['incident_analysis']
        assert 'NETRA Q incident orchestration agent' in incident_template
        assert 'recommended_actions' in incident_template
        assert 'confidence' in incident_template
    
    def test_incident_analysis_template_structure(self):
        """Test incident analysis template structure."""
        config = QApplicationConfig()
        template = config._get_incident_analysis_template()
        
        # Check for required sections
        assert 'Context:' in template
        assert 'Input Data:' in template
        assert 'Analysis Framework:' in template
        assert 'Output Format (JSON):' in template
        
        # Check for required fields in output format
        assert 'decision_id' in template
        assert 'threat_assessment' in template
        assert 'recommended_actions' in template
        assert 'reasoning_steps' in template


class TestQPromptTemplateManager:
    """Test Q prompt template manager."""
    
    @patch('boto3.client')
    def test_get_template(self, mock_boto_client):
        """Test template retrieval."""
        mock_q_client = Mock()
        mock_boto_client.return_value = mock_q_client
        
        manager = QPromptTemplateManager('test-app-123')
        
        # Test getting incident analysis template
        template = manager.get_template('incident_analysis')
        assert template != ''
        assert 'NETRA Q incident orchestration agent' in template
        
        # Test getting non-existent template
        empty_template = manager.get_template('non_existent')
        assert empty_template == ''
    
    def test_format_incident_prompt(self):
        """Test incident prompt formatting."""
        manager = QPromptTemplateManager('test-app-123')
        
        # Create test incident data
        incident_data = {
            'incident_id': 'INC-2024-001',
            'timestamp': '2024-01-01T12:00:00Z',
            'alert_data': {
                'source_ip': '192.168.1.100',
                'dest_ip': '10.0.0.1',
                'protocol': 'TCP',
                'anomaly_score': 0.85,
                'attack_vector': 'DDoS'
            },
            'model_results': {
                'detector_name': 'ddos_detector',
                'threat_class': 'DDoS',
                'confidence': 0.9
            }
        }
        
        historical_context = [
            {
                'incident_id': 'INC-2023-999',
                'threat_class': 'DDoS',
                'mitigation_effectiveness': 0.8
            }
        ]
        
        formatted_prompt = manager.format_incident_prompt(incident_data, historical_context)
        
        # Verify incident data is included
        assert 'INC-2024-001' in formatted_prompt
        assert '192.168.1.100' in formatted_prompt
        assert 'DDoS' in formatted_prompt
        assert '0.85' in formatted_prompt
        
        # Verify historical context is included
        assert 'INC-2023-999' in formatted_prompt
    
    @patch('boto3.client')
    def test_setup_rag_integration(self, mock_boto_client):
        """Test RAG integration setup."""
        mock_q_client = Mock()
        mock_q_client.create_retriever.return_value = {
            'retrieverId': 'retriever-123'
        }
        mock_boto_client.return_value = mock_q_client
        
        manager = QPromptTemplateManager('test-app-123')
        retriever_id = manager.setup_rag_integration('https://opensearch.example.com')
        
        assert retriever_id == 'retriever-123'
        mock_q_client.create_retriever.assert_called_once()
        
        # Verify retriever configuration
        call_args = mock_q_client.create_retriever.call_args
        assert call_args[1]['applicationId'] == 'test-app-123'
        assert call_args[1]['type'] == 'NATIVE_INDEX'
        assert 'configuration' in call_args[1]


class TestPromptTemplateContent:
    """Test prompt template content and structure."""
    
    def test_incident_analysis_template_json_structure(self):
        """Test that incident analysis template produces valid JSON structure."""
        config = QApplicationConfig()
        template = config._get_incident_analysis_template()
        
        # Extract JSON structure from template
        json_start = template.find('{{')
        json_end = template.rfind('}}') + 2
        json_template = template[json_start:json_end]
        
        # Verify it contains expected JSON fields
        assert '"decision_id"' in json_template
        assert '"threat_assessment"' in json_template
        assert '"recommended_actions"' in json_template
        assert '"confidence"' in json_template
        assert '"reasoning_steps"' in json_template
    
    def test_action_recommendation_template(self):
        """Test action recommendation template."""
        config = QApplicationConfig()
        template = config._get_action_recommendation_template()
        
        assert 'Action Selection Criteria:' in template
        assert 'Effectiveness against identified threat vector' in template
        assert 'Minimal disruption to legitimate traffic' in template
        assert 'Output JSON format' in template
    
    def test_explainability_template(self):
        """Test explainability summary template."""
        config = QApplicationConfig()
        template = config._get_explainability_template()
        
        assert 'human-readable explanation' in template
        assert 'What was detected and why' in template
        assert 'How the decision was made' in template
        assert 'Security analysts and compliance auditors' in template


if __name__ == '__main__':
    pytest.main([__file__])