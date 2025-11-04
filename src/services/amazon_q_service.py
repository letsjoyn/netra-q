"""
Amazon Q service integration for incident analysis and reasoning.
"""

import json
import logging
import os
from typing import Dict, Any, List, Optional
import boto3
from datetime import datetime

from src.models import IncidentInput, IncidentOutput, RecommendedAction
from src.utils import SerializationUtils
from src.services.q_application_config import QPromptTemplateManager

logger = logging.getLogger(__name__)

class AmazonQService:
    """Amazon Q service for incident analysis."""
    
    def __init__(self, application_id: str, region: str = 'us-east-1', opensearch_endpoint: str = None):
        self.application_id = application_id
        self.region = region
        self.q_client = boto3.client('qbusiness', region_name=region)
        self.opensearch_client = boto3.client('opensearchserverless', region_name=region)
        self.template_manager = QPromptTemplateManager(application_id, region)
        
        # Set up RAG integration if OpenSearch endpoint provided
        if opensearch_endpoint:
            self.template_manager.setup_rag_integration(opensearch_endpoint)
        
    def analyze_incident(self, incident_input: IncidentInput) -> Optional[IncidentOutput]:
        """Analyze incident using Amazon Q with custom prompt templates."""
        try:
            # Get historical context for RAG
            historical_context = self._get_historical_context(incident_input)
            
            # Build prompt using custom template
            prompt = self._build_analysis_prompt_with_template(incident_input, historical_context)
            
            # Invoke Q with retrieval-augmented generation
            response = self.q_client.chat_sync(
                applicationId=self.application_id,
                userMessage=prompt,
                conversationId=f"incident-{incident_input.incident_id}",
                attachments=[],  # Could include relevant documents
                attributeFilter={
                    'andAllFilters': [
                        {
                            'equalsTo': {
                                'name': 'incident_type',
                                'value': {'stringValue': incident_input.model_results.threat_class if incident_input.model_results else 'unknown'}
                            }
                        }
                    ]
                } if incident_input.model_results else None
            )
            
            return self._parse_q_response_enhanced(response, incident_input.incident_id)
            
        except Exception as e:
            logger.error(f"Q analysis failed: {e}")
            return self._create_fallback_response(incident_input.incident_id)
    
    def _build_analysis_prompt_with_template(self, incident: IncidentInput, historical_context: List[Dict] = None) -> str:
        """Build analysis prompt using custom template."""
        # Convert incident to dictionary format for template
        incident_data = {
            'incident_id': incident.incident_id,
            'timestamp': incident.timestamp,
            'alert_data': {
                'source_ip': incident.alert_data.source_ip if incident.alert_data else None,
                'dest_ip': incident.alert_data.dest_ip if incident.alert_data else None,
                'protocol': incident.alert_data.protocol if incident.alert_data else None,
                'anomaly_score': incident.alert_data.anomaly_score if incident.alert_data else None,
                'attack_vector': incident.alert_data.attack_vector if incident.alert_data else None,
                'source_port': incident.alert_data.source_port if incident.alert_data else None,
                'dest_port': incident.alert_data.dest_port if incident.alert_data else None,
                'flow_stats': incident.alert_data.flow_stats if incident.alert_data else None
            },
            'model_results': {
                'detector_name': incident.model_results.detector_name if incident.model_results else None,
                'threat_class': incident.model_results.threat_class if incident.model_results else None,
                'confidence': incident.model_results.confidence if incident.model_results else None,
                'feature_contributions': incident.model_results.feature_contributions if incident.model_results else None
            },
            'system_state': incident.system_state if hasattr(incident, 'system_state') else {}
        }
        
        return self.template_manager.format_incident_prompt(incident_data, historical_context)
    
    def _build_analysis_prompt(self, incident: IncidentInput) -> str:
        """Legacy prompt builder - kept for backward compatibility."""
        return f"""
Analyze this NETRA security incident and provide mitigation recommendations:

INCIDENT: {incident.incident_id}
TIMESTAMP: {incident.timestamp}

ALERT DATA:
- Source IP: {incident.alert_data.source_ip if incident.alert_data else 'N/A'}
- Destination IP: {incident.alert_data.dest_ip if incident.alert_data else 'N/A'}
- Protocol: {incident.alert_data.protocol if incident.alert_data else 'N/A'}
- Anomaly Score: {incident.alert_data.anomaly_score if incident.alert_data else 'N/A'}
- Attack Vector: {incident.alert_data.attack_vector if incident.alert_data else 'N/A'}

MODEL RESULTS:
- Detector: {incident.model_results.detector_name if incident.model_results else 'N/A'}
- Threat Class: {incident.model_results.threat_class if incident.model_results else 'N/A'}
- Confidence: {incident.model_results.confidence if incident.model_results else 'N/A'}

Provide JSON response with:
1. recommended_actions: List of actions with justification
2. confidence: Overall confidence score (0-1)
3. priority: HIGH/MEDIUM/LOW
4. summary: Brief explanation of reasoning

Focus on minimal, effective mitigations. Consider historical similar incidents.
"""
    
    def _parse_q_response_enhanced(self, response: Dict[str, Any], incident_id: str) -> IncidentOutput:
        """Parse enhanced Amazon Q response with custom template output."""
        try:
            message = response.get('systemMessage', '')
            sources = response.get('sourceAttributions', [])
            
            # Extract JSON from response
            if '{' in message and '}' in message:
                start = message.find('{')
                end = message.rfind('}') + 1
                json_str = message[start:end]
                q_data = json.loads(json_str)
            else:
                return self._create_fallback_response(incident_id)
            
            # Parse recommended actions with enhanced details
            actions = []
            for action_data in q_data.get('recommended_actions', []):
                action = RecommendedAction(
                    action=action_data.get('action', 'block_ip'),
                    params=action_data.get('params', {}),
                    justification=action_data.get('justification', ''),
                    priority=action_data.get('priority', 'MEDIUM'),
                    expected_impact=action_data.get('expected_impact', '')
                )
                actions.append(action)
            
            # Create enhanced incident output
            output = IncidentOutput(
                incident_id=incident_id,
                recommended_actions=actions,
                execution_status="queued"
            )
            
            # Add enhanced metadata from Q response
            if hasattr(output, 'q_analysis'):
                output.q_analysis = {
                    'decision_id': q_data.get('decision_id'),
                    'confidence': q_data.get('confidence', 0.5),
                    'threat_assessment': q_data.get('threat_assessment', {}),
                    'reasoning_steps': q_data.get('reasoning_steps', []),
                    'historical_context': q_data.get('historical_context', {}),
                    'explainability_summary': q_data.get('explainability_summary', ''),
                    'sources': [source.get('title', '') for source in sources]
                }
            
            return output
            
        except Exception as e:
            logger.error(f"Failed to parse enhanced Q response: {e}")
            return self._create_fallback_response(incident_id)
    
    def _parse_q_response(self, response: Dict[str, Any], incident_id: str) -> IncidentOutput:
        """Legacy Q response parser - kept for backward compatibility."""
        try:
            message = response.get('systemMessage', '')
            
            # Extract JSON from response (simplified parsing)
            if '{' in message and '}' in message:
                start = message.find('{')
                end = message.rfind('}') + 1
                json_str = message[start:end]
                q_data = json.loads(json_str)
            else:
                return self._create_fallback_response(incident_id)
            
            actions = []
            for action_data in q_data.get('recommended_actions', []):
                action = RecommendedAction(
                    action=action_data.get('action', 'block_ip'),
                    params=action_data.get('params', {}),
                    justification=action_data.get('justification', '')
                )
                actions.append(action)
            
            return IncidentOutput(
                incident_id=incident_id,
                recommended_actions=actions,
                execution_status="queued"
            )
            
        except Exception as e:
            logger.error(f"Failed to parse Q response: {e}")
            return self._create_fallback_response(incident_id)
    
    def _get_historical_context(self, incident: IncidentInput, limit: int = 3) -> List[Dict]:
        """Retrieve historical incidents for RAG context."""
        try:
            if not incident.model_results:
                return []
            
            # Query OpenSearch for similar incidents
            query = {
                "query": {
                    "bool": {
                        "should": [
                            {
                                "match": {
                                    "threat_class": incident.model_results.threat_class
                                }
                            },
                            {
                                "match": {
                                    "attack_vector": incident.alert_data.attack_vector if incident.alert_data else ""
                                }
                            }
                        ],
                        "filter": [
                            {
                                "range": {
                                    "timestamp": {
                                        "gte": "now-30d"  # Last 30 days
                                    }
                                }
                            }
                        ]
                    }
                },
                "size": limit,
                "_source": ["incident_id", "threat_class", "attack_vector", "mitigation_actions", "effectiveness_score"]
            }
            
            # This would be implemented with actual OpenSearch client
            # For now, return mock historical context
            return [
                {
                    "incident_id": "inc-001",
                    "threat_class": incident.model_results.threat_class,
                    "attack_vector": incident.alert_data.attack_vector if incident.alert_data else "unknown",
                    "mitigation_actions": ["block_ip", "rate_limit"],
                    "effectiveness_score": 0.85
                }
            ]
            
        except Exception as e:
            logger.warning(f"Failed to retrieve historical context: {e}")
            return []
    
    def _create_fallback_response(self, incident_id: str) -> IncidentOutput:
        """Create fallback response when Q analysis fails."""
        return IncidentOutput(
            incident_id=incident_id,
            recommended_actions=[
                RecommendedAction(
                    action="block_ip",
                    params={"ip": "unknown"},
                    justification="Fallback action due to analysis failure"
                )
            ],
            execution_status="queued"
        )