"""
Supabase database client wrapper
"""
from supabase import create_client, Client
from typing import Optional, Dict, List, Any
from datetime import datetime
from config import settings
import logging

logger = logging.getLogger(__name__)


class DatabaseClient:
    """Wrapper for Supabase client with helper methods"""
    
    def __init__(self):
        self.client: Client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_SERVICE_ROLE_KEY  # Use service role for backend
        )
    
    async def get_active_domains(self) -> List[Dict]:
        """Get all active domains"""
        try:
            response = self.client.table('domains').select('*').eq('active', True).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error fetching active domains: {e}")
            return []
    
    async def get_active_mailboxes(self) -> List[Dict]:
        """Get all active mailboxes"""
        try:
            response = self.client.table('mailboxes').select('*').eq('active', True).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error fetching active mailboxes: {e}")
            return []
    
    async def get_mailboxes_by_domain(self, domain_id: str) -> List[Dict]:
        """Get all mailboxes for a specific domain"""
        try:
            response = self.client.table('mailboxes').select('*').eq('domain_id', domain_id).eq('active', True).execute()
            return response.data
        except Exception as e:
            logger.error(f"Error fetching mailboxes for domain {domain_id}: {e}")
            return []
    
    async def get_sending_ips(self, domain_id: str) -> List[str]:
        """Get sending IPs for a domain"""
        try:
            response = self.client.table('domains').select('sending_ips').eq('id', domain_id).single().execute()
            return response.data.get('sending_ips', [])
        except Exception as e:
            logger.error(f"Error fetching sending IPs for domain {domain_id}: {e}")
            return []
    
    async def get_dkim_selectors(self, domain_id: str) -> List[str]:
        """Get DKIM selectors for a domain"""
        try:
            response = self.client.table('domains').select('dkim_selectors').eq('id', domain_id).single().execute()
            return response.data.get('dkim_selectors', ['default', 'google', 'k1'])
        except Exception as e:
            logger.error(f"Error fetching DKIM selectors for domain {domain_id}: {e}")
            return ['default', 'google', 'k1']
    
    async def store_events(self, events: List[Dict]) -> bool:
        """Store multiple events"""
        if not events:
            return True
        
        try:
            self.client.table('events').insert(events).execute()
            return True
        except Exception as e:
            logger.error(f"Error storing events: {e}")
            return False
    
    async def get_events(
        self,
        organization_id: Optional[str] = None,
        domain_id: Optional[str] = None,
        mailbox_id: Optional[str] = None,
        event_type: Optional[str] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        state: Optional[str] = None,
        limit: int = 1000
    ) -> List[Dict]:
        """Get events with filters"""
        try:
            query = self.client.table('events').select('*')
            
            if organization_id:
                query = query.eq('organization_id', organization_id)
            if domain_id:
                query = query.eq('domain_id', domain_id)
            if mailbox_id:
                query = query.eq('mailbox_id', mailbox_id)
            if event_type:
                query = query.eq('event_type', event_type)
            if state:
                query = query.eq('state', state)
            if since:
                query = query.gte('timestamp', since.isoformat())
            if until:
                query = query.lte('timestamp', until.isoformat())
            
            query = query.order('timestamp', desc=True).limit(limit)
            
            response = query.execute()
            return response.data
        except Exception as e:
            logger.error(f"Error fetching events: {e}")
            return []
    
    async def create_scan_record(self) -> Optional[str]:
        """Create a new scan record"""
        try:
            response = self.client.table('scans').insert({
                'status': 'RUNNING',
                'started_at': datetime.utcnow().isoformat()
            }).execute()
            return response.data[0]['id']
        except Exception as e:
            logger.error(f"Error creating scan record: {e}")
            return None
    
    async def update_scan_record(self, scan_id: str, data: Dict) -> bool:
        """Update scan record"""
        try:
            self.client.table('scans').update(data).eq('id', scan_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating scan record {scan_id}: {e}")
            return False
    
    async def get_configuration(self, key: str, organization_id: Optional[str] = None) -> Optional[Any]:
        """Get configuration value"""
        try:
            query = self.client.table('configuration').select('value').eq('key', key)
            
            if organization_id:
                query = query.eq('organization_id', organization_id)
            
            response = query.single().execute()
            return response.data.get('value')
        except Exception as e:
            logger.debug(f"Configuration key {key} not found: {e}")
            return None
    
    async def create_incident(self, incident_data: Dict) -> Optional[str]:
        """Create a new incident"""
        try:
            response = self.client.table('incidents').insert(incident_data).execute()
            return response.data[0]['id']
        except Exception as e:
            logger.error(f"Error creating incident: {e}")
            return None
    
    async def update_incident(self, incident_id: str, data: Dict) -> bool:
        """Update incident"""
        try:
            self.client.table('incidents').update(data).eq('id', incident_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating incident {incident_id}: {e}")
            return False
    
    async def get_open_incidents(
        self,
        organization_id: Optional[str] = None,
        domain_id: Optional[str] = None,
        mailbox_id: Optional[str] = None
    ) -> List[Dict]:
        """Get open incidents"""
        try:
            query = self.client.table('incidents').select('*').eq('state', 'OPEN')
            
            if organization_id:
                query = query.eq('organization_id', organization_id)
            if domain_id:
                query = query.eq('domain_id', domain_id)
            if mailbox_id:
                query = query.eq('mailbox_id', mailbox_id)
            
            response = query.execute()
            return response.data
        except Exception as e:
            logger.error(f"Error fetching open incidents: {e}")
            return []
    
    async def store_health_score(self, health_data: Dict) -> bool:
        """Store health score"""
        try:
            self.client.table('health_scores').insert(health_data).execute()
            return True
        except Exception as e:
            logger.error(f"Error storing health score: {e}")
            return False
    
    async def update_entity_health(
        self,
        entity_type: str,  # 'domain' or 'mailbox'
        entity_id: str,
        health_score: int,
        health_trend: str
    ) -> bool:
        """Update cached health score on domain/mailbox"""
        try:
            table = 'domains' if entity_type == 'domain' else 'mailboxes'
            self.client.table(table).update({
                'current_health_score': health_score,
                'last_health_computed_at': datetime.utcnow().isoformat(),
                'health_trend': health_trend
            }).eq('id', entity_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating {entity_type} health for {entity_id}: {e}")
            return False
    
    async def store_metric(self, metric_type: str, data: Dict, value: Optional[float] = None) -> bool:
        """Store system metric"""
        try:
            self.client.table('system_metrics').insert({
                'metric_type': metric_type,
                'timestamp': datetime.utcnow().isoformat(),
                'value': value,
                'data': data
            }).execute()
            return True
        except Exception as e:
            logger.error(f"Error storing metric: {e}")
            return False
    
    async def create_alert(self, alert_data: Dict) -> Optional[str]:
        """Create alert record"""
        try:
            response = self.client.table('alerts').insert(alert_data).execute()
            return response.data[0]['id']
        except Exception as e:
            logger.error(f"Error creating alert: {e}")
            return None
    
    async def update_alert(self, alert_id: str, data: Dict) -> bool:
        """Update alert record"""
        try:
            self.client.table('alerts').update(data).eq('id', alert_id).execute()
            return True
        except Exception as e:
            logger.error(f"Error updating alert {alert_id}: {e}")
            return False


# Global database client instance
db = DatabaseClient()
