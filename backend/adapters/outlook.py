"""
Microsoft 365 / Outlook adapter
"""
from typing import Dict, Optional
from imapclient import IMAPClient
from email.message import EmailMessage
from adapters.base import MailProviderAdapter, ProviderWarning
import logging

logger = logging.getLogger(__name__)


class OutlookAdapter(MailProviderAdapter):
    """Microsoft 365 / Outlook adapter"""
    
    def get_provider_name(self) -> str:
        return "outlook"
    
    def get_folder_mapping(self) -> Dict[str, str]:
        return {
            'inbox': 'INBOX',
            'spam': 'Junk Email',
            'sent': 'Sent Items',
            'trash': 'Deleted Items',
            'drafts': 'Drafts'
        }
    
    def connect_imap(self, credentials: Dict) -> IMAPClient:
        """Connect to Outlook/O365 via IMAP"""
        host = credentials.get('imap_host', 'outlook.office365.com')
        port = credentials.get('imap_port', 993)
        
        try:
            client = IMAPClient(host, port=port, ssl=True, timeout=self.get_connection_timeout())
            
            # Standard authentication (OAuth2 can be added later)
            client.login(
                credentials['email'],
                credentials.get('app_password') or credentials.get('password')
            )
            
            logger.info(f"Connected to Outlook: {credentials['email']}")
            return client
            
        except Exception as e:
            logger.error(f"Failed to connect to Outlook for {credentials.get('email')}: {e}")
            raise
    
    def get_rate_limits(self) -> Dict[str, int]:
        """Outlook rate limits"""
        return {
            'requests_per_second': 8,
            'concurrent_connections': 10
        }
    
    def parse_provider_warnings(self, message: EmailMessage) -> Optional[ProviderWarning]:
        """Parse Outlook/Microsoft-specific warning emails"""
        sender = message.get('From', '').lower()
        subject = message.get('Subject', '')
        
        # Microsoft account team
        if 'account-security-noreply@accountprotection.microsoft.com' in sender:
            if any(keyword in subject.lower() for keyword in ['unusual', 'security', 'alert', 'suspicious']):
                return ProviderWarning(
                    type='SECURITY_ALERT',
                    severity='HIGH',
                    message=f"Microsoft security alert: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        # Postmaster
        if 'postmaster@' in sender or 'mailer-daemon@' in sender:
            if any(keyword in subject.lower() for keyword in ['delivery', 'failed', 'undelivered']):
                return ProviderWarning(
                    type='DELIVERY_ISSUE',
                    severity='MEDIUM',
                    message=f"Outlook delivery issue: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        # Microsoft 365 admin
        if 'microsoft365' in sender or 'office365' in sender:
            if any(keyword in subject.lower() for keyword in ['limit', 'restriction', 'suspended', 'blocked']):
                return ProviderWarning(
                    type='RESTRICTION',
                    severity='CRITICAL',
                    message=f"Microsoft 365 restriction: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        return None
    
    def get_severity_weights(self) -> Dict[str, float]:
        """Outlook severity weights"""
        return {
            'spam_folder_drift': 1.3,
            'bounce_rate': 1.2,
            'auth_failure': 1.1,
            'provider_warning': 1.3
        }
    
    def supports_oauth(self) -> bool:
        return True  # Can be implemented with Microsoft Graph API
