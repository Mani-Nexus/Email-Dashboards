"""
DNS Authentication Scanner (SPF/DKIM/DMARC)
"""
from typing import List, Dict, Optional
import dns.resolver
import dns.exception
import re
from datetime import datetime
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class AuthScanner:
    """Scan domain authentication records (SPF, DKIM, DMARC)"""
    
    def __init__(self, config=None):
        self.config = config or {}
        self.resolver = dns.resolver.Resolver()
        self.resolver.timeout = 5
        self.resolver.lifetime = 10
    
    async def scan_domain(self, domain: str, dkim_selectors: List[str] = None) -> List[Dict]:
        """
        Scan all authentication records for a domain
        
        Args:
            domain: Domain to scan
            dkim_selectors: List of DKIM selectors to check
        
        Returns:
            List of event dictionaries
        """
        events = []
        
        # SPF Check
        spf_result = await self.check_spf(domain)
        events.append({
            'event_type': 'AUTH_SPF_CHECK',
            'timestamp': now_utc().isoformat(),
            'data': spf_result,
            'severity': self._calculate_severity(spf_result)
        })
        
        # DKIM Checks
        selectors = dkim_selectors or ['default', 'google', 'k1', 'selector1', 'selector2']
        for selector in selectors:
            dkim_result = await self.check_dkim(domain, selector)
            if dkim_result['status'] != 'NOT_FOUND':  # Only log if selector exists
                events.append({
                    'event_type': 'AUTH_DKIM_CHECK',
                    'timestamp': now_utc().isoformat(),
                    'data': dkim_result,
                    'severity': self._calculate_severity(dkim_result)
                })
        
        # DMARC Check
        dmarc_result = await self.check_dmarc(domain)
        events.append({
            'event_type': 'AUTH_DMARC_CHECK',
            'timestamp': now_utc().isoformat(),
            'data': dmarc_result,
            'severity': self._calculate_severity(dmarc_result)
        })
        
        return events
    
    async def check_spf(self, domain: str) -> Dict:
        """Check SPF record"""
        try:
            answers = self.resolver.resolve(domain, 'TXT')
            spf_records = [str(rdata).strip('"') for rdata in answers if str(rdata).startswith('v=spf1')]
            
            if not spf_records:
                return {
                    'status': 'MISSING',
                    'valid': False,
                    'domain': domain
                }
            
            if len(spf_records) > 1:
                return {
                    'status': 'MULTIPLE',
                    'valid': False,
                    'domain': domain,
                    'records': spf_records
                }
            
            spf = spf_records[0]
            
            # Validate syntax
            validation = self._validate_spf_syntax(spf)
            
            # Count DNS lookups
            lookup_count = self._count_dns_lookups(spf)
            
            return {
                'status': 'PRESENT',
                'record': spf,
                'valid': validation['valid'] and lookup_count <= 10,
                'syntax_valid': validation['valid'],
                'errors': validation.get('errors', []),
                'dns_lookups': lookup_count,
                'exceeds_limit': lookup_count > 10,
                'domain': domain
            }
            
        except dns.resolver.NXDOMAIN:
            return {'status': 'DOMAIN_NOT_FOUND', 'valid': False, 'domain': domain}
        except dns.resolver.NoAnswer:
            return {'status': 'NO_TXT_RECORDS', 'valid': False, 'domain': domain}
        except Exception as e:
            logger.error(f"SPF check failed for {domain}: {e}")
            return {'status': 'ERROR', 'error': str(e), 'valid': False, 'domain': domain}
    
    async def check_dkim(self, domain: str, selector: str) -> Dict:
        """Check DKIM record for specific selector"""
        dkim_domain = f"{selector}._domainkey.{domain}"
        
        try:
            answers = self.resolver.resolve(dkim_domain, 'TXT')
            dkim_records = [str(rdata).strip('"').replace('" "', '') for rdata in answers]
            
            if not dkim_records:
                return {
                    'status': 'NOT_FOUND',
                    'valid': False,
                    'domain': domain,
                    'selector': selector
                }
            
            dkim = dkim_records[0]
            
            # Validate DKIM record
            validation = self._validate_dkim_record(dkim)
            
            return {
                'status': 'PRESENT',
                'record': dkim,
                'valid': validation['valid'],
                'errors': validation.get('errors', []),
                'domain': domain,
                'selector': selector,
                'public_key_present': 'p=' in dkim
            }
            
        except dns.resolver.NXDOMAIN:
            return {'status': 'NOT_FOUND', 'valid': False, 'domain': domain, 'selector': selector}
        except dns.resolver.NoAnswer:
            return {'status': 'NOT_FOUND', 'valid': False, 'domain': domain, 'selector': selector}
        except Exception as e:
            logger.error(f"DKIM check failed for {selector}._domainkey.{domain}: {e}")
            return {'status': 'ERROR', 'error': str(e), 'valid': False, 'domain': domain, 'selector': selector}
    
    async def check_dmarc(self, domain: str) -> Dict:
        """Check DMARC record"""
        dmarc_domain = f"_dmarc.{domain}"
        
        try:
            answers = self.resolver.resolve(dmarc_domain, 'TXT')
            dmarc_records = [str(rdata).strip('"') for rdata in answers if str(rdata).startswith('v=DMARC1')]
            
            if not dmarc_records:
                return {
                    'status': 'MISSING',
                    'valid': False,
                    'domain': domain
                }
            
            if len(dmarc_records) > 1:
                return {
                    'status': 'MULTIPLE',
                    'valid': False,
                    'domain': domain,
                    'records': dmarc_records
                }
            
            dmarc = dmarc_records[0]
            
            # Parse DMARC policy
            policy_match = re.search(r'p=(\w+)', dmarc)
            policy = policy_match.group(1) if policy_match else 'none'
            
            # Parse subdomain policy
            sp_match = re.search(r'sp=(\w+)', dmarc)
            subdomain_policy = sp_match.group(1) if sp_match else policy
            
            # Parse percentage
            pct_match = re.search(r'pct=(\d+)', dmarc)
            percentage = int(pct_match.group(1)) if pct_match else 100
            
            # Parse RUA (aggregate reports)
            rua_match = re.search(r'rua=([^;]+)', dmarc)
            rua = rua_match.group(1) if rua_match else None
            
            # Parse RUF (forensic reports)
            ruf_match = re.search(r'ruf=([^;]+)', dmarc)
            ruf = ruf_match.group(1) if ruf_match else None
            
            return {
                'status': 'PRESENT',
                'record': dmarc,
                'valid': True,
                'policy': policy,
                'subdomain_policy': subdomain_policy,
                'percentage': percentage,
                'rua': rua,
                'ruf': ruf,
                'domain': domain,
                'has_reporting': rua is not None or ruf is not None
            }
            
        except dns.resolver.NXDOMAIN:
            return {'status': 'MISSING', 'valid': False, 'domain': domain}
        except dns.resolver.NoAnswer:
            return {'status': 'MISSING', 'valid': False, 'domain': domain}
        except Exception as e:
            logger.error(f"DMARC check failed for {domain}: {e}")
            return {'status': 'ERROR', 'error': str(e), 'valid': False, 'domain': domain}
    
    def _validate_spf_syntax(self, spf: str) -> Dict:
        """Validate SPF record syntax"""
        errors = []
        
        if not spf.startswith('v=spf1'):
            errors.append("SPF record must start with 'v=spf1'")
        
        # Check for common syntax errors
        if '  ' in spf:
            errors.append("Multiple consecutive spaces found")
        
        # Validate mechanisms
        mechanisms = spf.split()[1:]  # Skip v=spf1
        for mech in mechanisms:
            if mech.startswith(('ip4:', 'ip6:', 'a:', 'mx:', 'include:', 'exists:')):
                continue
            elif mech in ['a', 'mx', 'ptr', '+all', '-all', '~all', '?all']:
                continue
            elif mech.startswith(('+', '-', '~', '?')):
                continue
            else:
                errors.append(f"Unknown mechanism: {mech}")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    def _count_dns_lookups(self, spf: str) -> int:
        """Count DNS lookups in SPF record (RFC 7208 limit: 10)"""
        count = 0
        
        # Count mechanisms that cause DNS lookups
        mechanisms = spf.split()[1:]  # Skip v=spf1
        for mech in mechanisms:
            if mech.startswith(('a', 'mx', 'include:', 'exists:', 'redirect=')):
                count += 1
            elif mech == 'ptr':  # ptr is deprecated but counts
                count += 1
        
        return count
    
    def _validate_dkim_record(self, dkim: str) -> Dict:
        """Validate DKIM record"""
        errors = []
        
        # Check for public key
        if 'p=' not in dkim:
            errors.append("Missing public key (p=)")
        
        # Check for empty public key (revoked)
        if re.search(r'p=\s*;', dkim) or dkim.endswith('p='):
            errors.append("Empty public key (revoked DKIM)")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors
        }
    
    def _calculate_severity(self, result: Dict) -> str:
        """Calculate severity based on result"""
        if not result.get('valid', False):
            return 'HIGH'
        
        if result.get('status') == 'MISSING':
            return 'CRITICAL'
        
        if result.get('exceeds_limit'):
            return 'HIGH'
        
        if result.get('errors'):
            return 'MEDIUM'
        
        return 'INFO'
