"""
Simple dashboard for NETRA Q system monitoring.
"""

import json
import logging
from datetime import datetime
from flask import Flask, render_template, jsonify, request
import boto3

app = Flask(__name__)
logger = logging.getLogger(__name__)

@app.route('/')
def dashboard():
    """Main dashboard page."""
    return render_template('dashboard.html')

@app.route('/api/incidents')
def get_incidents():
    """Get recent incidents with some randomization for live demo."""
    try:
        import random
        
        # Base incidents with some randomization for live feel
        base_incidents = [
            {
                'incident_id': f'INC-2025-11-04-{random.randint(100000, 999999)}',
                'timestamp': datetime.now().isoformat(),
                'status': random.choice(['resolved', 'in_progress', 'resolved']),
                'threat_class': 'Volumetric DDoS',
                'confidence': round(random.uniform(0.85, 0.98), 2),
                'actions_taken': ['block_ip', 'rate_limit', 'scale_service']
            },
            {
                'incident_id': f'INC-2025-11-04-{random.randint(100000, 999999)}', 
                'timestamp': datetime.now().isoformat(),
                'status': random.choice(['in_progress', 'resolved']),
                'threat_class': 'SQL Injection',
                'confidence': round(random.uniform(0.80, 0.95), 2),
                'actions_taken': ['update_waf_rule']
            },
            {
                'incident_id': f'INC-2025-11-04-{random.randint(100000, 999999)}',
                'timestamp': datetime.now().isoformat(),
                'status': 'resolved',
                'threat_class': 'Brute Force',
                'confidence': round(random.uniform(0.85, 0.96), 2),
                'actions_taken': ['block_ip', 'enable_mfa']
            },
            {
                'incident_id': f'INC-2025-11-04-{random.randint(100000, 999999)}',
                'timestamp': datetime.now().isoformat(),
                'status': 'resolved',
                'threat_class': 'Malware C2',
                'confidence': round(random.uniform(0.88, 0.95), 2),
                'actions_taken': ['block_domain', 'isolate_host']
            }
        ]
        
        # Add a new "incoming" incident occasionally
        if random.random() > 0.7:
            new_incident = {
                'incident_id': f'INC-2025-11-04-{random.randint(100000, 999999)}',
                'timestamp': datetime.now().isoformat(),
                'status': 'in_progress',
                'threat_class': random.choice(['Port Scan', 'Phishing', 'Ransomware']),
                'confidence': round(random.uniform(0.75, 0.92), 2),
                'actions_taken': ['analyzing']
            }
            base_incidents.insert(0, new_incident)
        
        return jsonify(base_incidents[:6])  # Show max 6 incidents
        
    except Exception as e:
        logger.error(f"Failed to get incidents: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/metrics')
def get_metrics():
    """Get system metrics."""
    try:
        # Dynamic metrics that change slightly for live demo effect
        import random
        
        # Base values with small random variations
        base_mttd = 12
        base_mttm = 45
        base_incidents = 47
        base_actions = 89
        
        metrics = {
            'mttd': base_mttd + random.randint(-3, 5),  # 9-17 seconds
            'mttm': base_mttm + random.randint(-8, 15),  # 37-60 seconds
            'false_positive_rate': round(random.uniform(0.018, 0.028), 3),  # 1.8-2.8%
            'incidents_today': base_incidents + random.randint(-2, 8),  # 45-55 incidents
            'actions_executed': base_actions + random.randint(-3, 12),  # 86-101 actions
            'system_health': random.choice(['healthy', 'healthy', 'healthy', 'optimal'])  # Mostly healthy
        }
        
        return jsonify(metrics)
        
    except Exception as e:
        logger.error(f"Failed to get metrics: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/explainability/<incident_id>')
def get_explainability(incident_id):
    """Get explainability log for incident."""
    try:
        # Mock explainability data
        explainability = {
            'incident_id': incident_id,
            'decision_id': 'dec-123456',
            'reasoning_steps': [
                {
                    'step': 'threat_analysis',
                    'notes': 'High anomaly score detected from source IP',
                    'confidence': 0.95
                },
                {
                    'step': 'historical_comparison',
                    'notes': 'Similar pattern found in 3 previous incidents',
                    'confidence': 0.88
                },
                {
                    'step': 'action_selection',
                    'notes': 'Selected IP blocking based on threat severity',
                    'confidence': 0.92
                }
            ],
            'recommended_actions': [
                {
                    'action': 'block_ip',
                    'params': {'ip': '192.168.1.100'},
                    'justification': 'Source IP shows malicious behavior pattern'
                }
            ]
        }
        
        return jsonify(explainability)
        
    except Exception as e:
        logger.error(f"Failed to get explainability: {e}")
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)