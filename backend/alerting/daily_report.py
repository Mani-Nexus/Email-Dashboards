"""
Daily Report Generator - Send summary email at 9:00 PM UTC
"""
from typing import Dict, List
from datetime import datetime, timedelta, date
from alerting.smtp_sender import smtp_sender
from utils.db import db
from utils.timezone import now_utc, should_run_daily_task
from utils.metrics import metrics
from config import settings
import logging

logger = logging.getLogger(__name__)


class DailyReportGenerator:
    """Generate and send daily summary reports"""
    
    def __init__(self):
        self.report_time = settings.DAILY_REPORT_TIME_UTC
        self.last_run = None
    
    async def should_generate_report(self) -> bool:
        """Check if it's time to generate daily report"""
        return should_run_daily_task(
            self.last_run,
            self.report_time,
            'UTC'
        )
    
    async def generate_and_send_report(self):
        """Generate and send daily report"""
        try:
            logger.info("Generating daily report...")
            
            # Get all organizations
            orgs = await db.client.table('organizations').select('*').eq('active', True).execute()
            
            for org in orgs.data:
                await self._generate_org_report(org)
            
            self.last_run = now_utc()
            logger.info("Daily reports sent successfully")
            
        except Exception as e:
            logger.error(f"Error generating daily reports: {e}")
            await metrics.record_daily_report_failed(str(e))
    
    async def _generate_org_report(self, org: Dict):
        """Generate report for a single organization"""
        try:
            org_id = org['id']
            report_date = now_utc().date()
            
            # Gather data
            data = await self._gather_report_data(org_id)
            
            # Generate content
            subject = f"📊 Daily Email Health Report - {report_date}"
            body_text = self._generate_report_text(data, report_date)
            body_html = self._generate_report_html(data, report_date)
            
            # Get recipients
            recipients = settings.alert_recipients_list
            
            # Create report record
            report_id = await db.client.table('daily_reports').insert({
                'organization_id': org_id,
                'report_date': report_date.isoformat(),
                'content': data,
                'html_body': body_html
            }).execute()
            
            report_id = report_id.data[0]['id'] if report_id.data else None
            
            # Send email
            success, message_id, error = await smtp_sender.send_email(
                to=recipients,
                subject=subject,
                body_text=body_text,
                body_html=body_html
            )
            
            # Update report record
            if report_id:
                await db.client.table('daily_reports').update({
                    'sent': success,
                    'sent_at': now_utc().isoformat() if success else None,
                    'recipients': recipients,
                    'smtp_message_id': message_id,
                    'delivery_error': error
                }).eq('id', report_id).execute()
            
            if success:
                await metrics.record_daily_report_sent(len(recipients))
                logger.info(f"Daily report sent for organization {org['name']}")
            else:
                await metrics.record_daily_report_failed(error or 'Unknown error')
                logger.error(f"Failed to send daily report: {error}")
        
        except Exception as e:
            logger.error(f"Error generating report for org {org.get('name')}: {e}")
            await metrics.record_daily_report_failed(str(e))
    
    async def _gather_report_data(self, org_id: str) -> Dict:
        """Gather all data for the report"""
        yesterday = (now_utc() - timedelta(days=1)).isoformat()
        
        # Get domains
        domains = await db.client.table('domains').select('*').eq(
            'organization_id', org_id
        ).eq('active', True).execute()
        
        # Get mailboxes
        mailboxes = await db.client.table('mailboxes').select('*').eq(
            'organization_id', org_id
        ).eq('active', True).execute()
        
        # Get incidents (last 24h)
        incidents_new = await db.client.table('incidents').select('*').eq(
            'organization_id', org_id
        ).gte('created_at', yesterday).execute()
        
        incidents_open = await db.client.table('incidents').select('*').eq(
            'organization_id', org_id
        ).eq('state', 'OPEN').execute()
        
        # Get events (last 24h)
        events = await db.client.table('events').select('*').eq(
            'organization_id', org_id
        ).gte('timestamp', yesterday).execute()
        
        # Calculate statistics
        stats = self._calculate_statistics(domains.data, mailboxes.data, events.data)
        
        return {
            'organization_id': org_id,
            'report_date': now_utc().date().isoformat(),
            'domains': domains.data,
            'mailboxes': mailboxes.data,
            'incidents_new': incidents_new.data,
            'incidents_open': incidents_open.data,
            'events': events.data,
            'statistics': stats
        }
    
    def _calculate_statistics(
        self,
        domains: List[Dict],
        mailboxes: List[Dict],
        events: List[Dict]
    ) -> Dict:
        """Calculate report statistics"""
        # Domain health distribution
        domain_health = {
            'excellent': sum(1 for d in domains if (d.get('current_health_score') or 0) >= 90),
            'good': sum(1 for d in domains if 70 <= (d.get('current_health_score') or 0) < 90),
            'warning': sum(1 for d in domains if 50 <= (d.get('current_health_score') or 0) < 70),
            'critical': sum(1 for d in domains if (d.get('current_health_score') or 0) < 50)
        }
        
        # Event breakdown
        event_counts = {}
        for event in events:
            event_type = event['event_type']
            event_counts[event_type] = event_counts.get(event_type, 0) + 1
        
        # Severity breakdown
        severity_counts = {
            'CRITICAL': sum(1 for e in events if e['severity'] == 'CRITICAL'),
            'HIGH': sum(1 for e in events if e['severity'] == 'HIGH'),
            'MEDIUM': sum(1 for e in events if e['severity'] == 'MEDIUM'),
            'LOW': sum(1 for e in events if e['severity'] == 'LOW'),
            'INFO': sum(1 for e in events if e['severity'] == 'INFO')
        }
        
        # Auth failures
        auth_failures = sum(1 for e in events if e['event_type'].startswith('AUTH_') and not e['data'].get('valid'))
        
        # Blocklist hits
        blocklist_hits = sum(1 for e in events if e['event_type'] == 'BLOCKLIST_CHECK' and e['data'].get('listed'))
        
        # Bounces
        bounces = sum(1 for e in events if e['event_type'] == 'BOUNCE_DETECTED')
        
        return {
            'total_domains': len(domains),
            'total_mailboxes': len(mailboxes),
            'domain_health': domain_health,
            'total_events': len(events),
            'event_counts': event_counts,
            'severity_counts': severity_counts,
            'auth_failures': auth_failures,
            'blocklist_hits': blocklist_hits,
            'bounces': bounces
        }
    
    def _generate_report_text(self, data: Dict, report_date: date) -> str:
        """Generate plain text report"""
        stats = data['statistics']
        
        lines = [
            "=" * 60,
            f"DAILY EMAIL HEALTH REPORT - {report_date}",
            "=" * 60,
            "",
            "SYSTEM OVERVIEW",
            "-" * 60,
            f"Total Domains Monitored: {stats['total_domains']}",
            f"Total Mailboxes Monitored: {stats['total_mailboxes']}",
            f"Events Generated (24h): {stats['total_events']}",
            "",
            "DOMAIN HEALTH DISTRIBUTION",
            "-" * 60,
            f"  Excellent (90-100): {stats['domain_health']['excellent']} domains",
            f"  Good (70-89):       {stats['domain_health']['good']} domains",
            f"  Warning (50-69):    {stats['domain_health']['warning']} domains",
            f"  Critical (<50):     {stats['domain_health']['critical']} domains",
            ""
        ]
        
        # Domains at risk
        at_risk = [d for d in data['domains'] if (d.get('current_health_score') or 100) < 70]
        if at_risk:
            lines.extend([
                "⚠️  DOMAINS AT RISK",
                "-" * 60
            ])
            for domain in at_risk[:10]:  # Top 10
                score = domain.get('current_health_score', 0)
                trend = domain.get('health_trend', 'UNKNOWN')
                lines.append(f"  • {domain['domain']}: {score}/100 ({trend})")
            lines.append("")
        
        # New incidents
        if data['incidents_new']:
            lines.extend([
                f"🚨 NEW INCIDENTS (Last 24h): {len(data['incidents_new'])}",
                "-" * 60
            ])
            for incident in data['incidents_new'][:5]:  # Top 5
                lines.append(f"  • [{incident['severity']}] {incident['title']}")
            lines.append("")
        
        # Open incidents
        if data['incidents_open']:
            lines.extend([
                f"📋 OPEN INCIDENTS: {len(data['incidents_open'])}",
                "-" * 60
            ])
            for incident in data['incidents_open'][:5]:  # Top 5
                lines.append(f"  • [{incident['severity']}] {incident['title']}")
            lines.append("")
        
        # Key metrics
        lines.extend([
            "KEY METRICS (Last 24h)",
            "-" * 60,
            f"  Authentication Failures: {stats['auth_failures']}",
            f"  Blocklist Hits: {stats['blocklist_hits']}",
            f"  Bounces Detected: {stats['bounces']}",
            "",
            "EVENT SEVERITY BREAKDOWN",
            "-" * 60,
            f"  CRITICAL: {stats['severity_counts']['CRITICAL']}",
            f"  HIGH:     {stats['severity_counts']['HIGH']}",
            f"  MEDIUM:   {stats['severity_counts']['MEDIUM']}",
            f"  LOW:      {stats['severity_counts']['LOW']}",
            f"  INFO:     {stats['severity_counts']['INFO']}",
            "",
            "=" * 60,
            "End of Daily Report",
            "=" * 60
        ])
        
        return '\n'.join(lines)
    
    def _generate_report_html(self, data: Dict, report_date: date) -> str:
        """Generate HTML report"""
        stats = data['statistics']
        
        # Calculate overall health
        total_domains = stats['total_domains']
        if total_domains > 0:
            avg_health = sum(d.get('current_health_score', 0) for d in data['domains']) / total_domains
        else:
            avg_health = 100
        
        health_color = '#22c55e' if avg_health >= 80 else '#eab308' if avg_health >= 60 else '#ef4444'
        
        html = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; background: #f9fafb; }}
                .container {{ max-width: 800px; margin: 0 auto; padding: 20px; }}
                .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; border-radius: 8px 8px 0 0; text-align: center; }}
                .content {{ background: white; padding: 30px; border: 1px solid #e5e7eb; }}
                .section {{ margin: 20px 0; }}
                .section-title {{ font-size: 18px; font-weight: bold; color: #1f2937; border-bottom: 2px solid #e5e7eb; padding-bottom: 10px; margin-bottom: 15px; }}
                .metric-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin: 15px 0; }}
                .metric-card {{ background: #f9fafb; padding: 15px; border-radius: 8px; border: 1px solid #e5e7eb; }}
                .metric-value {{ font-size: 32px; font-weight: bold; color: #1f2937; }}
                .metric-label {{ font-size: 14px; color: #6b7280; margin-top: 5px; }}
                .health-bar {{ background: #e5e7eb; height: 30px; border-radius: 15px; overflow: hidden; margin: 10px 0; }}
                .health-fill {{ background: {health_color}; height: 100%; display: flex; align-items: center; justify-content: center; color: white; font-weight: bold; }}
                .incident-list {{ list-style: none; padding: 0; }}
                .incident-item {{ background: #fef3c7; padding: 12px; margin: 8px 0; border-left: 4px solid #f59e0b; border-radius: 4px; }}
                .incident-critical {{ background: #fee2e2; border-left-color: #dc2626; }}
                .domain-item {{ padding: 10px; margin: 5px 0; background: #f9fafb; border-radius: 4px; display: flex; justify-content: space-between; align-items: center; }}
                .footer {{ background: #f3f4f6; padding: 20px; border-radius: 0 0 8px 8px; text-align: center; font-size: 12px; color: #6b7280; }}
                .badge {{ display: inline-block; padding: 4px 12px; border-radius: 12px; font-size: 12px; font-weight: bold; }}
                .badge-critical {{ background: #fee2e2; color: #991b1b; }}
                .badge-high {{ background: #fed7aa; color: #9a3412; }}
                .badge-medium {{ background: #fef3c7; color: #92400e; }}
                .badge-good {{ background: #d1fae5; color: #065f46; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h1 style="margin: 0;">📊 Daily Email Health Report</h1>
                    <p style="margin: 10px 0 0 0; opacity: 0.9;">{report_date}</p>
                </div>
                
                <div class="content">
                    <!-- Overall Health -->
                    <div class="section">
                        <div class="section-title">Overall System Health</div>
                        <div class="health-bar">
                            <div class="health-fill" style="width: {avg_health}%;">{avg_health:.0f}/100</div>
                        </div>
                    </div>
                    
                    <!-- Key Metrics -->
                    <div class="section">
                        <div class="section-title">Key Metrics (Last 24 Hours)</div>
                        <div class="metric-grid">
                            <div class="metric-card">
                                <div class="metric-value">{stats['total_domains']}</div>
                                <div class="metric-label">Domains Monitored</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-value">{stats['total_mailboxes']}</div>
                                <div class="metric-label">Mailboxes Monitored</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-value" style="color: #dc2626;">{stats['auth_failures']}</div>
                                <div class="metric-label">Auth Failures</div>
                            </div>
                            <div class="metric-card">
                                <div class="metric-value" style="color: #dc2626;">{stats['blocklist_hits']}</div>
                                <div class="metric-label">Blocklist Hits</div>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Domain Health Distribution -->
                    <div class="section">
                        <div class="section-title">Domain Health Distribution</div>
                        <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                            <span class="badge badge-good">Excellent (90-100): {stats['domain_health']['excellent']}</span>
                            <span class="badge badge-good">Good (70-89): {stats['domain_health']['good']}</span>
                            <span class="badge badge-medium">Warning (50-69): {stats['domain_health']['warning']}</span>
                            <span class="badge badge-critical">Critical (<50): {stats['domain_health']['critical']}</span>
                        </div>
                    </div>
        """
        
        # Domains at risk
        at_risk = [d for d in data['domains'] if (d.get('current_health_score') or 100) < 70]
        if at_risk:
            html += """
                    <div class="section">
                        <div class="section-title">⚠️ Domains at Risk</div>
            """
            for domain in at_risk[:10]:
                score = domain.get('current_health_score', 0)
                trend = domain.get('health_trend', 'UNKNOWN')
                trend_icon = '📈' if trend == 'IMPROVING' else '📉' if trend == 'DEGRADING' else '➡️'
                
                html += f"""
                        <div class="domain-item">
                            <span><strong>{domain['domain']}</strong></span>
                            <span>{trend_icon} {score}/100</span>
                        </div>
                """
            html += "</div>"
        
        # New incidents
        if data['incidents_new']:
            html += f"""
                    <div class="section">
                        <div class="section-title">🚨 New Incidents ({len(data['incidents_new'])})</div>
                        <ul class="incident-list">
            """
            for incident in data['incidents_new'][:5]:
                css_class = 'incident-critical' if incident['severity'] in ['CRITICAL', 'HIGH'] else 'incident-item'
                html += f"""
                            <li class="{css_class}">
                                <span class="badge badge-{incident['severity'].lower()}">{incident['severity']}</span>
                                <strong>{incident['title']}</strong>
                            </li>
                """
            html += """
                        </ul>
                    </div>
            """
        
        # Open incidents
        if data['incidents_open']:
            html += f"""
                    <div class="section">
                        <div class="section-title">📋 Open Incidents ({len(data['incidents_open'])})</div>
                        <ul class="incident-list">
            """
            for incident in data['incidents_open'][:5]:
                css_class = 'incident-critical' if incident['severity'] in ['CRITICAL', 'HIGH'] else 'incident-item'
                html += f"""
                            <li class="{css_class}">
                                <span class="badge badge-{incident['severity'].lower()}">{incident['severity']}</span>
                                <strong>{incident['title']}</strong>
                            </li>
                """
            html += """
                        </ul>
                    </div>
            """
        
        html += """
                </div>
                
                <div class="footer">
                    <p style="margin: 0;">This is an automated daily report from Email Health Monitoring Platform</p>
                    <p style="margin: 5px 0 0 0;">Generated at """ + now_utc().strftime('%Y-%m-%d %H:%M:%S UTC') + """</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html


# Global daily report generator instance
daily_report_generator = DailyReportGenerator()
