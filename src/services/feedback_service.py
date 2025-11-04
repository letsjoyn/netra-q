"""
Feedback service for NETRA model improvement.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime

from src.clients.netra_api_client import NetraAPIClient, ModelUpdateRequest, MitigationHistoryEntry

logger = logging.getLogger(__name__)

class FeedbackService:
    """Service for providing feedback to NETRA models."""
    
    def __init__(self, netra_client: NetraAPIClient):
        self.netra_client = netra_client
        
    def analyze_mitigation_outcomes(self, incidents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze mitigation outcomes for patterns."""
        try:
            false_positives = 0
            total_incidents = len(incidents)
            avg_effectiveness = 0.0
            
            for incident in incidents:
                if incident.get('false_positive', False):
                    false_positives += 1
                avg_effectiveness += incident.get('effectiveness_score', 0.0)
            
            if total_incidents > 0:
                avg_effectiveness /= total_incidents
                fp_rate = false_positives / total_incidents
            else:
                fp_rate = 0.0
            
            return {
                'total_incidents': total_incidents,
                'false_positive_rate': fp_rate,
                'average_effectiveness': avg_effectiveness,
                'needs_adjustment': fp_rate > 0.1 or avg_effectiveness < 0.7
            }
            
        except Exception as e:
            logger.error(f"Outcome analysis failed: {e}")
            return {}
    
    def generate_parameter_updates(self, analysis: Dict[str, Any]) -> List[ModelUpdateRequest]:
        """Generate parameter update recommendations."""
        updates = []
        
        try:
            if analysis.get('false_positive_rate', 0) > 0.1:
                # Increase detection threshold to reduce false positives
                updates.append(ModelUpdateRequest(
                    detector_name="netra_ddos_v2",
                    parameter_updates={"anomaly_threshold": 0.85},
                    reason="Reduce false positive rate",
                    confidence_threshold=0.9
                ))
            
            if analysis.get('average_effectiveness', 1.0) < 0.7:
                # Adjust feature weights for better detection
                updates.append(ModelUpdateRequest(
                    detector_name="netra_ddos_v2", 
                    parameter_updates={"feature_weights": {"packet_rate": 0.9, "byte_rate": 0.8}},
                    reason="Improve detection effectiveness"
                ))
            
            return updates
            
        except Exception as e:
            logger.error(f"Parameter update generation failed: {e}")
            return []
    
    def send_model_updates(self, updates: List[ModelUpdateRequest]) -> bool:
        """Send model updates to NETRA."""
        try:
            success_count = 0
            
            for update in updates:
                if self.netra_client.update_model_parameters(update):
                    success_count += 1
                    
            logger.info(f"Sent {success_count}/{len(updates)} model updates successfully")
            return success_count == len(updates)
            
        except Exception as e:
            logger.error(f"Model update sending failed: {e}")
            return False
    
    def post_mitigation_history(self, incident_data: Dict[str, Any]) -> bool:
        """Post mitigation history to NETRA."""
        try:
            history_entry = MitigationHistoryEntry(
                incident_id=incident_data['incident_id'],
                mitigation_actions=incident_data.get('mitigation_actions', []),
                effectiveness_score=incident_data.get('effectiveness_score', 0.5),
                false_positive=incident_data.get('false_positive', False),
                execution_time_ms=incident_data.get('execution_time_ms', 0),
                post_mitigation_metrics=incident_data.get('post_mitigation_metrics', {})
            )
            
            return self.netra_client.post_mitigation_history(history_entry)
            
        except Exception as e:
            logger.error(f"Mitigation history posting failed: {e}")
            return False