"""
Explainability log data models for audit and compliance.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
from uuid import uuid4


@dataclass
class ReasoningStep:
    """Individual step in Amazon Q reasoning process."""
    step: str
    notes: str
    evidence_path: str = ""
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PolicyCheck:
    """Policy matrix validation result."""
    action: str
    permission: str  # auto|manual
    checked_by: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class ExecutionResult:
    """Action execution outcome."""
    status: str  # executed|failed|skipped
    actor: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    outcome: str = ""
    error_details: Optional[str] = None


@dataclass
class PostMitigationMetrics:
    """System metrics after mitigation actions."""
    latency_ms: Optional[float] = None
    requests_per_min: Optional[int] = None
    error_rate: Optional[float] = None
    cpu_utilization: Optional[float] = None
    memory_utilization: Optional[float] = None
    network_throughput: Optional[float] = None


@dataclass
class ExplainabilityLog:
    """Complete explainability log for incident analysis and response."""
    incident_id: str
    decision_id: str = field(default_factory=lambda: str(uuid4()))
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    input_snapshot: Dict[str, Any] = field(default_factory=dict)
    q_reasoning_steps: List[ReasoningStep] = field(default_factory=list)
    recommended_actions: List[Dict[str, Any]] = field(default_factory=list)
    policy_check: Optional[PolicyCheck] = None
    execution_result: Optional[ExecutionResult] = None
    post_mitigation_metrics: Optional[PostMitigationMetrics] = None
    references: List[str] = field(default_factory=list)
    q_generated_summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "incident_id": self.incident_id,
            "decision_id": self.decision_id,
            "timestamp": self.timestamp,
            "input_snapshot": self.input_snapshot,
            "q_reasoning_steps": [
                {
                    "step": step.step,
                    "notes": step.notes,
                    "evidence_path": step.evidence_path,
                    "metrics": step.metrics
                } for step in self.q_reasoning_steps
            ],
            "recommended_actions": self.recommended_actions,
            "policy_check": {
                "action": self.policy_check.action,
                "permission": self.policy_check.permission,
                "checked_by": self.policy_check.checked_by,
                "timestamp": self.policy_check.timestamp
            } if self.policy_check else None,
            "execution_result": {
                "status": self.execution_result.status,
                "actor": self.execution_result.actor,
                "timestamp": self.execution_result.timestamp,
                "outcome": self.execution_result.outcome,
                "error_details": self.execution_result.error_details
            } if self.execution_result else None,
            "post_mitigation_metrics": {
                "latency_ms": self.post_mitigation_metrics.latency_ms,
                "requests_per_min": self.post_mitigation_metrics.requests_per_min,
                "error_rate": self.post_mitigation_metrics.error_rate,
                "cpu_utilization": self.post_mitigation_metrics.cpu_utilization,
                "memory_utilization": self.post_mitigation_metrics.memory_utilization,
                "network_throughput": self.post_mitigation_metrics.network_throughput
            } if self.post_mitigation_metrics else None,
            "references": self.references,
            "q_generated_summary": self.q_generated_summary
        }

    def to_markdown(self) -> str:
        """Generate human-readable markdown summary."""
        md = f"""# Incident Analysis Report

## Incident Details
- **Incident ID**: {self.incident_id}
- **Decision ID**: {self.decision_id}
- **Timestamp**: {self.timestamp}

## Amazon Q Analysis Summary
{self.q_generated_summary}

## Reasoning Steps
"""
        for i, step in enumerate(self.q_reasoning_steps, 1):
            md += f"""
### Step {i}: {step.step}
{step.notes}

**Evidence**: {step.evidence_path}
**Metrics**: {step.metrics}
"""

        md += f"""
## Recommended Actions
"""
        for i, action in enumerate(self.recommended_actions, 1):
            md += f"""
### Action {i}: {action.get('action', 'Unknown')}
- **Parameters**: {action.get('params', {})}
- **Justification**: {action.get('justification', 'Not provided')}
- **Auto-approved**: {action.get('auto', False)}
"""

        if self.policy_check:
            md += f"""
## Policy Check
- **Action**: {self.policy_check.action}
- **Permission**: {self.policy_check.permission}
- **Checked by**: {self.policy_check.checked_by}
- **Timestamp**: {self.policy_check.timestamp}
"""

        if self.execution_result:
            md += f"""
## Execution Result
- **Status**: {self.execution_result.status}
- **Actor**: {self.execution_result.actor}
- **Outcome**: {self.execution_result.outcome}
- **Timestamp**: {self.execution_result.timestamp}
"""
            if self.execution_result.error_details:
                md += f"- **Error Details**: {self.execution_result.error_details}\n"

        if self.post_mitigation_metrics:
            md += f"""
## Post-Mitigation Metrics
- **Latency**: {self.post_mitigation_metrics.latency_ms}ms
- **Requests/min**: {self.post_mitigation_metrics.requests_per_min}
- **Error Rate**: {self.post_mitigation_metrics.error_rate}%
- **CPU Utilization**: {self.post_mitigation_metrics.cpu_utilization}%
- **Memory Utilization**: {self.post_mitigation_metrics.memory_utilization}%
- **Network Throughput**: {self.post_mitigation_metrics.network_throughput} Mbps
"""

        if self.references:
            md += f"""
## References
Similar incidents: {', '.join(self.references)}
"""

        return md

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ExplainabilityLog':
        """Create instance from dictionary."""
        reasoning_steps = [
            ReasoningStep(
                step=step["step"],
                notes=step["notes"],
                evidence_path=step.get("evidence_path", ""),
                metrics=step.get("metrics", {})
            ) for step in data.get("q_reasoning_steps", [])
        ]

        policy_check = None
        if data.get("policy_check"):
            policy_check = PolicyCheck(**data["policy_check"])

        execution_result = None
        if data.get("execution_result"):
            execution_result = ExecutionResult(**data["execution_result"])

        post_mitigation_metrics = None
        if data.get("post_mitigation_metrics"):
            post_mitigation_metrics = PostMitigationMetrics(**data["post_mitigation_metrics"])

        return cls(
            incident_id=data["incident_id"],
            decision_id=data.get("decision_id", str(uuid4())),
            timestamp=data.get("timestamp", datetime.utcnow().isoformat()),
            input_snapshot=data.get("input_snapshot", {}),
            q_reasoning_steps=reasoning_steps,
            recommended_actions=data.get("recommended_actions", []),
            policy_check=policy_check,
            execution_result=execution_result,
            post_mitigation_metrics=post_mitigation_metrics,
            references=data.get("references", []),
            q_generated_summary=data.get("q_generated_summary", "")
        )