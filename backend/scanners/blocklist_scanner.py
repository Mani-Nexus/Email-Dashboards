"""
Blocklist Scanner
Checks IPs against multiple DNS-based blocklists
"""
from typing import List, Dict
import dns.resolver
import dns.exception
from datetime import datetime
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class BlocklistScanner:
    """Scan IPs against DNS blocklists"""
    
    # Major blocklists to check
    BLOCKLISTS = [
        {'name': 'Spamhaus ZEN', 'zone': 'zen.spamhaus.org', 'severity': 'CRITICAL'},
        {'name': 'Spamhaus SBL', 'zone': 'sbl.spamhaus.org', 'severity': 'CRITICAL'},
        {'name': 'Spamhaus XBL', 'zone': 'xbl.spamhaus.org', 'severity': 'CRITICAL'},
        {'name': 'UCEProtect Level 1', 'zone': 'dnsbl-1.uceprotect.net', 'severity': 'HIGH'},
        {'name': 'UCEProtect Level 2', 'zone': 'dnsbl-2.uceprotect.net', 'severity': 'MEDIUM'},
        {'name': 'UCEProtect Level 3', 'zone': 'dnsbl-3.uceprotect.net', 'severity': 'LOW'},
        {'name': 'Barracuda', 'zone': 'b.barracudacentral.org', 'severity': 'HIGH'},
        {'name': 'SpamCop', 'zone': 'bl.spamcop.net', 'severity': 'HIGH'},
        {'name': 'SORBS', 'zone': 'dnsbl.sorbs.net', 'severity': 'MEDIUM'},
        {'name': 'SpamRATS', 'zone': 'spam.spamrats.com', 'severity': 'MEDIUM'},
    ]
    
    def __init__(self, config=None):
        self.config = config or {}
        self.resolver = dns.resolver.Resolver()
        self.resolver.timeout = 3
        self.resolver.lifetime = 5
    
    async def scan_ip(self, ip: str) -> List[Dict]:
        """
        Scan IP against all blocklists
        
        Args:
            ip: IP address to check
        
        Returns:
            List of event dictionaries
        """
        events = []
        
        for blocklist in self.BLOCKLISTS:
            try:
                listed = await self._check_listing(ip, blocklist['zone'])
                
                events.append({
                    'event_type': 'BLOCKLIST_CHECK',
                    'timestamp': now_utc().isoformat(),
                    'data': {
                        'ip': ip,
                        'blocklist': blocklist['name'],
                        'zone': blocklist['zone'],
                        'listed': listed,
                        'checked_at': now_utc().isoformat()
                    },
                    'severity': blocklist['severity'] if listed else 'INFO'
                })
                
            except Exception as e:
                logger.error(f"Error checking {ip} against {blocklist['name']}: {e}")
                events.append({
                    'event_type': 'BLOCKLIST_CHECK',
                    'timestamp': now_utc().isoformat(),
                    'data': {
                        'ip': ip,
                        'blocklist': blocklist['name'],
                        'zone': blocklist['zone'],
                        'listed': None,
                        'error': str(e)
                    },
                    'severity': 'LOW'
                })
        
        return events
    
    async def _check_listing(self, ip: str, zone: str) -> bool:
        """
        Check if IP is listed in a specific blocklist
        
        Args:
            ip: IP address to check
            zone: Blocklist zone (e.g., 'zen.spamhaus.org')
        
        Returns:
            True if listed, False if not listed
        """
        # Reverse IP for DNSBL query
        reversed_ip = '.'.join(reversed(ip.split('.')))
        query = f'{reversed_ip}.{zone}'
        
        try:
            # If query succeeds, IP is listed
            self.resolver.resolve(query, 'A')
            logger.warning(f"IP {ip} is LISTED on {zone}")
            return True
            
        except dns.resolver.NXDOMAIN:
            # NXDOMAIN means not listed (good)
            return False
            
        except dns.resolver.NoAnswer:
            # No answer might mean not listed
            return False
            
        except dns.resolver.Timeout:
            logger.warning(f"Timeout checking {ip} on {zone}")
            raise
            
        except Exception as e:
            logger.error(f"Error checking {ip} on {zone}: {e}")
            raise
    
    def get_blocklist_info(self, blocklist_name: str) -> Dict:
        """Get information about a specific blocklist"""
        for bl in self.BLOCKLISTS:
            if bl['name'] == blocklist_name:
                return bl
        return None
