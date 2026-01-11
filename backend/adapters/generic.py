"""
Generic IMAP adapter for unknown providers
"""
from typing import Dict, Optional
from imapclient import IMAPClient
from email.message import EmailMessage
from adapters.base import MailProviderAdapter, ProviderWarning
import logging

logger = logging.getLogger(__name__)


class GenericIMAPAdapter(MailProviderAdapter):
    """Generic IMAP adapter for any provider"""
    
    def get_provider_name(self) -> str:
        return "generic"
    
    def get_folder_mapping(self) -> Dict[str, str]:
        """Standard IMAP folder names"""
        return {
            'inbox': 'INBOX',
            'spam': 'Spam',  # Try common variations
            'junk': 'Junk',
            'sent': 'Sent',
            'trash': 'Trash',
            'drafts': 'Drafts'
        }
    
    def connect_imap(self, credentials: Dict) -> IMAPClient:
        """Connect to generic IMAP server"""
        host = credentials.get('imap_host')
        port = credentials.get('imap_port', 993)
        use_ssl = credentials.get('imap_use_ssl', True)
        
        if not host:
            raise ValueError("imap_host is required for generic IMAP connection")
        
        try:
            client = IMAPClient(
                host,
                port=port,
                ssl=use_ssl,
                timeout=self.get_connection_timeout()
            )
            
            client.login(
                credentials['email'],
                credentials.get('password') or credentials.get('app_password')
            )
            
            logger.info(f"Connected to {host}: {credentials['email']}")
            return client
            
        except Exception as e:
            logger.error(f"Failed to connect to {host} for {credentials.get('email')}: {e}")
            raise
    
    def get_rate_limits(self) -> Dict[str, int]:
        """Conservative rate limits for unknown providers"""
        return {
            'requests_per_second': 5,
            'concurrent_connections': 5
        }
    
    def parse_provider_warnings(self, message: EmailMessage) -> Optional[ProviderWarning]:
        """Generic warning detection"""
        sender = message.get('From', '').lower()
        subject = message.get('Subject', '')
        
        # Generic postmaster/mailer-daemon detection
        if any(keyword in sender for keyword in ['postmaster@', 'mailer-daemon@', 'mail-daemon@']):
            if any(keyword in subject.lower() for keyword in ['delivery', 'failed', 'undelivered', 'bounce']):
                return ProviderWarning(
                    type='DELIVERY_ISSUE',
                    severity='MEDIUM',
                    message=f"Delivery issue: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        # Generic security/admin alerts
        if any(keyword in sender for keyword in ['noreply@', 'no-reply@', 'admin@', 'security@']):
            if any(keyword in subject.lower() for keyword in ['security', 'alert', 'warning', 'suspicious', 'unusual']):
                return ProviderWarning(
                    type='SECURITY_ALERT',
                    severity='MEDIUM',
                    message=f"Security alert: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        return None
    
    def get_severity_weights(self) -> Dict[str, float]:
        """Neutral severity weights"""
        return {
            'spam_folder_drift': 1.0,
            'bounce_rate': 1.0,
            'auth_failure': 1.0,
            'provider_warning': 1.0
        }
