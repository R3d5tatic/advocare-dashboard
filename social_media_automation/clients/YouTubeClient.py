"""
YouTube Client

Handles uploading videos to YouTube using the YouTube Data API v3.
Supports video uploads, metadata management, and basic analytics.
"""

import os
import json
import logging
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
import mimetypes
from urllib.parse import urlencode
from pathlib import Path

from utils.path_manager import path_manager

class YouTubeClient:
    """
    Client for YouTube API integration.
    
    Handles authentication, video uploads, and basic channel management
    through the YouTube Data API v3.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the YouTube client with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # YouTube API credentials
        self.api_key = os.getenv('YOUTUBE_API_KEY')
        self.access_token = os.getenv('YOUTUBE_ACCESS_TOKEN')
        self.refresh_token = os.getenv('YOUTUBE_REFRESH_TOKEN')
        self.client_id = os.getenv('YOUTUBE_CLIENT_ID')
        self.client_secret = os.getenv('YOUTUBE_CLIENT_SECRET')
        
        # API endpoints
        self.base_url = 'https://www.googleapis.com/youtube/v3'
        self.upload_url = 'https://www.googleapis.com/upload/youtube/v3'
        self.oauth_url = 'https://oauth2.googleapis.com/token'
        
        # Platform settings
        platform_settings = config.get('default_settings', {}).get('platform_settings', {})
        self.youtube_settings = platform_settings.get('youtube', {})
        self.title_limit = self.youtube_settings.get('title_limit', 100)
        self.description_limit = self.youtube_settings.get('description_limit', 5000)
        self.video_max_size = self.youtube_settings.get('video_max_size_mb', 128000) * 1024 * 1024  # Convert to bytes
        self.video_max_duration = self.youtube_settings.get('video_max_duration', 43200)  # 12 hours
        
        # Rate limiting
        self.rate_limit_delay = 2.0  # YouTube has stricter rate limits
        self.last_request_time = 0
        
        # Validate credentials
        if not self.api_key:
            self.logger.warning("YouTube API key not configured")
    
    def _enforce_rate_limit(self):
        """Enforce rate limiting between API requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            import time
            time.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = datetime.now().timestamp()
    
    def _refresh_access_token(self) -> bool:
        """Refresh the access token using the refresh token."""
        if not all([self.refresh_token, self.client_id, self.client_secret]):
            self.logger.error("Missing OAuth credentials for token refresh")
            return False
        
        try:
            data = {
                'client_id': self.client_id,
                'client_secret': self.client_secret,
                'refresh_token': self.refresh_token,
                'grant_type': 'refresh_token'
            }
            
            response = requests.post(self.oauth_url, data=data, timeout=30)
            response.raise_for_status()
            
            token_data = response.json()
            self.access_token = token_data.get('access_token')
            
            if self.access_token:
                self.logger.info("Successfully refreshed YouTube access token")
                return True
            else:
                self.logger.error("No access token in refresh response")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to refresh access token: {e}")
            return False
    
    def _get_auth_headers(self) -> Dict[str, str]:
        """Get authentication headers for API requests."""
        if not self.access_token:
            raise ValueError("YouTube access token not configured")
        
        return {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json'
        }
    
    def _make_request(self, endpoint: str, method: str = 'POST', data: Optional[Dict] = None, 
                     files: Optional[Dict] = None, params: Optional[Dict] = None,
                     base_url: Optional[str] = None) -> Dict[str, Any]:
        """Make authenticated request to YouTube API."""
        self._enforce_rate_limit()
        
        url = f"{base_url or self.base_url}/{endpoint}"
        
        # Add API key to params for GET requests
        if method == 'GET':
            if params is None:
                params = {}
            params['key'] = self.api_key
            url += '?' + urlencode(params)
            headers = {}
        else:
            headers = self._get_auth_headers()
        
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
                timeout=600  # 10 minute timeout for video uploads
            )
            
            # Handle token expiration
            if response.status_code == 401 and method != 'GET':
                self.logger.info("Access token expired, attempting refresh")
                if self._refresh_access_token():
                    # Retry with new token
                    headers = self._get_auth_headers()
                    if files:
                        headers.pop('Content-Type', None)
                    
                    response = requests.request(
                        method=method,
                        url=url,
                        headers=headers,
                        data=data,
                        files=files,
                        timeout=600
                    )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.RequestException as e:
            self.logger.error(f"YouTube API request failed: {e}")
            if hasattr(e, 'response') and e.response:
                self.logger.error(f"Response: {e.response.text}")
            raise
    
    def post_content(self, video_path: Optional[str] = None, caption: str = '', 
                    metadata: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Upload video to YouTube.
        
        Args:
            video_path: Path to video file (required for YouTube)
            caption: Description for the video
            metadata: Additional metadata (title, tags, etc.)
            
        Returns:
            Dictionary with upload result and video information
        """
        try:
            if not video_path or not os.path.exists(video_path):
                raise ValueError("Video file is required for YouTube uploads")
            
            # Prepare video metadata
            title = metadata.get('title', 'AdvoCare Content') if metadata else 'AdvoCare Content'
            description = caption
            tags = metadata.get('tags', []) if metadata else []
            privacy_status = metadata.get('privacy_status', 'public') if metadata else 'public'
            
            # Validate lengths
            if len(title) > self.title_limit:
                title = title[:self.title_limit-3] + '...'
            
            if len(description) > self.description_limit:
                description = description[:self.description_limit-3] + '...'
            
            # Upload video
            result = self._upload_video(video_path, title, description, tags, privacy_status)
            
            # Process response
            video_info = {
                'platform': 'youtube',
                'video_id': result.get('id'),
                'title': title,
                'description': description,
                'tags': tags,
                'privacy_status': privacy_status,
                'uploaded_at': datetime.now(),
                'status': 'uploaded',
                'url': f"https://youtube.com/watch?v={result.get('id')}" if result.get('id') else None,
                'api_response': result
            }
            
            self.logger.info(f"Successfully uploaded to YouTube: {video_info['video_id']}")
            return video_info
            
        except Exception as e:
            self.logger.error(f"Failed to upload to YouTube: {e}")
            return {
                'platform': 'youtube',
                'status': 'failed',
                'error': str(e),
                'uploaded_at': datetime.now()
            }
    
    def _upload_video(self, video_path: str, title: str, description: str, 
                     tags: List[str], privacy_status: str) -> Dict[str, Any]:
        """Upload video file to YouTube."""
        
        # Check file size
        file_size = os.path.getsize(video_path)
        if file_size > self.video_max_size:
            self.logger.error(f"Video file too large: {file_size} bytes > {self.video_max_size} bytes")
            raise ValueError("Video file too large for YouTube")
        
        # Get media type
        mime_type, _ = mimetypes.guess_type(video_path)
        if not mime_type or not mime_type.startswith('video/'):
            self.logger.error(f"Invalid video file type: {mime_type}")
            raise ValueError("Invalid video file type")
        
        # Prepare video metadata
        video_metadata = {
            'snippet': {
                'title': title,
                'description': description,
                'tags': tags,
                'categoryId': '22',  # People & Blogs category
                'defaultLanguage': 'en',
                'defaultAudioLanguage': 'en'
            },
            'status': {
                'privacyStatus': privacy_status,
                'embeddable': True,
                'license': 'youtube',
                'publicStatsViewable': True
            }
        }
        
        # Upload using resumable upload
        return self._resumable_upload(video_path, video_metadata, mime_type)
    
    def _resumable_upload(self, video_path: str, metadata: Dict[str, Any], 
                         mime_type: str) -> Dict[str, Any]:
        """Perform resumable upload to YouTube."""
        
        # Step 1: Initiate resumable upload
        headers = self._get_auth_headers()
        headers['X-Upload-Content-Type'] = mime_type
        headers['X-Upload-Content-Length'] = str(os.path.getsize(video_path))
        
        params = {
            'uploadType': 'resumable',
            'part': 'snippet,status'
        }
        
        init_url = f"{self.upload_url}/videos?" + urlencode(params)
        
        init_response = requests.post(
            init_url,
            headers=headers,
            data=json.dumps(metadata),
            timeout=60
        )
        init_response.raise_for_status()
        
        # Get upload URL from Location header
        upload_url = init_response.headers.get('Location')
        if not upload_url:
            raise ValueError("No upload URL returned from YouTube")
        
        # Step 2: Upload video file
        with open(video_path, 'rb') as video_file:
            upload_headers = {
                'Content-Type': mime_type
            }
            
            upload_response = requests.put(
                upload_url,
                headers=upload_headers,
                data=video_file,
                timeout=600  # 10 minute timeout
            )
            upload_response.raise_for_status()
            
            return upload_response.json()
    
    def get_video_metrics(self, video_id: str) -> Dict[str, Any]:
        """
        Get metrics for an uploaded video.
        
        Args:
            video_id: ID of the video to analyze
            
        Returns:
            Dictionary with video metrics
        """
        try:
            params = {
                'part': 'statistics,snippet',
                'id': video_id
            }
            
            response = self._make_request('videos', method='GET', params=params)
            
            items = response.get('items', [])
            if not items:
                raise ValueError(f"Video not found: {video_id}")
            
            video_data = items[0]
            statistics = video_data.get('statistics', {})
            snippet = video_data.get('snippet', {})
            
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'metrics': {
                    'views': int(statistics.get('viewCount', 0)),
                    'likes': int(statistics.get('likeCount', 0)),
                    'comments': int(statistics.get('commentCount', 0)),
                    'favorites': int(statistics.get('favoriteCount', 0))
                },
                'title': snippet.get('title'),
                'published_at': snippet.get('publishedAt'),
                'channel_id': snippet.get('channelId'),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get video metrics: {e}")
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def update_video_metadata(self, video_id: str, title: Optional[str] = None, 
                             description: Optional[str] = None, tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Update video metadata.
        
        Args:
            video_id: ID of the video to update
            title: New title (optional)
            description: New description (optional)
            tags: New tags (optional)
            
        Returns:
            Dictionary with update result
        """
        try:
            # Get current video data
            current_response = self._make_request(
                'videos',
                method='GET',
                params={'part': 'snippet', 'id': video_id}
            )
            
            items = current_response.get('items', [])
            if not items:
                raise ValueError(f"Video not found: {video_id}")
            
            current_snippet = items[0]['snippet']
            
            # Update only provided fields
            updated_snippet = current_snippet.copy()
            if title is not None:
                updated_snippet['title'] = title[:self.title_limit]
            if description is not None:
                updated_snippet['description'] = description[:self.description_limit]
            if tags is not None:
                updated_snippet['tags'] = tags
            
            # Update video
            update_data = {
                'id': video_id,
                'snippet': updated_snippet
            }
            
            result = self._make_request('videos', data=update_data, params={'part': 'snippet'})
            
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'status': 'updated',
                'updated_at': datetime.now(),
                'api_response': result
            }
            
        except Exception as e:
            self.logger.error(f"Failed to update video metadata: {e}")
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'status': 'update_failed',
                'error': str(e),
                'attempted_at': datetime.now()
            }
    
    def delete_video(self, video_id: str) -> Dict[str, Any]:
        """
        Delete a video.
        
        Args:
            video_id: ID of the video to delete
            
        Returns:
            Dictionary with deletion result
        """
        try:
            self._make_request(f'videos', method='DELETE', params={'id': video_id})
            
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'status': 'deleted',
                'deleted_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to delete video: {e}")
            return {
                'video_id': video_id,
                'platform': 'youtube',
                'status': 'delete_failed',
                'error': str(e),
                'attempted_at': datetime.now()
            }
    
    def get_channel_info(self) -> Dict[str, Any]:
        """Get information about the authenticated channel."""
        try:
            params = {
                'part': 'snippet,statistics',
                'mine': 'true'
            }
            
            response = self._make_request('channels', method='GET', params=params)
            
            items = response.get('items', [])
            if not items:
                raise ValueError("No channel found for authenticated user")
            
            channel_data = items[0]
            snippet = channel_data.get('snippet', {})
            statistics = channel_data.get('statistics', {})
            
            return {
                'platform': 'youtube',
                'channel_id': channel_data.get('id'),
                'title': snippet.get('title'),
                'description': snippet.get('description'),
                'subscriber_count': int(statistics.get('subscriberCount', 0)),
                'video_count': int(statistics.get('videoCount', 0)),
                'view_count': int(statistics.get('viewCount', 0)),
                'retrieved_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get channel info: {e}")
            return {
                'platform': 'youtube',
                'error': str(e),
                'retrieved_at': datetime.now()
            }
    
    def validate_credentials(self) -> bool:
        """Validate YouTube API credentials."""
        try:
            channel_info = self.get_channel_info()
            return 'error' not in channel_info
        except Exception:
            return False
    
    def get_platform_limits(self) -> Dict[str, Any]:
        """Get platform-specific limits and capabilities."""
        return {
            'title_limit': self.title_limit,
            'description_limit': self.description_limit,
            'video_max_size_mb': self.video_max_size // (1024 * 1024),
            'video_max_duration_seconds': self.video_max_duration,
            'supported_video_formats': ['mp4', 'mov', 'avi', 'wmv', 'flv', 'webm'],
            'rate_limit_delay': self.rate_limit_delay,
            'daily_upload_limit': 100,  # Approximate limit
            'tags_limit': 500  # Character limit for all tags combined
        }
