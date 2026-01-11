"""
Base adapter interface for all mail providers
"""
from abc import ABC, abstractmethod
from typing import Dict, Optional, List
from dataclasses import dataclass
from imapclient import IMAPClient
from email.message import EmailMessage


@dataclass
class ProviderWarning:
    """Provider-specific warning extracted from email"""
    type: str  # 'SECURITY_ALERT', 'DELIVERY_ISSUE', 'RESTRICTION', etc.
    severity: str  # 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
    message: str
    raw_subject: str
    raw_sender: str


class MailProviderAdapter(ABC):
    """Base class for all mail provider adapters"""
    
    @abstractmethod
    def get_provider_name(self) -> str:
        """Return provider name"""
        pass
    
    @abstractmethod
    def get_folder_mapping(self) -> Dict[str, str]:
        """
        Return provider-specific folder names
        
        Returns:
            Dict with keys: 'inbox', 'spam', 'promotions', 'sent'
        """
        pass
    
    @abstractmethod
    def connect_imap(self, credentials: Dict) -> IMAPClient:
        """
        Establish IMAP connection with provider-specific auth
        
        Args:
            credentials: Dict with connection details
                - email: str
                - password/app_password: str
                - oauth_token: Optional[str]
                - imap_host: Optional[str]
                - imap_port: Optional[int]
        
        Returns:
            Connected IMAPClient instance
        """
        pass
    
    @abstractmethod
    def get_rate_limits(self) -> Dict[str, int]:
        """
        Return provider-specific rate limits
        
        Returns:
            Dict with keys: 'requests_per_second', 'concurrent_connections'
        """
        pass
    
    @abstractmethod
    def parse_provider_warnings(self, message: EmailMessage) -> Optional[ProviderWarning]:
        """
        Extract provider-specific warning signals from email
        
        Args:
            message: Email message to parse
        
        Returns:
            ProviderWarning if detected, None otherwise
        """
        pass
    
    @abstractmethod
    def get_severity_weights(self) -> Dict[str, float]:
        """
        Provider-specific severity multipliers for health scoring
        
        Returns:
            Dict with keys: 'spam_folder_drift', 'bounce_rate', 'auth_failure'
        """
        pass
    
    def get_connection_timeout(self) -> int:
        """Connection timeout in seconds (can be overridden)"""
        return 30
    
    def supports_oauth(self) -> bool:
        """Whether provider supports OAuth (can be overridden)"""
        return False
