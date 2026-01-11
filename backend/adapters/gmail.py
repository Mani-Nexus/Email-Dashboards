"""
Gmail adapter with OAuth2 support
"""
from typing import Dict, Optional
from imapclient import IMAPClient
from email.message import EmailMessage
from adapters.base import MailProviderAdapter, ProviderWarning
import logging

logger = logging.getLogger(__name__)


class GmailAdapter(MailProviderAdapter):
    """Gmail-specific adapter"""
    
    def get_provider_name(self) -> str:
        return "gmail"
    
    def get_folder_mapping(self) -> Dict[str, str]:
        return {
            'inbox': 'INBOX',
            'spam': '[Gmail]/Spam',
            'promotions': '[Gmail]/Promotions',
            'sent': '[Gmail]/Sent Mail',
            'trash': '[Gmail]/Trash',
            'all': '[Gmail]/All Mail'
        }
    
    def connect_imap(self, credentials: Dict) -> IMAPClient:
        """Connect to Gmail via IMAP"""
        host = credentials.get('imap_host', 'imap.gmail.com')
        port = credentials.get('imap_port', 993)
        
        try:
            client = IMAPClient(host, port=port, ssl=True, timeout=self.get_connection_timeout())
            
            # Check for OAuth token first
            if credentials.get('oauth_token'):
                # OAuth2 authentication
                client.oauth2_login(
                    credentials['email'],
                    credentials['oauth_token']
                )
                logger.info(f"Connected to Gmail via OAuth2: {credentials['email']}")
            else:
                # App password authentication
                client.login(
                    credentials['email'],
                    credentials.get('app_password') or credentials.get('password')
                )
                logger.info(f"Connected to Gmail via app password: {credentials['email']}")
            
            return client
            
        except Exception as e:
            logger.error(f"Failed to connect to Gmail for {credentials.get('email')}: {e}")
            raise
    
    def get_rate_limits(self) -> Dict[str, int]:
        """Gmail rate limits"""
        return {
            'requests_per_second': 10,
            'concurrent_connections': 15
        }
    
    def parse_provider_warnings(self, message: EmailMessage) -> Optional[ProviderWarning]:
        """Parse Gmail-specific warning emails"""
        sender = message.get('From', '').lower()
        subject = message.get('Subject', '')
        
        # Google account security alerts
        if 'no-reply@accounts.google.com' in sender:
            if any(keyword in subject.lower() for keyword in ['suspicious', 'unusual', 'security', 'alert']):
                return ProviderWarning(
                    type='SECURITY_ALERT',
                    severity='HIGH',
                    message=f"Google security alert: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        # Postmaster warnings
        if 'postmaster@google.com' in sender or 'mail-daemon@google.com' in sender:
            if any(keyword in subject.lower() for keyword in ['delivery', 'failed', 'undelivered', 'bounce']):
                return ProviderWarning(
                    type='DELIVERY_ISSUE',
                    severity='MEDIUM',
                    message=f"Gmail delivery issue: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        # Gmail team notifications
        if 'googlemail-noreply@google.com' in sender:
            if any(keyword in subject.lower() for keyword in ['limit', 'restriction', 'suspended']):
                return ProviderWarning(
                    type='RESTRICTION',
                    severity='CRITICAL',
                    message=f"Gmail restriction: {subject}",
                    raw_subject=subject,
                    raw_sender=sender
                )
        
        return None
    
    def get_severity_weights(self) -> Dict[str, float]:
        """Gmail is stricter on reputation"""
        return {
            'spam_folder_drift': 1.5,  # Gmail heavily penalizes spam placement
            'bounce_rate': 1.3,
            'auth_failure': 1.2,
            'provider_warning': 1.4
        }
    
    def supports_oauth(self) -> bool:
        return True
