"""
Incident Manager - Group events into incidents with state machine
"""
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from utils.db import db
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class IncidentManager:
    """Manage incidents with state machine and auto-resolution"""
    
    # Incident type mappings from event types
    INCIDENT_MAPPINGS = {
        'AUTH_SPF_CHECK': {
            'condition': lambda e: not e['data'].get('valid'),
            'type': 'AUTH_FAILURE_SPF',
            'title_template': 'SPF Authentication Failure: {domain}',
            'severity': 'HIGH'
        },
        'AUTH_DKIM_CHECK': {
            'condition': lambda e: not e['data'].get('valid'),
            'type': 'AUTH_FAILURE_DKIM',
            'title_template': 'DKIM Authentication Failure: {domain} (selector: {selector})',
            'severity': 'HIGH'
        },
        'AUTH_DMARC_CHECK': {
            'condition': lambda e: e['data'].get('status') == 'MISSING',
            'type': 'AUTH_FAILURE_DMARC',
            'title_template': 'DMARC Record Missing: {domain}',
            'severity': 'CRITICAL'
        },
        'BLOCKLIST_CHECK': {
            'condition': lambda e: e['data'].get('listed') == True,
            'type': 'BLOCKLIST_LISTING',
            'title_template': 'IP Listed on {blocklist}: {ip}',
            'severity': 'CRITICAL'
        },
        'PROVIDER_WARNING': {
            'condition': lambda e: e['severity'] in ['HIGH', 'CRITICAL'],
            'type': 'PROVIDER_WARNING',
            'title_template': 'Provider Warning: {message}',
            'severity': lambda e: e['severity']
        },
        'BOUNCE_DETECTED': {
            'condition': lambda e: e['data'].get('bounce_type') in ['REPUTATION_BLOCK', 'POLICY_BLOCK'],
            'type': 'REPUTATION_ISSUE',
            'title_template': 'Reputation Block Detected: {bounce_type}',
            'severity': 'CRITICAL'
        },
        'IMAP_CONNECTION': {
            'condition': lambda e: e['data'].get('status') == 'FAILED',
            'type': 'IMAP_CONNECTION_FAILURE',
            'title_template': 'IMAP Connection Failed: {email}',
            'severity': 'HIGH'
        }
    }
    
    async def process_event(self, event: Dict) -> Optional[str]:
        """
        Process event and create/update incident if needed
        
        Args:
            event: Event dictionary
        
        Returns:
            Incident ID if created/updated, None otherwise
        """
        event_type = event['event_type']
        
        # Check if this event type should create an incident
        if event_type not in self.INCIDENT_MAPPINGS:
            return None
        
        mapping = self.INCIDENT_MAPPINGS[event_type]
        
        # Check condition
        if not mapping['condition'](event):
            # Event is not an issue - check if we should resolve existing incident
            await self._check_auto_resolution(event)
            return None
        
        # Event is an issue - create or update incident
        incident_type = mapping['type']
        
        # Check for existing open incident of this type
        existing = await self._find_open_incident(
            incident_type,
            event.get('domain_id'),
            event.get('mailbox_id')
        )
        
        if existing:
            # Update existing incident
            await self._update_incident(existing['id'], event)
            return existing['id']
        else:
            # Create new incident
            incident_id = await self._create_incident(event, mapping)
            return incident_id
    
    async def _find_open_incident(
        self,
        incident_type: str,
        domain_id: Optional[str],
        mailbox_id: Optional[str]
    ) -> Optional[Dict]:
        """Find existing open incident"""
        try:
            query = db.client.table('incidents').select('*').eq('incident_type', incident_type).eq('state', 'OPEN')
            
            if domain_id:
                query = query.eq('domain_id', domain_id)
            if mailbox_id:
                query = query.eq('mailbox_id', mailbox_id)
            
            result = query.order('created_at', desc=True).limit(1).execute()
            
            if result.data:
                return result.data[0]
        except Exception as e:
            logger.error(f"Error finding open incident: {e}")
        
        return None
    
    async def _create_incident(self, event: Dict, mapping: Dict) -> Optional[str]:
        """Create new incident"""
        try:
            # Generate title from template
            title = mapping['title_template'].format(**event['data'])
            
            # Get severity (can be static or dynamic)
            severity = mapping['severity']
            if callable(severity):
                severity = severity(event)
            
            # Create description
            description = self._generate_description(event)
            
            incident_data = {
                'incident_type': mapping['type'],
                'severity': severity,
                'title': title,
                'description': description,
                'organization_id': event.get('organization_id'),
                'domain_id': event.get('domain_id'),
                'mailbox_id': event.get('mailbox_id'),
                'state': 'OPEN',
                'created_at': now_utc().isoformat(),
                'updated_at': now_utc().isoformat()
            }
            
            incident_id = await db.create_incident(incident_data)
            
            if incident_id:
                # Link event to incident
                await db.client.table('events').update({
                    'incident_id': incident_id
                }).eq('id', event['id']).execute()
                
                logger.info(f"Created incident {incident_id}: {title}")
            
            return incident_id
            
        except Exception as e:
            logger.error(f"Error creating incident: {e}")
            return None
    
    async def _update_incident(self, incident_id: str, event: Dict):
        """Update existing incident"""
        try:
            # Link event to incident
            await db.client.table('events').update({
                'incident_id': incident_id
            }).eq('id', event['id']).execute()
            
            # Update incident timestamp
            await db.update_incident(incident_id, {
                'updated_at': now_utc().isoformat()
            })
            
        except Exception as e:
            logger.error(f"Error updating incident: {e}")
    
    async def _check_auto_resolution(self, event: Dict):
        """Check if event indicates an incident should be auto-resolved"""
        event_type = event['event_type']
        
        # Find related open incidents
        incident_type = None
        
        if event_type == 'AUTH_SPF_CHECK' and event['data'].get('valid'):
            incident_type = 'AUTH_FAILURE_SPF'
        elif event_type == 'AUTH_DKIM_CHECK' and event['data'].get('valid'):
            incident_type = 'AUTH_FAILURE_DKIM'
        elif event_type == 'AUTH_DMARC_CHECK' and event['data'].get('status') == 'PRESENT':
            incident_type = 'AUTH_FAILURE_DMARC'
        elif event_type == 'BLOCKLIST_CHECK' and event['data'].get('listed') == False:
            incident_type = 'BLOCKLIST_LISTING'
        elif event_type == 'IMAP_CONNECTION' and event['data'].get('status') == 'SUCCESS':
            incident_type = 'IMAP_CONNECTION_FAILURE'
        
        if incident_type:
            # Find and resolve related incidents
            incidents = await db.get_open_incidents(
                domain_id=event.get('domain_id'),
                mailbox_id=event.get('mailbox_id')
            )
            
            for incident in incidents:
                if incident['incident_type'] == incident_type:
                    await self._auto_resolve_incident(incident['id'])
    
    async def _auto_resolve_incident(self, incident_id: str):
        """Auto-resolve an incident"""
        try:
            await db.update_incident(incident_id, {
                'state': 'RESOLVED',
                'resolved_at': now_utc().isoformat(),
                'auto_resolved': True
            })
            
            logger.info(f"Auto-resolved incident {incident_id}")
            
        except Exception as e:
            logger.error(f"Error auto-resolving incident: {e}")
    
    def _generate_description(self, event: Dict) -> str:
        """Generate incident description from event"""
        event_type = event['event_type']
        data = event['data']
        
        if event_type.startswith('AUTH_'):
            return f"Authentication check failed. Details: {data}"
        elif event_type == 'BLOCKLIST_CHECK':
            return f"IP {data.get('ip')} is listed on {data.get('blocklist')}. This is a critical reputation issue."
        elif event_type == 'PROVIDER_WARNING':
            return f"Provider warning received: {data.get('message')}"
        elif event_type == 'BOUNCE_DETECTED':
            return f"Bounce detected: {data.get('bounce_type')}. Reason: {data.get('reason', 'Unknown')}"
        elif event_type == 'IMAP_CONNECTION':
            return f"IMAP connection failed: {data.get('error', 'Unknown error')}"
        else:
            return f"Event data: {data}"


# Global incident manager instance
incident_manager = IncidentManager()
