"""
IMAP Scanner - Read-only mailbox monitoring
Scans mailboxes for bounces, provider warnings, and spam drift
"""
from typing import List, Dict, Optional
from email import message_from_bytes
from email.message import EmailMessage
import email
from datetime import datetime, timedelta
from adapters import get_adapter
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class IMAPScanner:
    """Read-only IMAP scanner for mailbox monitoring"""
    
    def __init__(self, config=None):
        self.config = config or {}
    
    async def scan_mailbox(self, mailbox: Dict) -> List[Dict]:
        """
        Scan a mailbox for issues
        
        Args:
            mailbox: Mailbox dict with credentials and provider info
        
        Returns:
            List of event dictionaries
        """
        events = []
        adapter = get_adapter(mailbox['provider'])
        
        try:
            # Connect to IMAP (read-only)
            credentials = mailbox.get('credentials', {})
            credentials['email'] = mailbox['email']
            credentials['imap_host'] = mailbox.get('imap_host')
            credentials['imap_port'] = mailbox.get('imap_port', 993)
            credentials['imap_use_ssl'] = mailbox.get('imap_use_ssl', True)
            
            client = adapter.connect_imap(credentials)
            
            # Connection success event
            events.append({
                'event_type': 'IMAP_CONNECTION',
                'timestamp': now_utc().isoformat(),
                'data': {
                    'status': 'SUCCESS',
                    'provider': mailbox['provider'],
                    'email': mailbox['email']
                },
                'severity': 'INFO'
            })
            
            # Get folder mapping
            folder_mapping = adapter.get_folder_mapping()
            
            # Scan each folder
            for folder_type, folder_name in folder_mapping.items():
                try:
                    # Select folder (read-only)
                    client.select_folder(folder_name, readonly=True)
                    
                    # Fetch recent messages (last 24 hours)
                    since_date = (now_utc() - timedelta(hours=24)).date()
                    message_ids = client.search(['SINCE', since_date])
                    
                    if not message_ids:
                        continue
                    
                    # Fetch messages (limit to 100 most recent)
                    message_ids = message_ids[-100:] if len(message_ids) > 100 else message_ids
                    
                    messages_data = client.fetch(message_ids, ['RFC822', 'INTERNALDATE'])
                    
                    for msg_id, data in messages_data.items():
                        try:
                            # Parse email
                            msg = message_from_bytes(data[b'RFC822'])
                            internal_date = data[b'INTERNALDATE']
                            
                            # Check for provider warnings
                            warning = adapter.parse_provider_warnings(msg)
                            if warning:
                                events.append({
                                    'event_type': 'PROVIDER_WARNING',
                                    'timestamp': now_utc().isoformat(),
                                    'data': {
                                        'type': warning.type,
                                        'message': warning.message,
                                        'subject': warning.raw_subject,
                                        'sender': warning.raw_sender,
                                        'folder': folder_type
                                    },
                                    'severity': warning.severity
                                })
                            
                            # Check for bounces/NDRs
                            if self._is_bounce(msg):
                                bounce_data = self._extract_bounce_info(msg)
                                events.append({
                                    'event_type': 'BOUNCE_DETECTED',
                                    'timestamp': now_utc().isoformat(),
                                    'data': {
                                        **bounce_data,
                                        'folder': folder_type,
                                        'received_date': internal_date.isoformat() if internal_date else None
                                    },
                                    'severity': self._classify_bounce_severity(bounce_data)
                                })
                            
                            # Track folder placement (for spam drift analysis)
                            if folder_type in ['inbox', 'spam', 'promotions']:
                                events.append({
                                    'event_type': 'MESSAGE_FOLDER_PLACEMENT',
                                    'timestamp': internal_date.isoformat() if internal_date else now_utc().isoformat(),
                                    'data': {
                                        'folder': folder_type,
                                        'subject': msg.get('Subject', '')[:100],
                                        'from': msg.get('From', '')[:100]
                                    },
                                    'severity': 'INFO'
                                })
                        
                        except Exception as e:
                            logger.error(f"Error parsing message {msg_id}: {e}")
                            continue
                
                except Exception as e:
                    # Folder might not exist for this provider
                    logger.debug(f"Could not scan folder {folder_name}: {e}")
                    continue
            
            # Logout
            client.logout()
            
        except Exception as e:
            logger.error(f"IMAP scan failed for {mailbox['email']}: {e}")
            events.append({
                'event_type': 'IMAP_CONNECTION',
                'timestamp': now_utc().isoformat(),
                'data': {
                    'status': 'FAILED',
                    'error': str(e),
                    'provider': mailbox['provider'],
                    'email': mailbox['email']
                },
                'severity': 'CRITICAL'
            })
        
        return events
    
    def _is_bounce(self, msg: EmailMessage) -> bool:
        """Check if message is a bounce/NDR"""
        # Check sender
        sender = msg.get('From', '').lower()
        if any(keyword in sender for keyword in [
            'mailer-daemon',
            'postmaster',
            'mail-daemon',
            'noreply',
            'no-reply'
        ]):
            # Check subject for bounce indicators
            subject = msg.get('Subject', '').lower()
            if any(keyword in subject for keyword in [
                'delivery',
                'failed',
                'undelivered',
                'returned',
                'bounce',
                'rejected',
                'not delivered',
                'delivery status notification'
            ]):
                return True
        
        # Check content type for delivery status
        content_type = msg.get_content_type()
        if content_type == 'multipart/report':
            # Check for delivery-status
            for part in msg.walk():
                if part.get_content_type() == 'message/delivery-status':
                    return True
        
        return False
    
    def _extract_bounce_info(self, msg: EmailMessage) -> Dict:
        """Extract bounce information from message"""
        info = {
            'subject': msg.get('Subject', ''),
            'from': msg.get('From', ''),
            'to': msg.get('To', ''),
            'smtp_code': None,
            'reason': None,
            'bounce_type': 'UNKNOWN',
            'recipient': None
        }
        
        # Try to extract SMTP code and reason from body
        body = self._get_message_body(msg)
        
        # Look for SMTP codes (e.g., "550 5.7.1")
        import re
        smtp_pattern = r'(\d{3})\s+(\d\.\d\.\d)'
        match = re.search(smtp_pattern, body)
        if match:
            info['smtp_code'] = f"{match.group(1)} {match.group(2)}"
        
        # Extract reason (first line with error)
        lines = body.split('\n')
        for line in lines:
            if any(keyword in line.lower() for keyword in ['error', 'failed', 'rejected', 'blocked']):
                info['reason'] = line.strip()[:200]
                break
        
        # Try to extract recipient
        recipient_pattern = r'[\w\.-]+@[\w\.-]+\.\w+'
        recipients = re.findall(recipient_pattern, body)
        if recipients:
            info['recipient'] = recipients[0]
        
        # Classify bounce type based on SMTP code
        if info['smtp_code']:
            info['bounce_type'] = self._classify_bounce_type(info['smtp_code'], info['reason'] or '')
        
        return info
    
    def _get_message_body(self, msg: EmailMessage) -> str:
        """Extract message body text"""
        body = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                if content_type == 'text/plain':
                    try:
                        body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    except:
                        pass
        else:
            try:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
            except:
                body = str(msg.get_payload())
        
        return body
    
    def _classify_bounce_type(self, smtp_code: str, reason: str) -> str:
        """Classify bounce type from SMTP code"""
        reason_lower = reason.lower()
        
        # Hard bounces (5.x.x)
        if smtp_code.startswith('5.1'):
            return 'HARD_BOUNCE'  # Bad destination mailbox
        
        # Reputation/spam blocks
        if smtp_code.startswith('5.7'):
            if any(keyword in reason_lower for keyword in ['reputation', 'spam', 'blacklist', 'blocked']):
                return 'REPUTATION_BLOCK'
            else:
                return 'POLICY_BLOCK'
        
        # Rate limiting (4.x.x)
        if smtp_code.startswith('4.'):
            if any(keyword in reason_lower for keyword in ['rate', 'limit', 'throttle', 'too many']):
                return 'RATE_LIMIT'
            else:
                return 'TEMPORARY_FAILURE'
        
        # Mailbox full
        if '5.2.2' in smtp_code or 'quota' in reason_lower or 'full' in reason_lower:
            return 'MAILBOX_FULL'
        
        return 'UNKNOWN'
    
    def _classify_bounce_severity(self, bounce_data: Dict) -> str:
        """Classify bounce severity"""
        bounce_type = bounce_data.get('bounce_type', 'UNKNOWN')
        
        if bounce_type == 'REPUTATION_BLOCK':
            return 'CRITICAL'
        elif bounce_type in ['POLICY_BLOCK', 'HARD_BOUNCE']:
            return 'HIGH'
        elif bounce_type in ['RATE_LIMIT', 'MAILBOX_FULL']:
            return 'MEDIUM'
        else:
            return 'LOW'
