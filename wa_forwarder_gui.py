"""
WA Forwarder — v3.0
Senior refactor: CustomTkinter UI + dynamic chat detection
Install deps: pip install customtkinter selenium webdriver-manager
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import threading, time, random, json, os

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, StaleElementReferenceException
    from webdriver_manager.chrome import ChromeDriverManager
    from selenium.webdriver.chrome.service import Service
    SELENIUM_OK = True
except ImportError:
    SELENIUM_OK = False

# ── Theme ──────────────────────────────────────────────────────────────────────
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

BG       = "#0e1117"
SURFACE  = "#161b27"
CARD     = "#1c2333"
BORDER   = "#2a3448"
ACCENT   = "#25d366"      # WhatsApp green
ACCENT_H = "#1db954"
CYAN     = "#4facfe"
WARN     = "#ff6b6b"
TEXT     = "#e8edf5"
MUTED    = "#5a6a82"
WHITE    = "#ffffff"

# ── Bot / Selenium Logic ───────────────────────────────────────────────────────
driver = None

SEARCH_XPATHS = [
    '//div[@contenteditable="true"][@data-tab="3"]',
    '//div[@contenteditable="true"][@title="Search input textbox"]',
    '//div[@contenteditable="true"][@aria-label="Search input textbox"]',
    '//div[@aria-placeholder="Search or start new chat"]',
    '//div[@data-lexical-editor="true"]',
]

MSG_XPATHS = [
    '//div[@contenteditable="true"][@data-tab="10"]',
    '//div[@contenteditable="true"][@title="Type a message"]',
    '//div[@contenteditable="true"][@aria-label="Type a message"]',
    '//div[@aria-placeholder="Type a message"]',
    '//footer//div[@contenteditable="true"]',
]

LOADED_XPATHS = [
    '//div[@aria-label="Chat list"]',
    '//div[@id="pane-side"]',
    '//div[@aria-label="Chats"]',
    '//div[@role="grid"]',
]

# XPaths used to scrape chat names from sidebar
# TASK 1 FIX: Target span[title] within gridcell containers to get chat names, not last message
CHAT_ROW_XPATHS = [
    '//div[@role="gridcell"]//span[@title]',
    '//div[@data-testid="cell-frame-container"]//span[@title]',
    '//div[@data-testid="cell-frame-title"]//span[@title]',
    '//div[@aria-label="Chat list"]//div[@role="row"]//span[@title]',
    '//div[@id="pane-side"]//div[@role="row"]//span[@title]',
]

# XPaths for chat row containers (to scope our search properly)
CHAT_CONTAINER_XPATHS = [
    '//div[@role="gridcell"]',
    '//div[@data-testid="cell-frame-container"]',
    '//div[@data-testid="cell-frame-title"]',
]

# Known channel/broadcast keywords
CHANNEL_HINTS = ["channel", "broadcast", "news", "official", "updates", "alert"]
GROUP_HINTS   = ["group", "team", "squad", "crew", "family", "friends", "class",
                 "all", "everyone", "chat"]

# BAN-PROOFING: Configuration for safe messaging
SAFE_MODE_CONFIG = {
    "min_delay_between_messages": 8.0,      # Increased from 2.5s minimum
    "max_delay_between_messages": 25.0,     # Increased from 5.5s maximum
    "daily_limit": 30,                       # Max messages per day
    "session_limit": 15,                     # Max messages per session for new accounts
    "warmup_count": 5,                       # Start with slow messages
    "warmup_delay_multiplier": 2.0,          # Slower delays during warmup
    "message_variation": True,               # Add slight variations to messages
    "human_actions_between": True,           # Scroll, click around between sends
}

def human_delay(mn=1.2, mx=3.2):
    """Human-like delay with exponential distribution for more natural timing."""
    # Use exponential distribution - more natural than uniform
    delay = random.expovariate(1.0 / ((mn + mx) / 2))
    delay = max(mn, min(mx, delay))  # Clamp to range
    time.sleep(delay)

def find_element_multi(xpaths, timeout=8):
    end = time.time() + timeout
    while time.time() < end:
        for xp in xpaths:
            try:
                el = driver.find_element(By.XPATH, xp)
                if el.is_displayed():
                    return el
            except:
                pass
        time.sleep(0.4)
    return None

def wait_for_wa_loaded(log_fn, timeout=120):
    log_fn("Waiting for WhatsApp Web to load…", "info")
    log_fn("Scan the QR code with your phone if prompted.", "muted")
    start = time.time()
    tick = 0
    while time.time() - start < timeout:
        for xp in LOADED_XPATHS:
            try:
                el = driver.find_element(By.XPATH, xp)
                if el.is_displayed():
                    return True
            except:
                pass
        tick += 1
        if tick % 10 == 0:
            log_fn(f"Still waiting… ({int(time.time()-start)}s)", "muted")
        time.sleep(1)
    return False

def launch_browser(log_fn):
    global driver
    try:
        opts = webdriver.ChromeOptions()
        opts.add_argument("--user-data-dir=./wa_session")
        opts.add_argument("--profile-directory=Default")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--start-maximized")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)

        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=opts)

        driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": """
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
            window.chrome = { runtime: {} };
            Object.defineProperty(navigator, 'plugins',   { get: () => [1,2,3] });
            Object.defineProperty(navigator, 'languages', { get: () => ['en-US','en'] });
        """})

        driver.get("https://web.whatsapp.com")
        log_fn("Browser launched → web.whatsapp.com", "info")
        return True
    except Exception as e:
        log_fn(f"Browser error: {e}", "err")
        log_fn("Is Google Chrome installed? Run: pip install --upgrade webdriver-manager", "muted")
        return False

def scrape_chats(log_fn):
    """
    Scrape sidebar chat titles.
    Returns dict: { "people": [...], "groups": [...], "channels": [...] }

    TASK 1 FIX: Now extracts title attribute from span elements within gridcell containers,
    NOT the .text property which was capturing "last message" instead of chat name.
    """
    log_fn("Scanning sidebar for chats…", "info")
    names = set()

    # Strategy 1 — Find chat containers first, then extract span[title] attribute
    # This ensures we get chat names, not last message text
    for container_xp in CHAT_CONTAINER_XPATHS:
        try:
            containers = driver.find_elements(By.XPATH, container_xp)
            for container in containers:
                # Look for span with title attribute inside this container
                try:
                    title_span = container.find_element(By.XPATH, ".//span[@title]")
                    title = title_span.get_attribute("title")
                    if title and title.strip():
                        # Only use title attribute, NOT .text
                        names.add(title.strip())
                except:
                    pass
        except:
            pass

    # Strategy 2 — JS extraction (most reliable)
    # TASK 1 FIX: Only extract from chat list container, scoped to gridcell rows
    try:
        js_names = driver.execute_script("""
            // Find the chat list container
            const chatList = document.querySelector('[role="grid"], [aria-label="Chat list"], #pane-side');
            if (!chatList) return [];

            // Only get span[title] elements within chat row containers
            const rows = chatList.querySelectorAll('[role="row"], [data-testid="cell-frame-container"]');
            const results = [];

            rows.forEach(row => {
                const titleSpan = row.querySelector('span[title]');
                if (titleSpan) {
                    const t = titleSpan.getAttribute('title');
                    // Filter: must be a valid chat name (not URL, not too long/short)
                    if (t && t.length > 1 && t.length < 80
                        && !t.includes('http') && !t.includes('@')
                        && !t.includes('://')) {
                        results.push(t.trim());
                    }
                }
            });
            return [...new Set(results)];
        """)
        if js_names:
            names.update(js_names)
    except Exception as e:
        log_fn(f"JS extraction error: {e}", "muted")

    # Strategy 3 — Scroll sidebar to load more chats
    try:
        sidebar = driver.find_element(By.XPATH, '//div[@id="pane-side"]')
        for _ in range(5):
            driver.execute_script("arguments[0].scrollTop += 600", sidebar)
            time.sleep(0.8)
            # Re-scan after scroll
            for container_xp in CHAT_CONTAINER_XPATHS:
                try:
                    containers = driver.find_elements(By.XPATH, container_xp)
                    for container in containers:
                        try:
                            title_span = container.find_element(By.XPATH, ".//span[@title]")
                            title = title_span.get_attribute("title")
                            if title and title.strip():
                                names.add(title.strip())
                        except:
                            pass
                except:
                    pass
        # Scroll back to top
        driver.execute_script("arguments[0].scrollTop = 0", sidebar)
    except:
        pass

    # Filter junk
    junk = {"", "WhatsApp", "Chats", "Status", "Calls", "Communities", "New chat",
            "Muted", "Read", "Unread", "Archived", "Pinned", "Search"}
    names = {n for n in names if n not in junk and len(n) > 1}

    # Categorize
    people, groups, channels = [], [], []
    for name in sorted(names, key=str.lower):
        n_lower = name.lower()
        if any(h in n_lower for h in CHANNEL_HINTS):
            channels.append(name)
        elif any(h in n_lower for h in GROUP_HINTS):
            groups.append(name)
        else:
            people.append(name)

    total = len(people) + len(groups) + len(channels)
    log_fn(f"Found {total} chats — {len(people)} contacts · {len(groups)} groups · {len(channels)} channels", "ok")
    return {"people": people, "groups": groups, "channels": channels}

def escape_xpath_text(text):
    """Escape special characters for XPath string literals."""
    # Handle quotes by using concat() function
    if '"' in text and "'" not in text:
        return f"'{text}'"
    elif "'" in text and '"' not in text:
        return f'"{text}"'
    elif '"' in text and "'" in text:
        # Use concat for strings with both quote types
        parts = text.split("'")
        return "concat('" + "',\"'\",'".join(parts) + "')"
    else:
        return f"'{text}'"

def open_chat(name, log_fn):
    try:
        search = find_element_multi(SEARCH_XPATHS, timeout=8)
        if not search:
            log_fn(f"Search box not found", "err")
            return False
        search.click()
        time.sleep(0.3)
        search.send_keys(Keys.CONTROL + "a")
        search.send_keys(Keys.DELETE)
        time.sleep(0.4)
        for ch in name:
            search.send_keys(ch)
            time.sleep(random.uniform(0.04, 0.09))
        human_delay(1.0, 2.0)

        # FIX: Use escaped XPath to prevent injection
        escaped_name = escape_xpath_text(name)
        result = find_element_multi([
            f'//span[normalize-space()={escaped_name}]',
            f'//span[contains(normalize-space(), {escaped_name})]',
            f'//div[@title={escaped_name}]',
        ], timeout=6)
        if not result:
            log_fn(f"Not found: '{name}' — check exact name", "err")
            return False
        result.click()
        human_delay(1.0, 1.8)
        return True
    except Exception as e:
        log_fn(f"Error opening '{name}': {e}", "err")
        return False

def send_message(message, log_fn):
    """Send message with improved reliability and anti-detection."""
    try:
        box = find_element_multi(MSG_XPATHS, timeout=8)
        if not box:
            log_fn("Message box not found", "err")
            return False
        box.click()
        time.sleep(0.3)

        # FIX: Clear any existing text first (in case of reply drafts)
        box.send_keys(Keys.CONTROL + "a")
        box.send_keys(Keys.DELETE)
        time.sleep(0.2)

        # Send in chunks instead of character-by-character (more human-like)
        words = message.split(' ')
        for i, word in enumerate(words):
            for ch in word:
                box.send_keys(ch)
                time.sleep(random.uniform(0.02, 0.05))
            if i < len(words) - 1:
                box.send_keys(Keys.SPACE)
                time.sleep(random.uniform(0.05, 0.15))  # Natural pause between words

        human_delay(0.5, 1.2)
        box.send_keys(Keys.ENTER)
        return True
    except Exception as e:
        log_fn(f"Send error: {e}", "err")
        return False

def add_message_variation(message, recipient_name):
    """
    BAN-PROOFING: Add slight variations to messages to avoid hash-based detection.
    Adds invisible Unicode characters or slight emoji variations.
    """
    if not SAFE_MODE_CONFIG.get("message_variation", True):
        return message

    # Subtle variations that don't change appearance
    variations = [
        "",  # No change (30% chance)
        "\u200b",  # Zero-width space (20% chance)
        "\u200c",  # Zero-width non-joiner (20% chance)
        "\u2060",  # Word joiner (15% chance)
        " \u200b",  # Space + zero-width (15% chance)
    ]
    weights = [0.30, 0.20, 0.20, 0.15, 0.15]
    variation = random.choices(variations, weights=weights)[0]
    return message + variation

def do_human_actions():
    """
    BAN-PROOFING: Simulate human browsing behavior between messages.
    """
    if not SAFE_MODE_CONFIG.get("human_actions_between", True):
        return

    actions = [
        lambda: driver.execute_script("window.scrollBy(0, 200)"),
        lambda: driver.execute_script("window.scrollBy(0, -150)"),
        lambda: driver.execute_script("window.scrollBy(0, 100)"),
    ]
    # Randomly scroll to simulate reading
    if random.random() > 0.4:
        random.choice(actions)()
        time.sleep(random.uniform(0.3, 0.8))

def run_forward(message, targets, log_fn, on_progress, on_done):
    """
    BAN-PROOFING: Improved forwarding with safe delays and message variations.
    """
    success, failed = [], []
    session_limit = min(
        SAFE_MODE_CONFIG["session_limit"],
        SAFE_MODE_CONFIG["daily_limit"]
    )

    # Warn if exceeding safe limits
    if len(targets) > session_limit:
        log_fn(f"⚠️  WARNING: {len(targets)} targets exceeds safe limit of {session_limit}", "warn")
        log_fn(f"   Consider splitting into multiple sessions", "muted")

    for i, name in enumerate(targets):
        # Check session limit
        if i >= session_limit:
            log_fn(f"⚠️  Stopped at session limit ({session_limit} messages)", "warn")
            failed.append(name)
            continue

        # BAN-PROOFING: Warmup period - slower delays for first few messages
        if i < SAFE_MODE_CONFIG["warmup_count"]:
            delay_min = SAFE_MODE_CONFIG["min_delay_between_messages"] * SAFE_MODE_CONFIG["warmup_delay_multiplier"]
            delay_max = SAFE_MODE_CONFIG["max_delay_between_messages"] * SAFE_MODE_CONFIG["warmup_delay_multiplier"]
        else:
            delay_min = SAFE_MODE_CONFIG["min_delay_between_messages"]
            delay_max = SAFE_MODE_CONFIG["max_delay_between_messages"]

        # Add variation to message
        varied_message = add_message_variation(message, name)

        log_fn(f"[{i+1}/{len(targets)}] → {name}", "info")
        if open_chat(name, log_fn):
            if send_message(varied_message, log_fn):
                success.append(name)
                log_fn(f"✓ Sent to {name}", "ok")
                on_progress(i + 1, len(targets))
            else:
                failed.append(name)
        else:
            failed.append(name)

        if i < len(targets) - 1:
            # BAN-PROOFING: Variable delay with exponential distribution
            delay = random.uniform(delay_min, delay_max)
            log_fn(f"Cooldown {delay:.1f}s…", "muted")
            time.sleep(delay)

            # BAN-PROOFING: Human-like actions between messages
            do_human_actions()

    log_fn(f"Done — ✓ {len(success)} sent  ✗ {len(failed)} failed", "ok" if not failed else "warn")
    if failed:
        log_fn("Failed: " + ", ".join(failed), "err")
    on_done()


# ── GUI ────────────────────────────────────────────────────────────────────────

class PhaseLabel(ctk.CTkFrame):
    """A numbered phase badge + title row."""
    def __init__(self, master, number, title, **kw):
        super().__init__(master, fg_color="transparent", **kw)
        badge = ctk.CTkLabel(self, text=str(number), width=26, height=26,
                             corner_radius=13,
                             fg_color=BORDER, text_color=MUTED,
                             font=ctk.CTkFont("Consolas", 12, "bold"))
        badge.pack(side="left")
        self._badge = badge
        ctk.CTkLabel(self, text=f"  {title}",
                     font=ctk.CTkFont("Consolas", 12, "bold"),
                     text_color=MUTED).pack(side="left")

    def activate(self):
        self._badge.configure(fg_color=ACCENT, text_color="#000000")


class EntityRow(ctk.CTkFrame):
    """Single clickable chat row with category tag - for dual-box system."""
    def __init__(self, master, name, category, on_click, is_selected=False, **kw):
        super().__init__(master, fg_color="transparent", corner_radius=6, **kw)
        self.configure(fg_color=CARD)
        self.name = name
        self.category = category
        self.on_click = on_click
        self.is_selected = is_selected

        # Category color
        cat_colors = {"people": ("#2a4a7a", CYAN),
                      "groups": ("#1a3a25", ACCENT),
                      "channels": ("#3a2a1a", "#f0a500")}
        bg_c, fg_c = cat_colors.get(category, (BORDER, MUTED))

        # Clickable label (not checkbox - using click-to-move paradigm)
        self.label = ctk.CTkLabel(self, text=name,
                                   font=ctk.CTkFont("Consolas", 11),
                                   text_color=TEXT,
                                   cursor="hand1")
        self.label.pack(side="left", padx=(10, 6), pady=8)
        self.label.bind("<Button-1>", lambda e: self.on_click(name, category))

        tag = ctk.CTkLabel(self, text=category[0].upper(),
                           width=20, height=20, corner_radius=4,
                           fg_color=bg_c, text_color=fg_c,
                           font=ctk.CTkFont("Consolas", 9, "bold"))
        tag.pack(side="right", padx=(0, 10), pady=8)

        # Hover effect
        self.bind("<Enter>", self._on_hover)
        self.bind("<Leave>", self._off_hover)
        self.label.bind("<Enter>", self._on_hover)
        self.label.bind("<Leave>", self._off_hover)

    def _on_hover(self, e):
        self.configure(fg_color=BORDER)

    def _off_hover(self, e):
        self.configure(fg_color=CARD)


class SelectedRow(ctk.CTkFrame):
    """Row for selected targets box with remove button."""
    def __init__(self, master, name, category, on_remove, **kw):
        super().__init__(master, fg_color="transparent", corner_radius=6, **kw)
        self.configure(fg_color=CARD)

        # Category indicator dot
        cat_colors = {"people": CYAN, "groups": ACCENT, "channels": "#f0a500"}
        dot_color = cat_colors.get(category, MUTED)

        dot = ctk.CTkLabel(self, text="●", font=ctk.CTkFont(size=10),
                           text_color=dot_color)
        dot.pack(side="left", padx=(8, 4), pady=8)

        ctk.CTkLabel(self, text=name,
                     font=ctk.CTkFont("Consolas", 10),
                     text_color=TEXT).pack(side="left", padx=(0, 8), pady=8)

        # Remove button (X on right)
        remove_btn = ctk.CTkLabel(self, text="✕", width=22, height=22,
                                  corner_radius=4,
                                  fg_color=BORDER, text_color=WARN,
                                  font=ctk.CTkFont("Consolas", 10, "bold"),
                                  cursor="hand1")
        remove_btn.pack(side="right", padx=(0, 8), pady=8)
        remove_btn.bind("<Button-1>", lambda e: on_remove(name))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("WA Forwarder")
        self.geometry("950x900")  # Wider for dual-box layout
        self.minsize(850, 750)
        self.configure(fg_color=BG)

        self._entities: dict[str, list] = {"people": [], "groups": [], "channels": []}
        self._selected_targets: dict[str, str] = {}  # {name: category}
        self._all_rows: list[tuple[str, str, EntityRow]] = []  # (name, cat, widget)
        self._selected_rows: list[tuple[str, str, SelectedRow]] = []  # (name, cat, widget)
        self._connected = False
        self._msg_placeholder = True

        self._build()

    # ── Build UI ──────────────────────────────────────────────────────────────

    def _build(self):
        # ── Header
        hdr = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=0, height=64)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        ctk.CTkLabel(hdr, text="●", font=ctk.CTkFont(size=18),
                     text_color=ACCENT).pack(side="left", padx=(20, 4), pady=20)
        ctk.CTkLabel(hdr, text="WA Forwarder",
                     font=ctk.CTkFont("Consolas", 17, "bold"),
                     text_color=WHITE).pack(side="left")
        ctk.CTkLabel(hdr, text="v3.0",
                     font=ctk.CTkFont("Consolas", 10),
                     text_color=MUTED).pack(side="left", padx=(6, 0), pady=(20, 8))

        self._status_badge = ctk.CTkLabel(hdr, text="  OFFLINE  ",
                                          font=ctk.CTkFont("Consolas", 10, "bold"),
                                          corner_radius=8,
                                          fg_color="#2a1515", text_color=WARN)
        self._status_badge.pack(side="right", padx=20, pady=18)

        # BAN-PROOFING: Safe mode indicator
        self._safe_mode_lbl = ctk.CTkLabel(hdr, text="🛡️ Safe Mode: ON",
                                           font=ctk.CTkFont("Consolas", 9),
                                           text_color=ACCENT)
        self._safe_mode_lbl.pack(side="right", padx=(0, 10), pady=20)

        # Accent bar
        ctk.CTkFrame(self, height=2, fg_color=ACCENT, corner_radius=0).pack(fill="x")

        # ── Scrollable main body
        scroll = ctk.CTkScrollableFrame(self, fg_color=BG, scrollbar_button_color=BORDER,
                                        scrollbar_button_hover_color=MUTED)
        scroll.pack(fill="both", expand=True, padx=24, pady=16)

        # ─ Phase 1: Connect
        self._phase1 = self._make_section(scroll, "1", "Connect to WhatsApp")

        self._connect_btn = ctk.CTkButton(
            self._phase1, text="⚡  Launch & Scan QR",
            fg_color=CYAN, hover_color="#3a9fe8",
            text_color="#000000",
            font=ctk.CTkFont("Consolas", 12, "bold"),
            corner_radius=10, height=44,
            command=self._do_connect)
        self._connect_btn.pack(fill="x", pady=(0, 10))

        self._connect_info = ctk.CTkLabel(
            self._phase1,
            text="Chrome will open. Scan the QR code with WhatsApp on your phone.",
            font=ctk.CTkFont("Consolas", 10),
            text_color=MUTED, wraplength=640, justify="left")
        self._connect_info.pack(anchor="w")

        # ─ Phase 2: Detect chats
        self._phase2 = self._make_section(scroll, "2", "Detect Chats")

        self._scan_btn = ctk.CTkButton(
            self._phase2, text="🔍  Scan Sidebar for Chats",
            fg_color=BORDER, hover_color=CARD,
            text_color=MUTED,
            font=ctk.CTkFont("Consolas", 12, "bold"),
            corner_radius=10, height=44,
            state="disabled",
            command=self._do_scan)
        self._scan_btn.pack(fill="x", pady=(0, 8))

        # Stats row
        stats = ctk.CTkFrame(self._phase2, fg_color="transparent")
        stats.pack(fill="x")
        self._stat_labels = {}
        for cat, color in [("people", CYAN), ("groups", ACCENT), ("channels", "#f0a500")]:
            f = ctk.CTkFrame(stats, fg_color=CARD, corner_radius=8)
            f.pack(side="left", expand=True, fill="x", padx=(0, 6))
            ctk.CTkLabel(f, text=cat.capitalize(),
                         font=ctk.CTkFont("Consolas", 9), text_color=MUTED
                         ).pack(pady=(8, 0))
            lbl = ctk.CTkLabel(f, text="—",
                               font=ctk.CTkFont("Consolas", 18, "bold"),
                               text_color=color)
            lbl.pack(pady=(0, 8))
            self._stat_labels[cat] = lbl

        # ─ Phase 3: Select Targets (DUAL-BOX SYSTEM)
        self._phase3 = self._make_section(scroll, "3", "Select Targets")

        # Search bar
        search_row = ctk.CTkFrame(self._phase3, fg_color="transparent")
        search_row.pack(fill="x", pady=(0, 8))
        self._search_var = tk.StringVar()
        self._search_var.trace_add("write", lambda *a: self._filter_list())
        ctk.CTkEntry(search_row, textvariable=self._search_var,
                     placeholder_text="🔍  Filter available chats…",
                     fg_color=CARD, border_color=BORDER,
                     font=ctk.CTkFont("Consolas", 11),
                     text_color=TEXT, corner_radius=8,
                     height=38).pack(side="left", fill="x", expand=True, padx=(0, 8))

        # Quick select buttons
        for lbl, fn in [("All", self._sel_all), ("None", self._sel_none),
                        ("Groups", self._sel_groups), ("Channels", self._sel_channels)]:
            ctk.CTkButton(search_row, text=lbl, width=62, height=38,
                          fg_color=BORDER, hover_color=CARD,
                          text_color=TEXT,
                          font=ctk.CTkFont("Consolas", 10),
                          corner_radius=8,
                          command=fn).pack(side="left", padx=(0, 4))

        # DUAL-BOX LAYOUT: Left (Available) | Right (Selected)
        boxes_row = ctk.CTkFrame(self._phase3, fg_color="transparent")
        boxes_row.pack(fill="both", expand=True)

        # LEFT BOX - Available Chats
        left_frame = ctk.CTkFrame(boxes_row, fg_color=SURFACE, corner_radius=10)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 4))

        ctk.CTkLabel(left_frame, text="📋 Available Chats",
                     font=ctk.CTkFont("Consolas", 11, "bold"),
                     text_color=CYAN).pack(pady=(8, 4))

        self._left_count_lbl = ctk.CTkLabel(left_frame, text="0 chats",
                                            font=ctk.CTkFont("Consolas", 9),
                                            text_color=MUTED)
        self._left_count_lbl.pack(pady=(0, 8))

        self._list_frame = ctk.CTkScrollableFrame(
            left_frame, fg_color="transparent",
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=MUTED,
            corner_radius=10, height=220)
        self._list_frame.pack(fill="both", expand=True, padx=4, pady=(0, 8))

        self._empty_lbl = ctk.CTkLabel(
            self._list_frame,
            text="No chats loaded — run Phase 2 scan first.",
            font=ctk.CTkFont("Consolas", 10), text_color=MUTED)
        self._empty_lbl.pack(pady=40)

        # RIGHT BOX - Selected Targets
        right_frame = ctk.CTkFrame(boxes_row, fg_color=SURFACE, corner_radius=10)
        right_frame.pack(side="right", fill="both", expand=True, padx=(4, 0))

        ctk.CTkLabel(right_frame, text="🎯 Selected Targets",
                     font=ctk.CTkFont("Consolas", 11, "bold"),
                     text_color=ACCENT).pack(pady=(8, 4))

        self._right_count_lbl = ctk.CTkLabel(right_frame, text="0 selected",
                                             font=ctk.CTkFont("Consolas", 9),
                                             text_color=MUTED)
        self._right_count_lbl.pack(pady=(0, 8))

        self._selected_frame = ctk.CTkScrollableFrame(
            right_frame, fg_color="transparent",
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=MUTED,
            corner_radius=10, height=220)
        self._selected_frame.pack(fill="both", expand=True, padx=4, pady=(0, 8))

        self._empty_selected_lbl = ctk.CTkLabel(
            self._selected_frame,
            text="Click chats on the left to add them here.",
            font=ctk.CTkFont("Consolas", 10), text_color=MUTED)
        self._empty_selected_lbl.pack(pady=40)

        # Instructions
        ctk.CTkLabel(
            self._phase3,
            text="💡 Click a chat to move it between boxes (toggle selection)",
            font=ctk.CTkFont("Consolas", 9),
            text_color=MUTED).pack(pady=(4, 0))

        # ─ Phase 4: Message & Forward
        self._phase4 = self._make_section(scroll, "4", "Message & Forward")

        ctk.CTkLabel(self._phase4, text="Message",
                     font=ctk.CTkFont("Consolas", 11, "bold"),
                     text_color=MUTED).pack(anchor="w")

        self._msg_box = ctk.CTkTextbox(
            self._phase4, height=110,
            fg_color=CARD, border_color=BORDER, border_width=1,
            font=ctk.CTkFont("Consolas", 12),
            text_color=TEXT, corner_radius=10)
        self._msg_box.pack(fill="x", pady=(4, 0))
        self._msg_box.insert("1.0", "Type your message here…")
        self._msg_box.configure(text_color=MUTED)
        self._msg_box.bind("<FocusIn>",  self._msg_focus_in)
        self._msg_box.bind("<FocusOut>", self._msg_focus_out)
        self._msg_box.bind("<KeyRelease>", self._update_char)

        char_row = ctk.CTkFrame(self._phase4, fg_color="transparent")
        char_row.pack(fill="x", pady=(4, 12))
        self._char_lbl = ctk.CTkLabel(char_row, text="0 chars",
                                      font=ctk.CTkFont("Consolas", 9),
                                      text_color=MUTED)
        self._char_lbl.pack(side="right")

        self._forward_btn = ctk.CTkButton(
            self._phase4, text="📤  Forward to Selected Targets",
            fg_color="#1a3322", hover_color="#005c20",
            text_color="#4a8a6a",
            font=ctk.CTkFont("Consolas", 13, "bold"),
            corner_radius=10, height=50,
            state="disabled",
            command=self._do_forward)
        self._forward_btn.pack(fill="x")

        # Progress bar
        self._prog_bar = ctk.CTkProgressBar(self._phase4, fg_color=BORDER,
                                            progress_color=ACCENT,
                                            corner_radius=4, height=4)
        self._prog_bar.pack(fill="x", pady=(8, 0))
        self._prog_bar.set(0)

        self._prog_lbl = ctk.CTkLabel(self._phase4, text="",
                                      font=ctk.CTkFont("Consolas", 9),
                                      text_color=MUTED)
        self._prog_lbl.pack(anchor="e")

        # ─ Log
        log_hdr = ctk.CTkFrame(scroll, fg_color="transparent")
        log_hdr.pack(fill="x", pady=(20, 4))
        ctk.CTkLabel(log_hdr, text="Activity Log",
                     font=ctk.CTkFont("Consolas", 11, "bold"),
                     text_color=MUTED).pack(side="left")
        ctk.CTkButton(log_hdr, text="Clear", width=60, height=26,
                      fg_color=BORDER, hover_color=CARD,
                      text_color=MUTED,
                      font=ctk.CTkFont("Consolas", 9),
                      corner_radius=6,
                      command=self._clear_log).pack(side="right")

        self._log_box = ctk.CTkTextbox(
            scroll, height=160,
            fg_color=SURFACE, border_color=BORDER, border_width=1,
            font=ctk.CTkFont("Consolas", 10),
            text_color=ACCENT, corner_radius=10,
            state="disabled")
        self._log_box.pack(fill="x")
        self._log_box.tag_config("ok",   foreground=ACCENT)
        self._log_box.tag_config("info", foreground=CYAN)
        self._log_box.tag_config("err",  foreground=WARN)
        self._log_box.tag_config("warn", foreground="#f0a500")
        self._log_box.tag_config("muted",foreground=MUTED)

        self._log("WA Forwarder v3.0 ready.", "info")
        self._log("Start with Phase 1 — click Launch & Scan QR.", "muted")

    def _make_section(self, parent, num, title):
        """Creates a numbered card section."""
        outer = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=12)
        outer.pack(fill="x", pady=(0, 14))

        # Phase header
        hrow = ctk.CTkFrame(outer, fg_color="transparent")
        hrow.pack(fill="x", padx=18, pady=(14, 10))
        badge = ctk.CTkLabel(hrow, text=num, width=28, height=28,
                             corner_radius=14,
                             fg_color=BORDER, text_color=MUTED,
                             font=ctk.CTkFont("Consolas", 12, "bold"))
        badge.pack(side="left")
        ctk.CTkLabel(hrow, text=f"  {title}",
                     font=ctk.CTkFont("Consolas", 13, "bold"),
                     text_color=TEXT).pack(side="left")

        body = ctk.CTkFrame(outer, fg_color="transparent")
        body.pack(fill="x", padx=18, pady=(0, 16))
        return body

    # ── Message box placeholder ───────────────────────────────────────────────

    def _msg_focus_in(self, e):
        if self._msg_placeholder:
            self._msg_box.delete("1.0", "end")
            self._msg_box.configure(text_color=TEXT)
            self._msg_placeholder = False

    def _msg_focus_out(self, e):
        if not self._msg_box.get("1.0", "end").strip():
            self._msg_box.insert("1.0", "Type your message here…")
            self._msg_box.configure(text_color=MUTED)
            self._msg_placeholder = True

    def _update_char(self, e=None):
        if self._msg_placeholder:
            self._char_lbl.configure(text="0 chars")
            return
        n = len(self._msg_box.get("1.0", "end").strip())
        self._char_lbl.configure(text=f"{n} chars")

    # ── Log ───────────────────────────────────────────────────────────────────

    def _log(self, msg, tag="ok"):
        def _do():
            self._log_box.configure(state="normal")
            self._log_box.insert("end", f"{msg}\n", tag)
            self._log_box.see("end")
            self._log_box.configure(state="disabled")
        self.after(0, _do)

    def _clear_log(self):
        self._log_box.configure(state="normal")
        self._log_box.delete("1.0", "end")
        self._log_box.configure(state="disabled")

    # ── Entity list ───────────────────────────────────────────────────────────

    def _on_chat_click(self, name, category):
        """TASK 2: Handle click - move between available and selected boxes."""
        if name in self._selected_targets:
            # Remove from selected
            del self._selected_targets[name]
            self._remove_selected_row(name)
        else:
            # Add to selected
            self._selected_targets[name] = category
            self._add_selected_row(name, category)
        self._update_counts()
        self._update_forward_button()

    def _add_selected_row(self, name, category):
        """Add a row to the selected targets box."""
        # Hide empty label if visible
        self._empty_selected_lbl.pack_forget()

        row = SelectedRow(self._selected_frame, name, category, self._on_remove_click)
        row.pack(fill="x", pady=2, padx=4)
        self._selected_rows.append((name, category, row))

    def _remove_selected_row(self, name):
        """Remove a row from the selected targets box."""
        for i, (n, cat, row) in enumerate(self._selected_rows):
            if n == name:
                row.destroy()
                self._selected_rows.pop(i)
                break
        # Show empty label if no selections
        if not self._selected_rows:
            self._empty_selected_lbl.pack(pady=40)

    def _on_remove_click(self, name):
        """Handle X button click - remove from selected."""
        if name in self._selected_targets:
            del self._selected_targets[name]
            self._remove_selected_row(name)
            self._update_counts()
            self._update_forward_button()

    def _update_counts(self):
        """Update both box counts."""
        left_count = sum(len(v) for v in self._entities.values())
        right_count = len(self._selected_targets)
        self._left_count_lbl.configure(text=f"{left_count} chats")
        self._right_count_lbl.configure(text=f"{right_count} selected")

    def _update_forward_button(self):
        """Enable/disable forward button based on selection."""
        if len(self._selected_targets) > 0 and self._connected:
            self._forward_btn.configure(state="normal",
                                        fg_color="#004d1a", text_color=WHITE,
                                        hover_color="#006622")
        else:
            self._forward_btn.configure(state="disabled",
                                        fg_color="#1a3322", text_color="#4a8a6a")

    def _populate_list(self):
        """Populate the available chats list (left box)."""
        for w in self._list_frame.winfo_children():
            w.destroy()
        self._all_rows.clear()

        total = sum(len(v) for v in self._entities.values())
        if total == 0:
            ctk.CTkLabel(self._list_frame,
                         text="No chats found. Try scrolling WhatsApp Web and scan again.",
                         font=ctk.CTkFont("Consolas", 10), text_color=MUTED
                         ).pack(pady=30)
            self._update_counts()
            return

        for cat in ("groups", "channels", "people"):
            items = self._entities[cat]
            if not items:
                continue
            cat_colors = {"people": CYAN, "groups": ACCENT, "channels": "#f0a500"}
            ctk.CTkLabel(self._list_frame,
                         text=cat.upper(),
                         font=ctk.CTkFont("Consolas", 9, "bold"),
                         text_color=cat_colors[cat]).pack(anchor="w", padx=8, pady=(10, 2))
            for name in items:
                row = EntityRow(self._list_frame, name, cat, self._on_chat_click)
                row.pack(fill="x", pady=2, padx=4)
                self._all_rows.append((name, cat, row))

        self._update_counts()

    def _filter_list(self):
        """Filter available chats based on search."""
        q = self._search_var.get().lower()
        visible_count = 0
        for name, cat, row in self._all_rows:
            if q in name.lower():
                row.pack(fill="x", pady=2, padx=4)
                visible_count += 1
            else:
                row.pack_forget()
        self._left_count_lbl.configure(text=f"{visible_count} shown")

    def _sel_all(self):
        """Select all visible (filtered) chats."""
        q = self._search_var.get().lower()
        for name, cat, row in self._all_rows:
            if q in name.lower():  # Only select visible
                if name not in self._selected_targets:
                    self._selected_targets[name] = cat
                    self._add_selected_row(name, cat)
        self._update_counts()
        self._update_forward_button()

    def _sel_none(self):
        """Deselect all chats."""
        self._selected_targets.clear()
        for w in self._selected_frame.winfo_children():
            w.destroy()
        self._selected_rows.clear()
        self._empty_selected_lbl.pack(pady=40)
        self._update_counts()
        self._update_forward_button()

    def _sel_groups(self):
        """Select only groups."""
        self._sel_none()
        for name, cat, _ in self._all_rows:
            if cat == "groups":
                self._selected_targets[name] = cat
                self._add_selected_row(name, cat)
        self._update_counts()
        self._update_forward_button()

    def _sel_channels(self):
        """Select only channels."""
        self._sel_none()
        for name, cat, _ in self._all_rows:
            if cat == "channels":
                self._selected_targets[name] = cat
                self._add_selected_row(name, cat)
        self._update_counts()
        self._update_forward_button()

    # ── Phase 1: Connect ──────────────────────────────────────────────────────

    def _do_connect(self):
        if not SELENIUM_OK:
            messagebox.showerror("Missing",
                "Install dependencies first:\n\n"
                "pip install selenium webdriver-manager customtkinter")
            return
        self._connect_btn.configure(state="disabled", text="  Launching browser…")
        self._log("─" * 40, "muted")

        def run():
            ok = launch_browser(self._log)
            if not ok:
                self.after(0, lambda: self._connect_btn.configure(
                    state="normal", text="⚡  Launch & Scan QR"))
                return
            loaded = wait_for_wa_loaded(self._log, timeout=120)
            if loaded:
                self._connected = True
                self.after(0, self._on_connected)
            else:
                self._log("Timed out waiting for WhatsApp.", "err")
                self._log("Delete 'wa_session' folder and retry.", "muted")
                self.after(0, lambda: self._connect_btn.configure(
                    state="normal", text="⚡  Launch & Scan QR"))

        threading.Thread(target=run, daemon=True).start()

    def _on_connected(self):
        self._status_badge.configure(text="  ONLINE  ",
                                     fg_color="#0a2a15", text_color=ACCENT)
        self._connect_btn.configure(text="✅  Connected",
                                    fg_color="#003d14", text_color=ACCENT,
                                    hover_color="#003d14", state="disabled")
        self._connect_info.configure(text="WhatsApp Web is connected. Proceed to Phase 2.")
        self._scan_btn.configure(state="normal",
                                 fg_color=ACCENT, hover_color=ACCENT_H,
                                 text_color="#000000")
        self._log("Connected! Proceed to Phase 2 — scan chats.", "ok")

    # ── Phase 2: Scan chats ───────────────────────────────────────────────────

    def _do_scan(self):
        self._scan_btn.configure(state="disabled", text="  Scanning…")
        self._log("─" * 40, "muted")

        def run():
            entities = scrape_chats(self._log)
            self._entities = entities
            total = sum(len(v) for v in entities.values())
            self.after(0, lambda: self._on_scan_done(entities, total))

        threading.Thread(target=run, daemon=True).start()

    def _on_scan_done(self, entities, total):
        for cat, lbl in self._stat_labels.items():
            lbl.configure(text=str(len(entities[cat])))
        self._populate_list()
        self._scan_btn.configure(state="normal", text="🔄  Re-scan Sidebar")
        if total == 0:
            self._log("No chats found. Scroll down in WhatsApp Web and re-scan.", "warn")
        else:
            self._log(f"Loaded {total} chats. Select targets in Phase 3.", "ok")

    # ── Phase 4: Forward ──────────────────────────────────────────────────────

    def _do_forward(self):
        # TASK 3: Execute using selected targets from right box
        if self._msg_placeholder:
            messagebox.showwarning("No message", "Please type a message first.")
            return
        msg = self._msg_box.get("1.0", "end").strip()
        if not msg:
            messagebox.showwarning("No message", "Please type a message first.")
            return

        # TASK 3: Get targets from the selected box (right side)
        targets = list(self._selected_targets.keys())
        if not targets:
            messagebox.showwarning("No targets", "Select at least one chat from the left box.")
            return

        # BAN-PROOFING: Warn about safe limits
        session_limit = min(
            SAFE_MODE_CONFIG["session_limit"],
            SAFE_MODE_CONFIG["daily_limit"]
        )
        if len(targets) > session_limit:
            confirm = messagebox.askyesno(
                "Safe Mode Warning",
                f"You're sending to {len(targets)} contacts.\n\n"
                f"Recommended limit: {session_limit} messages/session\n\n"
                f"This increases ban risk. Continue anyway?"
            )
            if not confirm:
                self._forward_btn.configure(state="normal", text="📤  Forward to Selected Targets")
                return

        self._forward_btn.configure(state="disabled", text="  Forwarding…")
        self._prog_bar.set(0)
        self._prog_lbl.configure(text=f"0 / {len(targets)}")
        self._log("─" * 40, "muted")
        self._log(f"Forwarding to {len(targets)} target(s)…", "info")

        def on_progress(done, total):
            self.after(0, lambda: [
                self._prog_bar.set(done / total),
                self._prog_lbl.configure(text=f"{done} / {total}")
            ])

        def on_done():
            self.after(0, lambda: [
                self._forward_btn.configure(
                    state="normal", text="📤  Forward to Selected Targets"),
                self._prog_lbl.configure(text="Done ✓")
            ])

        # TASK 3: Pass log function properly
        threading.Thread(
            target=run_forward,
            args=(msg, targets,
                  lambda m, t="ok": self._log(m, t),
                  on_progress, on_done),
            daemon=True
        ).start()


# ── Entry point ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
