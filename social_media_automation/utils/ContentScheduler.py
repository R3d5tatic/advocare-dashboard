"""
Content Scheduler Utility

Handles scheduling and posting logic for social media content across
multiple platforms with optimal timing and frequency management.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import pytz
import uuid
from dataclasses import dataclass, asdict
import sqlite3
import threading

from utils.path_manager import path_manager

@dataclass
class ScheduledPost:
    """Data class for scheduled social media posts."""
    id: str
    platform: str
    content_type: str
    video_path: str
    caption: str
    hashtags: List[str]
    scheduled_time: datetime
    status: str  # 'scheduled', 'posted', 'failed', 'cancelled'
    campaign_type: str
    metadata: Dict[str, Any]
    created_at: datetime
    posted_at: Optional[datetime] = None
    error_message: Optional[str] = None
    retry_count: int = 0

class ContentScheduler:
    """
    Utility class for scheduling and managing social media content posting.
    
    Handles optimal timing, frequency limits, platform coordination,
    and automated posting workflows.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the content scheduler with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Scheduling settings
        schedule_settings = config.get('default_settings', {}).get('posting_schedule', {})
        self.timezone = pytz.timezone(schedule_settings.get('timezone', 'America/New_York'))
        self.optimal_times = schedule_settings.get('optimal_times', {})
        self.frequency_limits = schedule_settings.get('frequency_limits', {})
        
        # Database for persistent scheduling
        self.db_path = path_manager.get_social_media_path("data", "scheduler.db")
        self._init_database()
        
        # Thread lock for database operations
        self._db_lock = threading.Lock()
        
        # Active schedules cache
        self._scheduled_posts = {}
        self._load_scheduled_posts()
    
    def _init_database(self) -> None:
        """Initialize SQLite database for persistent scheduling."""
        try:
            # Create data directory if it doesn't exist
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            
            with sqlite3.connect(self.db_path) as conn:
                conn.execute('''
                    CREATE TABLE IF NOT EXISTS scheduled_posts (
                        id TEXT PRIMARY KEY,
                        platform TEXT NOT NULL,
                        content_type TEXT NOT NULL,
                        video_path TEXT NOT NULL,
                        caption TEXT NOT NULL,
                        hashtags TEXT NOT NULL,
                        scheduled_time TEXT NOT NULL,
                        status TEXT NOT NULL,
                        campaign_type TEXT NOT NULL,
                        metadata TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        posted_at TEXT,
                        error_message TEXT,
                        retry_count INTEGER DEFAULT 0
                    )
                ''')
                
                conn.execute('''
                    CREATE INDEX IF NOT EXISTS idx_scheduled_time 
                    ON scheduled_posts(scheduled_time)
                ''')
                
                conn.execute('''
                    CREATE INDEX IF NOT EXISTS idx_platform_status 
                    ON scheduled_posts(platform, status)
                ''')
                
                conn.commit()
                
        except Exception as e:
            self.logger.error(f"Failed to initialize scheduler database: {e}")
            raise
    
    def _load_scheduled_posts(self) -> None:
        """Load scheduled posts from database into memory."""
        try:
            with self._db_lock:
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    cursor = conn.execute('''
                        SELECT * FROM scheduled_posts 
                        WHERE status = 'scheduled' 
                        ORDER BY scheduled_time
                    ''')
                    
                    for row in cursor:
                        post = ScheduledPost(
                            id=row['id'],
                            platform=row['platform'],
                            content_type=row['content_type'],
                            video_path=row['video_path'],
                            caption=row['caption'],
                            hashtags=json.loads(row['hashtags']),
                            scheduled_time=datetime.fromisoformat(row['scheduled_time']),
                            status=row['status'],
                            campaign_type=row['campaign_type'],
                            metadata=json.loads(row['metadata']),
                            created_at=datetime.fromisoformat(row['created_at']),
                            posted_at=datetime.fromisoformat(row['posted_at']) if row['posted_at'] else None,
                            error_message=row['error_message'],
                            retry_count=row['retry_count']
                        )
                        self._scheduled_posts[post.id] = post
                        
        except Exception as e:
            self.logger.error(f"Failed to load scheduled posts: {e}")
    
    def schedule_content(self, content_items: List[Dict[str, Any]], 
                        schedule_options: Dict[str, Any],
                        global_schedule_settings: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Schedule content items for posting across platforms.
        
        Args:
            content_items: List of approved content items to schedule
            schedule_options: User-specified scheduling preferences
            global_schedule_settings: Global scheduling configuration
            
        Returns:
            List of scheduled post information
        """
        try:
            scheduled_posts = []
            
            # Parse schedule options
            schedule_type = schedule_options.get('type', 'optimal')  # 'immediate', 'optimal', 'custom'
            start_time = schedule_options.get('start_time')
            spacing_hours = schedule_options.get('spacing_hours', 4)
            platforms = schedule_options.get('platforms', ['twitter', 'facebook', 'instagram'])
            
            # Get current time in configured timezone
            now = datetime.now(self.timezone)
            
            for i, content_item in enumerate(content_items):
                platform = content_item['platform']
                
                if platform not in platforms:
                    continue
                
                # Determine posting time
                if schedule_type == 'immediate':
                    post_time = now + timedelta(minutes=i * 5)  # Stagger by 5 minutes
                elif schedule_type == 'custom' and start_time:
                    post_time = start_time + timedelta(hours=i * spacing_hours)
                else:  # optimal
                    post_time = self._get_optimal_posting_time(platform, now, i)
                
                # Check frequency limits
                if not self._check_frequency_limits(platform, post_time):
                    # Find next available slot
                    post_time = self._find_next_available_slot(platform, post_time)
                
                # Create scheduled post
                scheduled_post = self._create_scheduled_post(content_item, post_time, schedule_options)
                
                # Save to database
                self._save_scheduled_post(scheduled_post)
                
                # Add to memory cache
                self._scheduled_posts[scheduled_post.id] = scheduled_post
                
                scheduled_posts.append({
                    'id': scheduled_post.id,
                    'platform': platform,
                    'scheduled_time': post_time,
                    'status': 'scheduled',
                    'content_preview': content_item.get('caption', '')[:100] + '...'
                })
            
            self.logger.info(f"Scheduled {len(scheduled_posts)} posts")
            return scheduled_posts
            
        except Exception as e:
            self.logger.error(f"Content scheduling failed: {e}")
            raise
    
    def _get_optimal_posting_time(self, platform: str, base_time: datetime, offset: int) -> datetime:
        """Get optimal posting time for platform based on engagement data."""
        
        # Get platform optimal times
        platform_times = self.optimal_times.get(platform, ['09:00', '12:00', '17:00'])
        
        # Find next optimal time
        current_date = base_time.date()
        
        for days_ahead in range(7):  # Look up to 7 days ahead
            check_date = current_date + timedelta(days=days_ahead)
            
            for time_str in platform_times:
                hour, minute = map(int, time_str.split(':'))
                potential_time = self.timezone.localize(
                    datetime.combine(check_date, datetime.min.time().replace(hour=hour, minute=minute))
                )
                
                # Add offset for multiple posts
                potential_time += timedelta(hours=offset * 4)
                
                # Check if this time is in the future and available
                if potential_time > base_time and self._check_frequency_limits(platform, potential_time):
                    return potential_time
        
        # Fallback: schedule for next day at first optimal time
        next_day = current_date + timedelta(days=1)
        hour, minute = map(int, platform_times[0].split(':'))
        return self.timezone.localize(
            datetime.combine(next_day, datetime.min.time().replace(hour=hour, minute=minute))
        )
    
    def _check_frequency_limits(self, platform: str, post_time: datetime) -> bool:
        """Check if posting at this time violates frequency limits."""
        
        # Get frequency limits
        daily_max = self.frequency_limits.get('daily_max', 5)
        hourly_max = self.frequency_limits.get('hourly_max', 2)
        
        # Check daily limit
        day_start = post_time.replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        
        daily_count = sum(1 for post in self._scheduled_posts.values()
                         if post.platform == platform 
                         and post.status == 'scheduled'
                         and day_start <= post.scheduled_time < day_end)
        
        if daily_count >= daily_max:
            return False
        
        # Check hourly limit
        hour_start = post_time.replace(minute=0, second=0, microsecond=0)
        hour_end = hour_start + timedelta(hours=1)
        
        hourly_count = sum(1 for post in self._scheduled_posts.values()
                          if post.platform == platform 
                          and post.status == 'scheduled'
                          and hour_start <= post.scheduled_time < hour_end)
        
        if hourly_count >= hourly_max:
            return False
        
        return True
    
    def _find_next_available_slot(self, platform: str, preferred_time: datetime) -> datetime:
        """Find the next available posting slot for platform."""
        
        current_time = preferred_time
        max_attempts = 168  # One week in hours
        
        for _ in range(max_attempts):
            if self._check_frequency_limits(platform, current_time):
                return current_time
            current_time += timedelta(hours=1)
        
        # If no slot found, schedule far in the future
        return preferred_time + timedelta(days=7)
    
    def _create_scheduled_post(self, content_item: Dict[str, Any], 
                              post_time: datetime, schedule_options: Dict[str, Any]) -> ScheduledPost:
        """Create a ScheduledPost object from content item."""
        
        return ScheduledPost(
            id=str(uuid.uuid4()),
            platform=content_item['platform'],
            content_type='video',
            video_path=content_item['video_path'],
            caption=content_item['caption'],
            hashtags=content_item.get('hashtags', []),
            scheduled_time=post_time,
            status='scheduled',
            campaign_type=content_item.get('campaign_type', 'unknown'),
            metadata={
                'original_content': content_item,
                'schedule_options': schedule_options,
                'file_size': content_item.get('metadata', {}).get('file_size', 0),
                'duration': content_item.get('metadata', {}).get('duration', 0)
            },
            created_at=datetime.now(self.timezone)
        )
    
    def _save_scheduled_post(self, post: ScheduledPost) -> None:
        """Save scheduled post to database."""
        try:
            with self._db_lock:
                with sqlite3.connect(self.db_path) as conn:
                    conn.execute('''
                        INSERT OR REPLACE INTO scheduled_posts 
                        (id, platform, content_type, video_path, caption, hashtags, 
                         scheduled_time, status, campaign_type, metadata, created_at,
                         posted_at, error_message, retry_count)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        post.id,
                        post.platform,
                        post.content_type,
                        post.video_path,
                        post.caption,
                        json.dumps(post.hashtags),
                        post.scheduled_time.isoformat(),
                        post.status,
                        post.campaign_type,
                        json.dumps(post.metadata),
                        post.created_at.isoformat(),
                        post.posted_at.isoformat() if post.posted_at else None,
                        post.error_message,
                        post.retry_count
                    ))
                    conn.commit()
                    
        except Exception as e:
            self.logger.error(f"Failed to save scheduled post: {e}")
            raise
    
    def get_pending_posts(self, platform: Optional[str] = None) -> List[ScheduledPost]:
        """Get posts that are ready to be posted."""
        
        now = datetime.now(self.timezone)
        pending_posts = []
        
        for post in self._scheduled_posts.values():
            if post.status == 'scheduled' and post.scheduled_time <= now:
                if platform is None or post.platform == platform:
                    pending_posts.append(post)
        
        return sorted(pending_posts, key=lambda p: p.scheduled_time)
    
    def get_scheduled_posts(self, platform: Optional[str] = None, 
                           days_ahead: int = 7) -> List[ScheduledPost]:
        """Get upcoming scheduled posts."""
        
        now = datetime.now(self.timezone)
        end_time = now + timedelta(days=days_ahead)
        
        scheduled_posts = []
        
        for post in self._scheduled_posts.values():
            if (post.status == 'scheduled' and 
                now <= post.scheduled_time <= end_time):
                if platform is None or post.platform == platform:
                    scheduled_posts.append(post)
        
        return sorted(scheduled_posts, key=lambda p: p.scheduled_time)
    
    def update_post_status(self, post_id: str, status: str, 
                          error_message: Optional[str] = None) -> None:
        """Update the status of a scheduled post."""
        
        if post_id not in self._scheduled_posts:
            raise ValueError(f"Scheduled post not found: {post_id}")
        
        post = self._scheduled_posts[post_id]
        post.status = status
        
        if status == 'posted':
            post.posted_at = datetime.now(self.timezone)
        elif status == 'failed':
            post.error_message = error_message
            post.retry_count += 1
        
        # Update database
        self._save_scheduled_post(post)
        
        # Remove from cache if completed
        if status in ['posted', 'cancelled']:
            del self._scheduled_posts[post_id]
    
    def cancel_post(self, post_id: str) -> bool:
        """Cancel a scheduled post."""
        
        if post_id not in self._scheduled_posts:
            return False
        
        self.update_post_status(post_id, 'cancelled')
        self.logger.info(f"Cancelled scheduled post: {post_id}")
        return True
    
    def reschedule_post(self, post_id: str, new_time: datetime) -> bool:
        """Reschedule a post to a new time."""
        
        if post_id not in self._scheduled_posts:
            return False
        
        post = self._scheduled_posts[post_id]
        
        # Check if new time is available
        if not self._check_frequency_limits(post.platform, new_time):
            new_time = self._find_next_available_slot(post.platform, new_time)
        
        post.scheduled_time = new_time
        self._save_scheduled_post(post)
        
        self.logger.info(f"Rescheduled post {post_id} to {new_time}")
        return True
    
    def get_posting_analytics(self, days_back: int = 30) -> Dict[str, Any]:
        """Get analytics on posting frequency and timing."""
        
        try:
            with self._db_lock:
                with sqlite3.connect(self.db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    
                    # Get posting stats
                    since_date = datetime.now() - timedelta(days=days_back)
                    
                    cursor = conn.execute('''
                        SELECT platform, status, COUNT(*) as count
                        FROM scheduled_posts 
                        WHERE created_at >= ?
                        GROUP BY platform, status
                    ''', (since_date.isoformat(),))
                    
                    stats_by_platform = {}
                    for row in cursor:
                        platform = row['platform']
                        if platform not in stats_by_platform:
                            stats_by_platform[platform] = {}
                        stats_by_platform[platform][row['status']] = row['count']
                    
                    # Get optimal time performance
                    cursor = conn.execute('''
                        SELECT platform, 
                               strftime('%H', scheduled_time) as hour,
                               COUNT(*) as count
                        FROM scheduled_posts 
                        WHERE created_at >= ? AND status = 'posted'
                        GROUP BY platform, hour
                        ORDER BY platform, count DESC
                    ''', (since_date.isoformat(),))
                    
                    optimal_hours = {}
                    for row in cursor:
                        platform = row['platform']
                        if platform not in optimal_hours:
                            optimal_hours[platform] = []
                        optimal_hours[platform].append({
                            'hour': int(row['hour']),
                            'posts': row['count']
                        })
                    
                    return {
                        'period_days': days_back,
                        'stats_by_platform': stats_by_platform,
                        'optimal_hours': optimal_hours,
                        'total_scheduled': sum(len(stats) for stats in stats_by_platform.values()),
                        'generated_at': datetime.now().isoformat()
                    }
                    
        except Exception as e:
            self.logger.error(f"Failed to get posting analytics: {e}")
            return {'error': str(e)}
    
    def cleanup_old_posts(self, days_old: int = 90) -> int:
        """Clean up old completed posts from database."""
        
        try:
            cutoff_date = datetime.now() - timedelta(days=days_old)
            
            with self._db_lock:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.execute('''
                        DELETE FROM scheduled_posts 
                        WHERE status IN ('posted', 'cancelled', 'failed') 
                        AND created_at < ?
                    ''', (cutoff_date.isoformat(),))
                    
                    deleted_count = cursor.rowcount
                    conn.commit()
                    
                    self.logger.info(f"Cleaned up {deleted_count} old posts")
                    return deleted_count
                    
        except Exception as e:
            self.logger.error(f"Failed to cleanup old posts: {e}")
            return 0
    
    def get_schedule_conflicts(self, days_ahead: int = 7) -> List[Dict[str, Any]]:
        """Identify potential scheduling conflicts."""
        
        conflicts = []
        scheduled_posts = self.get_scheduled_posts(days_ahead=days_ahead)
        
        # Group by platform and time
        by_platform_time = {}
        for post in scheduled_posts:
            platform = post.platform
            time_slot = post.scheduled_time.replace(minute=0, second=0, microsecond=0)
            
            key = f"{platform}_{time_slot.isoformat()}"
            if key not in by_platform_time:
                by_platform_time[key] = []
            by_platform_time[key].append(post)
        
        # Check for conflicts
        for key, posts in by_platform_time.items():
            if len(posts) > self.frequency_limits.get('hourly_max', 2):
                conflicts.append({
                    'type': 'hourly_limit_exceeded',
                    'platform': posts[0].platform,
                    'time_slot': posts[0].scheduled_time.replace(minute=0, second=0, microsecond=0),
                    'post_count': len(posts),
                    'limit': self.frequency_limits.get('hourly_max', 2),
                    'affected_posts': [post.id for post in posts]
                })
        
        return conflicts
