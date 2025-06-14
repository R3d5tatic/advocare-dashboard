import streamlit as st
import glob
import os 

from utils.log_writer import make_dual_logger 
from utils.path_manager import path_manager
from utils.env_state_manager import initialize_session_state, save_session_state_to_env
from scraper.utils.browser_driver import run_async
from scraper.scraper_pipeline import (
    scrape_reports_batch,
    scrape_all_customer_orders,
    scrape_all_customer_order_details,
    generate_profiles
)

# === Init ===
initialize_session_state()
st.title("⛏️ AdvoCare Scraping Pipeline")

# === File Utility ===
def get_latest_metric_file(folder, prefix):
    files = sorted(glob.glob(os.path.join(folder, f"{prefix}_*.csv")), key=os.path.getmtime, reverse=True)
    return files[0] if files else None

# === Settings Panel ===
with st.expander("⚙️ Scraper Settings", expanded=False):
    st.session_state["advocare_username"] = st.text_input(
        "AdvoCare Username", 
        st.session_state["advocare_username"],
        help="Enter the your Advocare account email."
    )
    st.session_state["advocare_password"] = st.text_input(
        "AdvoCare Password", 
        st.session_state["advocare_password"], 
        type="password",
        help="Enter the your Advocare account password."
    )

    st.session_state["proxy_user"] = st.text_input(
        "Proxy Username", 
        st.session_state["proxy_user"],
        help="Username for proxy authentication."
    )
    st.session_state["proxy_pass"] = st.text_input(
        "Proxy Password", 
        st.session_state["proxy_pass"], 
        type="password",
        help="Password for proxy authentication."
    )
    st.session_state["proxy_host"] = st.text_input(
        "Proxy Host", 
        st.session_state["proxy_host"],
        help="IP address or domain name the proxy server."
    )
    st.session_state["proxy_port"] = st.text_input(
        "Proxy Port", 
        st.session_state["proxy_port"],
        help="Port number used by the proxy server."
    )

    st.session_state["headless"] = st.toggle(
        "Run browser in headless mode", 
        value=st.session_state["headless"],
        help="Enable this to run the browser without a visible UI."
    )

    st.session_state["debug"] = st.toggle(
        "🧪 Debug Mode", 
        value=st.session_state.get("debug", False),
        help="Enable debug mode to test individual steps and limit scrape volume."
    )
    if st.session_state["debug"]:
        st.session_state["debug_limit"] = st.number_input(
            "Limit debug items (N)", 
            min_value=1, max_value=100, value=10,
            help="Number of items to process in debug mode per section."
        )

    if st.button("💾 Save Settings"):
        save_session_state_to_env()
        st.success("✅ Settings saved!")

# === Debug Pipeline Steps ===
if st.session_state["debug"]:
    with st.expander("🛠 Run Individual Steps", expanded=False):
        session = st.session_state

        # Load cached or latest files
        session.my_customers = session.get("my_customers") or get_latest_metric_file("data", "advocare_customers")
        session.new_customers = session.get("new_customers") or get_latest_metric_file("data", "advocare_new_customers")
        session.pcs_tracker = session.get("pcs_tracker") or get_latest_metric_file("data", "advocare_pcs_tracker")
        session.preferred_orders = session.get("preferred_orders") or get_latest_metric_file("data", "advocare_preferred_orders")
        session.retail_orders = session.get("retail_orders") or get_latest_metric_file("data", "advocare_retail_orders")
        session.order_details = session.get("order_details") or get_latest_metric_file("data", "order_details")

        session.headless = session.get("headless")
        session.debug = session.get("debug")
        session.debug_limit = session.get("debug_limit", 10)

        proxy_config = {
            "host": session.proxy_host,
            "port": session.proxy_port,
            "user": session.proxy_user,
            "pass": session.proxy_pass
        }

        def _build_profiles_and_prompt_download():
            logger = make_dual_logger(streamlit_enabled=True)
            st.caption(f"📁 Logs will be saved to: `{logger.file_path}`")
            generate_profiles(
                my_customers=session.my_customers,
                new_customers=session.new_customers,
                pcs_tracker=session.pcs_tracker,
                preferred_orders=session.preferred_orders,
                retail_orders=session.retail_orders,
                order_details=session.order_details,
                log_func=logger,
            )
            st.success("✅ Customer Profiles built. Download available in output folder.")

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            if st.button("📄 Scrape Reports", use_container_width=True):
                logger = make_dual_logger(streamlit_enabled=True)
                st.caption(f"📁 Logs will be saved to: `{logger.file_path}`")
                run_async(
                    scrape_reports_batch,
                    username=session.advocare_username,
                    password=session.advocare_password,
                    proxy_config=proxy_config,
                    headless=session.headless,
                    log_func=logger,
                )

        with col2:
            if st.button("📦 Scrape Preferred & Retail Orders", use_container_width=True):
                logger = make_dual_logger(streamlit_enabled=True)
                st.caption(f"📁 Logs will be saved to: `{logger.file_path}`")
                run_async(
                    scrape_all_customer_orders,
                    my_customers_file=session.my_customers,
                    new_customers_file=session.new_customers,
                    username=session.advocare_username,
                    password=session.advocare_password,
                    proxy_config=proxy_config,
                    headless=session.headless,
                    debug=session.debug,
                    debug_limit=session.debug_limit,
                    log_func=logger,
                )

        with col3:
            if st.button("📦 Scrape Order Details", use_container_width=True):
                logger = make_dual_logger(streamlit_enabled=True)
                st.caption(f"📁 Logs will be saved to: `{logger.file_path}`")
                run_async(
                    scrape_all_customer_order_details,
                    preferred_orders_file=session.preferred_orders,
                    retail_orders_file=session.retail_orders,
                    username=session.advocare_username,
                    password=session.advocare_password,
                    proxy_config=proxy_config,
                    headless=session.headless,
                    debug=session.debug,
                    debug_limit=session.debug_limit,
                    log_func=logger,
                )

        with col4:
            st.button(
                "🏗️ Build Customer Profiles",
                use_container_width=True,
                on_click=_build_profiles_and_prompt_download
            )

with st.expander("📜 View Scraper Logs", expanded=False):
    LOG_DIR = path_manager.get_path("scraper", "logs")
    log_files = sorted(
        LOG_DIR.glob("*.log"),
        key=os.path.getmtime,
        reverse=True
    )

    if not log_files:
        st.warning("No log files found in scraper/logs.")
    else:
        selected_log = st.selectbox("Choose a log file to view:", log_files)

        # Increased upper limit to 10,000 lines
        num_lines = st.slider(
            "How many lines to show?", 
            min_value=10, max_value=10000, value=100, step=50,
            help="Adjust how many lines of the log file you want to preview below."
        )

        with open(selected_log, "r", encoding="utf-8") as f:
            lines = f.readlines()[-num_lines:]

        st.code("".join(lines), language="bash")