"""
Social Media Automation Module

This module provides automated social media content generation and posting capabilities
for AdvoCare distributors, including AI-powered video generation, caption creation,
and multi-platform posting.
"""

__version__ = "1.0.0"
__author__ = "AdvoCare Dashboard"

from .social_media_pipeline import SocialMediaPipeline
from .clients import VideoAIClient, CaptionAIClient, TwitterClient, FacebookClient, YouTubeClient
from .utils import VideoProcessor, ContentScheduler, ContentTemplate

__all__ = [
    "SocialMediaPipeline",
    "VideoAIClient", 
    "CaptionAIClient",
    "TwitterClient",
    "FacebookClient", 
    "YouTubeClient",
    "VideoProcessor",
    "ContentScheduler",
    "ContentTemplate"
]
