"""
Social Media Automation Pipeline

Main orchestration class that coordinates the entire social media automation workflow:
video processing, AI content generation, approval workflow, and multi-platform posting.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any

from utils.path_manager import path_manager
from .clients.VideoAIClient import VideoAIClient
from .clients.CaptionAIClient import CaptionAIClient
from .clients.TwitterClient import TwitterClient
from .clients.FacebookClient import FacebookClient
from .clients.YouTubeClient import YouTubeClient
from .utils.VideoProcessor import VideoProcessor
from .utils.ContentScheduler import ContentScheduler
from .utils.ContentTemplate import ContentTemplate

class SocialMediaPipeline:
    """
    Main pipeline class for social media automation workflow.
    
    Coordinates video processing, AI content generation, approval workflow,
    and multi-platform posting for AdvoCare distributors.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize the social media pipeline with configuration."""
        if config_path is None:
            config_path = path_manager.get_social_media_path("config.json")
        self.config = self._load_config(config_path)
        
        # Initialize logging
        self.logger = logging.getLogger(__name__)
        
        # Initialize components
        self.video_processor = VideoProcessor(self.config)
        self.content_scheduler = ContentScheduler(self.config)
        self.content_template = ContentTemplate(self.config)
        
        # Initialize AI clients
        self.video_ai_client = VideoAIClient(self.config)
        self.caption_ai_client = CaptionAIClient(self.config)
        
        # Initialize platform clients
        self.platform_clients = {
            'twitter': TwitterClient(self.config),
            'facebook': FacebookClient(self.config),
            'youtube': YouTubeClient(self.config)
        }
        
        # Pipeline state
        self.current_session = None
        self.generated_content = []
        self.approved_content = []
        self.scheduled_posts = []
    
    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            self.logger.error(f"Configuration file not found: {config_path}")
            return {}
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in configuration file: {e}")
            return {}
    
    def start_session(self, campaign_type: str, user_id: str) -> str:
        """Start a new content generation session."""
        session_id = f"{campaign_type}_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        self.current_session = {
            'session_id': session_id,
            'campaign_type': campaign_type,
            'user_id': user_id,
            'created_at': datetime.now(),
            'status': 'started',
            'uploaded_videos': [],
            'generated_content': [],
            'approved_content': [],
            'scheduled_posts': []
        }
        
        self.logger.info(f"Started new session: {session_id}")
        return session_id
    
    def process_uploaded_video(self, video_path: str, campaign_type: str) -> Dict[str, Any]:
        """Process uploaded video for content generation."""
        if not self.current_session:
            raise ValueError("No active session. Call start_session() first.")
        
        try:
            # Process video with VideoProcessor
            processed_video = self.video_processor.process_video(
                video_path, 
                campaign_type,
                self.config['default_settings']['video_processing']
            )
            
            # Add to session
            self.current_session['uploaded_videos'].append(processed_video)
            
            self.logger.info(f"Processed video: {video_path}")
            return processed_video
            
        except Exception as e:
            self.logger.error(f"Error processing video {video_path}: {e}")
            raise
    
    def generate_content_variants(self, video_data: Dict[str, Any], platforms: List[str]) -> List[Dict[str, Any]]:
        """Generate content variants for specified platforms using AI."""
        if not self.current_session:
            raise ValueError("No active session. Call start_session() first.")
        
        generated_variants = []
        campaign_type = self.current_session['campaign_type']
        
        try:
            for platform in platforms:
                # Get platform-specific settings
                platform_settings = self.config['default_settings']['platform_settings'].get(platform, {})
                
                # Load campaign template
                template = self.content_template.load_campaign_template(campaign_type, platform)
                
                # Generate AI-powered caption
                caption = self.caption_ai_client.generate_caption(
                    video_data=video_data,
                    platform=platform,
                    campaign_type=campaign_type,
                    template=template
                )
                
                # Process video for platform requirements
                platform_video = self.video_processor.optimize_for_platform(
                    video_data['processed_path'],
                    platform,
                    platform_settings
                )
                
                variant = {
                    'platform': platform,
                    'video_path': platform_video['output_path'],
                    'caption': caption,
                    'hashtags': caption.get('hashtags', []),
                    'metadata': {
                        'duration': platform_video['duration'],
                        'file_size': platform_video['file_size'],
                        'resolution': platform_video['resolution']
                    },
                    'generated_at': datetime.now(),
                    'status': 'pending_approval'
                }
                
                generated_variants.append(variant)
            
            # Add to session
            self.current_session['generated_content'].extend(generated_variants)
            self.generated_content.extend(generated_variants)
            
            self.logger.info(f"Generated {len(generated_variants)} content variants")
            return generated_variants
            
        except Exception as e:
            self.logger.error(f"Error generating content variants: {e}")
            raise
    
    def approve_content(self, content_ids: List[str], approved: bool = True) -> List[Dict[str, Any]]:
        """Approve or reject generated content."""
        if not self.current_session:
            raise ValueError("No active session. Call start_session() first.")
        
        approved_items = []
        
        for content_id in content_ids:
            # Find content in generated list
            content_item = None
            for item in self.current_session['generated_content']:
                if item.get('id') == content_id:
                    content_item = item
                    break
            
            if content_item:
                content_item['status'] = 'approved' if approved else 'rejected'
                content_item['approved_at'] = datetime.now()
                
                if approved:
                    self.current_session['approved_content'].append(content_item)
                    approved_items.append(content_item)
        
        self.logger.info(f"Approved {len(approved_items)} content items")
        return approved_items
    
    def schedule_posts(self, content_items: List[Dict[str, Any]], schedule_options: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Schedule approved content for posting."""
        if not self.current_session:
            raise ValueError("No active session. Call start_session() first.")
        
        try:
            scheduled_posts = self.content_scheduler.schedule_content(
                content_items,
                schedule_options,
                self.config['default_settings']['posting_schedule']
            )
            
            # Add to session
            self.current_session['scheduled_posts'].extend(scheduled_posts)
            self.scheduled_posts.extend(scheduled_posts)
            
            self.logger.info(f"Scheduled {len(scheduled_posts)} posts")
            return scheduled_posts
            
        except Exception as e:
            self.logger.error(f"Error scheduling posts: {e}")
            raise
    
    def post_content(self, post_id: str) -> Dict[str, Any]:
        """Post scheduled content to social media platform."""
        # Find scheduled post
        post_data = None
        for post in self.scheduled_posts:
            if post.get('id') == post_id:
                post_data = post
                break
        
        if not post_data:
            raise ValueError(f"Scheduled post not found: {post_id}")
        
        platform = post_data['platform']
        client = self.platform_clients.get(platform)
        
        if not client:
            raise ValueError(f"Platform client not available: {platform}")
        
        try:
            # Post to platform
            result = client.post_content(
                video_path=post_data['video_path'],
                caption=post_data['caption'],
                metadata=post_data.get('metadata', {})
            )
            
            # Update post status
            post_data['status'] = 'posted'
            post_data['posted_at'] = datetime.now()
            post_data['platform_response'] = result
            
            self.logger.info(f"Posted content to {platform}: {post_id}")
            return result
            
        except Exception as e:
            post_data['status'] = 'failed'
            post_data['error'] = str(e)
            self.logger.error(f"Error posting to {platform}: {e}")
            raise
    
    def get_session_status(self) -> Dict[str, Any]:
        """Get current session status and statistics."""
        if not self.current_session:
            return {'status': 'no_active_session'}
        
        return {
            'session_id': self.current_session['session_id'],
            'campaign_type': self.current_session['campaign_type'],
            'status': self.current_session['status'],
            'created_at': self.current_session['created_at'],
            'stats': {
                'uploaded_videos': len(self.current_session['uploaded_videos']),
                'generated_content': len(self.current_session['generated_content']),
                'approved_content': len(self.current_session['approved_content']),
                'scheduled_posts': len(self.current_session['scheduled_posts'])
            }
        }
    
    def cleanup_session(self) -> None:
        """Clean up current session and temporary files."""
        if self.current_session:
            # Clean up temporary video files
            for video in self.current_session['uploaded_videos']:
                temp_files = video.get('temp_files', [])
                for temp_file in temp_files:
                    try:
                        if os.path.exists(temp_file):
                            os.remove(temp_file)
                    except Exception as e:
                        self.logger.warning(f"Could not remove temp file {temp_file}: {e}")
            
            self.logger.info(f"Cleaned up session: {self.current_session['session_id']}")
            self.current_session = None
            self.generated_content = []
            self.approved_content = []
