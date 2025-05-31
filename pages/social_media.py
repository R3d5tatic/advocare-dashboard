import streamlit as st
import re
from utils import products_state_manager as psm
from social_media_automation.utils.CampaignManager import CampaignManager
from social_media_automation.utils.ContentScriptManager import ContentScriptManager
from social_media_automation.utils.campaign_utils import get_prompt, save_prompt, extract_variables, parse_prompt_sections, build_full_prompt

st.title("🎥 Social Media Content Generator")

# === Instantiate Managers
campaign_manager = CampaignManager()
if "selected_campaign_key" not in st.session_state:
    st.session_state.selected_campaign_key = None

script_manager = ContentScriptManager()
products = psm.load_products()

def to_snake_case(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s\-]+", "_", text)

# === Campaign Editor
with st.expander("🛠️ Campaign Editor"):
    tabs = st.tabs(["➕ Create Campaign", "🛠 Edit Campaign"])

    # Create
    with tabs[0]:
        new_name = st.text_input("Campaign Name", placeholder="e.g., Educational Push")
        new_desc = st.text_input("Short Description", placeholder="Explain what this campaign is for")
        if st.button("Create Campaign"):
            key = to_snake_case(new_name)
            result = campaign_manager.create_campaign(key, new_name, new_desc)
            if result.success:
                st.success(f"✅ Campaign '{key}' created.")
                st.rerun()
            else:
                st.warning(f"⚠️ {result.error}")

    # Edit
    with tabs[1]:
        campaigns_result = campaign_manager.get_campaigns()
        campaigns = campaigns_result.data if campaigns_result.success else []
        if not campaigns:
            st.info("No campaigns created yet.")
        else:
            options = [f"{c['key']} — {c['description']}" for c in campaigns]
            selected = st.selectbox("Select Campaign", options)
            campaign_key = selected.split(" — ")[0]
            st.session_state.selected_campaign_key = campaign_key

            if st.button("🗑️ Delete This Campaign", type="primary"):
                result = campaign_manager.delete_campaign(campaign_key)
                if result["success"]:
                    st.warning(f"🗑️ Campaign '{campaign_key}' deleted.")
                    st.rerun()
                else:
                    st.error(f"❌ Failed to delete campaign: {result['error']}")

            prompt_result = get_prompt(campaigns, campaign_key)
            if not prompt_result["success"]:
                st.error(prompt_result["error"])
                st.stop()
            prompt = prompt_result["prompt"]

            section_tabs = st.tabs(["🔒 Compliance", "🎬 Script", "📱 Instagram", "📹 YouTube", "🧩 Variables"])
            compliance_block, script_block, visual_block, instagram_block, youtube_block, _ = parse_prompt_sections(prompt)

            with section_tabs[0]:
                updated_compliance = st.text_area("Compliance Instructions", compliance_block, height=180)
            with section_tabs[1]:
                updated_script = st.text_area("Script Section", script_block, height=180)
            with section_tabs[2]:
                updated_instagram = st.text_area("Instagram Block", instagram_block, height=120)
            with section_tabs[3]:
                updated_youtube = st.text_area("YouTube Metadata", youtube_block, height=120)
            with section_tabs[4]:
                # === Fetch variables safely using Result
                vars_result = campaign_manager.get_variables(campaign_key)
                if not vars_result.success:
                    st.error(vars_result.error)
                    st.stop()
                variables = vars_result.data

                # === Extract used variables from prompt
                used_vars = extract_variables(prompt)
                missing_vars = [v for v in used_vars if v not in variables]
                if missing_vars:
                    st.warning(f"⚠️ Missing values for: {', '.join(missing_vars)}")

                # === Edit existing variables
                updated_vars = {}
                keys_to_remove = []
                for k, v in variables.items():
                    c1, c2, c3 = st.columns([3, 4, 1])
                    with c1:
                        new_k = st.text_input("Variable", k, key=f"{k}_key")
                    with c2:
                        new_v = st.text_input("Value", v, key=f"{k}_val")
                    with c3:
                        st.markdown("<div style='display:flex; align-items:center; height:100%; margin:auto;'>", unsafe_allow_html=True)
                        if st.button("❌", key=f"{k}_delete"):
                            delete_result = campaign_manager.delete_variable(campaign_key, k)
                            if delete_result.success:
                                st.warning(f"🗑️ Variable '{k}' deleted.")
                                st.rerun()
                            else:
                                st.error(f"❌ {delete_result.error}")
                        st.markdown("</div>", unsafe_allow_html=True)
                    updated_vars[new_k] = new_v

                # === Add new variable
                st.markdown("#### ➕ Add Variable")
                new_var_k = st.text_input("New Variable Name", key="new_var_k")
                new_var_v = st.text_input("New Variable Value", key="new_var_v")
                if st.button("Add Variable"):
                    if new_var_k.strip():
                        result = campaign_manager.update_variable(campaign_key, new_var_k.strip(), new_var_v.strip())
                        if result.success:
                            st.success(f"✅ Variable '{new_var_k}' added.")
                            st.rerun()
                        else:
                            st.error(f"❌ {result.error}")

            if st.button("💾 Save Prompt"):
                new_prompt = build_full_prompt(
                    updated_compliance,
                    updated_script,
                    visual_block,
                    updated_instagram,
                    updated_youtube,
                    variables
                )

                save_result = save_prompt(campaigns, campaign_key, new_prompt)

                if not save_result["success"]:
                    st.error(save_result["error"])
                else:
                    st.success("✅ Prompt saved.")
                    st.rerun()

# === Script Generator
st.divider()
col1, col2 = st.columns(2)

# Left: Generator
with col1:
    with st.expander("📝 Generate Script"):
        campaigns = campaign_manager.get_campaigns().data
        if not campaigns:
            st.info("Create a campaign first.")
        else:
            campaign_key = st.selectbox("Select Campaign", [c["key"] for c in campaigns], key="gen_campaign")
            st.session_state.selected_campaign_key = campaign_key
            product_names = [p["name"] for p in products]
            product = st.selectbox("Product", product_names)
            product_data = next((p for p in products if p["name"] == product), {})
            persona = st.text_input("Who's this for?", "busy professionals")
            filename = st.text_input("Save filename", value="video_tip_1")
            test = st.checkbox("Test mode only", value=False)

# Right: Script Editor
with col2:
    with st.expander("📚 Scripts"):
        campaign_key = st.session_state.get("selected_campaign_key")
        if not campaign_key:
            st.warning("⚠️ Select a campaign first to view scripts.")
        else:
            scripts = script_manager.get_scripts(campaign_key).data
            if not scripts:
                st.info("No scripts yet.")
            else:
                options = [f"{s['id']} — {s['created_at']}" for s in scripts]
                selected_script = st.selectbox("Select Script", options)
                script_id = selected_script.split(" — ")[0]
                script = next((s for s in scripts if s["id"] == script_id), None)

                if script:
                    edited = st.text_area("Edit Script", script["content"], height=300)
                    if st.button("💾 Save Changes", key="save_script"):
                        update_result = script_manager.update_script(campaign_key, script_id, edited)
                        if update_result.success:
                            st.success("✅ Script updated.")
                        else:
                            st.error(f"❌ {update_result.error}")
                        st.rerun()

                    if st.button("🗑️ Delete Script", key="delete_script"):
                        delete_result = script_manager.delete_script(campaign_key, script_id)
                        if delete_result.success:
                            st.warning("🗑️ Script deleted.")
                        else:
                            st.error(f"❌ {delete_result.error}")
                        st.rerun()

# === Trigger
result = None
status = st.empty()
c1, c2, c3 = st.columns(3)

with c2:
    if st.button("🚀 Generate", use_container_width=True):
        data = {
            "product_name": product,
            "persona": persona,
            "product_benefits": product_data.get("benefits", [])
        }
        status.markdown("🧠 Generating...")
        result = campaign_manager.execute_campaign(campaign_key, data, filename, save=not test)

# === Display Result
if result:
    if result.success:
        st.success("✅ Script generated.")
        st.text_area("📄 Script", result.data["script"], height=300)
        c1, c2 = st.columns(2)
        with c1:
            st.download_button("📥 Download", result.data["script"], file_name=f"{filename}.txt", mime="text/plain")
        with c2:
            st.markdown("""
                <a href="https://www.opus.pro" target="_blank">
                    <button style="width:100%; padding:0.5rem 1rem; font-size:16px; background-color:#f37a2b; color:white; border:none; border-radius:4px;">
                        🚀 Go to Opus Clip
                    </button>
                </a>
            """, unsafe_allow_html=True)
    else:
        status.error(result.error)
