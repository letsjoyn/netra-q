"""
NETRA API client for model parameter updates and incident data retrieval.

This client handles communication with NETRA's API endpoints for:
- Retrieving incident details and context
- Updating model parameters based on feedback
- Posting mitigation history and outcomes
"""

import json
import logging
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
from dataclasses import dataclass
import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry

from src.utils.serialization import SerializationUtils

logger = logging.getLogger(__name__)


@dataclass
class CircuitBreakerState:
    """Circuit breaker state for API resilience."""
    failure_count: int = 0
    last_failure_time: Optional[datetime] = None
    state: str = "CLOSED"  # CLOSED, OPEN, HALF_OPEN
    failure_threshold: int = 5
    timeout_duration: int = 60  # seconds


@dataclass
class ModelUpdateRequest:
    """Model parameter update request structure."""
    detector_name: str
    parameter_updates: Dict[str, Any]
    reason: str
    confidence_threshold: Optional[float] = None
    feature_weights: Optional[Dict[str, float]] = None
    detection_thresholds: Optional[Dict[str, float]] = None


@dataclass
class MitigationHistoryEntry:
    """Mitigation history entry for NETRA feedback."""
    incident_id: str
    mitigation_actions: List[Dict[str, Any]]
    effectiveness_score: float
    false_positive: bool
    execution_time_ms: int
    post_mitigation_metrics: Dict[str, Any]


class NetraAPIClient:
    """
    Client for interacting with NETRA API endpoints.
    
    Provides methods for:
    - Incident data retrieval
    - Model parameter updates
    - Mitigation history reporting
    - Circuit breaker pattern for resilience
    """
    
    def __init__(self, base_url: str, api_key: str, timeout: int = 30):
        """
        Initialize NETRA API client.
        
        Args:
            base_url: NETRA API base URL
            api_key: API authentication key
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.timeout = timeout
        
        # Circuit breaker for resilience
        self.circuit_breaker = CircuitBreakerState()
        
        # Configure HTTP session with retries
        self.session = requests.Session()
        retry_strategy = Retry(
            total=3,
            status_forcelist=[429, 500, 502, 503, 504],
            method_whitelist=["HEAD", "GET", "OPTIONS", "POST"],
            backoff_factor=1
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # Set default headers
        self.session.headers.update({
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json',
            'User-Agent': 'NETRA-Q-Client/1.0'
        })
        
        logger.info(f"Initialized NETRA API client for {self.base_url}")

    def get_incident_details(self, incident_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve detailed incident information from NETRA.
        
        Args:
            incident_id: Incident identifier
            
        Returns:
            Incident details or None if failed
        """
        if not self._can_make_request():
            logger.warning("Circuit breaker is OPEN, skipping API request")
            return None
            
        try:
            url = f"{self.base_url}/api/v1/incidents/{incident_id}"
            logger.info(f"Fetching incident details: {incident_id}")
            
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            incident_data = response.json()
            self._record_success()
            
            logger.info(f"Successfully retrieved incident details for {incident_id}")
            return incident_data
            
        except requests.exceptions.RequestException as e:
            self._record_failure()
            logger.error(f"Failed to get incident details for {incident_id}: {e}")
            return None
        except json.JSONDecodeError as e:
            self._record_failure()
            logger.error(f"Invalid JSON response for incident {incident_id}: {e}")
            return None

    def update_model_parameters(self, update_request: ModelUpdateRequest) -> bool:
        """
        Update NETRA model parameters based on feedback.
        
        Args:
            update_request: Model update request
            
        Returns:
            True if successful, False otherwise
        """
        if not self._can_make_request():
            logger.warning("Circuit breaker is OPEN, skipping parameter update")
            return False
            
        try:
            url = f"{self.base_url}/api/v1/models/update_params"
            
            payload = {
                'detector_name': update_request.detector_name,
                'parameter_updates': update_request.parameter_updates,
                'reason': update_request.reason,
                'timestamp': datetime.utcnow().isoformat(),
                'source': 'netra_q_feedback'
            }
            
            # Add optional parameters
            if update_request.confidence_threshold is not None:
                payload['confidence_threshold'] = update_request.confidence_threshold
            if update_request.feature_weights:
                payload['feature_weights'] = update_request.feature_weights
            if update_request.detection_thresholds:
                payload['detection_thresholds'] = update_request.detection_thresholds
                
            logger.info(f"Updating model parameters for {update_request.detector_name}")
            
            response = self.session.post(
                url, 
                json=payload, 
                timeout=self.timeout
            )
            response.raise_for_status()
            
            self._record_success()
            logger.info(f"Successfully updated model parameters for {update_request.detector_name}")
            return True
            
        except requests.exceptions.RequestException as e:
            self._record_failure()
            logger.error(f"Failed to update model parameters: {e}")
            return False

    def post_mitigation_history(self, history_entry: MitigationHistoryEntry) -> bool:
        """
        Post mitigation history and outcomes to NETRA.
        
        Args:
            history_entry: Mitigation history entry
            
        Returns:
            True if successful, False otherwise
        """
        if not self._can_make_request():
            logger.warning("Circuit breaker is OPEN, skipping mitigation history post")
            return False
            
        try:
            url = f"{self.base_url}/api/v1/mitigation_history"
            
            payload = {
                'incident_id': history_entry.incident_id,
                'mitigation_actions': history_entry.mitigation_actions,
                'effectiveness_score': history_entry.effectiveness_score,
                'false_positive': history_entry.false_positive,
                'execution_time_ms': history_entry.execution_time_ms,
                'post_mitigation_metrics': history_entry.post_mitigation_metrics,
                'timestamp': datetime.utcnow().isoformat(),
                'source': 'netra_q_system'
            }
            
            logger.info(f"Posting mitigation history for incident {history_entry.incident_id}")
            
            response = self.session.post(
                url,
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()
            
            self._record_success()
            logger.info(f"Successfully posted mitigation history for {history_entry.incident_id}")
            return True
            
        except requests.exceptions.RequestException as e:
            self._record_failure()
            logger.error(f"Failed to post mitigation history: {e}")
            return False

    def get_model_status(self, detector_name: str) -> Optional[Dict[str, Any]]:
        """
        Get current model status and parameters.
        
        Args:
            detector_name: Name of the detector model
            
        Returns:
            Model status information or None if failed
        """
        if not self._can_make_request():
            logger.warning("Circuit breaker is OPEN, skipping model status request")
            return None
            
        try:
            url = f"{self.base_url}/api/v1/models/{detector_name}/status"
            
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            
            model_status = response.json()
            self._record_success()
            
            logger.info(f"Retrieved model status for {detector_name}")
            return model_status
            
        except requests.exceptions.RequestException as e:
            self._record_failure()
            logger.error(f"Failed to get model status for {detector_name}: {e}")
            return None

    def health_check(self) -> bool:
        """
        Perform health check on NETRA API.
        
        Returns:
            True if API is healthy, False otherwise
        """
        try:
            url = f"{self.base_url}/api/v1/health"
            
            response = self.session.get(url, timeout=10)  # Shorter timeout for health check
            response.raise_for_status()
            
            health_data = response.json()
            is_healthy = health_data.get('status') == 'healthy'
            
            if is_healthy:
                self._record_success()
                logger.info("NETRA API health check passed")
            else:
                self._record_failure()
                logger.warning(f"NETRA API health check failed: {health_data}")
                
            return is_healthy
            
        except Exception as e:
            self._record_failure()
            logger.error(f"NETRA API health check failed: {e}")
            return False

    def _can_make_request(self) -> bool:
        """
        Check if circuit breaker allows making requests.
        
        Returns:
            True if requests are allowed, False otherwise
        """
        now = datetime.utcnow()
        
        if self.circuit_breaker.state == "CLOSED":
            return True
        elif self.circuit_breaker.state == "OPEN":
            # Check if timeout period has passed
            if (self.circuit_breaker.last_failure_time and 
                now - self.circuit_breaker.last_failure_time > 
                timedelta(seconds=self.circuit_breaker.timeout_duration)):
                self.circuit_breaker.state = "HALF_OPEN"
                logger.info("Circuit breaker moved to HALF_OPEN state")
                return True
            return False
        elif self.circuit_breaker.state == "HALF_OPEN":
            return True
        
        return False

    def _record_success(self) -> None:
        """Record successful API call."""
        if self.circuit_breaker.state == "HALF_OPEN":
            # Reset circuit breaker on successful call
            self.circuit_breaker.state = "CLOSED"
            self.circuit_breaker.failure_count = 0
            self.circuit_breaker.last_failure_time = None
            logger.info("Circuit breaker reset to CLOSED state")

    def _record_failure(self) -> None:
        """Record failed API call and update circuit breaker."""
        self.circuit_breaker.failure_count += 1
        self.circuit_breaker.last_failure_time = datetime.utcnow()
        
        if (self.circuit_breaker.failure_count >= self.circuit_breaker.failure_threshold and
            self.circuit_breaker.state != "OPEN"):
            self.circuit_breaker.state = "OPEN"
            logger.warning(f"Circuit breaker opened after {self.circuit_breaker.failure_count} failures")

    def get_circuit_breaker_status(self) -> Dict[str, Any]:
        """
        Get current circuit breaker status.
        
        Returns:
            Circuit breaker status information
        """
        return {
            'state': self.circuit_breaker.state,
            'failure_count': self.circuit_breaker.failure_count,
            'last_failure_time': self.circuit_breaker.last_failure_time.isoformat() if self.circuit_breaker.last_failure_time else None,
            'failure_threshold': self.circuit_breaker.failure_threshold,
            'timeout_duration': self.circuit_breaker.timeout_duration
        }

    def reset_circuit_breaker(self) -> None:
        """Manually reset circuit breaker to CLOSED state."""
        self.circuit_breaker.state = "CLOSED"
        self.circuit_breaker.failure_count = 0
        self.circuit_breaker.last_failure_time = None
        logger.info("Circuit breaker manually reset to CLOSED state")


# Factory function for creating NETRA API client
def create_netra_client(base_url: str, api_key: str, **kwargs) -> NetraAPIClient:
    """
    Factory function to create NETRA API client.
    
    Args:
        base_url: NETRA API base URL
        api_key: API authentication key
        **kwargs: Additional client configuration
        
    Returns:
        Configured NETRA API client
    """
    return NetraAPIClient(base_url, api_key, **kwargs)


# For testing and development
if __name__ == "__main__":
    import os
    
    # Test configuration
    base_url = os.environ.get('NETRA_API_ENDPOINT', 'https://api.netra.example.com')
    api_key = os.environ.get('NETRA_API_KEY', 'test-key')
    
    # Create client
    client = create_netra_client(base_url, api_key)
    
    # Test health check
    is_healthy = client.health_check()
    print(f"NETRA API Health: {'OK' if is_healthy else 'FAILED'}")
    
    # Test circuit breaker status
    cb_status = client.get_circuit_breaker_status()
    print(f"Circuit Breaker Status: {cb_status}")
    
    # Test model parameter update
    update_request = ModelUpdateRequest(
        detector_name="test_detector",
        parameter_updates={"threshold": 0.8},
        reason="Test update from NETRA Q client"
    )
    
    success = client.update_model_parameters(update_request)
    print(f"Model Update: {'SUCCESS' if success else 'FAILED'}")