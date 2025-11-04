#!/usr/bin/env python3
"""
Real-time demo script for NETRA Q system.
Sends live alerts to Kinesis and shows real-time processing.
"""

import json
import time
import random
import boto3
from datetime import datetime
import threading

class RealtimeDemo:
    def __init__(self, stream_name="netra-q-alerts-dev", region="us-east-1"):
        self.kinesis = boto3.client('kinesis', region_name=region)
        self.stream_name = stream_name
        self.running = False
        
    def generate_alert(self):
        """Generate a realistic security alert."""
        attack_types = [
            {"type": "DDoS", "severity": "high", "confidence": 0.95},
            {"type": "SQL_Injection", "severity": "critical", "confidence": 0.89},
            {"type": "Brute_Force", "severity": "medium", "confidence": 0.87},
            {"type": "Malware_C2", "severity": "high", "confidence": 0.92},
            {"type": "Port_Scan", "severity": "low", "confidence": 0.78}
        ]
        
        attack = random.choice(attack_types)
        
        alert = {
            "incident_id": f"INC-{datetime.now().strftime('%Y-%m-%d-%H%M%S')}-{random.randint(100000, 999999)}",
            "timestamp": datetime.now().isoformat(),
            "source_ip": f"{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}.{random.randint(1,255)}",
            "attack_vector": attack["type"],
            "severity": attack["severity"],
            "confidence": attack["confidence"],
            "anomaly_score": round(random.uniform(0.7, 0.99), 2),
            "threat_indicators": {
                "suspicious_patterns": random.randint(3, 15),
                "known_bad_ips": random.choice([True, False]),
                "payload_analysis": "malicious" if random.random() > 0.3 else "suspicious"
            },
            "network_metadata": {
                "destination_port": random.choice([80, 443, 22, 3389, 1433]),
                "protocol": random.choice(["TCP", "UDP", "HTTP", "HTTPS"]),
                "bytes_transferred": random.randint(1024, 1048576)
            }
        }
        
        return alert
    
    def send_alert(self, alert):
        """Send alert to Kinesis stream."""
        try:
            response = self.kinesis.put_record(
                StreamName=self.stream_name,
                Data=json.dumps(alert),
                PartitionKey=alert["incident_id"]
            )
            print(f"🚨 ALERT SENT: {alert['incident_id']} - {alert['attack_vector']} (Confidence: {alert['confidence']*100:.0f}%)")
            return response
        except Exception as e:
            print(f"❌ Failed to send alert: {e}")
            return None
    
    def start_continuous_demo(self, interval=10):
        """Start sending alerts continuously."""
        print("🎬 Starting Real-Time NETRA Q Demo")
        print("=" * 50)
        print(f"📡 Sending alerts to: {self.stream_name}")
        print(f"⏱️  Alert interval: {interval} seconds")
        print("🛑 Press Ctrl+C to stop")
        print()
        
        self.running = True
        
        try:
            while self.running:
                alert = self.generate_alert()
                self.send_alert(alert)
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\n🛑 Demo stopped by user")
            self.running = False
    
    def send_burst_demo(self, count=5):
        """Send a burst of alerts for immediate demo."""
        print(f"🚀 Sending {count} alerts for immediate demo...")
        print()
        
        for i in range(count):
            alert = self.generate_alert()
            self.send_alert(alert)
            time.sleep(2)  # Short delay between alerts
        
        print(f"\n✅ Sent {count} alerts successfully!")
        print("🔍 Check your Lambda logs and Step Functions for processing")

def main():
    demo = RealtimeDemo()
    
    print("NETRA Q Real-Time Demo Options:")
    print("1. Send burst of 5 alerts (quick demo)")
    print("2. Start continuous demo (10 second intervals)")
    print("3. Custom burst count")
    
    choice = input("\nSelect option (1-3): ").strip()
    
    if choice == "1":
        demo.send_burst_demo(5)
    elif choice == "2":
        demo.start_continuous_demo(10)
    elif choice == "3":
        count = int(input("How many alerts to send? "))
        demo.send_burst_demo(count)
    else:
        print("Invalid choice")

if __name__ == "__main__":
    main()