"""
Content Template Utility

Handles loading, managing, and processing of content templates
for different campaign types and social media platforms.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import re
from pathlib import Path

class ContentTemplate:
    """
    Utility class for managing content templates and campaign configurations.
    
    Handles template loading, variable substitution, and campaign-specific
    content generation guidelines.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the content template manager with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Template directories
        self.base_dir = os.path.dirname(os.path.dirname(__file__))  # social_media_automation/
        self.campaigns_dir = os.path.join(self.base_dir, 'campaigns')
        
        # Supported campaign types
        self.campaign_types = config.get('campaign_types', [
            'product_highlights', 'testimonials', 'educational_content'
        ])
        
        # Supported platforms
        self.supported_platforms = config.get('supported_platforms', [
            'twitter', 'facebook', 'instagram', 'youtube'
        ])
        
        # Template cache
        self._template_cache = {}
        self._config_cache = {}
        
        # Load all templates
        self._load_all_templates()
    
    def _load_all_templates(self) -> None:
        """Load all campaign templates and configurations."""
        try:
            for campaign_type in self.campaign_types:
                campaign_dir = os.path.join(self.campaigns_dir, campaign_type)
                
                if os.path.exists(campaign_dir):
                    # Load campaign configuration
                    config_path = os.path.join(campaign_dir, 'config.json')
                    if os.path.exists(config_path):
                        with open(config_path, 'r') as f:
                            self._config_cache[campaign_type] = json.load(f)
                    
                    # Load prompt templates
                    prompt_dir = os.path.join(campaign_dir, 'prompt_templates')
                    if os.path.exists(prompt_dir):
                        for template_file in os.listdir(prompt_dir):
                            if template_file.endswith('.txt'):
                                template_name = os.path.splitext(template_file)[0]
                                template_path = os.path.join(prompt_dir, template_file)
                                
                                with open(template_path, 'r') as f:
                                    template_content = f.read()
                                
                                cache_key = f"{campaign_type}_{template_name}"
                                self._template_cache[cache_key] = template_content
            
            self.logger.info(f"Loaded templates for {len(self._config_cache)} campaign types")
            
        except Exception as e:
            self.logger.error(f"Failed to load templates: {e}")
    
    def get_campaign_config(self, campaign_type: str) -> Dict[str, Any]:
        """Get configuration for a specific campaign type."""
        
        if campaign_type not in self._config_cache:
            raise ValueError(f"Campaign type not found: {campaign_type}")
        
        return self._config_cache[campaign_type].copy()
    
    def load_campaign_template(self, campaign_type: str, platform: str) -> Dict[str, Any]:
        """
        Load campaign template for specific platform.
        
        Args:
            campaign_type: Type of campaign (product_highlights, testimonials, etc.)
            platform: Target platform (twitter, facebook, instagram, youtube)
            
        Returns:
            Dictionary with template information and guidelines
        """
        try:
            # Get campaign configuration
            campaign_config = self.get_campaign_config(campaign_type)
            
            # Get platform-specific customization
            platform_config = campaign_config.get('platform_customization', {}).get(platform, {})
            
            # Load prompt template
            template_key = f"{campaign_type}_personalization"
            prompt_template = self._template_cache.get(template_key, '')
            
            # Combine into template object
            template = {
                'campaign_type': campaign_type,
                'platform': platform,
                'content_guidelines': campaign_config.get('content_guidelines', {}),
                'platform_settings': platform_config,
                'prompt_template': prompt_template,
                'ai_prompts': campaign_config.get('ai_prompts', {}),
                'video_requirements': campaign_config.get('video_requirements', {}),
                'scheduling': campaign_config.get('scheduling', {}),
                'compliance': campaign_config.get('compliance', {})
            }
            
            return template
            
        except Exception as e:
            self.logger.error(f"Failed to load template for {campaign_type}/{platform}: {e}")
            raise
    
    def generate_prompt(self, campaign_type: str, platform: str, 
                       variables: Dict[str, Any], prompt_type: str = 'caption') -> str:
        """
        Generate AI prompt with variable substitution.
        
        Args:
            campaign_type: Type of campaign
            platform: Target platform
            variables: Variables to substitute in template
            prompt_type: Type of prompt ('caption' or 'video')
            
        Returns:
            Generated prompt string with variables substituted
        """
        try:
            # Load template
            template = self.load_campaign_template(campaign_type, platform)
            prompt_template = template['prompt_template']
            
            if not prompt_template:
                raise ValueError(f"No prompt template found for {campaign_type}")
            
            # Extract the appropriate section based on prompt_type
            if prompt_type == 'caption':
                section_start = "## Caption Generation Prompt Template"
                section_end = "## Platform-Specific Customizations"
            elif prompt_type == 'video':
                section_start = "## Video Generation Prompt Template"
                section_end = "## Caption Generation Prompt Template"
            else:
                raise ValueError(f"Unsupported prompt type: {prompt_type}")
            
            # Extract section
            start_idx = prompt_template.find(section_start)
            end_idx = prompt_template.find(section_end)
            
            if start_idx == -1:
                # Fallback to full template
                section_template = prompt_template
            else:
                if end_idx == -1:
                    section_template = prompt_template[start_idx:]
                else:
                    section_template = prompt_template[start_idx:end_idx]
            
            # Prepare variables with defaults
            template_vars = self._prepare_template_variables(variables, template, platform)
            
            # Substitute variables
            generated_prompt = self._substitute_variables(section_template, template_vars)
            
            return generated_prompt
            
        except Exception as e:
            self.logger.error(f"Failed to generate prompt: {e}")
            raise
    
    def _prepare_template_variables(self, variables: Dict[str, Any], 
                                  template: Dict[str, Any], platform: str) -> Dict[str, Any]:
        """Prepare variables for template substitution with defaults."""
        
        # Start with provided variables
        template_vars = variables.copy()
        
        # Add platform-specific defaults
        platform_settings = self.config.get('default_settings', {}).get('platform_settings', {})
        platform_config = platform_settings.get(platform, {})
        
        template_vars.setdefault('platform', platform)
        template_vars.setdefault('character_limit', platform_config.get('character_limit', 280))
        template_vars.setdefault('video_duration', template.get('video_requirements', {}).get('preferred_duration', 30))
        
        # Add campaign-specific defaults
        content_guidelines = template.get('content_guidelines', {})
        template_vars.setdefault('key_benefits', ', '.join(content_guidelines.get('key_messages', [])))
        template_vars.setdefault('target_audience', 'health-conscious consumers')
        template_vars.setdefault('brand_voice', self.config.get('default_settings', {}).get('content_generation', {}).get('brand_voice', 'professional_friendly'))
        
        # Add platform-specific hashtags
        platform_settings = template.get('platform_settings', {})
        template_vars.setdefault('hashtags', platform_settings.get('hashtags', ['#AdvoCare']))
        
        return template_vars
    
    def _substitute_variables(self, template: str, variables: Dict[str, Any]) -> str:
        """Substitute variables in template string."""
        
        result = template
        
        # Find all variable placeholders {variable_name}
        pattern = r'\{([^}]+)\}'
        matches = re.findall(pattern, template)
        
        for match in matches:
            variable_name = match.strip()
            
            if variable_name in variables:
                value = variables[variable_name]
                
                # Convert lists to comma-separated strings
                if isinstance(value, list):
                    value = ', '.join(str(item) for item in value)
                elif not isinstance(value, str):
                    value = str(value)
                
                # Replace placeholder
                placeholder = '{' + variable_name + '}'
                result = result.replace(placeholder, value)
            else:
                # Log missing variable but don't fail
                self.logger.warning(f"Template variable not provided: {variable_name}")
        
        return result
    
    def get_content_guidelines(self, campaign_type: str, platform: str) -> Dict[str, Any]:
        """Get content guidelines for campaign type and platform."""
        
        try:
            template = self.load_campaign_template(campaign_type, platform)
            
            guidelines = {
                'key_messages': template.get('content_guidelines', {}).get('key_messages', []),
                'required_elements': template.get('content_guidelines', {}).get('required_elements', []),
                'tone': template.get('content_guidelines', {}).get('tone', 'professional'),
                'avoid_topics': template.get('content_guidelines', {}).get('avoid_topics', []),
                'platform_hashtags': template.get('platform_settings', {}).get('hashtags', []),
                'caption_style': template.get('platform_settings', {}).get('caption_style', 'engaging'),
                'video_length': template.get('platform_settings', {}).get('video_length', 30),
                'compliance': template.get('compliance', {})
            }
            
            return guidelines
            
        except Exception as e:
            self.logger.error(f"Failed to get content guidelines: {e}")
            return {}
    
    def validate_content(self, content: Dict[str, Any], campaign_type: str, 
                        platform: str) -> Dict[str, Any]:
        """
        Validate content against campaign guidelines.
        
        Args:
            content: Content to validate (caption, hashtags, etc.)
            campaign_type: Type of campaign
            platform: Target platform
            
        Returns:
            Validation result with issues and recommendations
        """
        try:
            guidelines = self.get_content_guidelines(campaign_type, platform)
            issues = []
            recommendations = []
            
            caption = content.get('caption', '')
            hashtags = content.get('hashtags', [])
            
            # Check character limits
            platform_settings = self.config.get('default_settings', {}).get('platform_settings', {})
            char_limit = platform_settings.get(platform, {}).get('character_limit', 280)
            
            full_text = caption + ' ' + ' '.join(hashtags)
            if len(full_text) > char_limit:
                issues.append(f"Content exceeds character limit: {len(full_text)} > {char_limit}")
                recommendations.append("Shorten caption or reduce hashtags")
            
            # Check required elements
            required_elements = guidelines.get('required_elements', [])
            for element in required_elements:
                if element == 'call_to_action':
                    cta_words = ['learn', 'discover', 'try', 'join', 'start', 'contact', 'visit']
                    if not any(word in caption.lower() for word in cta_words):
                        issues.append("Missing call-to-action")
                        recommendations.append("Add a clear call-to-action")
                elif element == 'product_name':
                    if 'advocare' not in caption.lower():
                        issues.append("AdvoCare brand name not mentioned")
                        recommendations.append("Include AdvoCare brand name")
            
            # Check avoid topics
            avoid_topics = guidelines.get('avoid_topics', [])
            for topic in avoid_topics:
                if topic == 'medical_claims':
                    medical_words = ['cure', 'treat', 'diagnose', 'prevent', 'disease']
                    if any(word in caption.lower() for word in medical_words):
                        issues.append("Contains potential medical claims")
                        recommendations.append("Remove medical language")
                elif topic == 'unrealistic_promises':
                    promise_words = ['guaranteed', 'instant', 'miracle', 'overnight']
                    if any(word in caption.lower() for word in promise_words):
                        issues.append("Contains unrealistic promises")
                        recommendations.append("Use more realistic language")
            
            # Check hashtag count
            hashtag_limit = self.config.get('default_settings', {}).get('content_generation', {}).get('hashtag_limit', 10)
            if len(hashtags) > hashtag_limit:
                issues.append(f"Too many hashtags: {len(hashtags)} > {hashtag_limit}")
                recommendations.append("Reduce number of hashtags")
            
            # Check compliance requirements
            compliance = guidelines.get('compliance', {})
            if compliance.get('required_disclaimers'):
                disclaimers = compliance['required_disclaimers']
                for disclaimer in disclaimers:
                    if disclaimer.lower() not in caption.lower():
                        issues.append(f"Missing required disclaimer: {disclaimer}")
                        recommendations.append(f"Add disclaimer: {disclaimer}")
            
            return {
                'valid': len(issues) == 0,
                'issues': issues,
                'recommendations': recommendations,
                'character_count': len(full_text),
                'character_limit': char_limit,
                'hashtag_count': len(hashtags),
                'hashtag_limit': hashtag_limit,
                'validated_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Content validation failed: {e}")
            return {
                'valid': False,
                'issues': [f"Validation error: {str(e)}"],
                'recommendations': [],
                'validated_at': datetime.now()
            }
    
    def get_template_variables(self, campaign_type: str) -> List[str]:
        """Get list of available template variables for campaign type."""
        
        try:
            template_key = f"{campaign_type}_personalization"
            template_content = self._template_cache.get(template_key, '')
            
            if not template_content:
                return []
            
            # Extract variable placeholders
            pattern = r'\{([^}]+)\}'
            variables = re.findall(pattern, template_content)
            
            # Remove duplicates and sort
            unique_variables = sorted(list(set(variables)))
            
            return unique_variables
            
        except Exception as e:
            self.logger.error(f"Failed to get template variables: {e}")
            return []
    
    def get_campaign_types(self) -> List[Dict[str, Any]]:
        """Get list of available campaign types with descriptions."""
        
        campaign_info = []
        
        for campaign_type in self.campaign_types:
            config = self._config_cache.get(campaign_type, {})
            
            campaign_info.append({
                'type': campaign_type,
                'name': campaign_type.replace('_', ' ').title(),
                'description': config.get('description', ''),
                'settings': config.get('settings', {}),
                'video_requirements': config.get('video_requirements', {}),
                'supported_platforms': list(config.get('platform_customization', {}).keys())
            })
        
        return campaign_info
    
    def get_platform_requirements(self, platform: str) -> Dict[str, Any]:
        """Get platform-specific requirements and limits."""
        
        platform_settings = self.config.get('default_settings', {}).get('platform_settings', {})
        platform_config = platform_settings.get(platform, {})
        
        return {
            'platform': platform,
            'character_limit': platform_config.get('character_limit', 280),
            'video_max_size_mb': platform_config.get('video_max_size_mb', 100),
            'video_max_duration': platform_config.get('video_max_duration', 60),
            'supported_formats': ['mp4', 'mov'],
            'optimal_aspect_ratios': ['16:9', '9:16', '1:1'],
            'hashtag_recommendations': 3 if platform == 'twitter' else 5
        }
    
    def refresh_templates(self) -> None:
        """Reload all templates from disk."""
        
        self._template_cache.clear()
        self._config_cache.clear()
        self._load_all_templates()
        
        self.logger.info("Templates refreshed from disk")
