"""
Alert Engine - Real-time alerting on critical issues
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from alerting.smtp_sender import smtp_sender
from utils.db import db
from utils.timezone import now_utc
from utils.metrics import metrics
from config import settings
import logging

logger = logging.getLogger(__name__)


class AlertEngine:
    """Generate and send real-time alerts"""
    
    # Alert type configurations
    ALERT_CONFIGS = {
        'BLOCKLIST_LISTING': {
            'subject_template': '🚨 CRITICAL: IP Listed on Blocklist - {ip}',
            'priority': 'CRITICAL',
            'cooldown_hours': 1  # Don't re-alert for 1 hour
        },
        'AUTH_FAILURE_SPF': {
            'subject_template': '⚠️ SPF Authentication Failure - {domain}',
            'priority': 'HIGH',
            'cooldown_hours': 6
        },
        'AUTH_FAILURE_DKIM': {
            'subject_template': '⚠️ DKIM Authentication Failure - {domain}',
            'priority': 'HIGH',
            'cooldown_hours': 6
        },
        'AUTH_FAILURE_DMARC': {
            'subject_template': '🚨 DMARC Record Missing - {domain}',
            'priority': 'CRITICAL',
            'cooldown_hours': 6
        },
        'PROVIDER_WARNING': {
            'subject_template': '⚠️ Provider Warning - {message}',
            'priority': 'HIGH',
            'cooldown_hours': 3
        },
        'REPUTATION_ISSUE': {
            'subject_template': '🚨 Reputation Block Detected - {bounce_type}',
            'priority': 'CRITICAL',
            'cooldown_hours': 1
        },
        'IMAP_CONNECTION_FAILURE': {
            'subject_template': '⚠️ IMAP Connection Failed - {email}',
            'priority': 'MEDIUM',
            'cooldown_hours': 12
        }
    }
    
    async def process_incident(self, incident: Dict):
        """
        Process incident and send alert if needed
        
        Args:
            incident: Incident dictionary
        """
        incident_type = incident['incident_type']
        
        # Check if we should alert on this incident type
        if incident_type not in self.ALERT_CONFIGS:
            return
        
        config = self.ALERT_CONFIGS[incident_type]
        
        # Check if alert was already sent for this incident
        if incident.get('alert_sent'):
            return
        
        # Check cooldown period (don't spam alerts)
        if await self._is_in_cooldown(incident_type, incident):
            logger.info(f"Alert for {incident_type} is in cooldown period, skipping")
            return
        
        # Generate alert
        alert_data = await self._generate_alert(incident, config)
        
        # Send alert
        await self._send_alert(alert_data, incident)
    
    async def _is_in_cooldown(self, incident_type: str, incident: Dict) -> bool:
        """Check if similar alert was sent recently"""
        config = self.ALERT_CONFIGS[incident_type]
        cooldown_hours = config['cooldown_hours']
        
        cutoff = (now_utc() - timedelta(hours=cooldown_hours)).isoformat()
        
        try:
            # Check for recent alerts of same type
            query = db.client.table('alerts').select('*').eq(
                'alert_type', incident_type
            ).gte('created_at', cutoff).eq('sent', True)
            
            if incident.get('domain_id'):
                # Find domain name for comparison
                domain = await db.client.table('domains').select('domain').eq('id', incident['domain_id']).single().execute()
                if domain.data:
                    # Check if alert contains this domain
                    query = query.ilike('subject', f"%{domain.data['domain']}%")
            
            result = query.execute()
            
            return len(result.data) > 0
            
        except Exception as e:
            logger.error(f"Error checking cooldown: {e}")
            return False
    
    async def _generate_alert(self, incident: Dict, config: Dict) -> Dict:
        """Generate alert content"""
        # Get related domain/mailbox info
        domain_info = None
        mailbox_info = None
        
        if incident.get('domain_id'):
            try:
                result = await db.client.table('domains').select('*').eq('id', incident['domain_id']).single().execute()
                domain_info = result.data
            except:
                pass
        
        if incident.get('mailbox_id'):
            try:
                result = await db.client.table('mailboxes').select('*').eq('id', incident['mailbox_id']).single().execute()
                mailbox_info = result.data
            except:
                pass
        
        # Generate subject
        subject_data = {
            'domain': domain_info['domain'] if domain_info else 'Unknown',
            'email': mailbox_info['email'] if mailbox_info else 'Unknown',
            'ip': 'Unknown',
            'message': incident['title'],
            'bounce_type': incident['title']
        }
        
        subject = config['subject_template'].format(**subject_data)
        
        # Generate body
        body_text = self._generate_alert_body_text(incident, domain_info, mailbox_info)
        body_html = self._generate_alert_body_html(incident, domain_info, mailbox_info)
        
        return {
            'alert_type': incident['incident_type'],
            'severity': incident['severity'],
            'subject': subject,
            'body': body_text,
            'body_html': body_html,
            'organization_id': incident['organization_id'],
            'incident_id': incident['id']
        }
    
    def _generate_alert_body_text(
        self,
        incident: Dict,
        domain_info: Optional[Dict],
        mailbox_info: Optional[Dict]
    ) -> str:
        """Generate plain text alert body"""
        lines = [
            "Email Health Monitoring Alert",
            "=" * 50,
            "",
            f"Incident: {incident['title']}",
            f"Severity: {incident['severity']}",
            f"Detected: {incident['created_at']}",
            "",
            "Description:",
            incident.get('description', 'No description available'),
            ""
        ]
        
        if domain_info:
            lines.extend([
                "Domain Information:",
                f"  Domain: {domain_info['domain']}",
                f"  Health Score: {domain_info.get('current_health_score', 'N/A')}/100",
                f"  Trend: {domain_info.get('health_trend', 'N/A')}",
                ""
            ])
        
        if mailbox_info:
            lines.extend([
                "Mailbox Information:",
                f"  Email: {mailbox_info['email']}",
                f"  Provider: {mailbox_info['provider']}",
                f"  Health Score: {mailbox_info.get('current_health_score', 'N/A')}/100",
                ""
            ])
        
        lines.extend([
            "Action Required:",
            "Please investigate this issue immediately to prevent reputation damage.",
            "",
            "---",
            "This is an automated alert from Email Health Monitoring Platform"
        ])
        
        return '\n'.join(lines)
    
    def _generate_alert_body_html(
        self,
        incident: Dict,
        domain_info: Optional[Dict],
        mailbox_info: Optional[Dict]
    ) -> str:
        """Generate HTML alert body"""
        severity_colors = {
            'CRITICAL': '#dc2626',
            'HIGH': '#ea580c',
            'MEDIUM': '#d97706',
            'LOW': '#65a30d'
        }
        
        color = severity_colors.get(incident['severity'], '#6b7280')
        
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background: {color}; color: white; padding: 20px; border-radius: 8px 8px 0 0; }}
                .content {{ background: #f9fafb; padding: 20px; border: 1px solid #e5e7eb; }}
                .footer {{ background: #f3f4f6; padding: 15px; border-radius: 0 0 8px 8px; font-size: 12px; color: #6b7280; }}
                .info-box {{ background: white; padding: 15px; margin: 10px 0; border-left: 4px solid {color}; }}
                .label {{ font-weight: bold; color: #4b5563; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2 style="margin: 0;">🚨 Email Health Alert</h2>
                    <p style="margin: 5px 0 0 0; opacity: 0.9;">{incident['severity']} Priority</p>
                </div>
                
                <div class="content">
                    <h3>{incident['title']}</h3>
                    <p><span class="label">Detected:</span> {incident['created_at']}</p>
                    
                    <div class="info-box">
                        <p><strong>Description:</strong></p>
                        <p>{incident.get('description', 'No description available')}</p>
                    </div>
        """
        
        if domain_info:
            health_score = domain_info.get('current_health_score', 0)
            health_color = '#22c55e' if health_score >= 80 else '#eab308' if health_score >= 60 else '#ef4444'
            
            html += f"""
                    <div class="info-box">
                        <p><strong>Domain Information:</strong></p>
                        <p><span class="label">Domain:</span> {domain_info['domain']}</p>
                        <p><span class="label">Health Score:</span> <span style="color: {health_color}; font-weight: bold;">{health_score}/100</span></p>
                        <p><span class="label">Trend:</span> {domain_info.get('health_trend', 'N/A')}</p>
                    </div>
            """
        
        if mailbox_info:
            html += f"""
                    <div class="info-box">
                        <p><strong>Mailbox Information:</strong></p>
                        <p><span class="label">Email:</span> {mailbox_info['email']}</p>
                        <p><span class="label">Provider:</span> {mailbox_info['provider']}</p>
                        <p><span class="label">Health Score:</span> {mailbox_info.get('current_health_score', 'N/A')}/100</p>
                    </div>
            """
        
        html += """
                    <div class="info-box" style="background: #fef3c7; border-left-color: #f59e0b;">
                        <p><strong>⚠️ Action Required:</strong></p>
                        <p>Please investigate this issue immediately to prevent reputation damage.</p>
                    </div>
                </div>
                
                <div class="footer">
                    <p style="margin: 0;">This is an automated alert from Email Health Monitoring Platform</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html
    
    async def _send_alert(self, alert_data: Dict, incident: Dict):
        """Send alert email"""
        try:
            # Get recipients
            recipients = settings.alert_recipients_list
            
            # Create alert record
            alert_id = await db.create_alert(alert_data)
            
            # Send email
            success, message_id, error = await smtp_sender.send_email(
                to=recipients,
                subject=alert_data['subject'],
                body_text=alert_data['body'],
                body_html=alert_data.get('body_html')
            )
            
            # Update alert record
            if alert_id:
                await db.update_alert(alert_id, {
                    'sent': success,
                    'sent_at': now_utc().isoformat() if success else None,
                    'recipients': recipients,
                    'smtp_message_id': message_id,
                    'delivery_error': error
                })
            
            # Update incident
            if success:
                await db.update_incident(incident['id'], {
                    'alert_sent': True,
                    'alert_sent_at': now_utc().isoformat()
                })
                
                # Record metric
                await metrics.record_alert_sent(
                    alert_data['alert_type'],
                    alert_data['severity'],
                    len(recipients)
                )
                
                logger.info(f"Alert sent for incident {incident['id']}: {alert_data['subject']}")
            else:
                await metrics.record_alert_failed(alert_data['alert_type'], error or 'Unknown error')
                logger.error(f"Failed to send alert for incident {incident['id']}: {error}")
        
        except Exception as e:
            logger.error(f"Error sending alert: {e}")
            await metrics.record_alert_failed(alert_data.get('alert_type', 'UNKNOWN'), str(e))


# Global alert engine instance
alert_engine = AlertEngine()
