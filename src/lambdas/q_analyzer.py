"""
Amazon Q analyzer Lambda function.
"""

import json
import logging
import os
from typing import Dict, Any

from src.services.amazon_q_service import AmazonQService
from src.models import IncidentInput
from src.utils import SerializationUtils

logger = logging.getLogger()
logger.setLevel(logging.INFO)

Q_APPLICATION_ID = os.environ.get('Q_APPLICATION_ID')

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Lambda handler for Q analysis."""
    try:
        incident_input = IncidentInput.from_dict(event)
        
        q_service = AmazonQService(Q_APPLICATION_ID)
        result = q_service.analyze_incident(incident_input)
        
        if result:
            return result.to_dict()
        else:
            return {"error": "Analysis failed"}
            
    except Exception as e:
        logger.error(f"Q analysis error: {e}")
        return {"error": str(e)}