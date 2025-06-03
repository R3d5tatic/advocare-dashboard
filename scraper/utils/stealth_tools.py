import os
import random
import time
import zipfile
import string
import zipfile
import string
import subprocess
import undetected_chromedriver as uc

from selenium.webdriver.chrome import service as fs

# 🧠 List of common user agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
]

def create_proxy_auth_extension(proxy_host, proxy_port, proxy_username, proxy_password,
                                 scheme='http', plugin_path='proxy_auth_plugin.zip'):
    manifest_json = """
    {
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "Chrome Proxy Auth Extension",
        "permissions": [
            "proxy",
            "tabs",
            "unlimitedStorage",
            "storage",
            "<all_urls>",
            "webRequest",
            "webRequestBlocking"
        ],
        "background": {
            "scripts": ["background.js"]
        },
        "minimum_chrome_version":"22.0.0"
    }
    """

    background_js = string.Template("""
    var config = {
        mode: "fixed_servers",
        rules: {
            singleProxy: {
                scheme: "${scheme}",
                host: "${host}",
                port: parseInt(${port})
            },
            bypassList: ["localhost"]
        }
    };
    chrome.proxy.settings.set({value: config, scope: "regular"}, function() {});
    chrome.webRequest.onAuthRequired.addListener(
        function(details, callbackFn) {
            callbackFn({
                authCredentials: {
                    username: "${username}",
                    password: "${password}"
                }
            });
        },
        {urls: ["<all_urls>"]},
        ['blocking']
    );
    """).substitute(
        host=proxy_host,
        port=proxy_port,
        username=proxy_username,
        password=proxy_password,
        scheme=scheme
    )

    with zipfile.ZipFile(plugin_path, 'w') as zp:
        zp.writestr("manifest.json", manifest_json)
        zp.writestr("background.js", background_js)

    return plugin_path

def get_chrome_major_version():
    try:
        output = subprocess.check_output(
            r'reg query "HKEY_CURRENT_USER\Software\Google\Chrome\BLBeacon" /v version',
            shell=True
        ).decode()
        return int(output.strip().split()[-1].split('.')[0])
    except:
        return 136  # fallback default

def setup_driver(proxy_config=None, headless=False, download_dir=None):
    version_main = get_chrome_major_version()
    options = uc.ChromeOptions()

    # Spoofing user-agent and window size
    options.add_argument(f"user-agent={get_random_user_agent()}")
    options.add_argument(f"--window-size={get_random_viewport()}")

    # ✅ Headless mode tweaks
    if headless:
        options.add_argument("--headless=chrome")  # More reliable than 'new'
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--window-position=0,0")
        options.add_argument("--disable-infobars")
        options.add_argument("--start-maximized")
        options.add_argument("--hide-scrollbars")

    # Download preferences
    if download_dir:
        prefs = {
            "download.default_directory": os.path.abspath(download_dir),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "plugins.always_open_pdf_externally": True
        }
        options.add_experimental_option("prefs", prefs)
    
    # Proxy extension if configured
    if proxy_config:
        plugin_path = create_proxy_auth_extension(
            proxy_host=proxy_config["host"],
            proxy_port=proxy_config["port"],
            proxy_username=proxy_config["user"],
            proxy_password=proxy_config["pass"]
        )
        options.add_extension(plugin_path)

    # 🔐 Optional: disable WebRTC leak (extra stealth)
    options.add_argument("--disable-features=WebRtcHideLocalIpsWithMdns")        

    return uc.Chrome(options=options, version_main=version_main)

# 🔁 Random human delay
def random_human_delay(min_sec=0.3, max_sec=1.2):
    time.sleep(random.uniform(min_sec, max_sec))

def get_random_user_agent():
    return random.choice(USER_AGENTS)

def get_random_viewport():
    widths = [1366, 1440, 1600, 1920]
    heights = [768, 900, 1080]
    return f"{random.choice(widths)},{random.choice(heights)}"