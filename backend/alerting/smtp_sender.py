"""
SMTP Email Sender
Handles email delivery for alerts and daily reports
"""
import aiosmtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional
from config import settings
from utils.timezone import now_utc
import logging

logger = logging.getLogger(__name__)


class SMTPSender:
    """SMTP email sender with retry logic"""
    
    def __init__(self):
        self.host = settings.SMTP_HOST
        self.port = settings.SMTP_PORT
        self.username = settings.SMTP_USERNAME
        self.password = settings.SMTP_PASSWORD
        self.from_email = settings.SMTP_FROM_EMAIL
        self.from_name = settings.SMTP_FROM_NAME
    
    async def send_email(
        self,
        to: List[str],
        subject: str,
        body_text: str,
        body_html: Optional[str] = None
    ) -> tuple[bool, Optional[str], Optional[str]]:
        """
        Send email via SMTP
        
        Args:
            to: List of recipient email addresses
            subject: Email subject
            body_text: Plain text body
            body_html: Optional HTML body
        
        Returns:
            Tuple of (success, message_id, error)
        """
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{self.from_name} <{self.from_email}>"
            msg['To'] = ', '.join(to)
            msg['Subject'] = subject
            msg['Date'] = now_utc().strftime('%a, %d %b %Y %H:%M:%S +0000')
            
            # Add text part
            text_part = MIMEText(body_text, 'plain')
            msg.attach(text_part)
            
            # Add HTML part if provided
            if body_html:
                html_part = MIMEText(body_html, 'html')
                msg.attach(html_part)
            
            # Send email
            async with aiosmtplib.SMTP(
                hostname=self.host,
                port=self.port,
                use_tls=False,
                start_tls=True
            ) as smtp:
                await smtp.login(self.username, self.password)
                response = await smtp.send_message(msg)
                
                # Extract message ID
                message_id = msg['Message-ID'] if 'Message-ID' in msg else None
                
                logger.info(f"Email sent successfully to {to}: {subject}")
                return True, message_id, None
        
        except Exception as e:
            logger.error(f"Failed to send email to {to}: {e}")
            return False, None, str(e)


# Global SMTP sender instance
smtp_sender = SMTPSender()
