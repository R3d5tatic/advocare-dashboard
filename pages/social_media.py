import streamlit as st
import os
import tempfile
from datetime import datetime, timedelta

from social_media_automation.social_media_pipeline import SocialMediaPipeline
from social_media_automation.utils.VideoProcessor import VideoProcessor
from social_media_automation.utils.ContentScheduler import ContentScheduler
from social_media_automation.utils.ContentTemplate import ContentTemplate
from utils.env_state_manager import initialize_social_media_session_state

# Initialize session state
initialize_social_media_session_state()

def init_social_media_pipeline():
    """Initialize the social media automation pipeline."""
    try:
        # Load configuration
        config_path = os.path.join("social_media_automation", "config.json")
        if not os.path.exists(config_path):
            st.error("Social media automation configuration not found")
            return None
        
        # Initialize pipeline
        pipeline = SocialMediaPipeline(config_path)
        return pipeline
    except Exception as e:
        st.error(f"Failed to initialize social media pipeline: {e}")
        return None

def display_video_upload_section():
    """Display video upload and processing section."""
    st.header("📹 Video Upload & Processing")
    
    # Campaign type selection
    campaign_types = [
        ("product_highlights", "Product Highlights"),
        ("testimonials", "Customer Testimonials"),
        ("educational_content", "Educational Content")
    ]
    
    selected_campaign = st.selectbox(
        "Select Campaign Type",
        options=[ct[0] for ct in campaign_types],
        format_func=lambda x: next(ct[1] for ct in campaign_types if ct[0] == x),
        key="campaign_type"
    )
    
    # Video upload
    uploaded_file = st.file_uploader(
        "Upload Video File",
        type=['mp4', 'mov', 'avi', 'mkv'],
        help="Upload a video file for your social media campaign"
    )
    
    if uploaded_file is not None:
        # Display video info
        col1, col2 = st.columns(2)
        
        with col1:
            st.video(uploaded_file)
        
        with col2:
            st.write("**Video Information:**")
            st.write(f"- **Filename:** {uploaded_file.name}")
            st.write(f"- **Size:** {uploaded_file.size / (1024*1024):.2f} MB")
            st.write(f"- **Type:** {uploaded_file.type}")
            st.write(f"- **Campaign:** {next(ct[1] for ct in campaign_types if ct[0] == selected_campaign)}")
        
        # Processing options
        st.subheader("Processing Options")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            max_duration = st.number_input(
                "Max Duration (seconds)",
                min_value=10,
                max_value=300,
                value=60,
                help="Maximum video duration for social media"
            )
        
        with col2:
            target_quality = st.selectbox(
                "Video Quality",
                options=["high", "medium", "low"],
                index=0,
                help="Video compression quality"
            )
        
        with col3:
            enable_stabilization = st.checkbox(
                "Enable Stabilization",
                value=False,
                help="Apply video stabilization (slower processing)"
            )
        
        # Process video button
        if st.button("Process Video", type="primary"):
            with st.spinner("Processing video..."):
                try:
                    # Save uploaded file temporarily
                    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded_file.name)[1]) as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        temp_path = tmp_file.name
                    
                    # Initialize pipeline if not already done
                    if 'pipeline' not in st.session_state:
                        st.session_state.pipeline = init_social_media_pipeline()
                    
                    if st.session_state.pipeline:
                        # Start session
                        session_id = st.session_state.pipeline.start_session(selected_campaign, "streamlit_user")
                        
                        # Process video
                        processing_options = {
                            'max_duration': max_duration,
                            'compression_quality': target_quality,
                            'stabilization': enable_stabilization
                        }
                        
                        processed_video = st.session_state.pipeline.process_uploaded_video(
                            temp_path, 
                            selected_campaign
                        )
                        
                        # Store in session state
                        st.session_state.processed_video = processed_video
                        st.session_state.session_id = session_id
                        
                        st.success("Video processed successfully!")
                        st.rerun()
                    
                except Exception as e:
                    st.error(f"Video processing failed: {e}")
                finally:
                    # Clean up temp file
                    if 'temp_path' in locals() and os.path.exists(temp_path):
                        os.unlink(temp_path)

def display_content_generation_section():
    """Display AI content generation section."""
    st.header("🤖 AI Content Generation")
    
    if 'processed_video' not in st.session_state:
        st.info("Please upload and process a video first.")
        return
    
    # Platform selection
    st.subheader("Select Target Platforms")
    
    platforms = {
        'twitter': 'Twitter/X',
        'facebook': 'Facebook',
        'instagram': 'Instagram',
        'youtube': 'YouTube'
    }
    
    selected_platforms = []
    cols = st.columns(len(platforms))
    
    for i, (platform_key, platform_name) in enumerate(platforms.items()):
        with cols[i]:
            if st.checkbox(platform_name, key=f"platform_{platform_key}"):
                selected_platforms.append(platform_key)
    
    if not selected_platforms:
        st.warning("Please select at least one platform.")
        return
    
    # Content customization
    st.subheader("Content Customization")
    
    col1, col2 = st.columns(2)
    
    with col1:
        custom_message = st.text_area(
            "Custom Message/Context",
            placeholder="Add any specific context or messaging for this content...",
            help="This will be used to personalize the AI-generated content"
        )
    
    with col2:
        target_audience = st.selectbox(
            "Target Audience",
            options=[
                "health_conscious_consumers",
                "fitness_enthusiasts", 
                "busy_professionals",
                "families",
                "athletes",
                "wellness_beginners"
            ],
            format_func=lambda x: x.replace('_', ' ').title()
        )
    
    # Generate content button
    if st.button("Generate Content", type="primary"):
        with st.spinner("Generating AI content for selected platforms..."):
            try:
                if 'pipeline' not in st.session_state:
                    st.session_state.pipeline = init_social_media_pipeline()
                
                if st.session_state.pipeline:
                    # Generate content variants
                    generated_content = st.session_state.pipeline.generate_content_variants(
                        st.session_state.processed_video,
                        selected_platforms
                    )
                    
                    # Store in session state
                    st.session_state.generated_content = generated_content
                    
                    st.success(f"Generated content for {len(selected_platforms)} platforms!")
                    st.rerun()
                
            except Exception as e:
                st.error(f"Content generation failed: {e}")

def display_content_approval_section():
    """Display content approval and editing section."""
    st.header("✅ Content Approval & Editing")
    
    if 'generated_content' not in st.session_state:
        st.info("Please generate content first.")
        return
    
    generated_content = st.session_state.generated_content
    
    if not generated_content:
        st.warning("No content available for approval.")
        return
    
    # Display generated content for each platform
    approved_content = []
    
    for i, content_item in enumerate(generated_content):
        platform = content_item['platform']
        caption = content_item['caption']
        hashtags = content_item.get('hashtags', [])
        
        st.subheader(f"{platform.title()} Content")
        
        # Create expandable section for each platform
        with st.expander(f"Review {platform.title()} Content", expanded=True):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                # Editable caption
                edited_caption = st.text_area(
                    "Caption",
                    value=caption.get('caption', '') if isinstance(caption, dict) else str(caption),
                    height=150,
                    key=f"caption_{platform}_{i}"
                )
                
                # Editable hashtags
                hashtag_text = ' '.join(hashtags) if hashtags else ''
                edited_hashtags = st.text_input(
                    "Hashtags",
                    value=hashtag_text,
                    help="Separate hashtags with spaces",
                    key=f"hashtags_{platform}_{i}"
                )
            
            with col2:
                # Content metrics
                st.write("**Content Metrics:**")
                full_text = edited_caption + ' ' + edited_hashtags
                st.write(f"- **Characters:** {len(full_text)}")
                st.write(f"- **Hashtags:** {len(edited_hashtags.split()) if edited_hashtags else 0}")
                
                # Platform limits
                platform_limits = {
                    'twitter': 280,
                    'facebook': 63206,
                    'instagram': 2200,
                    'youtube': 5000
                }
                
                limit = platform_limits.get(platform, 280)
                if len(full_text) > limit:
                    st.error(f"Exceeds {platform} limit ({limit} chars)")
                else:
                    st.success(f"Within {platform} limit")
            
            # Approval buttons
            col1, col2, col3 = st.columns(3)
            
            with col1:
                if st.button(f"✅ Approve {platform.title()}", key=f"approve_{platform}_{i}"):
                    # Update content item
                    content_item['caption'] = edited_caption
                    content_item['hashtags'] = edited_hashtags.split() if edited_hashtags else []
                    content_item['status'] = 'approved'
                    approved_content.append(content_item)
                    st.success(f"{platform.title()} content approved!")
            
            with col2:
                if st.button(f"🔄 Regenerate {platform.title()}", key=f"regen_{platform}_{i}"):
                    st.info(f"Regenerating {platform} content...")
                    # TODO: Implement regeneration logic
            
            with col3:
                if st.button(f"❌ Reject {platform.title()}", key=f"reject_{platform}_{i}"):
                    st.warning(f"{platform.title()} content rejected")
    
    # Store approved content
    if approved_content:
        if 'approved_content' not in st.session_state:
            st.session_state.approved_content = []
        
        # Update approved content list
        for content in approved_content:
            # Check if already approved
            existing = next((c for c in st.session_state.approved_content if c['platform'] == content['platform']), None)
            if existing:
                # Update existing
                existing.update(content)
            else:
                # Add new
                st.session_state.approved_content.append(content)
    
    # Show approved content summary
    if 'approved_content' in st.session_state and st.session_state.approved_content:
        st.success(f"✅ {len(st.session_state.approved_content)} content items approved and ready for scheduling")

def display_scheduling_section():
    """Display content scheduling and posting section."""
    st.header("📅 Content Scheduling & Posting")
    
    if 'approved_content' not in st.session_state or not st.session_state.approved_content:
        st.info("Please approve content first.")
        return
    
    approved_content = st.session_state.approved_content
    
    st.subheader("Scheduling Options")
    
    # Scheduling type
    schedule_type = st.radio(
        "Scheduling Type",
        options=["immediate", "optimal", "custom"],
        format_func=lambda x: {
            "immediate": "Post Immediately",
            "optimal": "Optimal Times",
            "custom": "Custom Schedule"
        }[x],
        horizontal=True
    )
    
    # Schedule configuration
    col1, col2 = st.columns(2)
    
    with col1:
        if schedule_type == "custom":
            start_date = st.date_input(
                "Start Date",
                value=datetime.now().date(),
                min_value=datetime.now().date()
            )
            
            start_time = st.time_input(
                "Start Time",
                value=datetime.now().time()
            )
            
            spacing_hours = st.number_input(
                "Hours Between Posts",
                min_value=1,
                max_value=168,
                value=4
            )
        
        elif schedule_type == "optimal":
            st.info("Content will be scheduled at optimal times for each platform based on engagement data.")
    
    with col2:
        # Platform selection for scheduling
        st.write("**Platforms to Schedule:**")
        platforms_to_schedule = []
        
        for content in approved_content:
            platform = content['platform']
            if st.checkbox(f"{platform.title()}", value=True, key=f"schedule_{platform}"):
                platforms_to_schedule.append(platform)
    
    # Preview schedule
    if platforms_to_schedule:
        st.subheader("Schedule Preview")
        
        # Calculate posting times
        now = datetime.now()
        
        for i, content in enumerate(approved_content):
            if content['platform'] in platforms_to_schedule:
                if schedule_type == "immediate":
                    post_time = now + timedelta(minutes=i * 5)
                elif schedule_type == "custom":
                    start_datetime = datetime.combine(start_date, start_time)
                    post_time = start_datetime + timedelta(hours=i * spacing_hours)
                else:  # optimal
                    # Simplified optimal time calculation
                    optimal_times = {
                        'twitter': [9, 12, 17],
                        'facebook': [10, 15, 19],
                        'instagram': [11, 14, 20],
                        'youtube': [14, 18]
                    }
                    
                    platform_times = optimal_times.get(content['platform'], [12])
                    next_hour = platform_times[i % len(platform_times)]
                    
                    post_time = now.replace(hour=next_hour, minute=0, second=0, microsecond=0)
                    if post_time <= now:
                        post_time += timedelta(days=1)
                
                # Display schedule item
                col1, col2, col3 = st.columns([2, 2, 1])
                
                with col1:
                    st.write(f"**{content['platform'].title()}**")
                
                with col2:
                    st.write(f"📅 {post_time.strftime('%Y-%m-%d %H:%M')}")
                
                with col3:
                    st.write("⏳ Scheduled")
    
    # Schedule posts button
    if st.button("📅 Schedule Posts", type="primary"):
        with st.spinner("Scheduling posts..."):
            try:
                if 'pipeline' not in st.session_state:
                    st.session_state.pipeline = init_social_media_pipeline()
                
                if st.session_state.pipeline:
                    # Prepare schedule options
                    schedule_options = {
                        'type': schedule_type,
                        'platforms': platforms_to_schedule
                    }
                    
                    if schedule_type == "custom":
                        schedule_options['start_time'] = datetime.combine(start_date, start_time)
                        schedule_options['spacing_hours'] = spacing_hours
                    
                    # Filter approved content for selected platforms
                    content_to_schedule = [
                        content for content in approved_content 
                        if content['platform'] in platforms_to_schedule
                    ]
                    
                    # Schedule posts
                    scheduled_posts = st.session_state.pipeline.schedule_posts(
                        content_to_schedule,
                        schedule_options,
                        {}  # Global schedule settings from config
                    )
                    
                    # Store scheduled posts
                    st.session_state.scheduled_posts = scheduled_posts
                    
                    st.success(f"✅ Successfully scheduled {len(scheduled_posts)} posts!")
                    
                    # Show scheduled posts
                    for post in scheduled_posts:
                        st.write(f"- **{post['platform'].title()}**: {post['scheduled_time']}")
                
            except Exception as e:
                st.error(f"Scheduling failed: {e}")

def display_status_section():
    """Display current session status and analytics."""
    st.header("📊 Status & Analytics")
    
    # Session status
    if 'pipeline' in st.session_state and st.session_state.pipeline:
        status = st.session_state.pipeline.get_session_status()
        
        if status.get('status') != 'no_active_session':
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric("Videos Uploaded", status.get('stats', {}).get('uploaded_videos', 0))
            
            with col2:
                st.metric("Content Generated", status.get('stats', {}).get('generated_content', 0))
            
            with col3:
                st.metric("Content Approved", status.get('stats', {}).get('approved_content', 0))
            
            with col4:
                st.metric("Posts Scheduled", status.get('stats', {}).get('scheduled_posts', 0))
            
            # Session info
            st.subheader("Current Session")
            st.write(f"- **Session ID:** {status.get('session_id', 'N/A')}")
            st.write(f"- **Campaign Type:** {status.get('campaign_type', 'N/A')}")
            st.write(f"- **Created:** {status.get('created_at', 'N/A')}")
    
    # Scheduled posts
    if 'scheduled_posts' in st.session_state:
        st.subheader("Scheduled Posts")
        
        for post in st.session_state.scheduled_posts:
            with st.expander(f"{post['platform'].title()} - {post['scheduled_time']}"):
                st.write(f"**Platform:** {post['platform'].title()}")
                st.write(f"**Scheduled Time:** {post['scheduled_time']}")
                st.write(f"**Status:** {post['status']}")
                st.write(f"**Preview:** {post['content_preview']}")
    
    # Clear session button
    if st.button("🗑️ Clear Session", help="Clear current session and start fresh"):
        # Clear session state
        keys_to_clear = [
            'pipeline', 'processed_video', 'generated_content', 
            'approved_content', 'scheduled_posts', 'session_id'
        ]
        
        for key in keys_to_clear:
            if key in st.session_state:
                del st.session_state[key]
        
        st.success("Session cleared!")
        st.rerun()

def main():
    """Main function for the social media automation page."""
    
    # Page title
    st.title("📱 Social Media Automation")
    st.markdown("Create, approve, and schedule social media content with AI assistance")
    
    # Check for required environment variables
    required_env_vars = [
        'OPENAI_API_KEY',
        # Add other required API keys as needed
    ]

    env_vars = {var: os.getenv(var) for var in required_env_vars}
    
    missing_vars = [var for var in required_env_vars if not env_vars.get(var)]
    
    if missing_vars:
        st.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        st.info("Please configure these in the Settings page.")
        return
    
    # Create tabs for different sections
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📹 Upload", 
        "🤖 Generate", 
        "✅ Approve", 
        "📅 Schedule", 
        "📊 Status"
    ])
    
    with tab1:
        display_video_upload_section()
    
    with tab2:
        display_content_generation_section()
    
    with tab3:
        display_content_approval_section()
    
    with tab4:
        display_scheduling_section()
    
    with tab5:
        display_status_section()

if __name__ == "__main__":
    main()
