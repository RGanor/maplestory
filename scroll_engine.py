import datetime
import io
import json
import math
import os
import random  # Added for jitter
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, List, Any, Optional
import cloudscraper

from browser_login import DEBUG_PORT as LOGIN_BROWSER_PORT, START_URL as LOGIN_BROWSER_START_URL
from notifier import alert_anti_bot

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 11_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
]

# Common headers to make requests look more human
COMMON_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9,en-GB;q=0.8,en;q=0.7",
    "Sec-Ch-Ua": '"Google Chrome";v="120", "Not A;Brand";v="8", "Chromium";v="120"',
    "Sec-Ch-Ua-Mobile": "?false",
    "Sec-Ch-Ua-Platform": '"Windows"',
    "Upgrade-Insecure-Requests": "1",
}

MESO_WATCH_BASE = "https://meso.watch"
MAPLESTORY_API_BASE = "https://maplestory.watch"

LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))
ITEM_INFO_PATH = os.path.join(LOCAL_DIR, "item_info.json")
CONFIG_PATH = os.path.join(LOCAL_DIR, "config.json")

# Minimum seconds between repeated anti-bot challenge prompts/notifications for the same target.
ANTIBOT_PROMPT_COOLDOWN_SEC = 15.0


def load_config() -> Dict[str, Any]:
    """Loads configuration with sane defaults."""
    default_config = {
        "data_source": "both",          # "meso.watch", "maplestory.watch", or "both"
        "fee_rate": 0.03,               # 3% selling fee
        "min_net_profit": 1000,         # Minimum net profit in mesos after fee
        "min_net_margin_pct": 2.5,      # Minimum net margin % after fee
        "min_sales24h": 15,             # Minimum 24h sales for high frequency turnover
        "max_listing_age_minutes": 60,  # Freshness window for fresh snipes (60 mins)
        "include_retroactive": True,    # Include listings up to 24h old that became profitable
        "max_retroactive_age_hours": 24, # Max age for retroactive listings (store permit lifetime)
        "fresh_threshold_minutes": 60,  # Listings <= 60m are Fresh, > 60m are Retroactive
        "max_buy_price": 0,             # Max buy price (0 = no budget limit)
        "refresh_interval_sec": 30,     # Polling frequency in monitor mode
        "enable_sound": True,
        "enable_macos_notifications": True,
        "discord_webhook_url": "",
        "use_playwright": True,         # Automatically bypass Cloudflare or prompt user to solve challenge
        "use_logged_in_browser": True,  # Read maplestory.watch through the logged-in Chrome window (browser_login.py)
        "logged_in_min_interval_sec": 2, # Minimum gap between logged-in requests
        "logged_in_cache_sec": 120,     # Item you opened yourself: reuse its lookup for this long
        "logged_in_catalog_cache_sec": 60, # Reuse the logged-in catalog for this long
        "logged_in_scan_refresh_sec": 600, # Scan: re-read an item whose lowest price/listing count is unchanged only this often
        "logged_in_max_lookups_per_scan": 20, # Scan: max item lookups per pass (0 = no cap); the rest follow on later passes
        "proxies": []                   # List of dicts: [{"host": "...", "port": ..., "username": "...", "password": "..."}, ...]
    }
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
                default_config.update(saved)
        except Exception:
            pass
    return default_config


def save_config(config: Dict[str, Any]):
    """Persists configuration to config.json."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)


def describe_pos(pos: Optional[Dict[str, Any]]) -> str:
    """
    Turns a shop's position in its Free Market room (x/y as 0-1 fractions, x from the left,
    y from the top) into words such as "right, bottom (99,72)". Empty when unknown.
    """
    try:
        x, y = float(pos["x"]), float(pos["y"])
    except (TypeError, KeyError, ValueError):
        return ""
    horiz = "left" if x < 0.33 else ("center" if x < 0.67 else "right")
    vert = "top" if y < 0.33 else ("middle" if y < 0.67 else "bottom")
    return f"{horiz}, {vert} ({x * 100:.0f},{y * 100:.0f})"


def parse_iso_ts(ts_str: Optional[str]) -> float:
    """Parses an ISO 8601 timestamp string into a UTC unix timestamp."""
    if not ts_str:
        return 0.0
    try:
        dt = datetime.datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        return dt.timestamp()
    except Exception:
        return 0.0


class ScrollEngine:
    def __init__(self, config: Optional[Dict[str, Any]] = None, data_source: Optional[str] = None):
        self.config = config or load_config()
        self.data_source = (data_source or self.config.get("data_source", "meso.watch")).lower()

        # Create multiple scrapers with different identities to prevent fingerprinting bans
        self._scrapers = [cloudscraper.create_scraper(browser={'api': ua}) for ua in USER_AGENTS]
        self._scraper_index = 0
        self._scraper_lock = threading.Lock()
        self._playwright_lock = threading.Lock()
        self._antobot_last_prompt: Dict[Any, float] = {}
        self._antobot_last_challenge_url: Optional[str] = None
        self._antobot_last_challenge_status: int = 0

        # Logged-in maplestory.watch session (requests go through the Chrome window, throttled)
        self._login_lock = threading.Lock()
        self._login_last_fetch: float = 0.0
        self._login_cache: Dict[str, Any] = {}
        self._login_scan_sig: Dict[str, Any] = {}
        self._login_blocked_until: float = 0.0
        self._login_last_warning: float = 0.0

        # meso.watch in-memory catalog cache
        self._meso_catalog_cache: Optional[Dict[str, Any]] = None
        self._meso_cache_time: float = 0.0
        self._meso_by_id: Dict[str, Dict[str, Any]] = {}
        self._meso_by_name: Dict[str, Dict[str, Any]] = {}
        self.market_name: str = "Classic World"
        self._cache_lock = threading.Lock()

        self.item_info = self._load_item_info()

    def _get_next_scraper(self) -> Any:
        """Rotates through the available scrapers."""
        with self._scraper_lock:
            scraper = self._scrapers[self._scraper_index]
            self._scraper_index = (self._scraper_index + 1) % len(self._scrapers)
            return scraper

    def _load_item_info(self) -> Dict[str, Any]:
        """Loads or downloads item_info.json mapping names to tabs/icons."""
        if os.path.exists(ITEM_INFO_PATH):
            try:
                with open(ITEM_INFO_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data.get("items", {})
            except Exception:
                pass

        # Try to download if missing
        try:
            data = self._curl_json(f"{MAPLESTORY_API_BASE}/item_info.json", timeout=10)
            if data:
                with open(ITEM_INFO_PATH, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                return data.get("items", {})
        except Exception as e:
            print(f"[Warning] Could not load item_info.json: {e}")
        return {}

    def is_scroll(self, item_name: str) -> bool:
        """Determines if an item is a scroll based on database metadata or name."""
        info = self.item_info.get(item_name)
        if info and len(info) > 1 and info[1] == "Scrolls":
            return True
        if "Scroll" in item_name or "SP Reset" in item_name or "AP Reset" in item_name:
            return True
        return False

    def _sync_cookies_from_playwright(self, context: Any, user_agent: Optional[str] = None) -> None:
        """Extracts cookies and headers from a verified Playwright browser session into rotating scrapers."""
        try:
            cookies = context.cookies()
            for c in cookies:
                c_name = c.get("name")
                c_val = c.get("value")
                c_domain = c.get("domain", "")
                c_path = c.get("path", "/")
                if not c_name:
                    continue
                for scraper in self._scrapers:
                    scraper.cookies.set(c_name, c_val, domain=c_domain, path=c_path)
            if user_agent:
                for scraper in self._scrapers:
                    scraper.headers["User-Agent"] = user_agent
        except Exception as e:
            print(f"[AntiBot] Failed syncing Playwright session cookies: {e}")

    def _fetch_with_playwright(
        self,
        url: str,
        referer: Optional[str] = None,
        timeout: int = 15,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetches JSON via Chromium (Playwright) to handle Cloudflare challenges.
        If Cloudflare requires interactive human verification (Turnstile checkbox, CAPTCHA, etc.),
        this prompts the user, alerts via system sound & desktop notification, opens a visible browser
        window, and waits for the human to complete the verification before continuing.
        """
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            print("[AntiBot] Playwright is not installed; cannot perform automatic browser verification.")
            return None

        ref = referer or ("https://meso.watch/" if "meso.watch" in url else "https://maplestory.watch/market")
        ua = random.choice(USER_AGENTS)
        proxies = self.config.get("proxies") or []

        def _make_launch_kwargs(headless: bool) -> Dict[str, Any]:
            kwargs: Dict[str, Any] = {
                "headless": headless,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-infobars",
                ],
            }
            if proxies:
                proxy_cfg = random.choice(proxies)
                if isinstance(proxy_cfg, dict) and proxy_cfg.get("host") and proxy_cfg.get("port"):
                    pw_proxy: Dict[str, str] = {
                        "server": f"http://{proxy_cfg['host']}:{proxy_cfg['port']}"
                    }
                    if proxy_cfg.get("username"):
                        pw_proxy["username"] = str(proxy_cfg["username"])
                    if proxy_cfg.get("password"):
                        pw_proxy["password"] = str(proxy_cfg["password"])
                    kwargs["proxy"] = pw_proxy
            return kwargs

        with self._playwright_lock:
            # Step 1: Attempt quick headless fetch for silent JS challenges
            browser = None
            has_human_challenge = False
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(**_make_launch_kwargs(headless=True))
                    context = browser.new_context(
                        user_agent=ua,
                        extra_http_headers={
                            "Referer": ref,
                            "Accept": "application/json, text/plain, */*",
                            "Accept-Language": COMMON_HEADERS["Accept-Language"],
                        },
                    )
                    page = context.new_page()
                    response = page.goto(url, wait_until="domcontentloaded", timeout=timeout * 1000)

                    # Quick path: immediate JSON response
                    if response is not None and response.status == 200:
                        try:
                            data = response.json()
                            self._sync_cookies_from_playwright(context, ua)
                            return data
                        except Exception:
                            pass

                    # Check body text
                    body_text = page.evaluate("() => document.body ? document.body.innerText.trim() : ''")
                    if body_text.startswith("{") or body_text.startswith("["):
                        try:
                            data = json.loads(body_text)
                            self._sync_cookies_from_playwright(context, ua)
                            return data
                        except Exception:
                            pass

                    # Check if challenge is present
                    page_lower = page.content().lower()
                    markers = [
                        "just a moment", "verify you are human", "turnstile",
                        "challenges.cloudflare.com", "cf-chl", "attention required",
                    ]
                    if (response and response.status in (403, 429)) or any(m in page_lower for m in markers):
                        has_human_challenge = True
            except Exception:
                has_human_challenge = True
            finally:
                if browser is not None:
                    try:
                        browser.close()
                    except Exception:
                        pass

            # Step 2: If headless fetch did not return data (e.g. Cloudflare Turnstile block,
            # JS challenge, or anti-bot interstitial), prompt the user and open a visible
            # headed browser window for them to solve the verification check.

            print("\n" + "=" * 76)
            print("☁️  CLOUDFLARE HUMAN VERIFICATION REQUIRED")
            print(f"Target: {url}")
            print("🧑‍💻 A browser window has opened for you.")
            print("👉 Please solve the 'Verify you are human' / Turnstile challenge in the window.")
            print("⏳ The program is waiting and will resume automatically once you solve it...")
            print("=" * 76 + "\n", flush=True)

            try:
                alert_anti_bot(url=url, config=self.config)
            except Exception:
                pass

            browser = None
            try:
                with sync_playwright() as p:
                    # Launch visible headed browser for human interaction
                    browser = p.chromium.launch(**_make_launch_kwargs(headless=False))
                    context = browser.new_context(
                        user_agent=ua,
                        extra_http_headers={
                            "Referer": ref,
                            "Accept": "application/json, text/plain, */*",
                            "Accept-Language": COMMON_HEADERS["Accept-Language"],
                        },
                    )
                    page = context.new_page()
                    page.goto(url, wait_until="domcontentloaded", timeout=45000)

                    # Wait up to 120 seconds for the human user to solve the challenge
                    deadline = time.time() + 120
                    while time.time() < deadline:
                        page.wait_for_timeout(1500)
                        try:
                            body_text = page.evaluate("() => document.body ? document.body.innerText.trim() : ''")
                            if body_text.startswith("{") or body_text.startswith("["):
                                data = json.loads(body_text)
                                self._sync_cookies_from_playwright(context, ua)
                                print("[AntiBot] ✅ Cloudflare verification completed successfully! Scrape resuming...\n", flush=True)
                                return data

                            # Check if clearance cookie was issued and challenge page cleared
                            cookies = context.cookies()
                            has_clearance = any(c.get("name") == "cf_clearance" for c in cookies)
                            content_lower = page.content().lower()
                            still_challenging = any(m in content_lower for m in ["just a moment", "verify you are human", "cf-chl", "challenges.cloudflare.com"])

                            if has_clearance and not still_challenging:
                                self._sync_cookies_from_playwright(context, ua)
                                if body_text.startswith("{") or body_text.startswith("["):
                                    data = json.loads(body_text)
                                    print("[AntiBot] ✅ Cloudflare verification completed successfully! Scrape resuming...\n", flush=True)
                                    return data
                                # Try re-fetching the target endpoint with the cleared session
                                resp2 = page.goto(url, wait_until="networkidle", timeout=10000)
                                if resp2 and resp2.status == 200:
                                    try:
                                        data = resp2.json()
                                        print("[AntiBot] ✅ Cloudflare verification completed successfully! Scrape resuming...\n", flush=True)
                                        return data
                                    except Exception:
                                        pass
                        except Exception:
                            pass

                    print("[AntiBot] ⚠️ Timed out waiting for human verification.", flush=True)
                    return None
            except Exception as e:
                print(f"[AntiBot] Playwright interactive verification failed: {e}", flush=True)
                return None
            finally:
                if browser is not None:
                    try:
                        browser.close()
                    except Exception:
                        pass

    def _warn_login(self, msg: str) -> None:
        """Prints a login-related warning at most once every 10 minutes."""
        now = time.time()
        if now - self._login_last_warning >= 600:
            self._login_last_warning = now
            print(f"[Login] {msg}", flush=True)

    def _logged_in_fetch_many(self, paths: List[str], max_age: float) -> Dict[str, Dict[str, Any]]:
        """
        Fetches maplestory.watch API paths from inside the logged-in Chrome window opened by
        browser_login.py, which is the only place the Discord session and Cloudflare clearance
        both hold. Real lowest prices and shop listings are only served to that session.

        The site bans accounts it sees being read by scripts, so requests are serialized, spaced
        by logged_in_min_interval_sec, served from cache when younger than max_age, and paused
        for 5 minutes after any non-200 answer. Returns {path: data} for the paths it could serve.
        """
        out: Dict[str, Dict[str, Any]] = {}
        if not paths or not self.config.get("use_logged_in_browser", True):
            return out

        with self._login_lock:
            now = time.time()
            todo = []
            for path in paths:
                cached = self._login_cache.get(path)
                if cached and (now - cached[0]) <= max_age:
                    out[path] = cached[1]
                else:
                    todo.append(path)
            if not todo or now < self._login_blocked_until:
                return out

            # Cheap check that the login window is running before starting Playwright
            try:
                socket.create_connection(("127.0.0.1", LOGIN_BROWSER_PORT), timeout=0.5).close()
            except OSError:
                self._warn_login(
                    "No logged-in Chrome window found; maplestory.watch prices and shop locations "
                    "need it. Run: python3 browser_login.py"
                )
                return out

            min_gap = self.config.get("logged_in_min_interval_sec", 2)
            if len(todo) > 3:
                print(f"[Login] Reading {len(todo)} maplestory.watch items through your logged-in "
                      f"session (~{int(len(todo) * min_gap)}s)...", flush=True)
            try:
                from playwright.sync_api import sync_playwright

                with sync_playwright() as p:
                    browser = p.chromium.connect_over_cdp(
                        f"http://127.0.0.1:{LOGIN_BROWSER_PORT}", timeout=5000
                    )
                    context = browser.contexts[0]
                    page = next((pg for pg in context.pages if "maplestory.watch" in pg.url), None)
                    if page is None:
                        page = context.new_page()
                        page.goto(LOGIN_BROWSER_START_URL, wait_until="domcontentloaded", timeout=30000)

                    for path in todo:
                        wait = min_gap - (time.time() - self._login_last_fetch)
                        if wait > 0:
                            page.wait_for_timeout(wait * 1000)
                        result = page.evaluate(
                            """async (path) => {
                                const r = await fetch(path, {credentials: 'include'});
                                return {status: r.status, body: await r.text()};
                            }""",
                            path,
                        )
                        self._login_last_fetch = time.time()
                        if result.get("status") != 200:
                            self._login_blocked_until = time.time() + 300
                            print(f"[Login] maplestory.watch answered HTTP {result.get('status')}; "
                                  "pausing logged-in requests for 5 minutes.", flush=True)
                            break
                        try:
                            data = json.loads(result.get("body") or "")
                        except ValueError:
                            continue
                        if isinstance(data, dict):
                            self._login_cache[path] = (time.time(), data)
                            out[path] = data
            except Exception as e:
                print(f"[Login] Logged-in request failed: {e}", flush=True)
            return out

    def _fetch_via_logged_in_browser(self, path: str, max_age: Optional[float] = None) -> Optional[Dict[str, Any]]:
        """Single-path form of _logged_in_fetch_many; None when the logged-in window is unavailable."""
        if max_age is None:
            max_age = self.config.get("logged_in_cache_sec", 120)
        return self._logged_in_fetch_many([path], max_age).get(path)

    def _curl_json(self, url: str, referer: Optional[str] = None, timeout: int = 8) -> Optional[Dict[str, Any]]:
        """
        Fetches JSON using rotating cloudscraper instances, native macOS HTTP/2 curl,
        or automatic Playwright interactive verification fallback when Cloudflare challenges occur.
        """
        ref = referer or ("https://meso.watch/" if "meso.watch" in url else "https://maplestory.watch/market")
        headers = COMMON_HEADERS.copy()
        headers["Referer"] = ref

        # Method 1: Try native curl via subprocess (HTTP/2 on macOS passes through WAF on maplestory.watch seamlessly)
        try:
            curl_cmd = [
                "curl", "-s", "--compressed",
                "-H", f"User-Agent: {headers.get('User-Agent', USER_AGENTS[0])}",
                "-H", f"Referer: {ref}",
                "-H", "Accept: application/json, text/plain, */*",
                "-H", f"Accept-Language: {COMMON_HEADERS['Accept-Language']}",
                "--max-time", str(min(timeout, 10)),
                url
            ]
            curl_out = subprocess.check_output(curl_cmd, stderr=subprocess.DEVNULL)
            if curl_out:
                try:
                    cdata = json.loads(curl_out)
                    if isinstance(cdata, dict) and ("items" in cdata or "name" in cdata or "shops" in cdata or "market" in cdata):
                        return cdata
                except Exception:
                    pass
        except Exception:
            pass

        # Method 2: Try rotating cloudscraper instance
        result: Optional[Dict[str, Any]] = None
        challenge_detected = False
        status_code = 0
        try:
            time.sleep(random.uniform(0.1, 0.4))
            resp = self._get_next_scraper().get(url, headers=headers, timeout=timeout)
            status_code = resp.status_code
            challenge_detected = self._detect_antibot_challenge(resp, url)
            if not challenge_detected:
                try:
                    result = resp.json()
                except Exception:
                    pass
        except Exception as e:
            status_code = 0
            challenge_detected = True

        if result is not None:
            return result

        # Method 3: Cloudflare Challenge - Playwright with interactive human verification
        if challenge_detected or status_code in (403, 429):
            if self.config.get("use_playwright", True):
                pw_result = self._fetch_with_playwright(url, referer=ref, timeout=max(timeout, 15))
                if pw_result is not None:
                    return pw_result

            # Method 4: Prompt human user via desktop notification + terminal prompt
            self._prompt_human_for_challenge(url=url, status_code=status_code)
            try:
                time.sleep(1.0)
                retry_resp = self._get_next_scraper().get(url, headers=headers, timeout=timeout)
                if not self._detect_antibot_challenge(retry_resp, url):
                    return retry_resp.json()
            except Exception:
                pass

        return result

    def _detect_antibot_challenge(self, resp: Any, url: str) -> bool:
        """
        Heuristic anti-bot challenge / block detection for a scraped HTTP response.
        Flags 403/429 statuses, 'cf-mitigated: challenge' headers, and known JS
        interstitial markers in the response body. If response body is valid JSON with
        expected domain payload, it is NOT flagged as a challenge.
        """
        try:
            body = resp.text or ""
        except Exception:
            body = ""

        # If body is valid JSON containing expected catalog or item fields, it's not a block
        if body.startswith("{") or body.startswith("["):
            try:
                parsed = json.loads(body)
                if isinstance(parsed, dict) and ("items" in parsed or "name" in parsed or "shops" in parsed or "market" in parsed):
                    return False
            except Exception:
                pass

        try:
            status = getattr(resp, "status_code", 0)
        except Exception:
            return True
        if status in (403, 429):
            return True
        try:
            headers = getattr(resp, "headers", None) or {}
            mitigated = str(headers.get("cf-mitigated", "")).lower() if hasattr(headers, "get") else ""
            if mitigated and "challenge" in mitigated:
                return True
        except Exception:
            pass

        low = body.lower()
        markers = [
            "just a moment",
            "attention required",
            "checking your browser",
            "turnstile",
            "cf-chl",
            "challenges.cloudflare.com",
            "verify you are human",
        ]
        return any(m in low for m in markers)

    def _prompt_human_for_challenge(self, url: Optional[str] = None, status_code: int = 0) -> None:
        """
        Promotes a suspected Cloudflare anti-bot challenge to the user (terminal prompt +
        macOS notification + sound + default browser launch) so they can solve it in their browser and the scrape can
        continue. Dedupes repeated prompts for the same target within ANTIBOT_PROMPT_COOLDOWN_SEC.
        """
        key = (str(url), str(status_code))
        now = time.time()
        last_ts = self._antobot_last_prompt.get(key)
        if last_ts is not None and (now - last_ts) < ANTIBOT_PROMPT_COOLDOWN_SEC:
            return
        self._antobot_last_prompt[key] = now
        self._antobot_last_challenge_url = url
        self._antobot_last_challenge_status = status_code

        status_str = f" (HTTP {status_code})" if status_code else ""
        print("\n" + "=" * 76)
        print(f"⛔ CLOUDFLARE ANTI-BOT CHALLENGE DETECTED{status_str}")
        print(f"Target URL: {url}")
        print("🧑‍💻 Cloudflare requires human verification to access market data.")
        print("👉 Please open the link in your browser and complete the verification check.")
        print("=" * 76 + "\n", flush=True)

        try:
            alert_anti_bot(url=str(url or ""), config=self.config)
        except Exception:
            pass

        try:
            if url:
                webbrowser.open(url)
        except Exception:
            pass

        # If running in an interactive terminal, pause and allow the user to press Enter
        if sys.stdin and hasattr(sys.stdin, "isatty") and sys.stdin.isatty():
            try:
                input("👉 Once you have solved the verification in your browser, press [Enter] to resume...")
                print("[AntiBot] Resuming scrape...\n", flush=True)
            except (EOFError, io.UnsupportedOperation):
                pass

    # =========================================================================
    # MESO.WATCH INTEGRATION
    # =========================================================================

    def fetch_mesowatch_catalog(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Fetches the global market catalog from meso.watch (data/list.json).
        Caches results for 20 seconds to avoid unnecessary network fetches.
        """
        now = time.time()
        with self._cache_lock:
            if not force_refresh and self._meso_catalog_cache and (now - self._meso_cache_time < 20):
                return self._meso_catalog_cache

            url = f"{MESO_WATCH_BASE}/data/list.json"
            data = self._curl_json(url, referer="https://meso.watch/", timeout=10)
            if not data or "items" not in data:
                if self._meso_catalog_cache:
                    return self._meso_catalog_cache
                raise RuntimeError("Failed to fetch market catalog from meso.watch")

            self._meso_catalog_cache = data
            self._meso_cache_time = now
            self.market_name = data.get("market", "Classic World")

            # Index items
            self._meso_by_id = {}
            self._meso_by_name = {}
            for it in data.get("items", []):
                if "id" in it:
                    self._meso_by_id[it["id"]] = it
                if "name" in it:
                    self._meso_by_name[it["name"].lower()] = it

            return data

    def fetch_mesowatch_item(self, name_or_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetches active listings, recent sales, and price history for an item from meso.watch.
        Normalizes the payload into a unified structure for both the engine and web dashboard.
        """
        if not self._meso_by_name:
            try:
                self.fetch_mesowatch_catalog()
            except Exception:
                pass

        item_meta = self._meso_by_id.get(name_or_id) or self._meso_by_name.get(name_or_id.lower())
        if not item_meta:
            # Try reloading catalog once
            try:
                self.fetch_mesowatch_catalog(force_refresh=True)
                item_meta = self._meso_by_id.get(name_or_id) or self._meso_by_name.get(name_or_id.lower())
            except Exception:
                pass

        if not item_meta:
            return None

        raw_id = item_meta["id"]
        sanitized_id = raw_id.replace(":", "_") + ".json"
        market_enc = urllib.parse.quote(self.market_name)
        url = f"{MESO_WATCH_BASE}/data/markets/{market_enc}/item/{sanitized_id}"

        raw_detail = self._curl_json(url, referer="https://meso.watch/", timeout=8)
        if not raw_detail:
            return None

        # Normalize listings
        norm_listings = []
        for l in raw_detail.get("listings", []):
            channel_val = l.get("channel")
            channel_str = str(channel_val) if channel_val is not None else "?"

            loc = l.get("location")
            if not loc:
                ch_room = l.get("channelRoom")
                loc = f"Free Market <{ch_room}>" if ch_room else "Free Market"

            seen_ts = parse_iso_ts(l.get("lastSeen"))
            is_up = l.get("up", True)

            norm_listings.append({
                "seller": l.get("seller", "Unknown"),
                "title": "",
                "map": loc,
                "channel": channel_str,
                "unit": int(l.get("price", 0)),
                "price": int(l.get("price", 0)),
                "quantity": int(l.get("qty", 1)),
                "soldOut": False,
                "closed": not is_up,
                "seen": int(seen_ts),
                "firstSeen": int(seen_ts),
                "pos": None,
                "up": is_up,
                "source": "meso.watch"
            })

        # Normalize sales
        norm_sales = []
        for s in raw_detail.get("sales", [])[:50]:
            seen_ts = parse_iso_ts(s.get("time"))
            norm_sales.append({
                "unit": int(s.get("price", 0)),
                "price": int(s.get("price", 0)),
                "seller": s.get("seller", "Unknown"),
                "channel": "?",
                "map": s.get("location", "Free Market"),
                "seen": int(seen_ts),
                "time": s.get("time"),
                "source": "meso.watch"
            })

        # Normalize history into ECharts daily data
        norm_days = []
        for h in raw_detail.get("history", []):
            date_str = h.get("date", "")
            iso_str = f"{date_str}T12:00:00Z" if "T" not in date_str else date_str
            ts = parse_iso_ts(iso_str)
            day_num = int(ts // 86400)
            median_val = h.get("median", 0)
            low_val = h.get("low", median_val)
            high_val = h.get("high", median_val)
            volume = h.get("sold", 0)

            norm_days.append({
                "day": day_num,
                "sold": {
                    "median": median_val,
                    "q1": low_val,
                    "q3": high_val,
                    "avg": median_val,
                    "volume": volume
                },
                "asks": {
                    "median": median_val,
                    "q1": low_val,
                    "q3": high_val
                }
            })

        return {
            "source": "meso.watch",
            "id": raw_id,
            "name": item_meta.get("name"),
            "category": item_meta.get("category"),
            "icon": item_meta.get("icon"),
            "listings": norm_listings,
            "sales": norm_sales,
            "days": norm_days,
            "summary": {
                "name": item_meta.get("name"),
                "typical": item_meta.get("price"),
                "lowest": item_meta.get("low", item_meta.get("price")),
                "range": [item_meta.get("p25", item_meta.get("price")), item_meta.get("p75", item_meta.get("price"))],
                "change": item_meta.get("trend", 0),
                "units": item_meta.get("sold", 0),
                "volume": item_meta.get("mesosTraded", 0),
                "sales24h": item_meta.get("priceSales", 0),
                "asks": item_meta.get("asks", 0)
            }
        }

    def fetch_maplestory_catalog(self, logged_in: bool = False) -> Dict[str, Any]:
        """
        Fetches the global market catalog from maplestory.watch (/api/items).
        Signed out, the site omits each item's real lowest price and listing count and marks
        the answer "locked"; logged_in=True reads it through the logged-in Chrome window.
        """
        data = None
        if logged_in:
            data = self._fetch_via_logged_in_browser(
                "/api/items", max_age=self.config.get("logged_in_catalog_cache_sec", 60)
            )
        if data is None:
            url = f"{MAPLESTORY_API_BASE}/api/items"
            data = self._curl_json(url, referer="https://maplestory.watch/market", timeout=12)
        if not data or "items" not in data:
            raise RuntimeError("Failed to fetch market catalog from maplestory.watch")
        return data

    def fetch_maplestory_item(self, name: str, logged_in: bool = False) -> Optional[Dict[str, Any]]:
        """
        Fetches active shop listings and sales history from maplestory.watch (/api/item).
        With logged_in=True the lookup goes through the logged-in Chrome window so listings
        carry their shop location; it falls back to the anonymous fetch if that is unavailable.
        """
        path = f"/api/item?name={urllib.parse.quote(name)}"
        data = self._fetch_via_logged_in_browser(path) if logged_in else None
        if data is None:
            data = self._curl_json(f"{MAPLESTORY_API_BASE}{path}", referer="https://maplestory.watch/market", timeout=8)
        if data:
            data["source"] = "maplestory.watch"
        return data

    # =========================================================================
    # UNIFIED CATALOG & DETAIL ROUTING
    # =========================================================================

    def fetch_market_items(self, source: Optional[str] = None, logged_in: bool = False) -> Dict[str, Any]:
        """Fetches catalog from specified source ('meso.watch' or 'maplestory.watch')."""
        src = (source or self.data_source).lower()
        if src in ["maplestory.watch", "maple"]:
            return self.fetch_maplestory_catalog(logged_in=logged_in)

        # Default to meso.watch
        catalog = self.fetch_mesowatch_catalog()
        # Adapt meso items to common summary fields expected by candidate scanner
        adapted_items = []
        for it in catalog.get("items", []):
            name = it.get("name", "")
            price = it.get("price")
            adapted_items.append({
                "id": it.get("id"),
                "name": name,
                "category": it.get("category"),
                "typical": price,
                "lowest": it.get("low", price),
                "sales24h": it.get("priceSales", 0) or 0,
                "listed": it.get("asks", 0) or 0,
                "seen": int(parse_iso_ts(it.get("listedLast"))),
                "icon": it.get("icon"),
                "p25": it.get("p25"),
                "p75": it.get("p75"),
                "source": "meso.watch"
            })
        return {"items": adapted_items, "market": catalog.get("market", "Classic World")}

    def fetch_item_detail(self, name: str, source: Optional[str] = None, logged_in: bool = False) -> Optional[Dict[str, Any]]:
        """
        Fetches item detail from the requested or default provider, with automatic fallback.
        logged_in=True is for a single item the user asked about (see fetch_maplestory_item).
        """
        src = (source or self.data_source).lower()
        if src in ["meso.watch", "meso"]:
            return self.fetch_mesowatch_item(name)
        elif src in ["maplestory.watch", "maple"]:
            return self.fetch_maplestory_item(name, logged_in=logged_in)
        else:
            # "both": try meso.watch first, fallback to maplestory.watch
            return self.fetch_mesowatch_item(name) or self.fetch_maplestory_item(name, logged_in=logged_in)

    # =========================================================================
    # ARBITRAGE & DEAL EVALUATION LOGIC
    # =========================================================================

    def evaluate_deal(self, summary_item: Dict[str, Any], detail: Dict[str, Any], source: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Analyzes the order book of a scroll item and determines if a profitable flip exists.
        Calculates:
          - Buy Price (lowest active unit price)
          - Recommended Fast Sell Price (undercutting next active competitor by 1 meso)
          - Recommended Market Sell Price (near typical market value)
          - 3% Marketplace Fee deduction
          - Net Profit and Net Margin %
        """
        fee_rate = self.config.get("fee_rate", 0.03)
        min_profit = self.config.get("min_net_profit", 1000)
        min_margin = self.config.get("min_net_margin_pct", 2.5)
        min_sales = self.config.get("min_sales24h", 15)
        max_buy = self.config.get("max_buy_price", 0)
        max_age_min = self.config.get("max_listing_age_minutes", 60)
        include_retroactive = self.config.get("include_retroactive", True)
        max_retro_hours = self.config.get("max_retroactive_age_hours", 24)
        fresh_thresh_min = self.config.get("fresh_threshold_minutes", 60)
        now = time.time()

        # When retroactive deals are enabled, allow listings up to 24h old (store permit duration)
        max_allowed_sec = (max_retro_hours * 3600) if include_retroactive else (max_age_min * 60)

        name = summary_item["name"]
        typical = summary_item.get("typical")
        sales24h = summary_item.get("sales24h", 0) or 0
        src = source or detail.get("source") or summary_item.get("source") or self.data_source

        # Liquidity check
        if sales24h < min_sales:
            return None

        if typical is None or typical <= 0:
            return None

        # Filter active listings: MUST be not sold, not closed, valid price, and within max allowed age
        raw_listings = detail.get("listings", [])
        active_listings = [
            l for l in raw_listings
            if not l.get("soldOut") and not l.get("closed") and l.get("unit") is not None and l.get("unit") > 0
            and (now - (l.get("seen") or 0)) <= max_allowed_sec
        ]

        if not active_listings:
            # maplestory.watch only shows real shops to the logged-in session; a price guessed
            # from the signed-out summary is not a listing anyone can buy.
            if str(src).lower() in ["maplestory.watch", "maple"]:
                return None
            lowest_val = summary_item.get("lowest")
            if lowest_val is None and summary_item.get("range"):
                lowest_val = summary_item["range"][0]
            if lowest_val is not None and lowest_val > 0 and typical and lowest_val < typical:
                seen_time = summary_item.get("seen") or int(now)
                active_listings = [{
                    "seller": "Free Market Store",
                    "channel": "?",
                    "map": "Free Market",
                    "unit": int(lowest_val),
                    "price": int(lowest_val),
                    "quantity": 1,
                    "seen": int(seen_time),
                    "firstSeen": int(seen_time),
                    "soldOut": False,
                    "closed": False,
                }]
            else:
                return None

        # Sort active listings ascending by unit price
        active_listings.sort(key=lambda x: x["unit"])

        lowest_listing = active_listings[0]
        buy_price = int(lowest_listing["unit"])

        # Check max buy budget constraint if set
        if max_buy > 0 and buy_price > max_buy:
            return None

        # Calculate listing freshness and retroactive status
        seen_ts = lowest_listing.get("seen") or now
        first_ts = lowest_listing.get("firstSeen") or seen_ts
        oldest_ts = min(seen_ts, first_ts) if first_ts else seen_ts

        age_seconds = max(0, now - oldest_ts)
        age_minutes = round(age_seconds / 60, 1)
        age_hours = round(age_seconds / 3600, 1)

        is_retroactive = (age_minutes > fresh_thresh_min)
        deal_type = "retroactive" if is_retroactive else "fresh"

        if age_minutes < 1:
            seen_str = "<1m ago"
        elif age_minutes < 60:
            seen_str = f"{int(age_minutes)}m ago"
        elif age_hours < 24:
            seen_str = f"{age_hours:.1f}h ago"
        else:
            seen_str = f"{int(age_hours // 24)}d ago"

        retro_reason = (
            f"Listed {seen_str} · Market typical is {int(typical):,} mesos"
            if is_retroactive
            else "Fresh snipe"
        )

        # Count total units available at this lowest price
        total_qty_at_buy = sum(
            l.get("quantity", 1) for l in active_listings if l["unit"] == buy_price
        )

        # Find the next higher competitor's price (p_next)
        competitors = [l["unit"] for l in active_listings if l["unit"] > buy_price]
        p_next = min(competitors) if competitors else None

        # 1. FAST SELL RECOMMENDATION (High Frequency - Undercut Floor)
        if p_next is not None and p_next > buy_price:
            # Undercut competitor by 1 meso
            fast_sell = int(p_next - 1)
            # Never recommend listing above typical market price for a fast flip
            fast_sell = min(fast_sell, int(typical))
        else:
            # No higher active competitor exists (market empty or all at buy_price)
            # List at 98% of typical price to guarantee high velocity
            fast_sell = int(typical * 0.98)

        # Ensure fast_sell is at least buy_price
        if fast_sell < buy_price:
            fast_sell = buy_price

        # Fast Flip Economics (accounting for 3% fee)
        fast_fee = int(round(fast_sell * fee_rate))
        fast_net_rev = fast_sell - fast_fee
        fast_net_profit = fast_net_rev - buy_price
        fast_net_margin_pct = (fast_net_profit / buy_price) * 100 if buy_price > 0 else 0.0

        # 2. MARKET SELL RECOMMENDATION (Fair Market Median)
        market_sell = int(typical)
        market_fee = int(round(market_sell * fee_rate))
        market_net_rev = market_sell - market_fee
        market_net_profit = market_net_rev - buy_price
        market_net_margin_pct = (market_net_profit / buy_price) * 100 if buy_price > 0 else 0.0

        # Criteria check: Does it meet our profit and margin thresholds on fast flip?
        is_deal = (fast_net_profit >= min_profit and fast_net_margin_pct >= min_margin)

        if not is_deal:
            return None

        # Turnover velocity rating (daily sales volume)
        if sales24h >= 400:
            flip_speed = "⚡ ULTRA (400+/d)"
            speed_rank = 4
        elif sales24h >= 150:
            flip_speed = "🔥 VERY HIGH (150+/d)"
            speed_rank = 3
        elif sales24h >= 50:
            flip_speed = "🚀 HIGH (50+/d)"
            speed_rank = 2
        else:
            flip_speed = "⏱️ ACTIVE (15+/d)"
            speed_rank = 1

        # Determine external source URL
        meso_id = summary_item.get("id") or detail.get("id")
        if src in ["meso.watch", "meso"]:
            source_tag = "meso.watch"
            source_url = f"https://meso.watch/?item={urllib.parse.quote(str(meso_id))}" if meso_id else f"https://meso.watch/?q={urllib.parse.quote(name)}"
        else:
            source_tag = "maplestory.watch"
            source_url = f"https://maplestory.watch/market?item={urllib.parse.quote(name)}"

        # Icon URL
        icon_path = summary_item.get("icon") or detail.get("icon")
        item_meta = self.item_info.get(name)
        icon_id = item_meta[0] if (item_meta and len(item_meta) > 0) else None

        if icon_path and str(icon_path).startswith("icons/"):
            icon_url = f"https://meso.watch/{icon_path}"
        elif icon_id:
            icon_url = f"https://maplestory.io/api/MCW/1/item/{icon_id}/icon"
        else:
            icon_url = f"{MESO_WATCH_BASE}/favicon.png"

        # Unique listing signature to avoid duplicate alert notifications
        listing_id = f"{source_tag}_{lowest_listing.get('seller')}_{lowest_listing.get('channel')}_{lowest_listing.get('map')}_{buy_price}_{lowest_listing.get('seen')}"

        return {
            "id": listing_id,
            "source": source_tag,
            "source_url": source_url,
            "name": name,
            "icon_id": icon_id,
            "icon_url": icon_url,
            "buy_price": buy_price,
            "available_qty": total_qty_at_buy,
            "typical_price": int(typical),
            "fee_rate": fee_rate,
            "fee_rate_pct": round(fee_rate * 100, 1),
            # Fast Sell Recommendation
            "fast_sell_price": fast_sell,
            "fast_fee": fast_fee,
            "fast_net_profit": fast_net_profit,
            "fast_net_margin_pct": round(fast_net_margin_pct, 2),
            "fast_total_profit": fast_net_profit * total_qty_at_buy,
            # Market Sell Recommendation
            "market_sell_price": market_sell,
            "market_fee": market_fee,
            "market_net_profit": market_net_profit,
            "market_net_margin_pct": round(market_net_margin_pct, 2),
            # Liquidity & Velocity
            "sales24h": sales24h,
            "flip_speed": flip_speed,
            "speed_rank": speed_rank,
            # Freshness & Deal Timing
            "is_retroactive": is_retroactive,
            "deal_type": deal_type,
            "age_minutes": age_minutes,
            "age_hours": age_hours,
            "seen_str": seen_str,
            "first_seen_age_str": seen_str,
            "retro_reason": retro_reason,
            # Location details
            "channel": lowest_listing.get("channel", "?"),
            "map_name": lowest_listing.get("map") or lowest_listing.get("location") or "Free Market",
            "seller": lowest_listing.get("seller", "Unknown"),
            "shop_title": lowest_listing.get("title", ""),
            "pos": lowest_listing.get("pos"),
            "spot": describe_pos(lowest_listing.get("pos")),
            "first_seen": lowest_listing.get("firstSeen"),
            "seen": lowest_listing.get("seen"),
            "competitor_next_price": p_next
        }

    def _scan_mesowatch(self, max_workers: int = 12, search_query: str = "") -> List[Dict[str, Any]]:
        """Scans active scroll deals exclusively on meso.watch."""
        fee_rate = self.config.get("fee_rate", 0.03)
        min_profit = self.config.get("min_net_profit", 1000)
        min_sales = self.config.get("min_sales24h", 15)
        max_buy = self.config.get("max_buy_price", 0)

        catalog = self.fetch_mesowatch_catalog()
        all_items = catalog.get("items", [])

        candidates = []
        for it in all_items:
            name = it.get("name", "")
            if not self.is_scroll(name):
                continue
            if search_query and search_query.lower() not in name.lower():
                continue

            typical = it.get("price")
            sales24h = it.get("priceSales", 0) or 0
            asks = it.get("asks", 0) or 0
            low = it.get("low", typical)

            if not typical or typical <= 0 or sales24h < min_sales or asks <= 0:
                continue
            if max_buy > 0 and low and low > max_buy:
                continue

            # Theoretical maximum profit check
            theo_net_rev = typical * (1.0 - fee_rate)
            if (theo_net_rev - (low or typical)) >= min_profit:
                candidates.append(it)

        if not candidates:
            return []

        deals = []
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_item = {
                executor.submit(self.fetch_mesowatch_item, it["id"]): it
                for it in candidates
            }

            for future in as_completed(future_to_item):
                item_summary = future_to_item[future]
                try:
                    detail = future.result()
                    if detail:
                        # Build summary dict matching evaluate_deal expectations
                        summary_dict = {
                            "id": item_summary.get("id"),
                            "name": item_summary.get("name"),
                            "typical": item_summary.get("price"),
                            "sales24h": item_summary.get("priceSales", 0),
                            "icon": item_summary.get("icon"),
                            "source": "meso.watch"
                        }
                        deal = self.evaluate_deal(summary_dict, detail, source="meso.watch")
                        if deal:
                            deals.append(deal)
                except Exception:
                    continue

        return deals

    def _scan_maplestory(self, max_workers: int = 8, search_query: str = "") -> List[Dict[str, Any]]:
        """
        Scans active scroll deals on maplestory.watch through the logged-in session.
        Signed out, the site hides real lowest prices and shop listings, so there is nothing
        trustworthy to scan and this returns no deals.
        """
        fee_rate = self.config.get("fee_rate", 0.03)
        min_profit = self.config.get("min_net_profit", 1000)
        min_margin = self.config.get("min_net_margin_pct", 2.5)
        min_sales = self.config.get("min_sales24h", 15)
        max_buy = self.config.get("max_buy_price", 0)
        max_age_min = self.config.get("max_listing_age_minutes", 60)
        include_retroactive = self.config.get("include_retroactive", True)
        max_retro_hours = self.config.get("max_retroactive_age_hours", 24)
        now = time.time()
        max_age_sec = (max_retro_hours * 3600) if include_retroactive else (max_age_min * 60)

        market_data = self.fetch_maplestory_catalog(logged_in=True)
        if market_data.get("locked"):
            self._warn_login(
                "maplestory.watch is signed out, so its deals are skipped (prices without login are "
                "not real listings). Run: python3 browser_login.py and keep the window open."
            )
            return []

        candidates = []
        for it in market_data.get("items", []):
            name = it.get("name", "")
            if not self.is_scroll(name):
                continue
            if search_query and search_query.lower() not in name.lower():
                continue

            lowest = it.get("lowest")
            typical = it.get("typical")
            seen = it.get("seen", 0) or 0
            if not lowest or not typical or not it.get("listed"):
                continue
            if seen and (now - seen) > max_age_sec:
                continue
            if (it.get("sales24h", 0) or 0) < min_sales:
                continue
            if max_buy > 0 and lowest > max_buy:
                continue

            # Best case for this item: buy at the real lowest price, sell at typical
            theo_profit = typical * (1.0 - fee_rate) - lowest
            if theo_profit >= min_profit and (theo_profit / lowest) * 100 >= min_margin:
                candidates.append((theo_profit, it))

        if not candidates:
            return []
        candidates.sort(key=lambda c: c[0], reverse=True)

        # Re-read an item only when its lowest price or listing count moved, or it is due a refresh
        refresh_sec = self.config.get("logged_in_scan_refresh_sec", 600)
        max_lookups = self.config.get("logged_in_max_lookups_per_scan", 20)
        details: Dict[str, Dict[str, Any]] = {}
        to_fetch: List[str] = []
        sigs: Dict[str, Any] = {}
        for _, it in candidates:
            path = f"/api/item?name={urllib.parse.quote(it['name'])}"
            sig = (it.get("lowest"), it.get("listed"))
            cached = self._login_cache.get(path)
            if cached and self._login_scan_sig.get(path) == sig and (now - cached[0]) <= refresh_sec:
                details[path] = cached[1]
            elif max_lookups <= 0 or len(to_fetch) < max_lookups:
                to_fetch.append(path)
                sigs[path] = sig

        for path, data in self._logged_in_fetch_many(to_fetch, max_age=0).items():
            self._login_scan_sig[path] = sigs[path]
            details[path] = data

        deals = []
        for _, it in candidates:
            detail = details.get(f"/api/item?name={urllib.parse.quote(it['name'])}")
            if not detail or detail.get("locked"):
                continue
            detail["source"] = "maplestory.watch"
            it["source"] = "maplestory.watch"
            try:
                deal = self.evaluate_deal(it, detail, source="maplestory.watch")
            except Exception:
                continue
            if deal:
                deals.append(deal)

        return deals

    def scan_scroll_deals(
        self,
        max_workers: int = 12,
        search_query: str = "",
        source: Optional[str] = None,
        deal_type: Optional[str] = "all"
    ) -> List[Dict[str, Any]]:
        """
        Unified market scanner.
        Supports:
          - 'meso.watch' (default): High-speed scan via meso.watch
          - 'maplestory.watch': Classic scan via maplestory.watch
          - 'both' / 'all': Parallel dual-provider scan with unified deduplication and sorting
        Deal Types:
          - 'all' (default): Returns both fresh snipes and retroactive sleeper deals
          - 'fresh': Returns only fresh snipes (<= 1h old)
          - 'retroactive' / 'retro': Returns only retroactive deals (> 1h old)
        """
        src = (source or self.data_source).lower()

        if src in ["both", "all", "combined"]:
            deals = []
            with ThreadPoolExecutor(max_workers=2) as ex:
                f_meso = ex.submit(self._scan_mesowatch, max_workers, search_query)
                f_maple = ex.submit(self._scan_maplestory, max_workers, search_query)

                try:
                    deals.extend(f_meso.result())
                except Exception as e:
                    print(f"[Warning] meso.watch scan encountered an issue: {e}")

                try:
                    deals.extend(f_maple.result())
                except Exception as e:
                    print(f"[Warning] maplestory.watch scan encountered an issue: {e}")
        elif src in ["maplestory.watch", "maple"]:
            deals = self._scan_maplestory(max_workers=max_workers, search_query=search_query)
        else:
            # Default to meso.watch
            deals = self._scan_mesowatch(max_workers=max_workers, search_query=search_query)

        # Filter by deal type if specified
        dtype = (deal_type or "all").lower()
        if dtype in ["fresh", "new"]:
            deals = [d for d in deals if not d.get("is_retroactive")]
        elif dtype in ["retroactive", "retro", "sleeper"]:
            deals = [d for d in deals if d.get("is_retroactive")]

        # Sort deals: Prioritize fresh snipes first, then retroactive sleeper deals,
        # ordering each group by recency and net profit
        deals.sort(
            key=lambda d: (
                0 if d.get("is_retroactive") else 1,
                d.get("seen") or 0,
                d.get("fast_net_profit") or 0
            ),
            reverse=True
        )
        return deals