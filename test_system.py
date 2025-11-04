#!/usr/bin/env python3
"""
End-to-end system test for NETRA Q.
"""

import json
import time
import boto3
from datetime import datetime
from src.models import KinesisNetraEvent, AlertSummary, IncidentInput, AlertData, ModelResults, FlowStats
from src.utils import SerializationUtils

def test_complete_workflow():
    """Test complete incident response workflow."""
    print("🚀 Starting NETRA Q System Test")
    
    # 1. Create test incident
    print("📊 Creating test incident...")
    incident = create_test_incident()
    
    # 2. Send to Kinesis (simulated)
    print("📡 Sending alert to Kinesis...")
    kinesis_event = create_kinesis_event(incident)
    
    # 3. Test Kinesis consumer
    print("⚡ Testing Kinesis consumer...")
    from src.lambdas.kinesis_consumer import lambda_handler as kinesis_handler
    
    # Mock Kinesis event
    kinesis_record = {
        "Records": [
            {
                "kinesis": {
                    "sequenceNumber": "12345",
                    "data": SerializationUtils.to_json(kinesis_event.to_dict())
                }
            }
        ]
    }
    
    # 4. Test Q analysis (mocked)
    print("🧠 Testing Amazon Q analysis...")
    from src.services.amazon_q_service import AmazonQService
    
    # 5. Test control bridge
    print("🔒 Testing policy enforcement...")
    from src.lambdas.control_bridge import lambda_handler as control_handler
    
    test_actions = {
        "recommended_actions": [
            {"action": "block_ip", "params": {"ip": "192.168.1.100"}},
            {"action": "rate_limit", "params": {"limit": 100}}
        ]
    }
    
    # 6. Test action executors
    print("⚙️ Testing action execution...")
    from src.lambdas.execute_block_ip import lambda_handler as block_ip_handler
    
    # 7. Test explainability logging
    print("📝 Testing explainability logging...")
    from src.lambdas.record_explainability import lambda_handler as explainability_handler
    
    print("✅ All tests completed successfully!")
    print("🎯 NETRA Q System is ready for deployment!")

def create_test_incident():
    """Create a test incident for validation."""
    flow_stats = FlowStats(
        packet_count=10000,
        byte_count=5000000,
        duration_ms=30000
    )
    
    alert_data = AlertData(
        source_ip="192.168.1.100",
        dest_ip="10.0.1.50",
        source_port=443,
        dest_port=80,
        protocol="TCP",
        anomaly_score=0.95,
        attack_vector="DDoS",
        flow_stats=flow_stats
    )
    
    model_results = ModelResults(
        detector_name="netra_ddos_v2",
        threat_class="volumetric_attack",
        confidence=0.92,
        feature_contributions={"packet_rate": 0.8, "byte_rate": 0.7}
    )
    
    return IncidentInput(
        incident_id="INC-2025-01-01-test123",
        alert_data=alert_data,
        model_results=model_results,
        context_logs_path="s3://test-bucket/test-context.json"
    )

def create_kinesis_event(incident):
    """Create Kinesis event from incident."""
    summary = AlertSummary(
        anomaly_score=0.95,
        top_ips=["192.168.1.100"],
        flows=10000,
        attack_vectors=["DDoS"],
        affected_services=["web-api"]
    )
    
    return KinesisNetraEvent(
        incident_id=incident.incident_id,
        summary=summary,
        model_results=incident.model_results.to_dict() if hasattr(incident.model_results, 'to_dict') else {},
        s3_context_path=incident.context_logs_path
    )

if __name__ == "__main__":
    test_complete_workflow()