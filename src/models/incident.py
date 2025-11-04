"""
Core data models for the NETRA Q Incident Analysis and Response system.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from uuid import uuid4
import json


@dataclass
class FlowStats:
    """Network flow statistics from NETRA detection."""
    packet_count: int
    byte_count: int
    duration_ms: int


@dataclass
class AlertData:
    """Alert data structure from NETRA threat detection."""
    source_ip: str
    dest_ip: str
    source_port: int
    dest_port: int
    protocol: str
    anomaly_score: float
    attack_vector: str
    flow_stats: FlowStats


@dataclass
class ModelResults:
    """NETRA ML model detection results."""
    detector_name: str
    threat_class: str
    confidence: float
    feature_contributions: Dict[str, float]


@dataclass
class ServiceState:
    """Individual service state information."""
    name: str
    status: str
    instances: int


@dataclass
class SystemState:
    """Overall system state snapshot."""
    services: List[ServiceState]


@dataclass
class Requestor:
    """Information about the request originator."""
    user_id: str
    role: str


@dataclass
class IncidentInput:
    """Complete incident input data structure."""
    intent: str = "IncidentAnalysisAndResponse"
    incident_id: str = field(default_factory=lambda: f"INC-{datetime.now().strftime('%Y-%m-%d')}-{str(uuid4())[:8]}")
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    alert_data: AlertData = None
    model_results: ModelResults = None
    context_logs_path: str = ""
    system_state: SystemState = None
    requestor: Requestor = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "intent": self.intent,
            "incident_id": self.incident_id,
            "timestamp": self.timestamp,
            "alert_data": {
                "source_ip": self.alert_data.source_ip,
                "dest_ip": self.alert_data.dest_ip,
                "source_port": self.alert_data.source_port,
                "dest_port": self.alert_data.dest_port,
                "protocol": self.alert_data.protocol,
                "anomaly_score": self.alert_data.anomaly_score,
                "attack_vector": self.alert_data.attack_vector,
                "flow_stats": {
                    "packet_count": self.alert_data.flow_stats.packet_count,
                    "byte_count": self.alert_data.flow_stats.byte_count,
                    "duration_ms": self.alert_data.flow_stats.duration_ms
                }
            } if self.alert_data else None,
            "model_results": {
                "detector_name": self.model_results.detector_name,
                "threat_class": self.model_results.threat_class,
                "confidence": self.model_results.confidence,
                "feature_contributions": self.model_results.feature_contributions
            } if self.model_results else None,
            "context_logs_path": self.context_logs_path,
            "system_state": {
                "services": [
                    {
                        "name": service.name,
                        "status": service.status,
                        "instances": service.instances
                    } for service in self.system_state.services
                ]
            } if self.system_state else None,
            "requestor": {
                "user_id": self.requestor.user_id,
                "role": self.requestor.role
            } if self.requestor else None
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'IncidentInput':
        """Create instance from dictionary."""
        alert_data = None
        if data.get("alert_data"):
            flow_stats = FlowStats(**data["alert_data"]["flow_stats"])
            alert_data = AlertData(
                source_ip=data["alert_data"]["source_ip"],
                dest_ip=data["alert_data"]["dest_ip"],
                source_port=data["alert_data"]["source_port"],
                dest_port=data["alert_data"]["dest_port"],
                protocol=data["alert_data"]["protocol"],
                anomaly_score=data["alert_data"]["anomaly_score"],
                attack_vector=data["alert_data"]["attack_vector"],
                flow_stats=flow_stats
            )

        model_results = None
        if data.get("model_results"):
            model_results = ModelResults(**data["model_results"])

        system_state = None
        if data.get("system_state"):
            services = [ServiceState(**service) for service in data["system_state"]["services"]]
            system_state = SystemState(services=services)

        requestor = None
        if data.get("requestor"):
            requestor = Requestor(**data["requestor"])

        return cls(
            intent=data.get("intent", "IncidentAnalysisAndResponse"),
            incident_id=data.get("incident_id", ""),
            timestamp=data.get("timestamp", ""),
            alert_data=alert_data,
            model_results=model_results,
            context_logs_path=data.get("context_logs_path", ""),
            system_state=system_state,
            requestor=requestor
        )


@dataclass
class RecommendedAction:
    """Recommended mitigation action from Amazon Q."""
    action: str
    params: Dict[str, Any]
    auto: bool = False
    justification: str = ""
    priority: str = "MEDIUM"  # HIGH|MEDIUM|LOW
    expected_impact: str = ""


@dataclass
class IncidentOutput:
    """Amazon Q incident analysis output."""
    incident_id: str
    q_decision_id: str = field(default_factory=lambda: str(uuid4()))
    recommended_actions: List[RecommendedAction] = field(default_factory=list)
    explainability_log_path: str = ""
    execution_status: str = "queued"  # queued|executed|requires_approval|failed
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "incident_id": self.incident_id,
            "q_decision_id": self.q_decision_id,
            "recommended_actions": [
                {
                    "action": action.action,
                    "params": action.params,
                    "auto": action.auto,
                    "justification": action.justification,
                    "priority": action.priority,
                    "expected_impact": action.expected_impact
                } for action in self.recommended_actions
            ],
            "explainability_log_path": self.explainability_log_path,
            "execution_status": self.execution_status,
            "timestamp": self.timestamp
        }