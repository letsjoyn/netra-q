"""
Kinesis event data models for NETRA alert streaming.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any


@dataclass
class AlertSummary:
    """Summary of NETRA alert for Kinesis streaming."""
    anomaly_score: float
    top_ips: List[str]
    flows: int
    attack_vectors: List[str] = field(default_factory=list)
    affected_services: List[str] = field(default_factory=list)


@dataclass
class KinesisNetraEvent:
    """NETRA alert event structure for Kinesis Data Stream."""
    event_type: str = "netra.alert.summary"
    incident_id: str = ""
    summary_ts: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    summary: AlertSummary = None
    model_results: Dict[str, Any] = field(default_factory=dict)
    s3_context_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "event_type": self.event_type,
            "incident_id": self.incident_id,
            "summary_ts": self.summary_ts,
            "summary": {
                "anomaly_score": self.summary.anomaly_score,
                "top_ips": self.summary.top_ips,
                "flows": self.summary.flows,
                "attack_vectors": self.summary.attack_vectors,
                "affected_services": self.summary.affected_services
            } if self.summary else None,
            "model_results": self.model_results,
            "s3_context_path": self.s3_context_path
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'KinesisNetraEvent':
        """Create instance from dictionary."""
        summary = None
        if data.get("summary"):
            summary = AlertSummary(
                anomaly_score=data["summary"]["anomaly_score"],
                top_ips=data["summary"]["top_ips"],
                flows=data["summary"]["flows"],
                attack_vectors=data["summary"].get("attack_vectors", []),
                affected_services=data["summary"].get("affected_services", [])
            )

        return cls(
            event_type=data.get("event_type", "netra.alert.summary"),
            incident_id=data.get("incident_id", ""),
            summary_ts=data.get("summary_ts", ""),
            summary=summary,
            model_results=data.get("model_results", {}),
            s3_context_path=data.get("s3_context_path", "")
        )


@dataclass
class StepFunctionOutput:
    """Step Function execution result for SNS publishing."""
    incident_id: str
    execution_arn: str
    execution_status: str  # SUCCEEDED|FAILED|TIMED_OUT|ABORTED
    start_time: str
    end_time: str = ""
    actions_executed: List[str] = field(default_factory=list)
    actions_failed: List[str] = field(default_factory=list)
    explainability_log_path: str = ""
    error_details: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "incident_id": self.incident_id,
            "execution_arn": self.execution_arn,
            "execution_status": self.execution_status,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "actions_executed": self.actions_executed,
            "actions_failed": self.actions_failed,
            "explainability_log_path": self.explainability_log_path,
            "error_details": self.error_details
        }