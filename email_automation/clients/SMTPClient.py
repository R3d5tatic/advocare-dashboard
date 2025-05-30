#!/usr/bin/env python3
import os
import json
import time
import random
import logging
import smtplib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Union
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication

from dotenv import load_dotenv

# ─── ENV CONFIG ───────────────────────────────────────── #
load_dotenv()

class SMTPClient:
    """
    Generic SMTP client for sending emails with rate limiting and tracking capabilities.
    Works with any SMTP server that supports TLS.
    """
    
    def __init__(self, config_path: Optional[Union[str, Path]] = None, 
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 disable_delay: bool = False,
                 base_dir: Optional[Path] = None):
        """
        Initialize the SMTP client with configuration.
        
        Args:
            config_path: Path to config.json file. If None, uses default location.
            username: Optional override for SMTP username
            password: Optional override for SMTP password
            disable_delay: If True, disables all rate limiting delays
            base_dir: Base directory of the project
        """
        if base_dir is None:
            base_dir = Path.cwd()
            
        self.base_dir = base_dir
        self.config = self._load_config(config_path)
        self._setup_logging()
        
        # Override credentials if provided
        self.username = username or self.config['sender']['email']
        self.password = password or os.getenv('SMTP_PASSWORD')
        self.disable_delay = disable_delay
        
        # Rate limiting tracking
        self.emails_sent_today = 0
        self.emails_sent_hour = 0
        self.last_reset_time = datetime.now()
        
        print("📧 SMTPClient initialized with:")
        print(f"  - SMTP Server: {self.config['smtp']['host']}:{self.config['smtp']['port']}")
        print(f"  - Username: {self.username}")
        print(f"  - Rate limiting: {'Disabled' if disable_delay else 'Enabled'}")
        if not disable_delay:
            print(f"  - Rate limit: {self.config['sending']['rate_limit']['emails_per_hour']} emails/hour")
            print(f"  - Daily limit: {self.config['sending']['rate_limit']['emails_per_day']} emails/day")
            print(f"  - Delay between emails: {self.config['sending']['rate_limit']['delay_between_emails']}s")
        
    def _load_config(self, config_path: Optional[Union[str, Path]]) -> Dict:
        """Load configuration from JSON file."""
        if config_path is None:
            config_path = self.base_dir / "email_automation" / "config" / "smtp_config.json"
        else:
            config_path = Path(config_path)
            
        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")
            
        with config_path.open('r') as f:
            return json.load(f)
            
    def _setup_logging(self):
        """Configure logging based on config settings."""
        log_config = self.config['logging']
        log_path = Path(log_config['log_file'])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create a formatter that includes timestamp
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # File handler
        file_handler = logging.FileHandler(log_path)
        file_handler.setFormatter(formatter)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        
        # Setup logger
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(getattr(logging, log_config['log_level']))
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
    def _check_rate_limits(self) -> bool:
        """
        Check if we're within rate limits and update counters.
        Returns True if we can send, False if we need to wait.
        """
        now = datetime.now()
        
        # Reset daily counter if it's a new day
        if now.date() > self.last_reset_time.date():
            self.emails_sent_today = 0
            self.emails_sent_hour = 0
            self.last_reset_time = now
            print("🔄 Daily email counter reset")
            
        # Reset hourly counter if an hour has passed
        elif now - self.last_reset_time > timedelta(hours=1):
            self.emails_sent_hour = 0
            self.last_reset_time = now
            print("🔄 Hourly email counter reset")
            
        # Check limits
        if (self.emails_sent_today >= self.config['sending']['rate_limit']['emails_per_day'] or
            self.emails_sent_hour >= self.config['sending']['rate_limit']['emails_per_hour']):
            print(f"⚠️ Rate limit reached: {self.emails_sent_hour}/hour, {self.emails_sent_today}/day")
            return False
            
        return True
        
    def _apply_rate_limiting(self):
        """Apply rate limiting with random delays."""
        if self.disable_delay:
            return
            
        if not self._check_rate_limits():
            raise Exception("Rate limit exceeded. Please try again later.")
            
        # Add random delay between emails
        delay = self.config['sending']['rate_limit']['delay_between_emails']
        random_range = self.config['sending']['rate_limit']['random_delay_range']
        sleep_time = delay + random.uniform(-random_range, random_range)
        print(f"⏳ Waiting {sleep_time:.1f} seconds before sending next email...")
        time.sleep(sleep_time)
        
    def send_email(self, to_email: str, subject: str, body: str, 
                  html_body: Optional[str] = None,
                  attachments: Optional[List[str]] = None) -> bool:
        """
        Send an email using SMTP with rate limiting.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Plain text email body
            html_body: Optional HTML version of the email body
            attachments: Optional list of file paths to attach
            
        Returns:
            bool: True if email was sent successfully
        """
        try:
            self._apply_rate_limiting()
            
            # Create message
            message = MIMEMultipart('alternative')
            message['to'] = to_email
            message['from'] = f"{self.config['sender']['name']} <{self.username}>"
            message['subject'] = subject
            
            # Add plain text part
            message.attach(MIMEText(body, 'plain'))
            
            # Add HTML part if provided
            if html_body:
                message.attach(MIMEText(html_body, 'html'))
                
            # Add attachments if provided
            if attachments:
                for file_path in attachments:
                    with open(file_path, 'rb') as f:
                        part = MIMEApplication(f.read(), Name=os.path.basename(file_path))
                        part['Content-Disposition'] = f'attachment; filename="{os.path.basename(file_path)}"'
                        message.attach(part)
            
            # Send via SMTP
            smtp_config = self.config['smtp']
            with smtplib.SMTP(smtp_config['host'], smtp_config['port']) as server:
                if smtp_config['use_tls']:
                    server.starttls()
                server.login(self.username, self.password)
                server.send_message(message)
            
            print(f"✅ Email sent via SMTP to {to_email}")
            self.logger.info(f"Email sent via SMTP to {to_email}")
            
            # Update counters
            self.emails_sent_today += 1
            self.emails_sent_hour += 1
            
            return True
            
        except Exception as e:
            error_msg = f"Failed to send email to {to_email}: {str(e)}"
            print(f"❌ {error_msg}")
            self.logger.error(error_msg)
            return False
            
    def send_bulk_emails(self, emails: List[Dict[str, str]]) -> Dict[str, int]:
        """
        Send multiple emails with proper rate limiting.
        
        Args:
            emails: List of dictionaries containing email details
                   Each dict should have: to_email, subject, body, (optional) html_body, (optional) attachments
                   
        Returns:
            Dict with counts of successful and failed emails
        """
        results = {'success': 0, 'failed': 0}
        total = len(emails)
        
        print(f"\n📧 Starting bulk email send ({total} emails)")
        for idx, email_data in enumerate(emails, 1):
            print(f"\nProcessing email {idx}/{total}")
            try:
                success = self.send_email(
                    to_email=email_data['to_email'],
                    subject=email_data['subject'],
                    body=email_data['body'],
                    html_body=email_data.get('html_body'),
                    attachments=email_data.get('attachments')
                )
                if success:
                    results['success'] += 1
                else:
                    results['failed'] += 1
            except Exception as e:
                self.logger.error(f"Error in bulk send: {str(e)}")
                results['failed'] += 1
                
        print(f"\n📊 Bulk send complete:")
        print(f"  ✅ Successful: {results['success']}")
        print(f"  ❌ Failed: {results['failed']}")
        return results

if __name__ == "__main__":
    # Test email sending
    print("🧪 Running SMTPClient test...")
    
    # Initialize client with test credentials and disabled delay
    # Note: For Gmail, you must use an App Password, not your regular password
    # Get an App Password from: https://myaccount.google.com/apppasswords
    client = SMTPClient(
        username="your gmail username",
        password="your app password",  # Replace with App Password from Google Account
        disable_delay=True
    )
    
    # Test email data
    test_email = {
        'to_email': 'william.j.baltus@regainflow.com',
        'subject': 'Test Email from SMTPClient',
        'body': """Hi William,

This is a test email from the SMTPClient class. If you're receiving this, the email sending functionality is working correctly!

Best regards,
Your SMTP Client
""",
        'html_body': """
<html>
<body>
<h2>Test Email</h2>
<p>Hi William,</p>
<p>This is a test email from the <strong>SMTPClient</strong> class. If you're receiving this, the email sending functionality is working correctly!</p>
<p>Best regards,<br>Your SMTP Client</p>
</body>
</html>
"""
    }
    
    # Send test email
    print("\n📧 Sending test email...")
    success = client.send_email(**test_email)
    
    if success:
        print("\n✅ Test completed successfully!")
    else:
        print("\n❌ Test failed!") 