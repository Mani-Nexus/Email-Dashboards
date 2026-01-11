"""
Event Processor - Deduplication and lifecycle management
"""
from typing import List, Dict, Optional
import hashlib
import json
from datetime import datetime, timedelta
from utils.db import db
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class EventProcessor:
    """Process events with deduplication and lifecycle management"""
    
    def __init__(self):
        pass
    
    async def process_events(self, events: List[Dict]) -> List[Dict]:
        """
        Process events with deduplication and lifecycle tracking
        
        Args:
            events: List of raw events
        
        Returns:
            List of processed events ready for storage
        """
        processed = []
        
        for event in events:
            # Generate fingerprint for deduplication
            fingerprint = self._generate_fingerprint(event)
            event['fingerprint'] = fingerprint
            
            # Check if event already exists
            existing = await self._find_existing_event(fingerprint, event)
            
            if existing:
                # Event is ongoing - update last_seen_at
                await self._update_existing_event(existing['id'], event)
                event['state'] = 'ONGOING'
                event['first_seen_at'] = existing['first_seen_at']
                event['last_seen_at'] = now_utc().isoformat()
            else:
                # New event
                event['state'] = 'NEW'
                event['first_seen_at'] = now_utc().isoformat()
                event['last_seen_at'] = now_utc().isoformat()
            
            processed.append(event)
        
        return processed
    
    async def check_resolutions(self):
        """Check for events that should be marked as resolved"""
        # Get all ongoing events
        ongoing_events = await db.client.table('events').select('*').eq('state', 'ONGOING').execute()
        
        for event in ongoing_events.data:
            # Check if event hasn't been seen recently (24 hours)
            last_seen = datetime.fromisoformat(event['last_seen_at'].replace('Z', '+00:00'))
            age_hours = (now_utc() - last_seen).total_seconds() / 3600
            
            if age_hours > 24:
                # Mark as resolved
                await db.client.table('events').update({
                    'state': 'RESOLVED',
                    'resolved_at': now_utc().isoformat()
                }).eq('id', event['id']).execute()
                
                logger.info(f"Auto-resolved event {event['id']} (type: {event['event_type']})")
    
    def _generate_fingerprint(self, event: Dict) -> str:
        """
        Generate unique fingerprint for event deduplication
        
        Fingerprint based on:
        - Event type
        - Entity (domain_id or mailbox_id)
        - Key data fields (varies by event type)
        """
        components = [
            event['event_type'],
            str(event.get('domain_id', '')),
            str(event.get('mailbox_id', ''))
        ]
        
        # Add event-type-specific data
        event_type = event['event_type']
        data = event.get('data', {})
        
        if event_type == 'AUTH_SPF_CHECK':
            components.append(data.get('domain', ''))
            components.append(str(data.get('valid', False)))
        
        elif event_type == 'AUTH_DKIM_CHECK':
            components.append(data.get('domain', ''))
            components.append(data.get('selector', ''))
            components.append(str(data.get('valid', False)))
        
        elif event_type == 'AUTH_DMARC_CHECK':
            components.append(data.get('domain', ''))
            components.append(data.get('policy', ''))
        
        elif event_type == 'BLOCKLIST_CHECK':
            components.append(data.get('ip', ''))
            components.append(data.get('blocklist', ''))
            components.append(str(data.get('listed', False)))
        
        elif event_type == 'PROVIDER_WARNING':
            components.append(data.get('type', ''))
            components.append(data.get('subject', ''))
        
        elif event_type == 'BOUNCE_DETECTED':
            components.append(data.get('bounce_type', ''))
            components.append(data.get('recipient', ''))
        
        elif event_type == 'IMAP_CONNECTION':
            components.append(data.get('status', ''))
        
        # Generate SHA256 hash
        fingerprint_str = '|'.join(components)
        return hashlib.sha256(fingerprint_str.encode()).hexdigest()
    
    async def _find_existing_event(self, fingerprint: str, event: Dict) -> Optional[Dict]:
        """Find existing event with same fingerprint"""
        try:
            # Look for events with same fingerprint in last 48 hours
            cutoff = (now_utc() - timedelta(hours=48)).isoformat()
            
            result = await db.client.table('events').select('*').eq(
                'fingerprint', fingerprint
            ).gte('timestamp', cutoff).order('timestamp', desc=True).limit(1).execute()
            
            if result.data:
                return result.data[0]
        except Exception as e:
            logger.error(f"Error finding existing event: {e}")
        
        return None
    
    async def _update_existing_event(self, event_id: str, new_event: Dict):
        """Update existing event's last_seen_at"""
        try:
            await db.client.table('events').update({
                'last_seen_at': now_utc().isoformat(),
                'state': 'ONGOING'
            }).eq('id', event_id).execute()
        except Exception as e:
            logger.error(f"Error updating existing event: {e}")


# Global event processor instance
event_processor = EventProcessor()
