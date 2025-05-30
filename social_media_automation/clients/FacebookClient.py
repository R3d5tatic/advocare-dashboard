"""
Facebook Client

Handles posting content to Facebook and Instagram using the Facebook Graph API.
Supports text posts, video uploads, and basic page management.
"""

import os
import json
import logging
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import mimetypes
from pathlib import Path

from utils.path_manager import path_manager

class FacebookClient:
    """
    Client for Facebook/Instagram API integration.
    
    Handles authentication, content posting to both Facebook and Instagram,
    and basic analytics through the Facebook Graph API.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Facebook client with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Facebook API credentials
        self.access_token = os.getenv('FACEBOOK_ACCESS_TOKEN')
        self.page_id = os.getenv('FACEBOOK_PAGE_ID')
        self.instagram_account_id = os.getenv('INSTAGRAM_ACCOUNT_ID')
        self.app_id = os.getenv('FACEBOOK_APP_ID')
        self.app_secret = os.getenv('FACEBOOK_APP_SECRET')
        
        # API endpoints
        self.base_url = 'https://graph.facebook.com/v18.0'
        
        # Platform settings
        platform_settings = config.get('default_settings', {}).get('platform_settings', {})
        self.facebook_settings = platform_settings.get('facebook', {})
        self.character_limit = self.facebook_settings.get('character_limit', 63206)
        self.video_max_size = self.facebook_settings.get('video_max_size_mb', 4000) * 1024 * 1024  # Convert to bytes
        self.video_max_duration = self.facebook_settings.get('video_max_duration', 240)
        
        # Rate limiting
        self.rate_limit_delay = 1.0
        self.last_request_time = 0
        
        # Validate credentials
        if not self.access_token:
            self.logger.warning("Facebook API access token not configured")
    
    def _enforce_rate_limit(self):
        """Enforce rate limiting between API requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            import time
            time.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = datetime.now().timestamp()
    
    def _make_request(self, endpoint: str, method: str = 'POST', data: Optional[Dict] = None, 
                     files: Optional[Dict] = None) -> Dict[str, Any]:
        """Make authenticated request to Facebook Graph API."""
        self._enforce_rate_limit()
        
        if not self.access_token:
            raise ValueError("Facebook API access token not configured")
        
        url = f"{self.base_url}/{endpoint}"
        
        # Add access token to data
        if data is None:
            data = {}
        data['access_token'] = self.access_token
        
        try:
            response = requests.request(
                method=method,
                url=url,
                data=data,
                files=files,
                timeout=300  # 5 minute timeout for video uploads
            )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Facebook API request failed: {e}")
            if hasattr(e, 'response') and e.response:
                self.logger.error(f"Response: {e.response.text}")
            raise
    
    def post_content(self, video_path: Optional[str] = None, caption: str = '', 
                    metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Post content to Facebook.
        
        Args:
            video_path: Path to video file (optional)
            caption: Text content for the post
            metadata: Additional metadata for the post
            
        Returns:
            Dictionary with posting result and post information
        """
        try:
            if not self.page_id:
                raise ValueError("Facebook Page ID not configured")
            
            # Validate caption length
            if len(caption) > self.character_limit:
                self.logger.warning(f"Caption exceeds character limit ({len(caption)} > {self.character_limit})")
                caption = caption[:self.character_limit-3] + '...'
            
            # Post with video or text only
            if video_path and os.path.exists(video_path):
                result = self._post_video(caption, video_path)
            else:
                result = self._post_text(caption)
            
            # Process response
            post_info = {
                'platform': 'facebook',
                'post_id': result.get('id'),
                'message': caption,
                'posted_at': datetime.now(),
                'status': 'posted',
                'url': f"https://facebook.com/{result.get('id')}" if result.get('id') else None,
                'api_response': result
            }
            
            self.logger.info(f"Successfully posted to Facebook: {post_info['post_id']}")
            return post_info
            
        except Exception as e:
            self.logger.error(f"Failed to post to Facebook: {e}")
            return {
                'platform': 'facebook',
                'status': 'failed',
                'error': str(e),
                'posted_at': datetime.now()
            }
    
    def _post_text(self, message: str) -> Dict[str, Any]:
        """Post text-only content to Facebook page."""
        data = {
            'message': message
        }
        
        return self._make_request(f'{self.page_id}/feed', data=data)
    
    def _post_video(self, message: str, video_path: str) -> Dict[str, Any]:
        """Post video content to Facebook page."""
        # Check file size
        file_size = os.path.getsize(video_path)
        if file_size > self.video_max_size:
            self.logger.error(f"Video file too large: {file_size} bytes > {self.video_max_size} bytes")
            raise ValueError("Video file too large for Facebook")
        
        # Get media type
        mime_type, _ = mimetypes.guess_type(video_path)
        if not mime_type or not mime_type.startswith('video/'):
            self.logger.error(f"Invalid video file type: {mime_type}")
            raise ValueError("Invalid video file type")
        
        # Upload video
        with open(video_path, 'rb') as video_file:
            files = {'source': video_file}
            data = {
                'description': message,
                'title': 'AdvoCare Content'
            }
            
            return self._make_request(f'{self.page_id}/videos', data=data, files=files)
    
    def post_to_instagram(self, video_path: Optional[str] = None, caption: str = '', 
                         metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Post content to Instagram (requires Instagram Business Account).
        
        Args:
            video_path: Path to video file (optional)
            caption: Text content for the post
            metadata: Additional metadata for the post
            
        Returns:
            Dictionary with posting result and post information
        """
        try:
            if not self.instagram_account_id:
                raise ValueError("Instagram Account ID not configured")
            
            # Instagram has different character limits
            instagram_char_limit = 2200
            if len(caption) > instagram_char_limit:
                self.logger.warning(f"Caption exceeds Instagram character limit ({len(caption)} > {instagram_char_limit})")
                caption = caption[:instagram_char_limit-3] + '...'
            
            if video_path and os.path.exists(video_path):
                result = self._post_instagram_video(caption, video_path)
            else:
                # Instagram requires media for posts, so we can't post text-only
                raise ValueError("Instagram posts require media content")
            
            # Process response
            post_info = {
                'platform': 'instagram',
                'post_id': result.get('id'),
                'caption': caption,
                'posted_at': datetime.now(),
                'status': 'posted',
                'url': f"https://instagram.com/p/{result.get('id')}" if result.get('id') else None,
                'api_response': result
            }
            
            self.logger.info(f"Successfully posted to Instagram: {post_info['post_id']}")
            return post_info
            
        except Exception as e:
            self.logger.error(f"Failed to post to Instagram: {e}")
            return {
                'platform': 'instagram',
                'status': 'failed',
                'error': str(e),
                'posted_at': datetime.now()
            }
    
    def _post_instagram_video(self, caption: str, video_path: str) -> Dict[str, Any]:
        """Post video content to Instagram."""
        # Check file size (Instagram has smaller limits)
        instagram_video_limit = 100 * 1024 * 1024  # 100MB
        file_size = os.path.getsize(video_path)
        if file_size > instagram_video_limit:
            self.logger.error(f"Video file too large for Instagram: {file_size} bytes > {instagram_video_limit} bytes")
            raise ValueError("Video file too large for Instagram")
        
        # Step 1: Upload video and create media container
        with open(video_path, 'rb') as video_file:
            files = {'source': video_file}
            data = {
                'caption': caption,
                'media_type': 'VIDEO'
            }
            
            container_response = self._make_request(
                f'{self.instagram_account_id}/media',
                data=data,
                files=files
            )
            
            container_id = container_response.get('id')
            if not container_id:
                raise ValueError("Failed to create Instagram media container")
        
        # Step 2: Publish the media container
        publish_data = {
            'creation_id': container_id
        }
        
        return self._make_request(
            f'{self.instagram_account_id}/media_publish',
            data=publish_data
        )
    
    def get_post_metrics(self, post_id: str, platform: str = 'facebook') -> Dict[str, Any]:
        """
        Get metrics for a posted content.
        
        Args:
            post_id: ID of the post to analyze
            platform: Platform ('facebook' or 'instagram')
            
        Returns:
            Dictionary with post metrics
        """
        try:
            if platform == 'facebook':
                # Facebook post insights
                metrics_fields = 'insights.metric(post_impressions,post_engaged_users,post_clicks,post_reactions_like_total)'
                response = self._make_request(
                    f'{post_id}',
                    method='GET',
                    data={'fields': metrics_fields}
                )
                
                insights = response.get('insights', {}).get('data', [])
                metrics = {}
                
                for insight in insights:
                    metric_name = insight.get('name')
                    values = insight.get('values', [])
                    if values:
                        metrics[metric_name] = values[0].get('value', 0)
                
                return {
                    'post_id': post_id,
                    'platform': 'facebook',
                    'metrics': metrics,
                    'retrieved_at': datetime.now()
                }
                
            elif platform == 'instagram':
                # Instagram post insights
                metrics_fields = 'insights.metric(impressions,reach,engagement)'
                response = self._make_request(
                    f'{post_id}',
                    method='GET',
                    data={'fields': metrics_fields}
                )
                
                insights = response.get('insights', {}).get('data', [])
                metrics = {}
                
                for insight in insights:
                    metric_name = insight.get('name')
                    values = insight.get('values', [])
                    if values:
                        metrics[metric_name] = values[0].get('value', 0)
                
                return {
                    'post_id': post_id,
                    'platform': 'instagram',
                    'metrics': metrics,
                    'retrieved_at': datetime.now()
                }
            
        except Exception as e:
            self.logger.error(f"Failed to get {platform} post metrics: {e}")
            return {
                'post_id': post_id,
                'platform': platform,
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def delete_post(self, post_id: str) -> Dict[str, Any]:
        """
        Delete a Facebook or Instagram post.
        
        Args:
            post_id: ID of the post to delete
            
        Returns:
            Dictionary with deletion result
        """
        try:
            response = self._make_request(f'{post_id}', method='DELETE')
            
            return {
                'post_id': post_id,
                'platform': 'facebook',
                'status': 'deleted',
                'deleted_at': datetime.now(),
                'api_response': response
            }
            
        except Exception as e:
            self.logger.error(f"Failed to delete post: {e}")
            return {
                'post_id': post_id,
                'platform': 'facebook',
                'status': 'delete_failed',
                'error': str(e),
                'attempted_at': datetime.now()
            }
    
    def get_page_info(self) -> Dict[str, Any]:
        """Get information about the Facebook page."""
        try:
            if not self.page_id:
                raise ValueError("Facebook Page ID not configured")
            
            response = self._make_request(
                f'{self.page_id}',
                method='GET',
                data={'fields': 'id,name,username,followers_count,fan_count'}
            )
            
            return {
                'platform': 'facebook',
                'page_id': response.get('id'),
                'name': response.get('name'),
                'username': response.get('username'),
                'followers_count': response.get('followers_count', 0),
                'fan_count': response.get('fan_count', 0),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get page info: {e}")
            return {
                'platform': 'facebook',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def get_instagram_account_info(self) -> Dict[str, Any]:
        """Get information about the Instagram business account."""
        try:
            if not self.instagram_account_id:
                raise ValueError("Instagram Account ID not configured")
            
            response = self._make_request(
                f'{self.instagram_account_id}',
                method='GET',
                data={'fields': 'id,username,followers_count,media_count'}
            )
            
            return {
                'platform': 'instagram',
                'account_id': response.get('id'),
                'username': response.get('username'),
                'followers_count': response.get('followers_count', 0),
                'media_count': response.get('media_count', 0),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get Instagram account info: {e}")
            return {
                'platform': 'instagram',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def validate_credentials(self) -> Dict[str, bool]:
        """Validate Facebook and Instagram API credentials."""
        results = {
            'facebook': False,
            'instagram': False
        }
        
        try:
            # Test Facebook access
            if self.page_id:
                page_info = self.get_page_info()
                results['facebook'] = 'error' not in page_info
        except Exception:
            pass
        
        try:
            # Test Instagram access
            if self.instagram_account_id:
                instagram_info = self.get_instagram_account_info()
                results['instagram'] = 'error' not in instagram_info
        except Exception:
            pass
        
        return results
    
    def get_platform_limits(self) -> Dict[str, Dict[str, Any]]:
        """Get platform-specific limits and capabilities."""
        return {
            'facebook': {
                'character_limit': self.character_limit,
                'video_max_size_mb': self.video_max_size // (1024 * 1024),
                'video_max_duration_seconds': self.video_max_duration,
                'supported_video_formats': ['mp4', 'mov', 'avi'],
                'rate_limit_delay': self.rate_limit_delay,
                'posts_per_hour': 25  # Approximate limit
            },
            'instagram': {
                'character_limit': 2200,
                'video_max_size_mb': 100,
                'video_max_duration_seconds': 60,
                'supported_video_formats': ['mp4', 'mov'],
                'rate_limit_delay': self.rate_limit_delay,
                'posts_per_hour': 25  # Approximate limit
            }
        }
