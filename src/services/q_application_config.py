"""
Amazon Q application configuration and setup for NETRA incident analysis.
"""

import json
import logging
import boto3
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class QApplicationConfig:
    """Configuration manager for Amazon Q application."""
    
    def __init__(self, region: str = 'us-east-1'):
        self.region = region
        self.q_client = boto3.client('qbusiness', region_name=region)
        self.opensearch_client = boto3.client('opensearchserverless', region_name=region)
        
    def create_application(self, application_name: str, description: str = None) -> str:
        """Create Amazon Q application for NETRA incident analysis."""
        try:
            response = self.q_client.create_application(
                displayName=application_name,
                description=description or "NETRA Q incident orchestration agent for automated threat analysis and response",
                roleArn=self._get_application_role_arn(),
                identityCenterInstanceArn=self._get_identity_center_arn(),
                encryptionConfiguration={
                    'kmsKeyId': 'alias/aws/qbusiness'
                }
            )
            
            application_id = response['applicationId']
            logger.info(f"Created Q application: {application_id}")
            
            # Configure the application with custom settings
            self._configure_application_settings(application_id)
            
            return application_id
            
        except Exception as e:
            logger.error(f"Failed to create Q application: {e}")
            raise
    
    def create_knowledge_base(self, application_id: str, opensearch_index: str) -> str:
        """Create knowledge base with OpenSearch integration."""
        try:
            response = self.q_client.create_retriever(
                applicationId=application_id,
                type='NATIVE_INDEX',
                displayName='NETRA Historical Incidents',
                configuration={
                    'nativeIndexConfiguration': {
                        'indexId': opensearch_index,
                        'boostingOverride': {
                            'stringAttributeBoostingOverride': {
                                'incident_type': 'HIGH',
                                'attack_vector': 'HIGH',
                                'mitigation_effectiveness': 'MEDIUM'
                            }
                        }
                    }
                }
            )
            
            retriever_id = response['retrieverId']
            logger.info(f"Created knowledge base retriever: {retriever_id}")
            
            return retriever_id
            
        except Exception as e:
            logger.error(f"Failed to create knowledge base: {e}")
            raise
    
    def configure_prompt_templates(self, application_id: str) -> Dict[str, str]:
        """Configure custom prompt templates for incident analysis."""
        templates = {
            'incident_analysis': self._get_incident_analysis_template(),
            'action_recommendation': self._get_action_recommendation_template(),
            'explainability_summary': self._get_explainability_template()
        }
        
        # Store templates in application configuration
        for template_name, template_content in templates.items():
            self._store_prompt_template(application_id, template_name, template_content)
        
        return templates
    
    def _get_incident_analysis_template(self) -> str:
        """Get the main incident analysis prompt template."""
        return """
Context: You are the NETRA Q incident orchestration agent. Analyze NETRA model outputs, cross-check historical incidents, propose minimal mitigations, check Action Permission Matrix, and emit explainability logs.

Your role is to:
1. Analyze the current incident against NETRA model outputs
2. Query historical similar incidents for context
3. Recommend proportional mitigation actions
4. Provide clear reasoning and confidence scores
5. Generate explainable decision logs

Input Data:
- Incident ID: {incident_id}
- Timestamp: {timestamp}
- Alert Data: {alert_data}
- Model Results: {model_results}
- System State: {system_state}
- Historical Context: {historical_incidents}

Analysis Framework:
1. THREAT ASSESSMENT:
   - Evaluate anomaly score and confidence level
   - Identify attack vector and threat classification
   - Assess potential impact and urgency

2. HISTORICAL CONTEXT:
   - Compare with similar past incidents
   - Identify patterns and effectiveness of previous responses
   - Consider false positive likelihood

3. MITIGATION STRATEGY:
   - Recommend minimal effective actions
   - Prioritize by impact and execution complexity
   - Consider system state and current load

4. CONFIDENCE EVALUATION:
   - Assess certainty of threat classification
   - Evaluate quality of available evidence
   - Factor in model confidence and historical precedent

Output Format (JSON):
{{
  "decision_id": "uuid",
  "analysis_timestamp": "ISO8601",
  "threat_assessment": {{
    "severity": "HIGH|MEDIUM|LOW",
    "confidence": 0.0-1.0,
    "attack_vector": "string",
    "potential_impact": "string"
  }},
  "historical_context": {{
    "similar_incidents": ["incident_id1", "incident_id2"],
    "pattern_analysis": "string",
    "false_positive_likelihood": 0.0-1.0
  }},
  "recommended_actions": [
    {{
      "action": "block_ip|rate_limit|update_waf|scale_service",
      "params": {{}},
      "justification": "string",
      "priority": "HIGH|MEDIUM|LOW",
      "expected_impact": "string"
    }}
  ],
  "confidence": 0.0-1.0,
  "reasoning_steps": [
    {{
      "step": "string",
      "evidence": "string",
      "conclusion": "string"
    }}
  ],
  "references": ["source1", "source2"],
  "explainability_summary": "string"
}}

Focus on minimal, effective mitigations. Avoid over-reaction to low-confidence alerts.
"""

    def _get_action_recommendation_template(self) -> str:
        """Get the action recommendation prompt template."""
        return """
Based on the incident analysis, recommend specific mitigation actions:

Incident Context: {incident_context}
Threat Assessment: {threat_assessment}
Available Actions: {available_actions}
System Constraints: {system_constraints}

Action Selection Criteria:
1. Effectiveness against identified threat vector
2. Minimal disruption to legitimate traffic
3. Speed of implementation
4. Reversibility if needed

For each recommended action, provide:
- Specific parameters (IPs, rules, thresholds)
- Expected effectiveness (0-1 scale)
- Potential side effects
- Implementation priority

Output JSON format with action details and justification.
"""

    def _get_explainability_template(self) -> str:
        """Get the explainability summary prompt template."""
        return """
Generate a human-readable explanation of the incident analysis and response decision:

Analysis Data: {analysis_data}
Decision Context: {decision_context}
Actions Taken: {actions_taken}

Create a clear, concise summary that explains:
1. What was detected and why it was flagged
2. How the decision was made (evidence, reasoning)
3. What actions were recommended and why
4. Expected outcomes and monitoring points

Target audience: Security analysts and compliance auditors
Tone: Professional, technical but accessible
Length: 200-400 words
"""

    def _configure_application_settings(self, application_id: str):
        """Configure application-specific settings."""
        try:
            # Update application with custom configuration
            self.q_client.update_application(
                applicationId=application_id,
                description="NETRA Q incident orchestration agent with custom prompt templates",
                attachmentsConfiguration={
                    'attachmentsControlMode': 'ENABLED'
                }
            )
            
            logger.info(f"Configured application settings for {application_id}")
            
        except Exception as e:
            logger.warning(f"Failed to configure application settings: {e}")
    
    def _store_prompt_template(self, application_id: str, template_name: str, template_content: str):
        """Store prompt template in application configuration."""
        # In a real implementation, this would store templates in a configuration store
        # For now, we'll log the template registration
        logger.info(f"Registered prompt template '{template_name}' for application {application_id}")
    
    def _get_application_role_arn(self) -> str:
        """Get the IAM role ARN for the Q application."""
        # This would typically be retrieved from environment or configuration
        account_id = boto3.client('sts').get_caller_identity()['Account']
        return f"arn:aws:iam::{account_id}:role/amazon-q-application-role"
    
    def _get_identity_center_arn(self) -> str:
        """Get the Identity Center instance ARN."""
        # This would be configured based on your AWS SSO setup
        # For demo purposes, returning a placeholder
        return f"arn:aws:sso:::instance/ssoins-example"

class QPromptTemplateManager:
    """Manager for Q prompt templates and RAG integration."""
    
    def __init__(self, application_id: str, region: str = 'us-east-1'):
        self.application_id = application_id
        self.region = region
        self.q_client = boto3.client('qbusiness', region_name=region)
        
    def get_template(self, template_name: str) -> str:
        """Retrieve a specific prompt template."""
        templates = {
            'incident_analysis': QApplicationConfig()._get_incident_analysis_template(),
            'action_recommendation': QApplicationConfig()._get_action_recommendation_template(),
            'explainability_summary': QApplicationConfig()._get_explainability_template()
        }
        
        return templates.get(template_name, '')
    
    def format_incident_prompt(self, incident_data: Dict[str, Any], historical_context: List[Dict] = None) -> str:
        """Format the incident analysis prompt with actual data."""
        template = self.get_template('incident_analysis')
        
        # Format template with incident data
        formatted_prompt = template.format(
            incident_id=incident_data.get('incident_id', ''),
            timestamp=incident_data.get('timestamp', datetime.utcnow().isoformat()),
            alert_data=json.dumps(incident_data.get('alert_data', {}), indent=2),
            model_results=json.dumps(incident_data.get('model_results', {}), indent=2),
            system_state=json.dumps(incident_data.get('system_state', {}), indent=2),
            historical_incidents=json.dumps(historical_context or [], indent=2)
        )
        
        return formatted_prompt
    
    def setup_rag_integration(self, opensearch_endpoint: str, index_name: str = 'netra-incidents'):
        """Set up RAG integration with OpenSearch for historical incident context."""
        try:
            # Configure retriever for historical incidents
            response = self.q_client.create_retriever(
                applicationId=self.application_id,
                type='NATIVE_INDEX',
                displayName='NETRA Historical Incidents RAG',
                configuration={
                    'nativeIndexConfiguration': {
                        'indexId': index_name,
                        'boostingOverride': {
                            'stringAttributeBoostingOverride': {
                                'attack_vector': 'HIGH',
                                'threat_class': 'HIGH',
                                'mitigation_effectiveness': 'MEDIUM',
                                'incident_summary': 'MEDIUM'
                            },
                            'numberAttributeBoostingOverride': {
                                'anomaly_score': 'HIGH',
                                'confidence': 'HIGH'
                            },
                            'dateAttributeBoostingOverride': {
                                'timestamp': 'LOW'  # Prefer recent incidents slightly
                            }
                        }
                    }
                }
            )
            
            retriever_id = response['retrieverId']
            logger.info(f"Set up RAG integration with retriever: {retriever_id}")
            
            return retriever_id
            
        except Exception as e:
            logger.error(f"Failed to set up RAG integration: {e}")
            raise