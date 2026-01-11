"""
Health Scoring Engine
Computes mailbox and domain health scores (0-100)
"""
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from utils.db import db
from utils.timezone import now_utc
from utils.metrics import metrics
import logging

logger = logging.getLogger(__name__)


class HealthEngine:
    """Compute health scores for mailboxes and domains"""
    
    def __init__(self, window_hours: int = 24):
        self.window_hours = window_hours
    
    async def compute_mailbox_health(self, mailbox_id: str, organization_id: str) -> Dict:
        """
        Compute mailbox health score (0-100)
        
        Components:
        - IMAP Access Health (20%)
        - Provider Warnings (25%)
        - Bounce/NDR Rate (30%)
        - Spam Folder Drift (25%)
        """
        cutoff = now_utc() - timedelta(hours=self.window_hours)
        
        # Fetch events in window
        events = await db.get_events(
            mailbox_id=mailbox_id,
            since=cutoff
        )
        
        if not events:
            return {
                'score': 100,
                'confidence': 'LOW',
                'breakdown': {
                    'imap_health': 100,
                    'provider_warnings': 100,
                    'bounce_rate': 100,
                    'spam_drift': 100
                },
                'message': 'No data in window'
            }
        
        # Component scores
        imap_score = self._compute_imap_health(events)
        warning_score = self._compute_warning_score(events)
        bounce_score = self._compute_bounce_score(events)
        drift_score = self._compute_drift_score(events)
        
        # Weighted average
        health = (
            imap_score * 0.20 +
            warning_score * 0.25 +
            bounce_score * 0.30 +
            drift_score * 0.25
        )
        
        # Confidence based on data volume
        confidence = self._calculate_confidence(events)
        
        result = {
            'score': int(health),
            'confidence': confidence,
            'breakdown': {
                'imap_health': round(imap_score, 1),
                'provider_warnings': round(warning_score, 1),
                'bounce_rate': round(bounce_score, 1),
                'spam_drift': round(drift_score, 1)
            }
        }
        
        # Store health score
        await db.store_health_score({
            'organization_id': organization_id,
            'mailbox_id': mailbox_id,
            'score': result['score'],
            'breakdown': result['breakdown'],
            'confidence': confidence,
            'computed_at': now_utc().isoformat()
        })
        
        # Update cached health on mailbox
        trend = await self._calculate_trend(mailbox_id, result['score'])
        await db.update_entity_health('mailbox', mailbox_id, result['score'], trend)
        
        # Emit metric
        await metrics.record_health_score_computed('mailbox', result['score'], confidence)
        
        return result
    
    async def compute_domain_health(self, domain_id: str, organization_id: str) -> Dict:
        """
        Compute domain health score (0-100)
        
        Components:
        - Authentication Health (40%)
        - Blocklist Health (30%)
        - Aggregate Mailbox Health (30%)
        
        Note: Uses MIN (most conservative) - single critical failure tanks score
        """
        cutoff = now_utc() - timedelta(hours=self.window_hours)
        
        # Fetch events
        events = await db.get_events(
            domain_id=domain_id,
            since=cutoff
        )
        
        # Component scores
        auth_score = self._compute_auth_health(events)
        blocklist_score = self._compute_blocklist_health(events)
        mailbox_score = await self._compute_aggregate_mailbox_health(domain_id)
        
        # Domain health is minimum (most conservative)
        # A single critical failure should tank the score
        weighted_scores = [
            auth_score * 0.40,
            blocklist_score * 0.30,
            mailbox_score * 0.30
        ]
        
        health = min(weighted_scores) if weighted_scores else 100
        
        result = {
            'score': int(health),
            'breakdown': {
                'auth_health': round(auth_score, 1),
                'blocklist_health': round(blocklist_score, 1),
                'mailbox_health': round(mailbox_score, 1)
            }
        }
        
        # Store health score
        await db.store_health_score({
            'organization_id': organization_id,
            'domain_id': domain_id,
            'score': result['score'],
            'breakdown': result['breakdown'],
            'confidence': 'HIGH',
            'computed_at': now_utc().isoformat()
        })
        
        # Update cached health
        trend = await self._calculate_trend(domain_id, result['score'], entity_type='domain')
        await db.update_entity_health('domain', domain_id, result['score'], trend)
        
        # Emit metric
        await metrics.record_health_score_computed('domain', result['score'], 'HIGH')
        
        return result
    
    def _compute_imap_health(self, events: List[Dict]) -> float:
        """100 if all connections succeed, 0 if all fail"""
        connection_events = [e for e in events if e['event_type'] == 'IMAP_CONNECTION']
        
        if not connection_events:
            return 100.0  # No data = assume healthy
        
        success_count = sum(1 for e in connection_events if e['data'].get('status') == 'SUCCESS')
        return (success_count / len(connection_events)) * 100
    
    def _compute_warning_score(self, events: List[Dict]) -> float:
        """Deduct points for provider warnings"""
        warnings = [e for e in events if e['event_type'] == 'PROVIDER_WARNING']
        
        if not warnings:
            return 100.0
        
        # Severity-weighted deduction
        deduction = 0
        for w in warnings:
            severity = w.get('severity', 'LOW')
            if severity == 'CRITICAL':
                deduction += 30
            elif severity == 'HIGH':
                deduction += 20
            elif severity == 'MEDIUM':
                deduction += 10
            else:
                deduction += 5
        
        return max(0, 100 - deduction)
    
    def _compute_bounce_score(self, events: List[Dict]) -> float:
        """Density-based bounce scoring"""
        bounces = [e for e in events if e['event_type'] == 'BOUNCE_DETECTED']
        
        if not bounces:
            return 100.0
        
        # Classify bounces
        hard_bounces = sum(1 for b in bounces if b['data'].get('bounce_type') == 'HARD_BOUNCE')
        reputation_blocks = sum(1 for b in bounces if b['data'].get('bounce_type') == 'REPUTATION_BLOCK')
        policy_blocks = sum(1 for b in bounces if b['data'].get('bounce_type') == 'POLICY_BLOCK')
        
        # Weighted deduction
        deduction = (
            hard_bounces * 5 +
            reputation_blocks * 15 +
            policy_blocks * 10
        )
        
        return max(0, 100 - deduction)
    
    def _compute_drift_score(self, events: List[Dict]) -> float:
        """Measure inbox → spam drift"""
        placements = [e for e in events if e['event_type'] == 'MESSAGE_FOLDER_PLACEMENT']
        
        if not placements:
            return 100.0
        
        spam_count = sum(1 for p in placements if p['data'].get('folder') == 'spam')
        spam_rate = spam_count / len(placements)
        
        # Exponential penalty for spam drift
        if spam_rate > 0.5:
            return 0
        elif spam_rate > 0.3:
            return 30
        elif spam_rate > 0.1:
            return 60
        else:
            return max(0, 100 - (spam_rate * 100))
    
    def _compute_auth_health(self, events: List[Dict]) -> float:
        """SPF + DKIM + DMARC health"""
        auth_events = [e for e in events if e['event_type'].startswith('AUTH_')]
        
        if not auth_events:
            return 100.0
        
        # Latest check for each type
        latest_spf = self._get_latest(auth_events, 'AUTH_SPF_CHECK')
        latest_dkim = self._get_latest(auth_events, 'AUTH_DKIM_CHECK')
        latest_dmarc = self._get_latest(auth_events, 'AUTH_DMARC_CHECK')
        
        spf_score = 100 if latest_spf and latest_spf['data'].get('valid') else 0
        dkim_score = 100 if latest_dkim and latest_dkim['data'].get('valid') else 0
        dmarc_score = self._score_dmarc(latest_dmarc)
        
        return (spf_score + dkim_score + dmarc_score) / 3
    
    def _score_dmarc(self, event: Optional[Dict]) -> float:
        """Score DMARC policy"""
        if not event or event['data'].get('status') == 'MISSING':
            return 0
        
        policy = event['data'].get('policy', 'none')
        
        if policy == 'reject':
            return 100
        elif policy == 'quarantine':
            return 70
        elif policy == 'none':
            return 40
        else:
            return 0
    
    def _compute_blocklist_health(self, events: List[Dict]) -> float:
        """Any blocklist hit = 0 score"""
        blocklist_events = [e for e in events if e['event_type'] == 'BLOCKLIST_CHECK']
        
        if not blocklist_events:
            return 100.0
        
        # Check latest status for each blocklist
        listings = [e for e in blocklist_events if e['data'].get('listed') == True]
        
        if listings:
            return 0  # Critical failure
        else:
            return 100
    
    async def _compute_aggregate_mailbox_health(self, domain_id: str) -> float:
        """Average health of all mailboxes under this domain"""
        mailboxes = await db.get_mailboxes_by_domain(domain_id)
        
        if not mailboxes:
            return 100.0
        
        scores = []
        for mb in mailboxes:
            # Use cached health score if recent
            if mb.get('current_health_score') is not None:
                last_computed = mb.get('last_health_computed_at')
                if last_computed:
                    last_computed_dt = datetime.fromisoformat(last_computed.replace('Z', '+00:00'))
                    age_hours = (now_utc() - last_computed_dt).total_seconds() / 3600
                    if age_hours < 1:  # Use cached if less than 1 hour old
                        scores.append(mb['current_health_score'])
                        continue
            
            # Compute fresh if no cache
            mb_health = await self.compute_mailbox_health(mb['id'], mb['organization_id'])
            scores.append(mb_health['score'])
        
        return sum(scores) / len(scores) if scores else 100.0
    
    def _get_latest(self, events: List[Dict], event_type: str) -> Optional[Dict]:
        """Get latest event of specific type"""
        filtered = [e for e in events if e['event_type'] == event_type]
        if not filtered:
            return None
        return max(filtered, key=lambda e: e['timestamp'])
    
    def _calculate_confidence(self, events: List[Dict]) -> str:
        """Confidence based on data volume"""
        if len(events) > 100:
            return 'HIGH'
        elif len(events) > 20:
            return 'MEDIUM'
        else:
            return 'LOW'
    
    async def _calculate_trend(
        self,
        entity_id: str,
        current_score: int,
        entity_type: str = 'mailbox'
    ) -> str:
        """Calculate health trend"""
        # Get previous score
        table = 'health_scores'
        field = f'{entity_type}_id'
        
        try:
            # Get last 2 scores
            from utils.db import db
            scores = await db.client.table(table).select('score').eq(field, entity_id).order('computed_at', desc=True).limit(2).execute()
            
            if len(scores.data) < 2:
                return 'STABLE'
            
            previous_score = scores.data[1]['score']
            
            diff = current_score - previous_score
            
            if diff > 5:
                return 'IMPROVING'
            elif diff < -5:
                return 'DEGRADING'
            else:
                return 'STABLE'
        except:
            return 'STABLE'


# Global health engine instance
health_engine = HealthEngine()
