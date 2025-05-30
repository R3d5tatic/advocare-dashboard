"""
Caption AI Client

Handles AI-powered caption and content generation for social media posts
using OpenAI, Anthropic, or other language model APIs.
"""

import os
import json
import logging
import openai
from typing import Dict, List, Optional, Any
from datetime import datetime
import re
from pathlib import Path

from utils.path_manager import path_manager

class CaptionAIClient:
    """
    Client for AI-powered caption and content generation.
    
    Supports multiple AI language models with fallback capabilities.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Caption AI client with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Get AI service configuration
        ai_services = config.get('ai_services', {}).get('caption_generation', {})
        self.primary_service = ai_services.get('primary', 'openai')
        self.fallback_service = ai_services.get('fallback', 'anthropic')
        
        # Initialize OpenAI client
        openai.api_key = os.getenv('OPENAI_API_KEY')
        
        # Content generation settings
        content_settings = config.get('default_settings', {}).get('content_generation', {})
        self.ai_model = content_settings.get('ai_model', 'gpt-4')
        self.max_caption_length = content_settings.get('max_caption_length', 280)
        self.hashtag_limit = content_settings.get('hashtag_limit', 10)
        self.brand_voice = content_settings.get('brand_voice', 'professional_friendly')
        
        # Platform-specific settings
        self.platform_settings = config.get('default_settings', {}).get('platform_settings', {})
        
        # Rate limiting
        self.rate_limit_delay = 1.0
        self.last_request_time = 0
        
        # Create temp directory for caption processing
        self.temp_dir = path_manager.get_social_media_path("temp", "caption_ai")
        self.temp_dir.mkdir(parents=True, exist_ok=True)
    
    def _enforce_rate_limit(self):
        """Enforce rate limiting between API requests."""
        current_time = datetime.now().timestamp()
        time_since_last = current_time - self.last_request_time
        
        if time_since_last < self.rate_limit_delay:
            import time
            time.sleep(self.rate_limit_delay - time_since_last)
        
        self.last_request_time = datetime.now().timestamp()
    
    def generate_caption(self, video_data: Dict[str, Any], platform: str, 
                        campaign_type: str, template: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Generate AI-powered caption for social media post.
        
        Args:
            video_data: Information about the video content
            platform: Target social media platform
            campaign_type: Type of campaign (product_highlights, testimonials, etc.)
            template: Optional template with prompts and guidelines
            
        Returns:
            Dictionary with generated caption and metadata
        """
        try:
            # Get platform-specific constraints
            platform_config = self.platform_settings.get(platform, {})
            char_limit = platform_config.get('character_limit', self.max_caption_length)
            
            # Build prompt for AI generation
            prompt = self._build_caption_prompt(
                video_data, platform, campaign_type, template, char_limit
            )
            
            # Generate caption using primary service
            if self.primary_service == 'openai':
                result = self._generate_openai_caption(prompt, char_limit)
            elif self.primary_service == 'anthropic':
                result = self._generate_anthropic_caption(prompt, char_limit)
            else:
                raise ValueError(f"Unsupported primary service: {self.primary_service}")
            
            # Post-process and validate caption
            processed_result = self._process_caption_result(result, platform, char_limit)
            
            return processed_result
            
        except Exception as e:
            self.logger.warning(f"Primary service {self.primary_service} failed: {e}")
            
            # Try fallback service
            if self.primary_service != self.fallback_service:
                self.logger.info(f"Trying fallback service: {self.fallback_service}")
                return self._generate_fallback_caption(video_data, platform, campaign_type, template)
            else:
                raise
    
    def _build_caption_prompt(self, video_data: Dict[str, Any], platform: str, 
                             campaign_type: str, template: Optional[Dict], char_limit: int) -> str:
        """Build comprehensive prompt for AI caption generation."""
        
        # Base context about the video
        video_context = f"""
Video Content Analysis:
- Duration: {video_data.get('duration', 'Unknown')} seconds
- Type: {campaign_type}
- Platform: {platform}
- Brand Voice: {self.brand_voice}
"""
        
        # Add video description if available
        if video_data.get('description'):
            video_context += f"- Description: {video_data['description']}\n"
        
        # Add template-specific guidance
        template_guidance = ""
        if template:
            template_guidance = f"""
Campaign Template Guidelines:
- Campaign Type: {campaign_type}
- Key Messages: {template.get('key_messages', [])}
- Call to Action: {template.get('call_to_action', 'Learn more')}
- Target Audience: {template.get('target_audience', 'AdvoCare distributors and customers')}
"""
        
        # Platform-specific requirements
        platform_requirements = f"""
Platform Requirements for {platform}:
- Character Limit: {char_limit}
- Hashtag Limit: {self.hashtag_limit}
- Optimal Length: {self._get_optimal_length(platform)} characters
"""
        
        # Brand voice guidelines
        voice_guidelines = self._get_brand_voice_guidelines()
        
        # Main prompt
        main_prompt = f"""
Create an engaging social media caption for an AdvoCare distributor's {campaign_type} video.

{video_context}
{template_guidance}
{platform_requirements}

Brand Voice Guidelines:
{voice_guidelines}

Requirements:
1. Stay within {char_limit} characters total
2. Include relevant hashtags (max {self.hashtag_limit})
3. Include a clear call-to-action
4. Match the {self.brand_voice} brand voice
5. Be engaging and authentic
6. Focus on benefits to the audience

Please provide the response in JSON format with these fields:
- "caption": The main caption text
- "hashtags": Array of relevant hashtags
- "call_to_action": The specific call-to-action used
- "character_count": Total character count
- "engagement_tips": Brief tips for maximizing engagement
"""
        
        return main_prompt
    
    def _generate_openai_caption(self, prompt: str, char_limit: int) -> Dict[str, Any]:
        """Generate caption using OpenAI API."""
        self._enforce_rate_limit()
        
        try:
            response = openai.ChatCompletion.create(
                model=self.ai_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert social media content creator specializing in AdvoCare distributor marketing. Create engaging, authentic captions that drive engagement and sales."
                    },
                    {
                        "role": "user", 
                        "content": prompt
                    }
                ],
                max_tokens=1000,
                temperature=0.7,
                top_p=0.9
            )
            
            content = response.choices[0].message.content
            
            # Try to parse as JSON, fallback to text processing
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                result = self._parse_text_response(content, char_limit)
            
            result['service'] = 'openai'
            result['model'] = self.ai_model
            result['generated_at'] = datetime.now()
            
            return result
            
        except Exception as e:
            self.logger.error(f"OpenAI caption generation failed: {e}")
            raise
    
    def _generate_anthropic_caption(self, prompt: str, char_limit: int) -> Dict[str, Any]:
        """Generate caption using Anthropic Claude API."""
        # Note: This would require the Anthropic SDK
        # For now, return a structured fallback
        self.logger.warning("Anthropic integration not implemented, using fallback")
        
        return {
            'caption': f"Check out this amazing AdvoCare content! 🌟 #AdvoCare #Wellness #Success",
            'hashtags': ['#AdvoCare', '#Wellness', '#Success', '#Health', '#Business'],
            'call_to_action': 'Learn more about AdvoCare products!',
            'character_count': 85,
            'engagement_tips': ['Post during peak hours', 'Engage with comments quickly'],
            'service': 'anthropic_fallback',
            'generated_at': datetime.now()
        }
    
    def _generate_fallback_caption(self, video_data: Dict[str, Any], platform: str, 
                                  campaign_type: str, template: Optional[Dict]) -> Dict[str, Any]:
        """Generate fallback caption when AI services fail."""
        
        # Template-based fallback captions
        fallback_captions = {
            'product_highlights': [
                "Discover the power of AdvoCare products! 💪 Transform your wellness journey today. #AdvoCare #Wellness #Health",
                "Amazing results with AdvoCare! 🌟 See the difference quality nutrition makes. #AdvoCare #Nutrition #Results",
                "Your wellness journey starts here! ✨ Experience AdvoCare's premium products. #AdvoCare #Wellness #Journey"
            ],
            'testimonials': [
                "Real results from real people! 🙌 Hear how AdvoCare changed their life. #AdvoCare #Testimonial #Success",
                "Success stories that inspire! 💫 See how AdvoCare makes a difference. #AdvoCare #Success #Inspiration",
                "Life-changing results with AdvoCare! 🌟 Your transformation awaits. #AdvoCare #Transformation #Results"
            ],
            'educational_content': [
                "Learn something new about wellness! 📚 AdvoCare education for better health. #AdvoCare #Education #Wellness",
                "Knowledge is power! 💡 Discover wellness tips with AdvoCare. #AdvoCare #Tips #Health",
                "Wellness wisdom from AdvoCare! 🧠 Educate yourself for better health. #AdvoCare #Knowledge #Wellness"
            ]
        }
        
        import random
        captions = fallback_captions.get(campaign_type, fallback_captions['product_highlights'])
        selected_caption = random.choice(captions)
        
        # Extract hashtags from caption
        hashtags = re.findall(r'#\w+', selected_caption)
        caption_without_hashtags = re.sub(r'#\w+\s*', '', selected_caption).strip()
        
        return {
            'caption': caption_without_hashtags,
            'hashtags': hashtags,
            'call_to_action': 'Learn more about AdvoCare!',
            'character_count': len(selected_caption),
            'engagement_tips': ['Use relevant hashtags', 'Post consistently', 'Engage with your audience'],
            'service': 'fallback',
            'generated_at': datetime.now()
        }
    
    def _process_caption_result(self, result: Dict[str, Any], platform: str, char_limit: int) -> Dict[str, Any]:
        """Post-process and validate generated caption."""
        
        # Ensure required fields exist
        if 'caption' not in result:
            raise ValueError("Generated result missing caption field")
        
        caption = result['caption']
        hashtags = result.get('hashtags', [])
        
        # Combine caption and hashtags
        if hashtags:
            hashtag_text = ' ' + ' '.join(hashtags)
            full_text = caption + hashtag_text
        else:
            full_text = caption
            hashtag_text = ''
        
        # Truncate if too long
        if len(full_text) > char_limit:
            available_caption_length = char_limit - len(hashtag_text) - 1
            if available_caption_length > 50:  # Minimum viable caption length
                caption = caption[:available_caption_length].rsplit(' ', 1)[0] + '...'
                full_text = caption + hashtag_text
            else:
                # Remove some hashtags
                while len(full_text) > char_limit and hashtags:
                    hashtags.pop()
                    hashtag_text = ' ' + ' '.join(hashtags) if hashtags else ''
                    full_text = caption + hashtag_text
        
        # Update result
        result.update({
            'caption': caption,
            'hashtags': hashtags,
            'full_text': full_text,
            'character_count': len(full_text),
            'platform': platform,
            'within_limit': len(full_text) <= char_limit
        })
        
        return result
    
    def _parse_text_response(self, content: str, char_limit: int) -> Dict[str, Any]:
        """Parse non-JSON text response from AI service."""
        
        # Extract hashtags
        hashtags = re.findall(r'#\w+', content)
        
        # Remove hashtags from main content to get caption
        caption = re.sub(r'#\w+\s*', '', content).strip()
        
        # Clean up caption
        caption = re.sub(r'\n+', ' ', caption)
        caption = re.sub(r'\s+', ' ', caption).strip()
        
        return {
            'caption': caption,
            'hashtags': hashtags[:self.hashtag_limit],
            'call_to_action': 'Learn more!',
            'character_count': len(content),
            'engagement_tips': ['Post at optimal times', 'Engage with comments']
        }
    
    def _get_optimal_length(self, platform: str) -> int:
        """Get optimal caption length for platform."""
        optimal_lengths = {
            'twitter': 100,
            'facebook': 80,
            'instagram': 125,
            'youtube': 200
        }
        return optimal_lengths.get(platform, 100)
    
    def _get_brand_voice_guidelines(self) -> str:
        """Get brand voice guidelines based on configuration."""
        voice_guidelines = {
            'professional': "Use professional, authoritative tone. Focus on expertise and credibility.",
            'casual': "Use conversational, friendly tone. Be approachable and relatable.",
            'professional_friendly': "Balance professionalism with warmth. Be expert yet approachable.",
            'energetic': "Use enthusiastic, motivational tone. Inspire and energize the audience.",
            'educational': "Use informative, helpful tone. Focus on teaching and value."
        }
        
        return voice_guidelines.get(self.brand_voice, voice_guidelines['professional_friendly'])
    
    def generate_hashtag_suggestions(self, campaign_type: str, platform: str, 
                                   custom_keywords: List[str] = None) -> List[str]:
        """Generate relevant hashtag suggestions for campaign."""
        
        base_hashtags = {
            'product_highlights': [
                '#AdvoCare', '#Wellness', '#Health', '#Nutrition', '#Supplements',
                '#Fitness', '#Healthy', '#WellnessJourney', '#HealthyLiving', '#Nutrition'
            ],
            'testimonials': [
                '#AdvoCare', '#Success', '#Testimonial', '#Results', '#Transformation',
                '#SuccessStory', '#RealResults', '#LifeChange', '#Inspiration', '#Achievement'
            ],
            'educational_content': [
                '#AdvoCare', '#Education', '#Tips', '#Knowledge', '#Learn',
                '#HealthTips', '#WellnessTips', '#HealthEducation', '#Nutrition', '#Wellness'
            ]
        }
        
        # Platform-specific hashtags
        platform_hashtags = {
            'instagram': ['#InstaHealth', '#WellnessWednesday', '#MotivationMonday'],
            'twitter': ['#HealthChat', '#WellnessTips', '#MondayMotivation'],
            'facebook': ['#CommunityHealth', '#WellnessJourney'],
            'youtube': ['#HealthVideo', '#WellnessContent', '#EducationalVideo']
        }
        
        # Combine hashtags
        hashtags = base_hashtags.get(campaign_type, base_hashtags['product_highlights']).copy()
        hashtags.extend(platform_hashtags.get(platform, []))
        
        # Add custom keywords as hashtags
        if custom_keywords:
            for keyword in custom_keywords:
                hashtag = f"#{keyword.replace(' ', '').replace('-', '').title()}"
                if hashtag not in hashtags:
                    hashtags.append(hashtag)
        
        # Limit to hashtag limit
        return hashtags[:self.hashtag_limit]
    
    def analyze_caption_performance(self, caption_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze caption for potential performance factors."""
        
        caption = caption_data.get('caption', '')
        hashtags = caption_data.get('hashtags', [])
        
        analysis = {
            'length_score': self._score_length(caption),
            'hashtag_score': self._score_hashtags(hashtags),
            'engagement_score': self._score_engagement_potential(caption),
            'readability_score': self._score_readability(caption),
            'call_to_action_score': self._score_call_to_action(caption),
            'overall_score': 0
        }
        
        # Calculate overall score
        scores = [analysis[key] for key in analysis if key.endswith('_score') and key != 'overall_score']
        analysis['overall_score'] = sum(scores) / len(scores) if scores else 0
        
        # Add recommendations
        analysis['recommendations'] = self._generate_recommendations(analysis, caption_data)
        
        return analysis
    
    def _score_length(self, caption: str) -> float:
        """Score caption length (0-1)."""
        length = len(caption)
        if 80 <= length <= 125:
            return 1.0
        elif 50 <= length <= 150:
            return 0.8
        elif 30 <= length <= 200:
            return 0.6
        else:
            return 0.3
    
    def _score_hashtags(self, hashtags: List[str]) -> float:
        """Score hashtag usage (0-1)."""
        count = len(hashtags)
        if 3 <= count <= 7:
            return 1.0
        elif 1 <= count <= 10:
            return 0.8
        elif count == 0:
            return 0.2
        else:
            return 0.5
    
    def _score_engagement_potential(self, caption: str) -> float:
        """Score engagement potential based on content (0-1)."""
        engagement_words = ['amazing', 'incredible', 'transform', 'discover', 'join', 'learn', 'try', 'experience']
        question_marks = caption.count('?')
        exclamation_marks = caption.count('!')
        
        word_score = sum(1 for word in engagement_words if word.lower() in caption.lower()) / len(engagement_words)
        punctuation_score = min((question_marks + exclamation_marks) / 3, 1.0)
        
        return (word_score + punctuation_score) / 2
    
    def _score_readability(self, caption: str) -> float:
        """Score readability (0-1)."""
        sentences = caption.split('.')
        avg_sentence_length = sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0
        
        if 8 <= avg_sentence_length <= 15:
            return 1.0
        elif 5 <= avg_sentence_length <= 20:
            return 0.8
        else:
            return 0.6
    
    def _score_call_to_action(self, caption: str) -> float:
        """Score call-to-action presence and strength (0-1)."""
        cta_words = ['learn', 'discover', 'try', 'join', 'start', 'get', 'find', 'explore', 'contact', 'visit']
        cta_score = sum(1 for word in cta_words if word.lower() in caption.lower())
        
        return min(cta_score / 2, 1.0)
    
    def _generate_recommendations(self, analysis: Dict[str, Any], caption_data: Dict[str, Any]) -> List[str]:
        """Generate improvement recommendations based on analysis."""
        recommendations = []
        
        if analysis['length_score'] < 0.7:
            recommendations.append("Consider adjusting caption length to 80-125 characters for optimal engagement")
        
        if analysis['hashtag_score'] < 0.7:
            recommendations.append("Use 3-7 relevant hashtags for better discoverability")
        
        if analysis['engagement_score'] < 0.6:
            recommendations.append("Add more engaging words or questions to encourage interaction")
        
        if analysis['call_to_action_score'] < 0.5:
            recommendations.append("Include a clear call-to-action to drive desired behavior")
        
        return recommendations
