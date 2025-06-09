import nodriver as uc
import platform
import asyncio
import shutil
import platform

from utils.path_manager import path_manager
from scraper.utils.stealth_tools import get_random_user_agent, get_random_viewport

# FIX: Had to implement a monkey-patch to tab.sleep - tldr: streamlit async process on windows skibs when using nodriver  
def patch_all_tabs_sleep(browser):
    for tab in getattr(browser, "tabs", []):
        tab.sleep = asyncio.sleep

def clear_proxy_extension_dir():
    proxy_ext_dir = path_manager.get_path("scraper", "proxy_ext")
    if proxy_ext_dir.exists():
        shutil.rmtree(proxy_ext_dir)

async def launch_browser(proxy_config=None, headless=True, reuse_session=True):
    """
    Launch browser with optional proxy and stealth settings.
    Automatically clears and sets proxy extension if needed.
    Loads cookies if reuse_session is enabled.
    """
    print("🚀 Starting browser...")

    # === Step 1: Clean extension directory
    clear_proxy_extension_dir()

    # === Step 2: Build browser args
    browser_args = [
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--disable-gpu",
        "--disable-blink-features=AutomationControlled",
        f"--window-size={get_random_viewport()}",
        f"--user-agent={get_random_user_agent()}",
    ]

    if proxy_config:
        extension_path = create_proxy_auth_extension(
            proxy_host=proxy_config["host"],
            proxy_port=proxy_config["port"],
            username=proxy_config["user"],
            password=proxy_config["pass"],
        )
        browser_args.append(f"--load-extension={extension_path}")

    # === Step 3: Set up session storage (cookies) if reuse
    session_path = path_manager.get_path("scraper", ".session.dat")

    # === Step 4: Launch browser via Config
    config = uc.Config(
        headless=headless,
        browser_args=browser_args,
        sandbox=False,  # optional
        lang="en-US",
    )

    browser = await uc.Browser.create(config)
    patch_all_tabs_sleep(browser) # monkey-patching tab.sleep

    return browser

async def shutdown_browser(browser, log_func=print):
    """
    Cleanly stop the nodriver browser instance without saving cookies.
    Safe to call even if browser is None.
    """
    try:
        if browser:
            log_func("🧹 Attempting to close browser...")
            browser.stop()
            log_func("✅ Browser closed successfully.")
        else:
            log_func("⚠️ No browser instance to close.")
    except Exception as e:
        log_func(f"⚠️ Failed to close browser cleanly: {type(e).__name__}: {e}")

def run_async(func, *args, **kwargs):
    loop = asyncio.ProactorEventLoop() if platform.system() == "Windows" else asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    return loop.run_until_complete(func(*args, **kwargs))

def create_proxy_auth_extension(proxy_host, proxy_port, username, password):
    # === Get extension path via path_manager ===
    extension_dir = path_manager.get_path("scraper", "proxy_auth_ext")

    # === Clear the extension directory if it exists ===
    if extension_dir.exists():
        print(f"♻️ Clearing existing proxy extension at {extension_dir}")
        shutil.rmtree(extension_dir, ignore_errors=True)

    extension_dir.mkdir(parents=True, exist_ok=True)

    # === Write manifest.json ===
    manifest_json = {
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "Chrome Proxy",
        "permissions": ["proxy", "tabs", "unlimitedStorage", "storage", "<all_urls>", "webRequest", "webRequestBlocking"],
        "background": {
            "scripts": ["background.js"]
        }
    }

    background_js = f"""
    var config = {{
        mode: "fixed_servers",
        rules: {{
          singleProxy: {{
            scheme: "http",
            host: "{proxy_host}",
            port: parseInt({proxy_port})
          }},
          bypassList: ["localhost"]
        }}
    }};
    chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});

    chrome.webRequest.onAuthRequired.addListener(
      function(details, callback) {{
        callback({{
          authCredentials: {{
            username: "{username}",
            password: "{password}"
          }}
        }});
      }},
      {{urls: ["<all_urls>"]}},
      ['blocking']
    );
    """

    # Write files
    (extension_dir / "manifest.json").write_text(str(manifest_json).replace("'", '"'))
    (extension_dir / "background.js").write_text(background_js)

    print(f"🧩 Proxy auth extension created at: {extension_dir}")
    return str(extension_dir)
