import streamlit as st
import glob
import os

from utils.path_manager import path_manager, get_file_stem
from utils.env_state_manager import initialize_session_state, save_session_state_to_env
from scraper.scraper_pipline import (
    scrape_my_customers,
    scrape_new_customers,
    scrape_pcs_tracker,
    scrape_preferred_orders,
    scrape_retail_orders,
    scrape_order_details,
    generate_profile_and_tracker
)

# Init .env
initialize_session_state()

# Helper: logger
def make_step_logger():
    logs = []
    container = st.empty()
    def log_func(msg):
        logs.append(msg)
        container.markdown("```\n" + "\n".join(logs[-10:]) + "\n```")
    return log_func

def get_latest_metric_file(folder, prefix):
    pattern = os.path.join(folder, f"{prefix}_*.csv")
    files = sorted(glob.glob(pattern), key=os.path.getmtime, reverse=True)
    return files[0] if files else None

st.title("⛏️ AdvoCare Scraping Pipeline")

# === Settings ===
with st.expander("⚙️ Scraper Settings", expanded=False):
    # Username and Password
    st.session_state["advocare_username"] = st.text_input("AdvoCare Username", st.session_state["advocare_username"])
    st.session_state["advocare_password"] = st.text_input("AdvoCare Password", st.session_state["advocare_password"], type="password")

    # Proxy Details
    st.session_state["proxy_user"] = st.text_input("Proxy Username", st.session_state["proxy_user"])
    st.session_state["proxy_pass"] = st.text_input("Proxy Password", st.session_state["proxy_pass"], type="password")
    st.session_state["proxy_host"] = st.text_input("Proxy Host", st.session_state["proxy_host"])
    st.session_state["proxy_port"] = st.text_input("Proxy Port", st.session_state["proxy_port"])

    # Headless Toggle
    st.session_state["headless"] = st.toggle("Run browser in headless mode", value=st.session_state["headless"])

    # Save Button
    if st.button("💾 Save Settings"):
        save_session_state_to_env()
        st.success("✅ Settings saved!")

# === Individual Steps ===
with st.expander("🛠 Run Individual Steps", expanded=False):
    st.session_state.my_customers = st.session_state.get("my_customers") or get_latest_metric_file("data/customers", "advocare_customers")
    st.session_state.new_customers = st.session_state.get("new_customers") or get_latest_metric_file("data/new_customers", "advocare_new_customers")
    st.session_state.preferred_orders = st.session_state.get("preferred_orders") or get_latest_metric_file("data/orders", "advocare_preferred_orders")
    st.session_state.retail_orders = st.session_state.get("retail_orders") or get_latest_metric_file("data/orders", "advocare_retail_orders")
    st.session_state.order_details = st.session_state.get("order_details") or get_latest_metric_file("data/order_details", "order_details")
    st.session_state.pcs_tracker = st.session_state.get("pcs_tracker") or get_latest_metric_file("data/pcs_tracker", "advocare_pcs_discount_tracker")

    logger = make_step_logger()

    # Tracker Build Logic
    def _build_profiles_and_prompt_download(logger):
        generate_profile_and_tracker(
            my_customers=st.session_state.my_customers,
            new_customers=st.session_state.new_customers,
            preferred_orders=st.session_state.preferred_orders,
            retail_orders=st.session_state.retail_orders,
            order_details=st.session_state.order_details,
            discount_file=st.session_state.pcs_tracker,
            log_func=logger
        )

        st.success("✅ Customer Profiles built. Download available in output folder.")
    
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("👥 My Customers", use_container_width=True):
            st.session_state.my_customers = scrape_my_customers(
                username=st.session_state.advocare_username, 
                password=st.session_state.advocare_password, 
                log_func=logger, 
                proxy_config={
                    "host": st.session_state.proxy_host,
                    "port": st.session_state.proxy_port,
                    "user": st.session_state.proxy_user,
                    "pass": st.session_state.proxy_pass
                },
                headless=st.session_state.headless
            )

        if st.button("🧍 New Customers", use_container_width=True):
            st.session_state.new_customers = scrape_new_customers(
                username=st.session_state.advocare_username, 
                password=st.session_state.advocare_password, 
                log_func=logger, 
                proxy_config={
                    "host": st.session_state.proxy_host,
                    "port": st.session_state.proxy_port,
                    "user": st.session_state.proxy_user,
                    "pass": st.session_state.proxy_pass
                },
                headless=st.session_state.headless
            )

        if st.button("💸 Discount Tracker", use_container_width=True):
            st.session_state.pcs_tracker = scrape_pcs_tracker(
                username=st.session_state.advocare_username, 
                password=st.session_state.advocare_password, 
                log_func=logger, 
                proxy_config={
                    "host": st.session_state.proxy_host,
                    "port": st.session_state.proxy_port,
                    "user": st.session_state.proxy_user,
                    "pass": st.session_state.proxy_pass
                },
                headless=st.session_state.headless
            )

    with col2:
        st.button(
            "📦 Preferred Orders",
            use_container_width=True,
            on_click=lambda: st.session_state.update({
                "preferred_orders": scrape_preferred_orders(
                    st.session_state.my_customers,
                    st.session_state.new_customers,
                    username=st.session_state.advocare_username, 
                    password=st.session_state.advocare_password,
                    log_func=logger, 
                    proxy_config={
                        "host": st.session_state.proxy_host,
                        "port": st.session_state.proxy_port,
                        "user": st.session_state.proxy_user,
                        "pass": st.session_state.proxy_pass
                    },
                    headless=st.session_state.headless
                )
            })
        )

        st.button(
            "📦 Retail Orders",
            use_container_width=True,
            on_click=lambda: st.session_state.update({
                "retail_orders": scrape_retail_orders(
                    st.session_state.my_customers,
                    st.session_state.new_customers,
                    username=st.session_state.advocare_username, 
                    password=st.session_state.advocare_password, 
                    log_func=logger, 
                    proxy_config={
                        "host": st.session_state.proxy_host,
                        "port": st.session_state.proxy_port,
                        "user": st.session_state.proxy_user,
                        "pass": st.session_state.proxy_pass
                    },
                    headless=st.session_state.headless
                )
            })
        )

        st.button(
            "📄 Order Details",
            use_container_width=True,
            on_click=lambda: st.session_state.update({
                "order_details": scrape_order_details(
                    st.session_state.preferred_orders,
                    st.session_state.retail_orders,
                    username=st.session_state.advocare_username, 
                    password=st.session_state.advocare_password, 
                    log_func=logger, 
                    proxy_config={
                        "host": st.session_state.proxy_host,
                        "port": st.session_state.proxy_port,
                        "user": st.session_state.proxy_user,
                        "pass": st.session_state.proxy_pass
                    },
                    headless=st.session_state.headless
                )
            })
        )

    with col3:
        st.button(
            "🏗️ Build Customer Profiles",
            use_container_width=True,
            on_click=lambda: _build_profiles_and_prompt_download(logger)
        )

st.divider()

# === Full Pipeline ===
col1, col2, col3 = st.columns(3)

with col2:
    if st.button("🚀 Run Full Scraper", use_container_width=True, disabled=st.session_state.get("is_running", False)):
        st.session_state.is_running = True
        st.rerun()

if st.session_state.get("is_running"):
    progress = st.progress(0)
    try:
        # Step 1
        st.subheader("Step 1: My Customers")
        logger1 = make_step_logger()
        my_customers = scrape_my_customers(
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger1, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(15)

        # Step 2
        st.subheader("Step 2: New Customers")
        logger2 = make_step_logger()
        new_customers = scrape_new_customers(
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger2, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(30)

        # Step 3
        st.subheader("Step 3: Discount Tracker")
        logger3 = make_step_logger()
        pcs_tracker = scrape_pcs_tracker(
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger3, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(45)

        # Step 4
        st.subheader("Step 4: Preferred Orders")
        logger4 = make_step_logger()
        preferred_orders = scrape_preferred_orders(
            my_customers, new_customers, 
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger4, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(60)

        # Step 5
        st.subheader("Step 5: Retail Orders")
        logger5 = make_step_logger()
        retail_orders = scrape_retail_orders(
            my_customers, 
            new_customers, 
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger5, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(75)

        # Step 6
        st.subheader("Step 6: Order Details")
        logger6 = make_step_logger()
        scrape_order_details(
            preferred_orders, 
            retail_orders, 
            username=st.session_state.advocare_username, 
            password=st.session_state.advocare_password, 
            log_func=logger6, 
            proxy_config={
                "host": st.session_state.proxy_host,
                "port": st.session_state.proxy_port,
                "user": st.session_state.proxy_user,
                "pass": st.session_state.proxy_pass                                           
            },
            headless=st.session_state.headless
        )
        progress.progress(90)

        # Step 7
        st.subheader("Step 7: Build Customer Tracker")
        logger7 = make_step_logger()
        
        order_suffix = get_file_stem(retail_orders).split('_')[-1]
        order_details_path = path_manager.get_path("data", "order_details", f"order_details_{order_suffix}.csv")

        generate_profile_and_tracker(
            my_customers, 
            new_customers, 
            preferred_orders, 
            retail_orders,
            order_details_path,
            pcs_tracker,
        )
        progress.progress(100)
        st.success("✅ Scraping pipeline complete.")
    except Exception as e:
        st.error(f"❌ Pipeline failed: {e}")
    finally:
        st.session_state.is_running = False
