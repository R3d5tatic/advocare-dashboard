#!/usr/bin/env python3
import os
import sys
import json
import time
import random
import logging
import smtplib
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Union, Any
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication

# Add project root to Python path
project_root = Path(__file__).parent.parent.parent
sys.path.append(str(project_root))

from dotenv import load_dotenv
from utils.path_manager import path_manager

# ─── ENV CONFIG ───────────────────────────────────────── #
load_dotenv()

class SMTPClient:
    """
    SMTP client for sending emails.
    Handles:
    - Test mode (sends to test email)
    - Rate limiting
    - Error handling
    """
    
    def __init__(self, debug: bool = False, disable_delay: bool = False):
        """
        Initialize SMTP client.
        
        Args:
            debug: Enable debug logging
            disable_delay: Disable rate limiting delay (for testing)
        """
        self.debug = debug
        self.disable_delay = disable_delay
        
        # Setup logging
        if debug:
            logging.basicConfig(
                level=logging.INFO,
                format='%(asctime)s - [%(filename)s] - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            # Disable SMTP debug logging
            logging.getLogger('smtplib').setLevel(logging.WARNING)
            logging.getLogger('email').setLevel(logging.WARNING)
            logging.getLogger('urllib3').setLevel(logging.WARNING)
            logging.getLogger('requests').setLevel(logging.WARNING)
            
        # Load configuration
        self.config = self._load_config()
        
        # Get SMTP credentials from environment
        self.smtp_username = self.config['sender']['email']
        self.smtp_password = os.getenv('SMTP_PASSWORD')
        if not self.smtp_password:
            raise ValueError("SMTP_PASSWORD environment variable not set")
        
        # Initialize SMTP connection
        self.connection = None
        
    def _load_config(self) -> Dict[str, Any]:
        """Load SMTP configuration from config file."""
        config_path = project_root / "email_automation" / "config" / "smtp_config.json"
        if not config_path.exists():
            raise FileNotFoundError(f"SMTP config not found: {config_path}")
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
            
    def connect(self) -> bool:
        """Establish SMTP connection."""
        try:
            self.connection = smtplib.SMTP(self.config['smtp']['host'], self.config['smtp']['port'])
            if self.config['smtp']['use_tls']:
                self.connection.starttls()
            self.connection.login(self.smtp_username, self.smtp_password)
            if self.debug:
                self.logger.debug("SMTP connection established")
            return True
        except Exception as e:
            if self.debug:
                self.logger.error(f"Failed to connect to SMTP server: {str(e)}")
            return False
            
    def disconnect(self):
        """Close SMTP connection."""
        if self.connection:
            try:
                self.connection.quit()
                if self.debug:
                    self.logger.debug("SMTP connection closed")
            except Exception as e:
                if self.debug:
                    self.logger.error(f"Error closing SMTP connection: {str(e)}")
                    
    def send_email(self, to_email: str, subject: str, content: str, test_mode: bool = False) -> bool:
        """
        Send an email.
        
        Args:
            to_email: Recipient email address
            subject: Email subject
            content: Email content
            test_mode: If True, send to test email instead
            
        Returns:
            True if email was sent successfully
        """
        try:
            if not self.connection:
                if not self.connect():
                    return False
                    
            # Create message
            msg = MIMEMultipart()
            msg['From'] = f"{self.config['sender']['name']} <{self.smtp_username}>"
            msg['To'] = self.smtp_username if test_mode else to_email  # Use sender email as test email
            msg['Subject'] = subject
            
            # Add content
            msg.attach(MIMEText(content, 'plain'))
            
            # Send email
            self.connection.send_message(msg)
            
            if self.debug:
                self.logger.debug(f"Email sent successfully to {msg['To']}")
            return True
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Error sending email to {to_email}: {str(e)}")
            return False
            
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

if __name__ == "__main__":
    # Test SMTP functionality
    print("\n🧪 Testing SMTP Client...")
    
    # Initialize client with debug mode
    client = SMTPClient(debug=True)
    
    # Test email details
    test_email = client.smtp_username  # Use sender email as test recipient
    test_subject = "SMTP Client Test"
    test_content = """
    This is a test email from the SMTP Client.
    
    If you're receiving this, the SMTP configuration is working correctly!
    
    Best regards,
    SMTP Test Script
    """
    
    print(f"\n📧 Sending test email to: {test_email}")
    
    # Send test email
    success = client.send_email(
        to_email=test_email,
        subject=test_subject,
        content=test_content,
        test_mode=False
    )
    
    if success:
        print("✅ Test email sent successfully!")
    else:
        print("❌ Failed to send test email")
        
    # Clean up
    client.disconnect() 