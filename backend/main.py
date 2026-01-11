"""
Main entry point for Email & Domain Health Monitoring Platform
Runs scan orchestrator on schedule with full integration
"""
import asyncio
import logging
import sys
from datetime import datetime
from config import settings
from utils.timezone import now_utc
from scanners.auth_scanner import AuthScanner
from scanners.blocklist_scanner import BlocklistScanner
from scanners.imap_scanner import IMAPScanner
from engines.health_engine import health_engine
from engines.event_processor import event_processor
from engines.incident_manager import incident_manager
from alerting.alert_engine import alert_engine
from alerting.daily_report import daily_report_generator
from utils.db import db
from utils.metrics import metrics

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('monitor.log')
    ]
)

logger = logging.getLogger(__name__)


class FullOrchestrator:
    """Complete scan orchestrator with all components integrated"""
    
    def __init__(self):
        self.auth_scanner = AuthScanner()
        self.blocklist_scanner = BlocklistScanner()
        self.imap_scanner = IMAPScanner()
    
    async def run_scan_cycle(self):
        """Execute one complete scan cycle"""
        logger.info("=" * 60)
        logger.info(f"Starting scan cycle at {now_utc().isoformat()}")
        logger.info("=" * 60)
        
        scan_id = await db.create_scan_record()
        start_time = now_utc()
        
        results = {
            'scan_id': scan_id,
            'started_at': start_time,
            'domains_scanned': 0,
            'mailboxes_scanned': 0,
            'events_generated': 0,
            'incidents_created': 0,
            'alerts_sent': 0,
            'errors': []
        }
        
        try:
            # 1. Scan domains (auth + blocklist)
            logger.info("Phase 1: Scanning domains...")
            domains = await db.get_active_domains()
            logger.info(f"Found {len(domains)} active domains")
            
            for domain in domains:
                try:
                    await self.scan_domain(scan_id, domain)
                    results['domains_scanned'] += 1
                except Exception as e:
                    logger.error(f"Error scanning domain {domain['domain']}: {e}")
                    results['errors'].append({
                        'domain': domain['domain'],
                        'error': str(e)
                    })
            
            # 2. Scan mailboxes (IMAP)
            logger.info("Phase 2: Scanning mailboxes...")
            mailboxes = await db.get_active_mailboxes()
            logger.info(f"Found {len(mailboxes)} active mailboxes")
            
            for mailbox in mailboxes:
                try:
                    await self.scan_mailbox(scan_id, mailbox)
                    results['mailboxes_scanned'] += 1
                except Exception as e:
                    logger.error(f"Error scanning mailbox {mailbox['email']}: {e}")
                    results['errors'].append({
                        'mailbox': mailbox['email'],
                        'error': str(e)
                    })
            
            # 3. Check for auto-resolutions
            logger.info("Phase 3: Checking for auto-resolutions...")
            await event_processor.check_resolutions()
            
            # 4. Compute health scores
            logger.info("Phase 4: Computing health scores...")
            for domain in domains:
                try:
                    await health_engine.compute_domain_health(
                        domain['id'],
                        domain['organization_id']
                    )
                except Exception as e:
                    logger.error(f"Error computing health for domain {domain['domain']}: {e}")
            
            for mailbox in mailboxes:
                try:
                    await health_engine.compute_mailbox_health(
                        mailbox['id'],
                        mailbox['organization_id']
                    )
                except Exception as e:
                    logger.error(f"Error computing health for mailbox {mailbox['email']}: {e}")
            
            # 5. Process incidents and send alerts
            logger.info("Phase 5: Processing incidents and alerts...")
            open_incidents = await db.get_open_incidents()
            for incident in open_incidents:
                if not incident.get('alert_sent'):
                    try:
                        await alert_engine.process_incident(incident)
                        results['alerts_sent'] += 1
                    except Exception as e:
                        logger.error(f"Error processing incident {incident['id']}: {e}")
            
            # 6. Check if daily report should be sent
            logger.info("Phase 6: Checking daily report...")
            if await daily_report_generator.should_generate_report():
                try:
                    await daily_report_generator.generate_and_send_report()
                except Exception as e:
                    logger.error(f"Error generating daily report: {e}")
            
            # Update scan record
            completed_at = now_utc()
            duration = (completed_at - start_time).total_seconds()
            
            await db.update_scan_record(scan_id, {
                'status': 'COMPLETED' if not results['errors'] else 'PARTIAL_SUCCESS',
                'completed_at': completed_at.isoformat(),
                'duration_seconds': duration,
                'domains_scanned': results['domains_scanned'],
                'mailboxes_scanned': results['mailboxes_scanned'],
                'events_generated': results['events_generated'],
                'errors': results['errors']
            })
            
            # Emit metrics
            await metrics.record_scan_completed(
                duration,
                results['domains_scanned'],
                results['mailboxes_scanned'],
                results['events_generated'],
                len(results['errors'])
            )
            
            logger.info("=" * 60)
            logger.info(f"Scan completed in {duration:.2f}s")
            logger.info(f"  Domains scanned: {results['domains_scanned']}")
            logger.info(f"  Mailboxes scanned: {results['mailboxes_scanned']}")
            logger.info(f"  Events generated: {results['events_generated']}")
            logger.info(f"  Incidents created: {results['incidents_created']}")
            logger.info(f"  Alerts sent: {results['alerts_sent']}")
            logger.info(f"  Errors: {len(results['errors'])}")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Scan cycle failed: {e}")
            await metrics.record_scan_failed(str(e))
            raise
    
    async def scan_domain(self, scan_id: str, domain: Dict):
        """Scan a single domain"""
        logger.info(f"Scanning domain: {domain['domain']}")
        
        raw_events = []
        
        # Auth scan
        try:
            dkim_selectors = domain.get('dkim_selectors', ['default', 'google', 'k1'])
            auth_events = await self.auth_scanner.scan_domain(
                domain['domain'],
                dkim_selectors
            )
            raw_events.extend(auth_events)
            logger.info(f"  Auth scan: {len(auth_events)} events")
        except Exception as e:
            logger.error(f"  Auth scan failed: {e}")
        
        # Blocklist scan
        try:
            sending_ips = domain.get('sending_ips', [])
            if sending_ips:
                for ip in sending_ips:
                    bl_events = await self.blocklist_scanner.scan_ip(str(ip))
                    raw_events.extend(bl_events)
                logger.info(f"  Blocklist scan: {len(sending_ips)} IPs checked")
            else:
                logger.warning(f"  No sending IPs configured for {domain['domain']}")
        except Exception as e:
            logger.error(f"  Blocklist scan failed: {e}")
        
        # Process events
        if raw_events:
            # Add metadata
            for event in raw_events:
                event['domain_id'] = domain['id']
                event['organization_id'] = domain['organization_id']
                event['scan_id'] = scan_id
            
            # Process with deduplication
            processed_events = await event_processor.process_events(raw_events)
            
            # Store events
            await db.store_events(processed_events)
            
            # Create/update incidents
            for event in processed_events:
                if event.get('id'):  # Event was stored
                    incident_id = await incident_manager.process_event(event)
                    if incident_id:
                        logger.info(f"  Created/updated incident: {incident_id}")
            
            logger.info(f"  Stored {len(processed_events)} events")
    
    async def scan_mailbox(self, scan_id: str, mailbox: Dict):
        """Scan a single mailbox"""
        logger.info(f"Scanning mailbox: {mailbox['email']}")
        
        try:
            # IMAP scan
            raw_events = await self.imap_scanner.scan_mailbox(mailbox)
            
            if raw_events:
                # Add metadata
                for event in raw_events:
                    event['mailbox_id'] = mailbox['id']
                    event['domain_id'] = mailbox.get('domain_id')
                    event['organization_id'] = mailbox['organization_id']
                    event['scan_id'] = scan_id
                
                # Process with deduplication
                processed_events = await event_processor.process_events(raw_events)
                
                # Store events
                await db.store_events(processed_events)
                
                # Create/update incidents
                for event in processed_events:
                    if event.get('id'):
                        incident_id = await incident_manager.process_event(event)
                        if incident_id:
                            logger.info(f"  Created/updated incident: {incident_id}")
                
                logger.info(f"  Stored {len(processed_events)} events")
        
        except Exception as e:
            logger.error(f"  IMAP scan failed: {e}")
            raise


async def main():
    """Main entry point"""
    logger.info("=" * 60)
    logger.info("Email & Domain Health Monitoring Platform")
    logger.info("=" * 60)
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Scan interval: {settings.SCAN_INTERVAL_MINUTES} minutes")
    logger.info(f"Daily report time: {settings.DAILY_REPORT_TIME_UTC} UTC")
    logger.info(f"Alert recipients: {', '.join(settings.alert_recipients_list)}")
    logger.info("=" * 60)
    
    orchestrator = FullOrchestrator()
    
    # Run once for testing
    if '--run-once' in sys.argv:
        logger.info("Running single scan cycle (--run-once mode)")
        await orchestrator.run_scan_cycle()
        return
    
    # Continuous mode
    logger.info("Starting continuous monitoring...")
    while True:
        try:
            await orchestrator.run_scan_cycle()
        except Exception as e:
            logger.error(f"Scan cycle error: {e}")
        
        # Wait for next cycle
        wait_seconds = settings.SCAN_INTERVAL_MINUTES * 60
        logger.info(f"Waiting {settings.SCAN_INTERVAL_MINUTES} minutes until next scan...")
        await asyncio.sleep(wait_seconds)


if __name__ == "__main__":
    asyncio.run(main())
