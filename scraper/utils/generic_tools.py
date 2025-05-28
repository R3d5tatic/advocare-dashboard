import os
import time
import re
import undetected_chromedriver as uc

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from .stealth_tools import random_human_delay, get_random_user_agent, get_random_viewport, setup_driver

## NAVIGATION UTILS ##
def close_popups(driver, timeout=5):
    overlay_selector = ".modal-backdrop, div[role='dialog'], .popup-overlay"
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, overlay_selector))
        )
        print("🔍 Popup detected; attempting to close…")
    except TimeoutException:
        print("ℹ️ No standard popup appeared; continuing.")
    else:
        for _ in range(3):
            try:
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            except Exception:
                pass
            time.sleep(0.3)
        try:
            WebDriverWait(driver, timeout).until(
                EC.invisibility_of_element_located((By.CSS_SELECTOR, overlay_selector))
            )
            print("✅ Standard popup closed.")
        except TimeoutException:
            print("⚠️ Standard popup still present after ESC attempts.")

    try:
        driver.execute_script("""
            const el = document.getElementById('attentive_creative');
            if (el) el.remove();
        """)
        print("✅ Removed Attentive iframe overlay if present.")
    except Exception:
        pass

def login_to_advocare(username, password, proxy_config=None, headless=True):
    try:
        driver = setup_driver(
            proxy_config=proxy_config,
            headless=headless
        )
        driver.get("https://advocare.com/login")
        close_popups(driver)
        random_human_delay(1, 2)

        email = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "dwfrm_login_email"))
        )
        for c in username:
            email.send_keys(c)
            random_human_delay(0.05, 0.15)

        pwd = driver.find_element(By.ID, "dwfrm_login_password")
        for c in password:
            pwd.send_keys(c)
            random_human_delay(0.05, 0.15)

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        random_human_delay(2, 3)
        close_popups(driver)

        if not driver.session_id:
            raise RuntimeError("Browser session died after login")

        return driver

    except Exception as e:
        print("❌ Login failed:", e)
        try:
            driver.quit()
        except:
            pass
        return None

def wait_for_ajax(driver, timeout=15):
    try:
        print("🔍 Monitoring active AJAX requests and grid data...")
        WebDriverWait(driver, timeout).until(
            lambda d: d.execute_script("""
                var grid = $("#grid").data("kendoGrid");
                return grid && grid.dataSource && grid.dataSource.data().length > 0;
            """)
        )
        print("✅ Data grid populated with data.")
    except TimeoutException:
        print("⚠️ Timed out waiting for the data grid to populate.")
        try:
            grid_debug = driver.execute_script("""
                var grid = $("#grid").data("kendoGrid");
                return grid ? grid.dataSource.data().length : "No Grid Found";
            """)
            print(f"⚡ Kendo Grid State: {grid_debug}")
        except Exception as e:
            print(f"❌ Failed to check grid state: {e}")

def get_latest_file(folder: str, prefix: str) -> str:
    pattern = re.compile(rf"{re.escape(prefix)}_(\d{{2}})_(\d{{4}})\.csv")
    files = [
        f for f in os.listdir(folder)
        if re.match(pattern, f)
    ]

    if not files:
        print(f"❌ No files found in {folder} matching prefix '{prefix}'.")
        return None

    files.sort(
        key=lambda x: (
            int(re.search(pattern, x).group(2)),
            int(re.search(pattern, x).group(1))
        ),
        reverse=True
    )

    latest_file = os.path.join(folder, files[0])
    print(f"✅ Using latest file: {latest_file}")
    return latest_file