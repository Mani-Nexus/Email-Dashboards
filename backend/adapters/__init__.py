"""Provider adapters package"""

from adapters.base import MailProviderAdapter, ProviderWarning
from adapters.gmail import GmailAdapter
from adapters.outlook import OutlookAdapter
from adapters.generic import GenericIMAPAdapter

# Adapter registry
ADAPTERS = {
    'gmail': GmailAdapter,
    'google': GmailAdapter,
    'outlook': OutlookAdapter,
    'microsoft365': OutlookAdapter,
    'o365': OutlookAdapter,
    'generic': GenericIMAPAdapter
}


def get_adapter(provider: str) -> MailProviderAdapter:
    """Get adapter instance for provider"""
    adapter_class = ADAPTERS.get(provider.lower(), GenericIMAPAdapter)
    return adapter_class()
