import streamlit as st
import re
import json
from pathlib import Path
from social_media_automation.utils.CampaignExecutor import CampaignExecutor
from social_media_automation.utils.CampaignManager import create_campaign_folders

def load_campaigns_with_display_names(config_path: Path) -> tuple[list[str], dict[str, str], dict[str, str]]:
    with open(config_path, "r", encoding="utf-8") as f:
        campaigns = json.load(f)

    def format_campaign_name(key):
        return " ".join(word.capitalize() for word in key.split("_"))

    key_to_display = {k: format_campaign_name(k) for k in campaigns}
    display_to_key = {v: k for k, v in key_to_display.items()}
    return list(key_to_display.values()), key_to_display, display_to_key

def to_snake_case(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s\-]+", "_", text)
    return text

st.title("🎥 Social Media Content Generator")

product_config_path = Path("data/products.json")
products = json.load(open(product_config_path))

campaign_config_path = Path("social_media_automation/config/campaign_config.json")
display_names, key_to_display, display_to_key = load_campaigns_with_display_names(campaign_config_path)

# === Campaign Editor ===
with st.expander("🛠️ Campaign Editor"):
    st.markdown("### ✏️ Prompt Template")

    campaign_tabs = st.tabs(["➕ Create Campaign", "🛠 Edit Campaign"])
    with campaign_tabs[0]:
        raw_name = st.text_input("New Campaign Name", placeholder="e.g., New Campaign")
        description = st.text_input("Short Description", placeholder="Explain what this campaign is for")

        if st.button("Create Campaign"):
            if raw_name:
                snake_case_name = to_snake_case(raw_name)
                with open(campaign_config_path, "r", encoding="utf-8") as f:
                    campaign_config = json.load(f)

                if snake_case_name in campaign_config:
                    st.warning(f"⚠️ Campaign '{snake_case_name}' already exists.")
                else:
                    create_campaign_folders(Path.cwd(), snake_case_name)
                    campaign_config[snake_case_name] = {"description": description or "No description provided"}
                    with open(campaign_config_path, "w", encoding="utf-8") as f:
                        json.dump(campaign_config, f, indent=2)
                    st.success(f"✅ Campaign '{snake_case_name}' created and registered. Please refresh to edit it.")

    with campaign_tabs[1]:
        selected_display = st.selectbox("Select Campaign", display_names)
        edit_campaign = display_to_key[selected_display]

        prompt_path = Path.cwd() / "social_media_automation" / "campaigns" / edit_campaign / "prompts" / "video_transcript_prompt.txt"
        if prompt_path.exists():
            prompt_text = prompt_path.read_text(encoding="utf-8")

            # Attempt to split the prompt into sections
            try:
                compliance_block = prompt_text.split('---')[1].strip()
                sections = prompt_text.split("##")
                script_block = "##" + sections[1].strip() if len(sections) > 1 else ""
                visual_block = "##" + sections[2].strip() if len(sections) > 2 else ""
                instagram_block = "##" + sections[3].strip() if len(sections) > 3 else ""
                youtube_block = "##" + sections[4].strip() if len(sections) > 4 else ""
                variable_block = "##" + sections[5].strip() if len(sections) > 5 else ""
            except Exception:
                compliance_block = ""
                script_block = visual_block = instagram_block = youtube_block = variable_block = ""

            st.subheader("🔒 Compliance Instructions")
            updated_compliance = st.text_area("Compliance Block", compliance_block, height=180)

            st.subheader("🎬 Video Script Format")
            updated_script = st.text_area("Script Section", script_block, height=180)

            st.subheader("📱 Instagram Section")
            updated_instagram = st.text_area("Instagram Block", instagram_block, height=120)

            st.subheader("📹 YouTube Metadata")
            updated_youtube = st.text_area("YouTube Block", youtube_block, height=120)

            st.subheader("🧩 Variables")
            updated_variables = st.text_area("Variables Block", variable_block, height=100)

            # Save Button
            if st.button("💾 Save Structured Prompt"):
                final_prompt = (
                    "You are a social video content planner for AdvoCare Independent Distributors.\n\n"
                    "Your task is to generate a short-form creator script and supporting social media post content. Always comply with the following strict compliance guidelines:\n\n"
                    "---\n\n"
                    f"{updated_compliance.strip()}\n\n"
                    "---\n\n"
                    f"{updated_script.strip()}\n\n"
                    f"{visual_block.strip()}\n\n"
                    f"{updated_instagram.strip()}\n\n"
                    f"{updated_youtube.strip()}\n\n"
                    f"{updated_variables.strip()}"
                )
                prompt_path.write_text(final_prompt.strip(), encoding="utf-8")
                st.success("✅ Prompt saved successfully.")
        else:
            st.warning("⚠️ Prompt file not found. Create a campaign or upload it manually.")

# === Add Product UI ===
with st.expander("➕ Add a New Product"):
    new_name = st.text_input("New Product Name")
    new_benefit = st.text_area("New Product Benefit")

    if st.button("Add Product"):
        if new_name and all(p["name"] != new_name.strip() for p in products):
            products.append({"name": new_name.strip(), "benefit": new_benefit.strip()})
            with open(product_config_path, "w", encoding="utf-8") as f:
                json.dump(products, f, indent=2)
            st.success(f"✅ Product '{new_name}' added. Please reload the page to use it.")
        else:
            st.warning("⚠️ Product already exists or name is empty.")

st.divider()

col1, col2 = st.columns(2)

# === Script Generator ===
with col1:
    with st.expander("📝 Content Generator"):
        selected_display = st.selectbox("Select Campaign", display_names, key="campaign_selector")
        campaign = display_to_key[selected_display]

        product_names = [p["name"] for p in products]
        selected_product_name = st.selectbox("Product", product_names)
        product_entry = next((p for p in products if p["name"] == selected_product_name), {})
        benefit = st.text_area("Key Benefit", product_entry.get("benefit", ""))
        persona = st.text_input("Who's this for?", "busy professionals")

        filename_input = st.text_input("Save filename (no extension)", value="custom_script")
        test_mode = st.checkbox("Test mode only (don’t save)", value=False)

# === View/Edit Saved Scripts ===
with col2:
    with st.expander("📚 View/Edit Generated Scripts"):
        campaign_path = Path.cwd() / "social_media_automation" / "campaigns" / campaign / "script_templates"
        txt_files = list(campaign_path.glob("*.txt"))
        selected_file = st.selectbox("Select a script", txt_files)

        if selected_file:
            script_content = selected_file.read_text(encoding="utf-8")
            edited_script = st.text_area("✍️ Edit Script", script_content, height=300)

            if st.button("💾 Save Changes"):
                selected_file.write_text(edited_script.strip(), encoding="utf-8")
                st.success("✅ Changes saved!")

# === Script Generation ===
status_placeholder = st.empty()
col1, col2, col3 = st.columns(3)

result = None
with col2:
    if st.button("🚀 Generate Script", use_container_width=True):
        content_data = {
            "product_name": selected_product_name,
            "product_benefit": benefit,
            "persona": persona
        }

        status_placeholder.markdown("🧠 **Planning script generation...**")
        executor = CampaignExecutor(base_dir=Path.cwd(), debug=True)

        status_placeholder.markdown("💬 **Generating script with OpenAI...**")
        result = executor.execute_campaign(
            campaign,
            content_data,
            filename=filename_input,
            save=not test_mode
        )

# === Display Results ===
if result is not None:
    if result["success"]:
        status_placeholder.success("✅ Script generated and saved!")
        st.text_area("📄 Generated Script", result["script"], height=300)

        # Copy + Go to Opus Buttons
        col_dl, col_link = st.columns(2)
        with col_dl:
            st.download_button(
                "📋 Copy Script (Download)",
                data=result["script"],
                file_name=f"{filename_input}.txt",
                mime="text/plain"
            )
        with col_link:
            st.markdown("""
            <a href="https://www.opus.pro" target="_blank">
                <button style="width:100%; padding:0.5rem 1rem; font-size:16px; background-color:#f37a2b; color:white; border:none; border-radius:4px;">
                    🚀 Go to Opus Clip
                </button>
            </a>
            """, unsafe_allow_html=True)
    else:
        status_placeholder.error(result["error"])
