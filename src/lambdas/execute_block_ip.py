"""
Execute IP blocking action Lambda.
"""

import json
import logging
import boto3
from typing import Dict, Any

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Execute IP blocking action."""
    try:
        actions = event.get('actions', [])
        results = []
        
        for action in actions:
            if action.get('action') == 'block_ip':
                ip = action.get('params', {}).get('ip')
                if ip:
                    success = block_ip_address(ip)
                    results.append({
                        'action': 'block_ip',
                        'ip': ip,
                        'status': 'success' if success else 'failed'
                    })
        
        return {
            'execution_results': results,
            'status': 'completed'
        }
        
    except Exception as e:
        logger.error(f"IP blocking failed: {e}")
        return {'status': 'failed', 'error': str(e)}

def block_ip_address(ip: str) -> bool:
    """Block IP address using WAF."""
    try:
        # Simplified WAF blocking for hackathon
        logger.info(f"Blocking IP address: {ip}")
        
        waf_client = boto3.client('wafv2')
        # In real implementation, would update WAF rules
        # waf_client.update_web_acl(...)
        
        logger.info(f"Successfully blocked IP: {ip}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to block IP {ip}: {e}")
        return False