"""
Video AI Client

Handles AI-powered video generation and editing using various AI services
like Runway ML, Synthesia, or other video generation APIs.
"""

import os
import json
import logging
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import tempfile
from pathlib import Path

from utils.path_manager import path_manager

class VideoAIClient:
    """
    Client for AI video generation and editing services.
    
    Supports multiple AI video services with fallback capabilities.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Video AI client with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get AI service configuration
        ai_services = config.get('ai_services', {}).get('video_generation', {})
        self.primary_service = ai_services.get('primary', 'runway_ml')
        self.fallback_service = ai_services.get('fallback', 'synthesia')
        
        # Initialize service clients
        self.services = {
            'runway_ml': self._init_runway_client(),
            'synthesia': self._init_synthesia_client(),
            'custom': self._init_custom_client()
        }
        
        # Rate limiting
        self.rate_limit_delay = 1.0  # seconds between requests
        self.last_request_time = 0
        
        # Create temp directory for video processing
        self.temp_dir = path_manager.get_social_media_path("temp", "video_ai")
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def _init_runway_client(self) -> Dict[str, Any]:
        """Initialize Runway ML client configuration."""
        return {
            'api_key': os.getenv('RUNWAY_API_KEY'),
            'base_url': 'https://api.runwayml.com/v1',
            'supported_formats': ['mp4', 'mov'],
            'max_duration': 10,  # seconds
            'max_resolution': '1920x1080'
        }
    
    def _init_synthesia_client(self) -> Dict[str, Any]:
        """Initialize Synthesia client configuration."""
        return {
            'api_key': os.getenv('SYNTHESIA_API_KEY'),
            'base_url': 'https://api.synthesia.io/v2',
            'supported_formats': ['mp4'],
            'max_duration': 60,  # seconds
            'max_resolution': '1920x1080'
        }
    
    def _init_custom_client(self) -> Dict[str, Any]:
        """Initialize custom AI service client configuration."""
        return {
            'api_key': os.getenv('CUSTOM_VIDEO_AI_API_KEY'),
            'base_url': os.getenv('CUSTOM_VIDEO_AI_URL'),
            'supported_formats': ['mp4', 'mov', 'avi'],
            'max_duration': 300,  # seconds
            'max_resolution': '4096x2160'
        }
    
    def _enforce_rate_limit(self):
        """Enforce rate limiting between API requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            import time
            time.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = datetime.now().timestamp()
    
    def _make_request(self, service: str, endpoint: str, method: str = 'POST', 
                     data: Optional[Dict] = None, files: Optional[Dict] = None) -> Dict[str, Any]:
        """Make authenticated request to AI service."""
        self._enforce_rate_limit()
        
        service_config = self.services.get(service)
        if not service_config or not service_config.get('api_key'):
            raise ValueError(f"Service {service} not configured or missing API key")
        
        url = f"{service_config['base_url']}/{endpoint}"
        headers = {
            'Authorization': f"Bearer {service_config['api_key']}",
            'User-Agent': 'AdvoCare-Dashboard/1.0'
        }
        
        if data and not files:
            headers['Content-Type'] = 'application/json'
            data = json.dumps(data)
        
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                data=data,
                files=files,
                timeout=300  # 5 minute timeout for video processing
            )
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Request to {service} failed: {e}")
            raise
    
    def generate_video_from_text(self, prompt: str, style: str = 'professional', 
                                duration: int = 10, service: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate video from text prompt using AI.
        
        Args:
            prompt: Text description of the video to generate
            style: Video style (professional, casual, animated, etc.)
            duration: Video duration in seconds
            service: Specific service to use (optional)
            
        Returns:
            Dictionary with video generation result
        """
        service = service or self.primary_service
        
        try:
            if service == 'runway_ml':
                return self._generate_runway_video(prompt, style, duration)
            elif service == 'synthesia':
                return self._generate_synthesia_video(prompt, style, duration)
            elif service == 'custom':
                return self._generate_custom_video(prompt, style, duration)
            else:
                raise ValueError(f"Unsupported service: {service}")
                
        except Exception as e:
            self.logger.warning(f"Primary service {service} failed: {e}")
            
            # Try fallback service
            if service != self.fallback_service:
                self.logger.info(f"Trying fallback service: {self.fallback_service}")
                return self.generate_video_from_text(prompt, style, duration, self.fallback_service)
            else:
                raise
    
    def _generate_runway_video(self, prompt: str, style: str, duration: int) -> Dict[str, Any]:
        """Generate video using Runway ML API."""
        data = {
            'prompt': prompt,
            'style': style,
            'duration': min(duration, 10),  # Runway ML limit
            'resolution': '1920x1080',
            'format': 'mp4'
        }
        
        result = self._make_request('runway_ml', 'generate', data=data)
        
        return {
            'service': 'runway_ml',
            'video_id': result.get('id'),
            'status': result.get('status', 'processing'),
            'video_url': result.get('video_url'),
            'duration': duration,
            'format': 'mp4',
            'resolution': '1920x1080',
            'created_at': datetime.now()
        }
    
    def _generate_synthesia_video(self, prompt: str, style: str, duration: int) -> Dict[str, Any]:
        """Generate video using Synthesia API."""
        data = {
            'script': prompt,
            'avatar': self._get_avatar_for_style(style),
            'voice': self._get_voice_for_style(style),
            'background': self._get_background_for_style(style)
        }
        
        result = self._make_request('synthesia', 'videos', data=data)
        
        return {
            'service': 'synthesia',
            'video_id': result.get('id'),
            'status': result.get('status', 'processing'),
            'video_url': result.get('download_url'),
            'duration': duration,
            'format': 'mp4',
            'resolution': '1920x1080',
            'created_at': datetime.now()
        }
    
    def _generate_custom_video(self, prompt: str, style: str, duration: int) -> Dict[str, Any]:
        """Generate video using custom AI service."""
        data = {
            'prompt': prompt,
            'style': style,
            'duration': duration,
            'quality': 'high',
            'format': 'mp4'
        }
        
        result = self._make_request('custom', 'generate', data=data)
        
        return {
            'service': 'custom',
            'video_id': result.get('id'),
            'status': result.get('status', 'processing'),
            'video_url': result.get('url'),
            'duration': duration,
            'format': 'mp4',
            'resolution': result.get('resolution', '1920x1080'),
            'created_at': datetime.now()
        }
    
    def enhance_existing_video(self, video_path: str, enhancements: List[str], 
                              service: Optional[str] = None) -> Dict[str, Any]:
        """
        Enhance existing video with AI improvements.
        
        Args:
            video_path: Path to the video file to enhance
            enhancements: List of enhancements to apply (upscale, stabilize, etc.)
            service: Specific service to use (optional)
            
        Returns:
            Dictionary with enhancement result
        """
        service = service or self.primary_service
        
        if not os.path.exists(video_path):
            raise FileNotFoundError(f"Video file not found: {video_path}")
        
        try:
            with open(video_path, 'rb') as video_file:
                files = {'video': video_file}
                data = {'enhancements': json.dumps(enhancements)}
                
                if service == 'runway_ml':
                    result = self._make_request('runway_ml', 'enhance', files=files, data=data)
                elif service == 'custom':
                    result = self._make_request('custom', 'enhance', files=files, data=data)
                else:
                    raise ValueError(f"Service {service} does not support video enhancement")
                
                return {
                    'service': service,
                    'enhancement_id': result.get('id'),
                    'status': result.get('status', 'processing'),
                    'enhanced_video_url': result.get('enhanced_url'),
                    'enhancements_applied': enhancements,
                    'created_at': datetime.now()
                }
                
        except Exception as e:
            self.logger.error(f"Video enhancement failed: {e}")
            raise
    
    def get_generation_status(self, video_id: str, service: str) -> Dict[str, Any]:
        """
        Check the status of a video generation or enhancement job.
        
        Args:
            video_id: ID of the video generation job
            service: Service that is processing the video
            
        Returns:
            Dictionary with current status and details
        """
        try:
            if service == 'runway_ml':
                result = self._make_request('runway_ml', f'status/{video_id}', method='GET')
            elif service == 'synthesia':
                result = self._make_request('synthesia', f'videos/{video_id}', method='GET')
            elif service == 'custom':
                result = self._make_request('custom', f'status/{video_id}', method='GET')
            else:
                raise ValueError(f"Unsupported service: {service}")
            
            return {
                'video_id': video_id,
                'service': service,
                'status': result.get('status'),
                'progress': result.get('progress', 0),
                'video_url': result.get('video_url') or result.get('download_url'),
                'error': result.get('error'),
                'estimated_completion': result.get('estimated_completion'),
                'checked_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Status check failed for {video_id}: {e}")
            return {
                'video_id': video_id,
                'service': service,
                'status': 'error',
                'error': str(e),
                'checked_at': datetime.now()
            }
    
    def download_video(self, video_url: str, output_path: str) -> str:
        """
        Download generated video from AI service.
        
        Args:
            video_url: URL of the generated video
            output_path: Local path to save the video
            
        Returns:
            Path to the downloaded video file
        """
        try:
            response = requests.get(video_url, stream=True, timeout=300)
            response.raise_for_status()
            
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            with open(output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            self.logger.info(f"Video downloaded to: {output_path}")
            return output_path
            
        except Exception as e:
            self.logger.error(f"Video download failed: {e}")
            raise
    
    def _get_avatar_for_style(self, style: str) -> str:
        """Get appropriate avatar for video style (Synthesia)."""
        avatar_map = {
            'professional': 'anna_costume1_cameraA',
            'casual': 'james_costume1_cameraA',
            'friendly': 'sarah_costume1_cameraA',
            'corporate': 'michael_costume1_cameraA'
        }
        return avatar_map.get(style, 'anna_costume1_cameraA')
    
    def _get_voice_for_style(self, style: str) -> str:
        """Get appropriate voice for video style (Synthesia)."""
        voice_map = {
            'professional': 'en-US-AriaNeural',
            'casual': 'en-US-JennyNeural',
            'friendly': 'en-US-GuyNeural',
            'corporate': 'en-US-DavisNeural'
        }
        return voice_map.get(style, 'en-US-AriaNeural')
    
    def _get_background_for_style(self, style: str) -> str:
        """Get appropriate background for video style (Synthesia)."""
        background_map = {
            'professional': 'office_modern',
            'casual': 'home_office',
            'friendly': 'living_room',
            'corporate': 'conference_room'
        }
        return background_map.get(style, 'office_modern')
    
    def get_service_limits(self, service: str) -> Dict[str, Any]:
        """Get service-specific limits and capabilities."""
        service_config = self.services.get(service, {})
        return {
            'max_duration': service_config.get('max_duration', 60),
            'max_resolution': service_config.get('max_resolution', '1920x1080'),
            'supported_formats': service_config.get('supported_formats', ['mp4']),
            'rate_limit': self.rate_limit_delay
        }
