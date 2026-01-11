"""
System metrics collection for self-monitoring
"""
from typing import Dict, Optional
from utils.db import db
import logging

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collect and store system metrics"""
    
    @staticmethod
    async def record_scan_completed(
        duration_seconds: float,
        domains_scanned: int,
        mailboxes_scanned: int,
        events_generated: int,
        error_count: int
    ):
        """Record scan completion metrics"""
        await db.store_metric(
            metric_type='SCAN_COMPLETED',
            value=duration_seconds,
            data={
                'duration_seconds': duration_seconds,
                'domains_scanned': domains_scanned,
                'mailboxes_scanned': mailboxes_scanned,
                'events_generated': events_generated,
                'error_count': error_count
            }
        )
    
    @staticmethod
    async def record_scan_failed(error: str):
        """Record scan failure"""
        await db.store_metric(
            metric_type='SCAN_FAILED',
            data={'error': error}
        )
    
    @staticmethod
    async def record_alert_sent(alert_type: str, severity: str, recipients_count: int):
        """Record alert sent"""
        await db.store_metric(
            metric_type='ALERT_SENT',
            value=recipients_count,
            data={
                'alert_type': alert_type,
                'severity': severity,
                'recipients_count': recipients_count
            }
        )
    
    @staticmethod
    async def record_alert_failed(alert_type: str, error: str):
        """Record alert delivery failure"""
        await db.store_metric(
            metric_type='ALERT_FAILED',
            data={
                'alert_type': alert_type,
                'error': error
            }
        )
    
    @staticmethod
    async def record_daily_report_sent(recipients_count: int):
        """Record daily report sent"""
        await db.store_metric(
            metric_type='DAILY_REPORT_SENT',
            value=recipients_count,
            data={'recipients_count': recipients_count}
        )
    
    @staticmethod
    async def record_daily_report_failed(error: str):
        """Record daily report failure"""
        await db.store_metric(
            metric_type='DAILY_REPORT_FAILED',
            data={'error': error}
        )
    
    @staticmethod
    async def record_circuit_breaker_opened(service: str):
        """Record circuit breaker opened"""
        await db.store_metric(
            metric_type='CIRCUIT_BREAKER_OPENED',
            data={'service': service}
        )
        logger.warning(f"Circuit breaker OPENED for {service}")
    
    @staticmethod
    async def record_circuit_breaker_closed(service: str):
        """Record circuit breaker closed"""
        await db.store_metric(
            metric_type='CIRCUIT_BREAKER_CLOSED',
            data={'service': service}
        )
        logger.info(f"Circuit breaker CLOSED for {service}")
    
    @staticmethod
    async def record_health_score_computed(entity_type: str, score: int, confidence: str):
        """Record health score computation"""
        await db.store_metric(
            metric_type='HEALTH_SCORE_COMPUTED',
            value=score,
            data={
                'entity_type': entity_type,
                'score': score,
                'confidence': confidence
            }
        )


# Global metrics collector instance
metrics = MetricsCollector()
