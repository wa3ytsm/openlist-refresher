from playwright.sync_api import sync_playwright
import time
import sys
import os

# 将上级目录添加到sys.path，以便导入logger模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from logger import log_info, log_error

# logger = logging.getLogger(__name__) # Removed

class Cloud189Client:
    def __init__(self, headless=True):
        self.headless = headless

    def login_and_get_cookie(self, username, password):
        with sync_playwright() as p:
            # Add args for Docker environment compatibility
            browser = p.chromium.launch(
                headless=self.headless,
                args=['--no-sandbox', '--disable-setuid-sandbox']
            )
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page = context.new_page()
            
            try:
                log_info("Navigating to 189 login page...")
                page.goto("https://cloud.189.cn/web/login.html")
                page.wait_for_load_state("networkidle")

                # Wait for iframe
                log_info("Waiting for login iframe...")
                iframe_selector = "#udb_login"
                page.wait_for_selector(iframe_selector)
                frame = page.query_selector(iframe_selector).content_frame()
                
                if not frame:
                    log_error("Could not access login iframe")
                    return None

                # 1. Switch to Account Login
                log_info("Switching to Account Login...")
                frame.click("#tab-pw")
                time.sleep(1)

                # 2. Fill credentials
                log_info("Filling credentials...")
                frame.fill("#userName", username)
                frame.fill("#password", password)

                # 3. Check agreement box
                log_info("Checking agreement box...")
                # The checkbox might be a span that acts as a toggle
                agreement_box = frame.query_selector("#j-agreement-box")
                if agreement_box and "checkbox-icon1-checked" not in agreement_box.get_attribute("class"):
                    agreement_box.click()

                # 4. Click Login
                log_info("Clicking login button...")
                frame.click("#j-login")

                # Wait for navigation to main page
                log_info("Waiting for redirect...")
                # Usually redirects to cloud.189.cn/web/main.html or redirects via home.html
                try:
                    page.wait_for_url("**/main.html", timeout=30000)
                    log_info("Login successful (main.html reached).")
                except:
                    # Sometimes it stays on home or redirects elsewhere if there's a popup
                    log_info(f"Current URL after login attempt: {page.url}")
                    if "main.html" not in page.url and "home.html" not in page.url:
                         # Check if still in login
                         if "login.html" in page.url:
                             log_error("Still on login page. Check for error messages.")
                             error_msg = frame.query_selector("#j-accout-tip .txt")
                             if error_msg and error_msg.is_visible():
                                 log_error(f"Login error message: {error_msg.inner_text()}")
                             return None

                # Get cookies
                cookies = context.cookies()
                # We need all cookies for cloud.189.cn
                cookie_string = "; ".join([f"{c['name']}={c['value']}" for c in cookies])
                return cookie_string

            except Exception as e:
                log_error(f"Error during 189 login: {e}")
                try:
                    page.screenshot(path="login_error_debug.png")
                except:
                    pass
                return None
            finally:
                browser.close()