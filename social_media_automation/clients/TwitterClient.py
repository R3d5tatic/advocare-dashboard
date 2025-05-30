"""
Twitter Client

Handles posting content to Twitter/X platform using the Twitter API v2.
Supports text posts, media uploads, and basic engagement tracking.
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

class TwitterClient:
    """
    Client for Twitter/X API integration.
    
    Handles authentication, content posting, and basic analytics.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Twitter client with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Twitter API credentials
        self.api_key = os.getenv('TWITTER_API_KEY')
        self.api_secret = os.getenv('TWITTER_API_SECRET')
        self.access_token = os.getenv('TWITTER_ACCESS_TOKEN')
        self.access_token_secret = os.getenv('TWITTER_ACCESS_TOKEN_SECRET')
        self.bearer_token = os.getenv('TWITTER_BEARER_TOKEN')
        
        # API endpoints
        self.base_url = 'https://api.twitter.com/2'
        self.upload_url = 'https://upload.twitter.com/1.1'
        
        # Platform settings
        platform_settings = config.get('default_settings', {}).get('platform_settings', {})
        self.twitter_settings = platform_settings.get('twitter', {})
        self.character_limit = self.twitter_settings.get('character_limit', 280)
        self.video_max_size = self.twitter_settings.get('video_max_size_mb', 512) * 1024 * 1024  # Convert to bytes
        self.video_max_duration = self.twitter_settings.get('video_max_duration', 140)
        
        # Rate limiting
        self.rate_limit_delay = 1.0
        self.last_request_time = 0
        
        # Validate credentials
        if not all([self.api_key, self.api_secret, self.access_token, self.access_token_secret]):
            self.logger.warning("Twitter API credentials not fully configured")
    
    def _enforce_rate_limit(self):
        """Enforce rate limiting between API requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            import time
            time.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = datetime.now().timestamp()
    
    def _get_auth_headers(self, include_bearer: bool = False) -> Dict[str, str]:
        """Get authentication headers for API requests."""
        if include_bearer and self.bearer_token:
            return {
                'Authorization': f'Bearer {self.bearer_token}',
                'Content-Type': 'application/json'
            }
        else:
            # OAuth 1.0a headers would be generated here
            # For simplicity, using bearer token approach
            return {
                'Authorization': f'Bearer {self.bearer_token}',
                'Content-Type': 'application/json'
            }
    
    def _make_request(self, endpoint: str, method: str = 'POST', data: Optional[Dict] = None, 
                     files: Optional[Dict] = None, base_url: Optional[str] = None) -> Dict[str, Any]:
        """Make authenticated request to Twitter API."""
        self._enforce_rate_limit()
        
        if not self.bearer_token:
            raise ValueError("Twitter API credentials not configured")
        
        url = f"{base_url or self.base_url}/{endpoint}"
        headers = self._get_auth_headers(include_bearer=True)
        
        # Remove content-type for file uploads
        if files:
            headers.pop('Content-Type', None)
        
        try:
            if data and not files:
                data = json.dumps(data)
            
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                data=data,
                files=files,
                timeout=60
            )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Twitter API request failed: {e}")
            if hasattr(e, 'response') and e.response:
                self.logger.error(f"Response: {e.response.text}")
            raise
    
    def post_content(self, video_path: Optional[str] = None, caption: str = '', 
                    metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Post content to Twitter.
        
        Args:
            video_path: Path to video file (optional)
            caption: Text content for the tweet
            metadata: Additional metadata for the post
            
        Returns:
            Dictionary with posting result and tweet information
        """
        try:
            # Validate caption length
            if len(caption) > self.character_limit:
                self.logger.warning(f"Caption exceeds character limit ({len(caption)} > {self.character_limit})")
                caption = caption[:self.character_limit-3] + '...'
            
            media_ids = []
            
            # Upload video if provided
            if video_path and os.path.exists(video_path):
                media_id = self._upload_video(video_path)
                if media_id:
                    media_ids.append(media_id)
            
            # Create tweet data
            tweet_data = {
                'text': caption
            }
            
            # Add media if uploaded
            if media_ids:
                tweet_data['media'] = {
                    'media_ids': media_ids
                }
            
            # Post tweet
            result = self._make_request('tweets', data=tweet_data)
            
            # Process response
            tweet_info = {
                'platform': 'twitter',
                'tweet_id': result.get('data', {}).get('id'),
                'text': caption,
                'media_ids': media_ids,
                'posted_at': datetime.now(),
                'status': 'posted',
                'url': f"https://twitter.com/user/status/{result.get('data', {}).get('id')}" if result.get('data', {}).get('id') else None,
                'api_response': result
            }
            
            self.logger.info(f"Successfully posted to Twitter: {tweet_info['tweet_id']}")
            return tweet_info
            
        except Exception as e:
            self.logger.error(f"Failed to post to Twitter: {e}")
            return {
                'platform': 'twitter',
                'status': 'failed',
                'error': str(e),
                'posted_at': datetime.now()
            }
    
    def _upload_video(self, video_path: str) -> Optional[str]:
        """
        Upload video to Twitter.
        
        Args:
            video_path: Path to the video file
            
        Returns:
            Media ID if successful, None otherwise
        """
        try:
            # Check file size
            file_size = os.path.getsize(video_path)
            if file_size > self.video_max_size:
                self.logger.error(f"Video file too large: {file_size} bytes > {self.video_max_size} bytes")
                return None
            
            # Get media type
            mime_type, _ = mimetypes.guess_type(video_path)
            if not mime_type or not mime_type.startswith('video/'):
                self.logger.error(f"Invalid video file type: {mime_type}")
                return None
            
            # Initialize upload
            init_data = {
                'command': 'INIT',
                'media_type': mime_type,
                'total_bytes': file_size,
                'media_category': 'tweet_video'
            }
            
            init_response = self._make_request(
                'media/upload.json',
                data=init_data,
                base_url=self.upload_url
            )
            
            media_id = init_response.get('media_id_string')
            if not media_id:
                self.logger.error("Failed to initialize video upload")
                return None
            
            # Upload video in chunks
            chunk_size = 5 * 1024 * 1024  # 5MB chunks
            segment_index = 0
            
            with open(video_path, 'rb') as video_file:
                while True:
                    chunk = video_file.read(chunk_size)
                    if not chunk:
                        break
                    
                    append_data = {
                        'command': 'APPEND',
                        'media_id': media_id,
                        'segment_index': segment_index
                    }
                    
                    files = {'media': chunk}
                    
                    self._make_request(
                        'media/upload.json',
                        data=append_data,
                        files=files,
                        base_url=self.upload_url
                    )
                    
                    segment_index += 1
            
            # Finalize upload
            finalize_data = {
                'command': 'FINALIZE',
                'media_id': media_id
            }
            
            finalize_response = self._make_request(
                'media/upload.json',
                data=finalize_data,
                base_url=self.upload_url
            )
            
            # Check processing status if needed
            processing_info = finalize_response.get('processing_info')
            if processing_info:
                self._wait_for_processing(media_id)
            
            self.logger.info(f"Successfully uploaded video: {media_id}")
            return media_id
            
        except Exception as e:
            self.logger.error(f"Video upload failed: {e}")
            return None
    
    def _wait_for_processing(self, media_id: str, max_wait: int = 300) -> bool:
        """
        Wait for video processing to complete.
        
        Args:
            media_id: Media ID to check
            max_wait: Maximum wait time in seconds
            
        Returns:
            True if processing completed successfully
        """
        import time
        
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            try:
                status_response = self._make_request(
                    f'media/upload.json?command=STATUS&media_id={media_id}',
                    method='GET',
                    base_url=self.upload_url
                )
                
                processing_info = status_response.get('processing_info', {})
                state = processing_info.get('state')
                
                if state == 'succeeded':
                    return True
                elif state == 'failed':
                    error = processing_info.get('error', {})
                    self.logger.error(f"Video processing failed: {error}")
                    return False
                elif state == 'in_progress':
                    check_after = processing_info.get('check_after_secs', 5)
                    time.sleep(check_after)
                else:
                    time.sleep(5)
                    
            except Exception as e:
                self.logger.error(f"Error checking processing status: {e}")
                time.sleep(5)
        
        self.logger.error("Video processing timeout")
        return False
    
    def get_tweet_metrics(self, tweet_id: str) -> Dict[str, Any]:
        """
        Get metrics for a posted tweet.
        
        Args:
            tweet_id: ID of the tweet to analyze
            
        Returns:
            Dictionary with tweet metrics
        """
        try:
            # Get tweet with metrics
            params = {
                'tweet.fields': 'public_metrics,created_at,author_id',
                'expansions': 'author_id'
            }
            
            response = self._make_request(
                f'tweets/{tweet_id}',
                method='GET',
                data=params
            )
            
            tweet_data = response.get('data', {})
            metrics = tweet_data.get('public_metrics', {})
            
            return {
                'tweet_id': tweet_id,
                'platform': 'twitter',
                'metrics': {
                    'retweets': metrics.get('retweet_count', 0),
                    'likes': metrics.get('like_count', 0),
                    'replies': metrics.get('reply_count', 0),
                    'quotes': metrics.get('quote_count', 0),
                    'impressions': metrics.get('impression_count', 0)
                },
                'created_at': tweet_data.get('created_at'),
                'author_id': tweet_data.get('author_id'),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get tweet metrics: {e}")
            return {
                'tweet_id': tweet_id,
                'platform': 'twitter',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def delete_tweet(self, tweet_id: str) -> Dict[str, Any]:
        """
        Delete a tweet.
        
        Args:
            tweet_id: ID of the tweet to delete
            
        Returns:
            Dictionary with deletion result
        """
        try:
            response = self._make_request(f'tweets/{tweet_id}', method='DELETE')
            
            return {
                'tweet_id': tweet_id,
                'platform': 'twitter',
                'status': 'deleted',
                'deleted_at': datetime.now(),
                'api_response': response
            }
            
        except Exception as e:
            self.logger.error(f"Failed to delete tweet: {e}")
            return {
                'tweet_id': tweet_id,
                'platform': 'twitter',
                'status': 'delete_failed',
                'error': str(e),
                'attempted_at': datetime.now()
            }
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get information about the authenticated user."""
        try:
            response = self._make_request('users/me', method='GET')
            
            user_data = response.get('data', {})
            
            return {
                'platform': 'twitter',
                'user_id': user_data.get('id'),
                'username': user_data.get('username'),
                'name': user_data.get('name'),
                'verified': user_data.get('verified', False),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get user info: {e}")
            return {
                'platform': 'twitter',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def validate_credentials(self) -> bool:
        """Validate Twitter API credentials."""
        try:
            user_info = self.get_user_info()
            return 'error' not in user_info
        except Exception:
            return False
    
    def get_platform_limits(self) -> Dict[str, Any]:
        """Get platform-specific limits and capabilities."""
        return {
            'character_limit': self.character_limit,
            'video_max_size_mb': self.video_max_size // (1024 * 1024),
            'video_max_duration_seconds': self.video_max_duration,
            'supported_video_formats': ['mp4', 'mov'],
            'rate_limit_delay': self.rate_limit_delay,
            'daily_tweet_limit': 300,  # Approximate limit
            'media_per_tweet': 4
        }
