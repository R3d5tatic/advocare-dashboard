#!/usr/bin/env python3
import logging
from pathlib import Path
from typing import Dict, Any, Optional
import json
from jinja2 import Environment, FileSystemLoader, select_autoescape

class TemplateHandler:
    """
    Handles email template loading and rendering.
    Supports:
    - Multiple template types (HTML, plain text)
    - Template variables
    - Test mode
    """
    
    def __init__(self, debug: bool = False):
        """
        Initialize template handler.
        
        Args:
            debug: Enable debug logging
        """
        self.debug = debug
        
        # Setup logging
        if debug:
            logging.basicConfig(
                level=logging.DEBUG,
                format='%(asctime)s - %(levelname)s - %(message)s'
            )
            self.logger = logging.getLogger(__name__)
            self.logger.debug("[TemplateHandler] Debug mode enabled")
            
        # Load configuration
        self.config = self._load_config()
        
        # Setup Jinja2 environment
        template_dir = Path(__file__).parent.parent / 'templates'
        self.env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=select_autoescape(['html', 'xml'])
        )
        
    def _load_config(self) -> Dict[str, Any]:
        """Load template configuration from config file."""
        config_path = Path(__file__).parent.parent / 'config' / 'template_config.json'
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
            if self.debug:
                self.logger.debug(f"Loaded template config: {config}")
            return config
        except Exception as e:
            if self.debug:
                self.logger.error(f"Failed to load template config: {e}")
            raise
            
    def get_template(self, template_name: str) -> Any:
        """
        Get a template by name.
        
        Args:
            template_name: Name of the template to load
            
        Returns:
            Jinja2 template object
        """
        try:
            template = self.env.get_template(template_name)
            if self.debug:
                self.logger.debug(f"Loaded template: {template_name}")
            return template
        except Exception as e:
            if self.debug:
                self.logger.error(f"Failed to load template {template_name}: {e}")
            raise
            
    def render_template(self, template_name: str, variables: Dict[str, Any], test_mode: bool = True) -> str:
        """
        Render a template with variables.
        
        Args:
            template_name: Name of the template to render
            variables: Dictionary of variables to use in template
            test_mode: If True, adds test mode indicators
            
        Returns:
            Rendered template as string
        """
        try:
            template = self.get_template(template_name)
            
            # Add test mode variables
            if test_mode:
                variables['test_mode'] = True
                variables['test_indicator'] = self.config['test_mode']['indicator']
                
            # Render template
            rendered = template.render(**variables)
            
            if self.debug:
                self.logger.debug(f"Rendered template {template_name} with variables: {variables}")
                
            return rendered
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Failed to render template {template_name}: {e}")
            raise
            
    def get_template_variables(self, campaign_name: str, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get template variables for a campaign and customer.
        
        Args:
            campaign_name: Name of the campaign
            customer_data: Customer data dictionary
            
        Returns:
            Dictionary of template variables
        """
        try:
            # Get campaign-specific variables
            campaign_vars = self.config['campaigns'].get(campaign_name, {})
            
            # Combine with customer data
            variables = {
                'campaign': campaign_name,
                'customer': customer_data,
                **campaign_vars
            }
            
            if self.debug:
                self.logger.debug(f"Generated template variables for {campaign_name}: {variables}")
                
            return variables
            
        except Exception as e:
            if self.debug:
                self.logger.error(f"Failed to get template variables for {campaign_name}: {e}")
            raise 