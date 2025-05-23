import os
import time
import random
import re
import undetected_chromedriver as uc

from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

## NAVIGATION UTILS ##
def close_popups(driver, timeout=5):
    """
    If a modal/backdrop appears, wait for it, send ESC until it’s gone,
    and also remove any full-page Attentive iframe.
    """
    overlay_selector = ".modal-backdrop, div[role='dialog'], .popup-overlay"

    # 1) wait for the overlay to appear (or bail if none)
    try:
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, overlay_selector))
        )
        print("🔍 Popup detected; attempting to close…")
    except TimeoutException:
        print("ℹ️ No standard popup appeared; continuing.")
    else:
        # 2) send ESC a few times
        for _ in range(3):
            try:
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            except Exception:
                pass
            time.sleep(0.3)

        # 3) wait for the overlay to disappear
        try:
            WebDriverWait(driver, timeout).until(
                EC.invisibility_of_element_located((By.CSS_SELECTOR, overlay_selector))
            )
            print("✅ Standard popup closed.")
        except TimeoutException:
            print("⚠️ Standard popup still present after ESC attempts.")

    # 4) remove the Attentive “Sign Up” iframe if it exists
    try:
        driver.execute_script("""
            const el = document.getElementById('attentive_creative');
            if (el) el.remove();
        """)
        print("✅ Removed Attentive iframe overlay if present.")
    except Exception:
        pass

def login_to_advocare(username, password):
    options = uc.ChromeOptions()
    # options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-dev-shm-usage")
    options.add_experimental_option("prefs", {
        "credentials_enable_service": False,
        "profile.password_manager_enabled": False
    })

    driver = uc.Chrome(options=options)
    driver.get("https://advocare.com/login")

    try:
        close_popups(driver)
        time.sleep(2)

        email = WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "dwfrm_login_email"))
        )
        for c in username:
            email.send_keys(c)
            time.sleep(random.uniform(0.05, 0.15))

        pwd = driver.find_element(By.ID, "dwfrm_login_password")
        for c in password:
            pwd.send_keys(c)
            time.sleep(random.uniform(0.05, 0.15))

        driver.find_element(By.CSS_SELECTOR, "button[type='submit']").click()
        time.sleep(2)
        close_popups(driver)

        if driver.session_id is None:
            raise RuntimeError("Browser session died after login")

        return driver

    except Exception as e:
        print("❌ Login failed:", e)
        driver.quit()
        return None
    
def wait_for_ajax(driver, timeout=15):
    """
    Wait for the data grid to populate with a hard timeout.
    """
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
        print("⚡ Attempting to debug the page state...")
        try:
            grid_debug = driver.execute_script("""
                var grid = $("#grid").data("kendoGrid");
                return grid ? grid.dataSource.data().length : "No Grid Found";
            """)
            print(f"⚡ Kendo Grid State: {grid_debug}")
        except Exception as e:
            print(f"❌ Failed to check grid state: {e}")

def get_latest_file(folder: str, prefix: str) -> str:
    """
    Finds the latest file in a folder matching the prefix and MM_YYYY format.
    """
    pattern = re.compile(rf"{re.escape(prefix)}_(\d{{2}})_(\d{{4}})\.csv")
    files = [
        f for f in os.listdir(folder)
        if re.match(pattern, f)
    ]

    if not files:
        print(f"❌ No files found in {folder} matching prefix '{prefix}'.")
        return None

    # Sort by year, then month
    files.sort(
        key=lambda x: (
            int(re.search(pattern, x).group(2)),  # year
            int(re.search(pattern, x).group(1))   # month
        ),
        reverse=True
    )

    latest_file = os.path.join(folder, files[0])
    print(f"✅ Using latest file: {latest_file}")
    return latest_file