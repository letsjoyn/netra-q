#!/usr/bin/env python3
"""
Demo scenario for NETRA Q hackathon presentation.
"""

import json
import time
import random
from datetime import datetime
from src.models import *
from src.utils import SerializationUtils

def run_demo_scenario():
    """Run complete demo scenario."""
    print("🎬 NETRA Q Hackathon Demo Starting...")
    print("=" * 60)
    
    # Scenario 1: DDoS Attack Detection and Response
    print("\n🚨 SCENARIO 1: DDoS Attack Detection")
    print("-" * 40)
    
    ddos_incident = simulate_ddos_attack()
    print(f"📍 Incident ID: {ddos_incident.incident_id}")
    print(f"🎯 Attack Vector: {ddos_incident.alert_data.attack_vector}")
    print(f"📊 Anomaly Score: {ddos_incident.alert_data.anomaly_score}")
    print(f"🔍 Source IP: {ddos_incident.alert_data.source_ip}")
    
    # Simulate Q Analysis
    print("\n🧠 Amazon Q Analysis:")
    q_response = simulate_q_analysis(ddos_incident)
    for i, action in enumerate(q_response.recommended_actions, 1):
        print(f"   {i}. {action.action}: {action.justification}")
    
    # Simulate Policy Check
    print("\n🔒 Policy Enforcement:")
    policy_result = simulate_policy_check(q_response.recommended_actions)
    auto_actions = [a for a in policy_result if a['auto']]
    manual_actions = [a for a in policy_result if not a['auto']]
    
    print(f"   ✅ Auto-approved actions: {len(auto_actions)}")
    print(f"   ⏳ Manual approval needed: {len(manual_actions)}")
    
    # Simulate Action Execution
    print("\n⚡ Action Execution:")
    for action in auto_actions:
        print(f"   🔧 Executing {action['action']}...")
        time.sleep(0.5)  # Simulate execution time
        print(f"   ✅ {action['action']} completed successfully")
    
    # Simulate Explainability Logging
    print("\n📝 Explainability Logging:")
    explainability = simulate_explainability_log(ddos_incident, q_response)
    print(f"   📄 Log stored: s3://netra-explainability/{explainability.incident_id}.json")
    print(f"   🔗 Decision ID: {explainability.decision_id}")
    
    # Scenario 2: SQL Injection Attempt
    print("\n\n🚨 SCENARIO 2: SQL Injection Detection")
    print("-" * 40)
    
    sqli_incident = simulate_sqli_attack()
    print(f"📍 Incident ID: {sqli_incident.incident_id}")
    print(f"🎯 Attack Vector: {sqli_incident.alert_data.attack_vector}")
    print(f"📊 Confidence: {sqli_incident.model_results.confidence}")
    
    # This would require manual approval
    print("\n🔒 Policy Check: Manual approval required for WAF rule updates")
    print("📧 Notification sent to security team")
    print("⏳ Waiting for approval...")
    
    # Show metrics
    print("\n\n📈 SYSTEM METRICS")
    print("-" * 40)
    metrics = generate_demo_metrics()
    for metric, value in metrics.items():
        print(f"   {metric}: {value}")
    
    print("\n🎉 Demo Complete! NETRA Q System Successfully Demonstrated")
    print("=" * 60)

def simulate_ddos_attack():
    """Simulate DDoS attack incident."""
    flow_stats = FlowStats(
        packet_count=50000,
        byte_count=25000000,
        duration_ms=60000
    )
    
    alert_data = AlertData(
        source_ip="203.0.113.100",
        dest_ip="10.0.1.50",
        source_port=random.randint(1024, 65535),
        dest_port=80,
        protocol="TCP",
        anomaly_score=0.98,
        attack_vector="Volumetric DDoS",
        flow_stats=flow_stats
    )
    
    model_results = ModelResults(
        detector_name="netra_ddos_v3",
        threat_class="volumetric_attack",
        confidence=0.96,
        feature_contributions={
            "packet_rate": 0.95,
            "byte_rate": 0.88,
            "connection_count": 0.92,
            "geographic_anomaly": 0.75
        }
    )
    
    return IncidentInput(
        incident_id=f"INC-{datetime.now().strftime('%Y-%m-%d')}-{random.randint(100000, 999999)}",
        alert_data=alert_data,
        model_results=model_results
    )

def simulate_sqli_attack():
    """Simulate SQL injection attack."""
    flow_stats = FlowStats(
        packet_count=150,
        byte_count=75000,
        duration_ms=5000
    )
    
    alert_data = AlertData(
        source_ip="198.51.100.25",
        dest_ip="10.0.2.100",
        source_port=random.randint(1024, 65535),
        dest_port=443,
        protocol="HTTPS",
        anomaly_score=0.87,
        attack_vector="SQL Injection",
        flow_stats=flow_stats
    )
    
    model_results = ModelResults(
        detector_name="netra_sqli_v2",
        threat_class="injection_attack",
        confidence=0.89,
        feature_contributions={
            "payload_entropy": 0.85,
            "sql_keywords": 0.92,
            "parameter_anomaly": 0.78
        }
    )
    
    return IncidentInput(
        incident_id=f"INC-{datetime.now().strftime('%Y-%m-%d')}-{random.randint(100000, 999999)}",
        alert_data=alert_data,
        model_results=model_results
    )

def simulate_q_analysis(incident):
    """Simulate Amazon Q analysis response."""
    if incident.alert_data.attack_vector == "Volumetric DDoS":
        actions = [
            RecommendedAction(
                action="block_ip",
                params={"ip": incident.alert_data.source_ip},
                justification="Source IP shows sustained high-volume attack pattern"
            ),
            RecommendedAction(
                action="rate_limit",
                params={"limit": 100, "window": 60},
                justification="Implement rate limiting to mitigate ongoing attack"
            ),
            RecommendedAction(
                action="scale_service",
                params={"service_name": "web-frontend", "desired_capacity": 6},
                justification="Scale up to handle increased load during mitigation"
            )
        ]
    else:  # SQL Injection
        actions = [
            RecommendedAction(
                action="update_waf_rule",
                params={"rule_name": "sql_injection_protection", "action": "block"},
                justification="Block SQL injection patterns at WAF level"
            ),
            RecommendedAction(
                action="quarantine_host",
                params={"ip": incident.alert_data.source_ip},
                justification="Isolate attacking host for investigation"
            )
        ]
    
    return IncidentOutput(
        incident_id=incident.incident_id,
        recommended_actions=actions,
        execution_status="queued"
    )

def simulate_policy_check(actions):
    """Simulate policy matrix check."""
    policy_matrix = {
        "block_ip": "auto",
        "rate_limit": "auto",
        "scale_service": "auto",
        "update_waf_rule": "manual",
        "quarantine_host": "manual"
    }
    
    result = []
    for action in actions:
        action_dict = {
            "action": action.action,
            "params": action.params,
            "auto": policy_matrix.get(action.action, "manual") == "auto",
            "justification": action.justification
        }
        result.append(action_dict)
    
    return result

def simulate_explainability_log(incident, q_response):
    """Simulate explainability log creation."""
    reasoning_steps = [
        ReasoningStep(
            step="threat_classification",
            notes=f"Classified as {incident.model_results.threat_class} with {incident.model_results.confidence:.0%} confidence",
            evidence_path=f"model_outputs/{incident.incident_id}",
            metrics={"confidence": incident.model_results.confidence}
        ),
        ReasoningStep(
            step="historical_analysis",
            notes="Found 3 similar incidents in past 30 days with 85% pattern match",
            evidence_path="opensearch://netra-incidents/similar",
            metrics={"similarity_score": 0.85, "historical_count": 3}
        ),
        ReasoningStep(
            step="mitigation_selection",
            notes="Selected multi-layered approach based on attack severity and system capacity",
            evidence_path="decision_tree/mitigation_logic",
            metrics={"severity_score": 0.96}
        )
    ]
    
    return ExplainabilityLog(
        incident_id=incident.incident_id,
        input_snapshot=incident.to_dict(),
        q_reasoning_steps=reasoning_steps,
        recommended_actions=[action.to_dict() if hasattr(action, 'to_dict') else action.__dict__ for action in q_response.recommended_actions],
        references=["INC-2024-12-15-445566", "INC-2024-12-08-778899", "INC-2024-11-28-112233"],
        q_generated_summary=f"High-confidence {incident.alert_data.attack_vector} attack detected and mitigated through automated response system"
    )

def generate_demo_metrics():
    """Generate demo system metrics."""
    return {
        "Mean Time to Detection (MTTD)": "12 seconds",
        "Mean Time to Mitigation (MTTM)": "45 seconds", 
        "False Positive Rate": "2.3%",
        "Incidents Processed Today": "47",
        "Actions Auto-Executed": "89",
        "Manual Approvals Pending": "3",
        "System Availability": "99.97%",
        "Q Analysis Confidence Avg": "91.2%"
    }

if __name__ == "__main__":
    run_demo_scenario()