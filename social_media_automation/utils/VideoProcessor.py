"""
Video Processor Utility

Handles video processing, editing, optimization, and format conversion
for different social media platforms using FFmpeg and other tools.
"""

import os
import json
import logging
import subprocess
import tempfile
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import shutil
import mimetypes

from utils.path_manager import path_manager

class VideoProcessor:
    """
    Utility class for processing videos for social media platforms.
    
    Handles video compression, format conversion, aspect ratio adjustment,
    duration trimming, and platform-specific optimizations.
    """
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize the video processor with configuration."""
        self.config = config
        self.logger = logging.getLogger(__name__)
        
        # Video processing settings
        video_settings = config.get('default_settings', {}).get('video_processing', {})
        self.max_file_size = video_settings.get('max_file_size_mb', 100) * 1024 * 1024  # Convert to bytes
        self.supported_formats = video_settings.get('supported_formats', ['mp4', 'mov', 'avi', 'mkv'])
        self.output_format = video_settings.get('output_format', 'mp4')
        self.max_duration = video_settings.get('max_duration_seconds', 300)
        self.compression_quality = video_settings.get('compression_quality', 'high')
        
        # Platform settings
        self.platform_settings = config.get('default_settings', {}).get('platform_settings', {})
        
        # Temporary directory for processing
        self.temp_dir = path_manager.get_social_media_path("temp")
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        
        # Check for FFmpeg
        self.ffmpeg_available = self._check_ffmpeg()
        if not self.ffmpeg_available:
            self.logger.warning("FFmpeg not available. Video processing capabilities will be limited.")
    
    def _check_ffmpeg(self) -> bool:
        """Check if FFmpeg is available on the system."""
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False
    
    def process_video(self, video_path: str, campaign_type: str, 
                     processing_options: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Process uploaded video for content generation.
        
        Args:
            video_path: Path to the input video file
            campaign_type: Type of campaign (affects processing parameters)
            processing_options: Optional processing parameters
            
        Returns:
            Dictionary with processed video information
        """
        try:
            if not os.path.exists(video_path):
                raise FileNotFoundError(f"Video file not found: {video_path}")
            
            # Validate video file
            validation_result = self._validate_video(video_path)
            if not validation_result['valid']:
                raise ValueError(f"Invalid video file: {validation_result['error']}")
            
            # Get video metadata
            metadata = self._get_video_metadata(video_path)
            
            # Determine processing parameters based on campaign type
            processing_params = self._get_processing_params(campaign_type, processing_options)
            
            # Process video
            processed_path = self._process_video_file(video_path, processing_params)
            
            # Generate thumbnails
            thumbnails = self._generate_thumbnails(processed_path)
            
            # Create result
            result = {
                'original_path': video_path,
                'processed_path': processed_path,
                'campaign_type': campaign_type,
                'metadata': metadata,
                'processing_params': processing_params,
                'thumbnails': thumbnails,
                'file_size': os.path.getsize(processed_path),
                'duration': metadata.get('duration', 0),
                'resolution': metadata.get('resolution', 'unknown'),
                'format': self.output_format,
                'processed_at': datetime.now(),
                'temp_files': [processed_path] + thumbnails
            }
            
            self.logger.info(f"Successfully processed video: {video_path}")
            return result
            
        except Exception as e:
            self.logger.error(f"Video processing failed: {e}")
            raise
    
    def _validate_video(self, video_path: str) -> Dict[str, Any]:
        """Validate video file format and basic properties."""
        try:
            # Check file extension
            file_ext = os.path.splitext(video_path)[1].lower().lstrip('.')
            if file_ext not in self.supported_formats:
                return {
                    'valid': False,
                    'error': f"Unsupported format: {file_ext}. Supported: {self.supported_formats}"
                }
            
            # Check file size
            file_size = os.path.getsize(video_path)
            if file_size > self.max_file_size:
                return {
                    'valid': False,
                    'error': f"File too large: {file_size} bytes > {self.max_file_size} bytes"
                }
            
            # Check MIME type
            mime_type, _ = mimetypes.guess_type(video_path)
            if not mime_type or not mime_type.startswith('video/'):
                return {
                    'valid': False,
                    'error': f"Invalid MIME type: {mime_type}"
                }
            
            return {'valid': True}
            
        except Exception as e:
            return {'valid': False, 'error': str(e)}
    
    def _get_video_metadata(self, video_path: str) -> Dict[str, Any]:
        """Extract video metadata using FFprobe."""
        if not self.ffmpeg_available:
            return {
                'duration': 0,
                'resolution': 'unknown',
                'fps': 0,
                'codec': 'unknown'
            }
        
        try:
            cmd = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_format',
                '-show_streams',
                video_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            probe_data = json.loads(result.stdout)
            
            # Find video stream
            video_stream = None
            for stream in probe_data.get('streams', []):
                if stream.get('codec_type') == 'video':
                    video_stream = stream
                    break
            
            if not video_stream:
                raise ValueError("No video stream found")
            
            # Extract metadata
            duration = float(probe_data.get('format', {}).get('duration', 0))
            width = int(video_stream.get('width', 0))
            height = int(video_stream.get('height', 0))
            fps = eval(video_stream.get('r_frame_rate', '0/1'))  # Convert fraction to float
            codec = video_stream.get('codec_name', 'unknown')
            
            return {
                'duration': duration,
                'resolution': f"{width}x{height}",
                'width': width,
                'height': height,
                'fps': fps,
                'codec': codec,
                'bitrate': int(probe_data.get('format', {}).get('bit_rate', 0))
            }
            
        except Exception as e:
            self.logger.error(f"Failed to extract video metadata: {e}")
            return {
                'duration': 0,
                'resolution': 'unknown',
                'fps': 0,
                'codec': 'unknown'
            }
    
    def _get_processing_params(self, campaign_type: str, 
                             processing_options: Optional[Dict] = None) -> Dict[str, Any]:
        """Get processing parameters based on campaign type and options."""
        
        # Default parameters
        params = {
            'max_duration': self.max_duration,
            'target_resolution': '1920x1080',
            'target_fps': 30,
            'compression_quality': self.compression_quality,
            'audio_enabled': True,
            'stabilization': False
        }
        
        # Campaign-specific adjustments
        if campaign_type == 'product_highlights':
            params.update({
                'max_duration': 60,
                'target_resolution': '1920x1080',
                'compression_quality': 'high',
                'stabilization': True
            })
        elif campaign_type == 'testimonials':
            params.update({
                'max_duration': 90,
                'target_resolution': '1920x1080',
                'compression_quality': 'high',
                'audio_enabled': True
            })
        elif campaign_type == 'educational_content':
            params.update({
                'max_duration': 120,
                'target_resolution': '1920x1080',
                'compression_quality': 'high',
                'audio_enabled': True
            })
        
        # Apply user options
        if processing_options:
            params.update(processing_options)
        
        return params
    
    def _process_video_file(self, input_path: str, params: Dict[str, Any]) -> str:
        """Process video file with specified parameters."""
        if not self.ffmpeg_available:
            # If FFmpeg not available, just copy the file
            output_path = os.path.join(self.temp_dir, f"processed_{os.path.basename(input_path)}")
            shutil.copy2(input_path, output_path)
            return output_path
        
        try:
            # Generate output filename
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_path = os.path.join(self.temp_dir, f"processed_{base_name}.{self.output_format}")
            
            # Build FFmpeg command
            cmd = ['ffmpeg', '-i', input_path]
            
            # Video codec and quality
            if params['compression_quality'] == 'high':
                cmd.extend(['-c:v', 'libx264', '-crf', '18'])
            elif params['compression_quality'] == 'medium':
                cmd.extend(['-c:v', 'libx264', '-crf', '23'])
            else:  # low
                cmd.extend(['-c:v', 'libx264', '-crf', '28'])
            
            # Resolution
            if params.get('target_resolution'):
                cmd.extend(['-vf', f"scale={params['target_resolution']}:force_original_aspect_ratio=decrease,pad={params['target_resolution']}:(ow-iw)/2:(oh-ih)/2"])
            
            # Frame rate
            if params.get('target_fps'):
                cmd.extend(['-r', str(params['target_fps'])])
            
            # Duration limit
            if params.get('max_duration'):
                cmd.extend(['-t', str(params['max_duration'])])
            
            # Audio
            if params.get('audio_enabled', True):
                cmd.extend(['-c:a', 'aac', '-b:a', '128k'])
            else:
                cmd.extend(['-an'])
            
            # Stabilization
            if params.get('stabilization'):
                cmd.extend(['-vf', 'vidstabdetect=stepsize=6:shakiness=8:accuracy=9:result=/tmp/transforms.trf'])
            
            # Output settings
            cmd.extend(['-movflags', '+faststart'])  # Optimize for web streaming
            cmd.extend(['-y'])  # Overwrite output file
            cmd.append(output_path)
            
            # Run FFmpeg
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            if not os.path.exists(output_path):
                raise ValueError("FFmpeg processing failed - no output file created")
            
            self.logger.info(f"Video processed successfully: {output_path}")
            return output_path
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"FFmpeg processing failed: {e.stderr}")
            raise ValueError(f"Video processing failed: {e.stderr}")
        except Exception as e:
            self.logger.error(f"Video processing error: {e}")
            raise
    
    def optimize_for_platform(self, video_path: str, platform: str, 
                             platform_settings: Dict[str, Any]) -> Dict[str, Any]:
        """
        Optimize video for specific social media platform.
        
        Args:
            video_path: Path to the video file
            platform: Target platform (twitter, facebook, instagram, youtube)
            platform_settings: Platform-specific settings
            
        Returns:
            Dictionary with optimized video information
        """
        try:
            # Get platform requirements
            max_size = platform_settings.get('video_max_size_mb', 100) * 1024 * 1024
            max_duration = platform_settings.get('video_max_duration', 60)
            char_limit = platform_settings.get('character_limit', 280)
            
            # Platform-specific optimizations
            optimization_params = self._get_platform_optimization_params(platform, platform_settings)
            
            # Process video for platform
            optimized_path = self._optimize_video_for_platform(video_path, optimization_params)
            
            # Verify size constraints
            file_size = os.path.getsize(optimized_path)
            if file_size > max_size:
                # Re-process with more aggressive compression
                optimization_params['compression_quality'] = 'low'
                optimized_path = self._optimize_video_for_platform(video_path, optimization_params)
                file_size = os.path.getsize(optimized_path)
            
            # Get final metadata
            metadata = self._get_video_metadata(optimized_path)
            
            return {
                'platform': platform,
                'output_path': optimized_path,
                'file_size': file_size,
                'duration': metadata.get('duration', 0),
                'resolution': metadata.get('resolution', 'unknown'),
                'within_limits': {
                    'size': file_size <= max_size,
                    'duration': metadata.get('duration', 0) <= max_duration
                },
                'optimization_params': optimization_params,
                'optimized_at': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Platform optimization failed for {platform}: {e}")
            raise
    
    def _get_platform_optimization_params(self, platform: str, 
                                        platform_settings: Dict[str, Any]) -> Dict[str, Any]:
        """Get optimization parameters for specific platform."""
        
        base_params = {
            'compression_quality': 'medium',
            'audio_enabled': True
        }
        
        if platform == 'twitter':
            base_params.update({
                'target_resolution': '1280x720',
                'max_duration': platform_settings.get('video_max_duration', 140),
                'target_fps': 30,
                'compression_quality': 'medium'
            })
        elif platform == 'facebook':
            base_params.update({
                'target_resolution': '1920x1080',
                'max_duration': platform_settings.get('video_max_duration', 240),
                'target_fps': 30,
                'compression_quality': 'high'
            })
        elif platform == 'instagram':
            base_params.update({
                'target_resolution': '1080x1080',  # Square format
                'max_duration': platform_settings.get('video_max_duration', 60),
                'target_fps': 30,
                'compression_quality': 'high'
            })
        elif platform == 'youtube':
            base_params.update({
                'target_resolution': '1920x1080',
                'max_duration': platform_settings.get('video_max_duration', 43200),  # 12 hours
                'target_fps': 30,
                'compression_quality': 'high'
            })
        
        return base_params
    
    def _optimize_video_for_platform(self, input_path: str, params: Dict[str, Any]) -> str:
        """Optimize video with platform-specific parameters."""
        if not self.ffmpeg_available:
            # If FFmpeg not available, just copy the file
            output_path = os.path.join(self.temp_dir, f"platform_{os.path.basename(input_path)}")
            shutil.copy2(input_path, output_path)
            return output_path
        
        try:
            # Generate output filename
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_path = os.path.join(self.temp_dir, f"platform_{base_name}.{self.output_format}")
            
            # Build FFmpeg command
            cmd = ['ffmpeg', '-i', input_path]
            
            # Video codec and quality
            if params['compression_quality'] == 'high':
                cmd.extend(['-c:v', 'libx264', '-crf', '20'])
            elif params['compression_quality'] == 'medium':
                cmd.extend(['-c:v', 'libx264', '-crf', '25'])
            else:  # low
                cmd.extend(['-c:v', 'libx264', '-crf', '30'])
            
            # Resolution and aspect ratio
            if params.get('target_resolution'):
                resolution = params['target_resolution']
                if resolution == '1080x1080':  # Square format for Instagram
                    cmd.extend(['-vf', f"scale=1080:1080:force_original_aspect_ratio=increase,crop=1080:1080"])
                else:
                    cmd.extend(['-vf', f"scale={resolution}:force_original_aspect_ratio=decrease,pad={resolution}:(ow-iw)/2:(oh-ih)/2"])
            
            # Frame rate
            if params.get('target_fps'):
                cmd.extend(['-r', str(params['target_fps'])])
            
            # Duration limit
            if params.get('max_duration'):
                cmd.extend(['-t', str(params['max_duration'])])
            
            # Audio
            if params.get('audio_enabled', True):
                cmd.extend(['-c:a', 'aac', '-b:a', '128k'])
            else:
                cmd.extend(['-an'])
            
            # Output settings
            cmd.extend(['-movflags', '+faststart'])
            cmd.extend(['-y'])
            cmd.append(output_path)
            
            # Run FFmpeg
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            
            if not os.path.exists(output_path):
                raise ValueError("Platform optimization failed - no output file created")
            
            return output_path
            
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Platform optimization failed: {e.stderr}")
            raise ValueError(f"Platform optimization failed: {e.stderr}")
        except Exception as e:
            self.logger.error(f"Platform optimization error: {e}")
            raise
    
    def _generate_thumbnails(self, video_path: str, count: int = 3) -> List[str]:
        """Generate thumbnail images from video."""
        if not self.ffmpeg_available:
            return []
        
        try:
            thumbnails = []
            base_name = os.path.splitext(os.path.basename(video_path))[0]
            
            # Get video duration for thumbnail timing
            metadata = self._get_video_metadata(video_path)
            duration = metadata.get('duration', 10)
            
            for i in range(count):
                # Calculate timestamp for thumbnail
                timestamp = (duration / (count + 1)) * (i + 1)
                
                # Generate thumbnail filename
                thumbnail_path = os.path.join(self.temp_dir, f"{base_name}_thumb_{i+1}.jpg")
                
                # FFmpeg command for thumbnail
                cmd = [
                    'ffmpeg',
                    '-i', video_path,
                    '-ss', str(timestamp),
                    '-vframes', '1',
                    '-q:v', '2',
                    '-y',
                    thumbnail_path
                ]
                
                result = subprocess.run(cmd, capture_output=True, text=True, check=True)
                
                if os.path.exists(thumbnail_path):
                    thumbnails.append(thumbnail_path)
            
            return thumbnails
            
        except Exception as e:
            self.logger.warning(f"Thumbnail generation failed: {e}")
            return []
    
    def get_video_info(self, video_path: str) -> Dict[str, Any]:
        """Get comprehensive video information."""
        try:
            metadata = self._get_video_metadata(video_path)
            file_size = os.path.getsize(video_path)
            
            return {
                'path': video_path,
                'file_size': file_size,
                'file_size_mb': file_size / (1024 * 1024),
                'duration': metadata.get('duration', 0),
                'resolution': metadata.get('resolution', 'unknown'),
                'width': metadata.get('width', 0),
                'height': metadata.get('height', 0),
                'fps': metadata.get('fps', 0),
                'codec': metadata.get('codec', 'unknown'),
                'bitrate': metadata.get('bitrate', 0),
                'aspect_ratio': self._calculate_aspect_ratio(metadata.get('width', 0), metadata.get('height', 0))
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get video info: {e}")
            return {'error': str(e)}
    
    def _calculate_aspect_ratio(self, width: int, height: int) -> str:
        """Calculate aspect ratio string from width and height."""
        if width == 0 or height == 0:
            return 'unknown'
        
        # Common aspect ratios
        ratio = width / height
        
        if abs(ratio - 16/9) < 0.1:
            return '16:9'
        elif abs(ratio - 9/16) < 0.1:
            return '9:16'
        elif abs(ratio - 1) < 0.1:
            return '1:1'
        elif abs(ratio - 4/3) < 0.1:
            return '4:3'
        elif abs(ratio - 3/4) < 0.1:
            return '3:4'
        else:
            return f"{width}:{height}"
    
    def cleanup_temp_files(self, file_paths: List[str]) -> None:
        """Clean up temporary files."""
        for file_path in file_paths:
            try:
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                self.logger.warning(f"Could not remove temp file {file_path}: {e}")
    
    def __del__(self):
        """Clean up temporary directory on destruction."""
        try:
            if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir)
        except Exception:
            pass  # Ignore cleanup errors
