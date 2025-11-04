"""
Data validation utilities for NETRA Q system.
"""

import re
import ipaddress
from typing import Dict, Any, List, Tuple
from datetime import datetime


class ValidationError(Exception):
    """Custom exception for validation errors."""
    pass


class DataValidator:
    """Validates incident data structures and API inputs."""

    @staticmethod
    def validate_ip_address(ip: str) -> bool:
        """Validate IP address format."""
        try:
            ipaddress.ip_address(ip)
            return True
        except ValueError:
            return False

    @staticmethod
    def validate_port(port: int) -> bool:
        """Validate port number range."""
        return 1 <= port <= 65535

    @staticmethod
    def validate_protocol(protocol: str) -> bool:
        """Validate network protocol."""
        valid_protocols = {'TCP', 'UDP', 'ICMP', 'HTTP', 'HTTPS', 'DNS', 'SSH', 'FTP'}
        return protocol.upper() in valid_protocols

    @staticmethod
    def validate_anomaly_score(score: float) -> bool:
        """Validate anomaly score range."""
        return 0.0 <= score <= 1.0

    @staticmethod
    def validate_confidence_score(confidence: float) -> bool:
        """Validate confidence score range."""
        return 0.0 <= confidence <= 1.0

    @staticmethod
    def validate_incident_id(incident_id: str) -> bool:
        """Validate incident ID format (INC-YYYY-MM-DD-xxxxxxxx)."""
        pattern = r'^INC-\d{4}-\d{2}-\d{2}-[a-f0-9]{8}$'
        return bool(re.match(pattern, incident_id))

    @staticmethod
    def validate_timestamp(timestamp: str) -> bool:
        """Validate ISO8601 timestamp format."""
        try:
            datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            return True
        except ValueError:
            return False

    @classmethod
    def validate_alert_data(cls, alert_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate complete alert data structure.
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # Required fields
        required_fields = ['source_ip', 'dest_ip', 'source_port', 'dest_port', 
                          'protocol', 'anomaly_score', 'attack_vector', 'flow_stats']
        
        for field in required_fields:
            if field not in alert_data:
                errors.append(f"Missing required field: {field}")

        if errors:
            return False, errors

        # Validate IP addresses
        if not cls.validate_ip_address(alert_data['source_ip']):
            errors.append(f"Invalid source IP: {alert_data['source_ip']}")
        
        if not cls.validate_ip_address(alert_data['dest_ip']):
            errors.append(f"Invalid destination IP: {alert_data['dest_ip']}")

        # Validate ports
        if not cls.validate_port(alert_data['source_port']):
            errors.append(f"Invalid source port: {alert_data['source_port']}")
        
        if not cls.validate_port(alert_data['dest_port']):
            errors.append(f"Invalid destination port: {alert_data['dest_port']}")

        # Validate protocol
        if not cls.validate_protocol(alert_data['protocol']):
            errors.append(f"Invalid protocol: {alert_data['protocol']}")

        # Validate anomaly score
        if not cls.validate_anomaly_score(alert_data['anomaly_score']):
            errors.append(f"Invalid anomaly score: {alert_data['anomaly_score']}")

        # Validate flow stats
        flow_stats = alert_data.get('flow_stats', {})
        required_flow_fields = ['packet_count', 'byte_count', 'duration_ms']
        
        for field in required_flow_fields:
            if field not in flow_stats:
                errors.append(f"Missing flow stats field: {field}")
            elif not isinstance(flow_stats[field], int) or flow_stats[field] < 0:
                errors.append(f"Invalid flow stats {field}: {flow_stats[field]}")

        return len(errors) == 0, errors

    @classmethod
    def validate_model_results(cls, model_results: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate model results structure.
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # Required fields
        required_fields = ['detector_name', 'threat_class', 'confidence', 'feature_contributions']
        
        for field in required_fields:
            if field not in model_results:
                errors.append(f"Missing required field: {field}")

        if errors:
            return False, errors

        # Validate confidence score
        if not cls.validate_confidence_score(model_results['confidence']):
            errors.append(f"Invalid confidence score: {model_results['confidence']}")

        # Validate feature contributions
        feature_contributions = model_results.get('feature_contributions', {})
        if not isinstance(feature_contributions, dict):
            errors.append("Feature contributions must be a dictionary")
        else:
            for feature, contribution in feature_contributions.items():
                if not isinstance(contribution, (int, float)):
                    errors.append(f"Invalid feature contribution for {feature}: {contribution}")

        return len(errors) == 0, errors

    @classmethod
    def validate_incident_input(cls, incident_data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate complete incident input structure.
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # Validate incident ID if present
        if 'incident_id' in incident_data and incident_data['incident_id']:
            if not cls.validate_incident_id(incident_data['incident_id']):
                errors.append(f"Invalid incident ID format: {incident_data['incident_id']}")

        # Validate timestamp if present
        if 'timestamp' in incident_data and incident_data['timestamp']:
            if not cls.validate_timestamp(incident_data['timestamp']):
                errors.append(f"Invalid timestamp format: {incident_data['timestamp']}")

        # Validate alert data
        if 'alert_data' in incident_data and incident_data['alert_data']:
            alert_valid, alert_errors = cls.validate_alert_data(incident_data['alert_data'])
            if not alert_valid:
                errors.extend([f"Alert data: {error}" for error in alert_errors])

        # Validate model results
        if 'model_results' in incident_data and incident_data['model_results']:
            model_valid, model_errors = cls.validate_model_results(incident_data['model_results'])
            if not model_valid:
                errors.extend([f"Model results: {error}" for error in model_errors])

        return len(errors) == 0, errors

    @staticmethod
    def validate_action_permission(action: str, permission: str) -> bool:
        """Validate action permission values."""
        valid_actions = {
            'block_ip', 'rate_limit', 'update_waf_rule', 'scale_service',
            'terminate_instance', 'quarantine_host', 'reconfigure_lb', 'deploy_patch'
        }
        valid_permissions = {'auto', 'manual'}
        
        return action in valid_actions and permission in valid_permissions

    @classmethod
    def validate_permission_matrix(cls, matrix: Dict[str, str]) -> Tuple[bool, List[str]]:
        """
        Validate action permission matrix.
        
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        if not isinstance(matrix, dict):
            return False, ["Permission matrix must be a dictionary"]

        for action, permission in matrix.items():
            if not cls.validate_action_permission(action, permission):
                errors.append(f"Invalid action/permission pair: {action}={permission}")

        return len(errors) == 0, errors