import streamlit as st
import streamlit.components.v1 as components
import re

from utils import products_state_manager as psm
from social_media_automation.utils.CampaignManager import CampaignManager
from social_media_automation.utils.ContentScriptManager import ContentScriptManager
from social_media_automation.utils.PromptManager import PromptManager

st.title("🎥 Social Media Content Generator")

# === Instantiate Managers
campaign_manager = CampaignManager()
if "selected_campaign_key" not in st.session_state:
    st.session_state.selected_campaign_key = None

script_manager = ContentScriptManager()
prompt_manager = PromptManager()
products = psm.load_products()

def to_snake_case(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[\s\-]+", "_", text)

# === Campaign Editor
with st.expander("🛠️ Campaign Editor"):
    tabs = st.tabs(["➕ Create Campaign", "🛠 Edit Campaign"])

    # === Create
    with tabs[0]:
        new_name = st.text_input(
            "Campaign Name", 
            placeholder="e.g., Educational Push", 
            help="Give your campaign a unique name."
        )       

        new_desc = st.text_input(
            "Short Description", 
            placeholder="Explain what this campaign is for",
            help="Briefly describe the goal or target of this campaign."
        )

        # Get all existing campaign keys
        existing_keys = [c["key"] for c in campaign_manager.get_campaigns().data]
        
        if st.button("Create Campaign", help="Click to create and save a new campaign"):
            key = to_snake_case(new_name)
            if not new_name.strip():
                st.warning("⚠️ Campaign name cannot be empty.")
            elif key in existing_keys:
                st.warning(f"⚠️ Campaign key '{key}' already exists.")
            else:
                result = campaign_manager.create_campaign(key, new_name, new_desc)
                if result.success:
                    st.success(f"✅ Campaign '{key}' created.")
                    st.session_state.selected_campaign_key = key
                    st.rerun()
                else:
                    st.error(f"❌ {result.error}")

    # === Edit
    with tabs[1]:
        campaigns = campaign_manager.get_campaigns().data
        if not campaigns:
            st.info("No campaigns created yet.")
        else:
            options = [f"{c['key']} — {c['description']}" for c in campaigns]
            selected = st.selectbox(
                "Select Campaign", 
                options,
                help="Choose an existing campaign to edit or update."
            )

            campaign_key = selected.split(" — ")[0]
            st.session_state.selected_campaign_key = campaign_key

            if st.button("🗑️ Delete This Campaign", type="primary", help="Permanently delete this campaign"):
                result = campaign_manager.delete_campaign(campaign_key)
                if result.success:
                    st.warning(f"🗑️ Campaign '{campaign_key}' deleted.")
                    st.rerun()
                else:
                    st.error(f"❌ Failed to delete campaign: {result.error}")

            # === Prompt Editing Tabs ===
            st.markdown("#### ✏️ Prompt Sections")

            prompt_result = prompt_manager.get_prompt(campaign_key)
            if not prompt_result.success:
                st.error(prompt_result.error)
                st.stop()

            labels = ["🤖 System", "🔒 Compliance", "🎬 Script", "🏞️ Environment", "📱 Instagram", "📹 YouTube"]
            tool_tips = [
                "General AI instructions for generating consistent behavior.",
                "Include legal, brand, or safety rules the content must follow.",
                "Main structure or content body to be generated.",
                "Describe background visuals, tone, or setting.",
                "Include hashtags, handles, or platform-specific tags.",
                "Add YouTube tags, title ideas, or SEO descriptors."
            ]

            tabs = st.tabs(labels)
            sections = prompt_manager.parse_prompt_sections(prompt_result.data)
            updated_sections = []

            for i, tab in enumerate(tabs):
                with tab:
                    updated = st.text_area(
                        label=labels[i],
                        value=sections[i],
                        height=160,
                        help=tool_tips[i]
                    )
                    updated_sections.append(updated)

            # === Variable Schema Management ===
            st.markdown("#### 🎛️ Defined Variables")
            var_schema_result = campaign_manager.get_variable_schema(campaign_key)
            if not var_schema_result.success:
                st.error(var_schema_result.error)
                st.stop()

            variable_schema = var_schema_result.data

            if st.button("➕ Add Variable", key="add_var_btn", help="Append a new blank variable to this campaign"):
                variable_schema.append({"name": "", "type": "text"})
                save_result = campaign_manager.save_variables(campaign_key, variable_schema)
                if save_result.success:
                    st.rerun()
                else:
                    st.error(f"❌ Failed to save new variable: {save_result.error}")

            updated_schema = []
            for i, var in enumerate(variable_schema):
                if isinstance(var, str):
                    var = { "name": var, "type": "text" }

                col1, col2, col3, col4 = st.columns([2, 2, 2, 1])
                with col1:
                    var_name = st.text_input(
                        "Variable Name", 
                        var.get("name", ""), 
                        key=f"var_name_{i}",
                        help=f"This variable will be referenced in the prompt with {{variable_name}}."
                    )
                with col2:
                    var_type = st.selectbox(
                        "Input Type", 
                        ["text", "dropdown"], 
                        index=0 if var.get("type") == "text" else 1, 
                        key=f"var_type_{i}",
                        help="Choose 'text' for free-form input or 'dropdown' for predefined options."
                    )
                with col3:
                    var_source = ""
                    if var_type == "dropdown":
                        var_source = st.selectbox(
                            "Dropdown Source", 
                            ["products"], 
                            key=f"var_source_{i}",
                            help="Select a data source for the dropdown. Currently only 'products' is supported."
                        )                
                with col4:
                    del_key = f"del_var_{i}"
                    if st.button("❌", key=del_key, help="Delete this variable from the campaign"):
                        delete_result = campaign_manager.delete_variable(campaign_key, var["name"])
                        if delete_result.success:
                            st.warning(f"🗑️ Variable '{var['name']}' deleted.")
                            st.rerun()
                        else:
                            st.error(f"❌ {delete_result.error}")

                updated_schema.append({
                    "name": var_name,
                    "type": var_type,
                    **({"source": var_source} if var_type == "dropdown" else {})
                })

            # === Copy-to-Clipboard Buttons
            st.markdown("#### 📋 Copy Prompt Variables")
            preview_vars = sorted(set([
                *[v["name"] for v in updated_schema],
                "product", "product_description", "product_price", "product_benefits", "product_benefits_list"
            ]))

            cols = st.columns(4)
            for i, var in enumerate(preview_vars):
                with cols[i % 4]:
                    components.html(
                        f"""
                        <button onclick="navigator.clipboard.writeText('{{{{ {var} }}}}')"
                            class="st-copy-button">📋 {{{{ {var} }}}}</button>
                        <style>
                        .st-copy-button {{
                            display: inline-flex;
                            align-items: center;
                            justify-content: center;
                            padding: 0.4rem 0.4rem;
                            border-radius: .5rem;
                            background-color: rgb(19, 23, 32);
                            border: 1px solid rgba(250, 250, 250, 0.2);
                            color: white;
                            width: 100%;
                            cursor: pointer;
                            margin-top: 6px;
                        }}
                        .st-copy-button:hover {{
                            border-color: rgb(255, 75, 75);
                            color: rgb(255, 75, 75);
                        }}
                        </style>
                        """,
                        height=50
                    )                

            if st.button("💾 Save Campaign Changes"):
                updated_sections_dict = {
                    "system": updated_sections[0],
                    "compliance": updated_sections[1],
                    "script": updated_sections[2],
                    "environment": updated_sections[3],
                    "instagram": updated_sections[4],
                    "youtube": updated_sections[5],
                }

                update_result = campaign_manager.update_prompt_and_variables(
                    campaign_key,
                    updated_sections=updated_sections_dict,
                    updated_variables=updated_schema
                )

                if update_result.success:
                    st.success("✅ Campaign changes saved.")
                else:
                    st.error(f"❌ Failed to save: {update_result.error}")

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

            schema_result = campaign_manager.get_variable_schema(campaign_key)
            if not schema_result.success:
                st.warning("⚠️ Could not load variables.")
                st.stop()
            schema = schema_result.data

            user_inputs = {}
            for var in schema:
                name = var["name"]
                input_key = f"input_{name}"

                if var["type"] == "dropdown" and var.get("source") == "products":
                    product_id = st.selectbox("Select Product", [p["id"] for p in products], key=input_key)
        
                    if product_id:
                        product_data = next((p for p in products if p["id"] == product_id), {})

                        show_details = st.checkbox("📦 Show Product Details", value=False, key="toggle_product_details")

                        if show_details:
                            st.markdown("#### 🧪 Auto-Filled Product Info")
                            st.text_input("Product Name", value=product_data.get("name", ""), disabled=True)
                            st.text_area("Product Description", value=product_data.get("description", ""), height=80, disabled=True)
                            st.text_input("Price", value=f"${product_data.get('price', 0):.2f}", disabled=True)
                            st.text_area(
                                "Benefits (Auto Bullet List)",
                                value="\n".join(f"- {b}" for b in product_data.get("benefits", [])),
                                height=120,
                                disabled=True
                            )
                else:
                    user_inputs[name] = st.text_input(f"{name}", key=f"input_{name}")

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
col1, col2 = st.columns(2)

with col1:
    if st.button("🚀 Generate", use_container_width=True):
        schema_result = campaign_manager.get_variable_schema(campaign_key)
        if not schema_result.success:
            status.error("❌ Failed to load campaign variables.")
            st.stop()

        schema = schema_result.data
        data = {}

        # Extract product_id from Streamlit session
        product_id = st.session_state.get("input_product_id")

        # Load product details if selected
        product_data = next((p for p in products if p["id"] == product_id), {}) if product_id else {}

        # Add system-level derived vars (autofilled even if not manually declared)
        if product_data:
            data.update({
                "product_id": product_id,
                "product": product_data.get("name", ""),
                "product_description": product_data.get("description", ""),
                "product_price": f"${product_data.get('price', 0):.2f}",
                "product_benefits": product_data.get("benefits", []),
                "product_benefits_list": "\n".join(f"- {b}" for b in product_data.get("benefits", [])),
            })

        # Fill remaining user-declared variables
        for var in schema:
            name = var["name"]
            if name in data:
                continue  # already handled by product logic
            value = st.session_state.get(f"input_{name}")
            if not value:
                st.error(f"⚠️ Missing value for required variable: {name}")
                st.stop()
            data[name] = value

        # Run generator
        status.markdown("🧠 Generating...")
        result = campaign_manager.execute_campaign(campaign_key, data, filename, save=not test)

    st.markdown("""
        <a href="https://www.opus.pro" target="_blank">
            <button style="width:100%; padding:0.5rem 1rem; font-size:16px; background-color:#f37a2b; color:white; border:none; border-radius:4px;">
                🚀 Go to Opus Clip
            </button>
        </a>
    """, unsafe_allow_html=True)

# === Display Result
if result:
    if result.success:
        st.success("✅ Script generated.")
        st.text_area("📄 Script", result.data["script"], height=300)
        col1, _ = st.columns(2)
        with col1:
            st.download_button("📥 Download", result.data["script"], file_name=f"{filename}.txt", mime="text/plain")
    else:
        status.error(result.error)