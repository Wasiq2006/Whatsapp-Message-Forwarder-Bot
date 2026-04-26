# WA Forwarder v3.1

> **Automated WhatsApp bulk message forwarder with scheduling, direct search, and modern GUI.**

![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)
![Selenium](https://img.shields.io/badge/Selenium-4.x-green.svg)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-orange.svg)
![Version](https://img.shields.io/badge/Version-3.1-green.svg)

---

## ✨ What's New in v3.1

### 🎉 Major Features Added

- **📅 Message Scheduling** - Schedule messages to send at specific times automatically
- **🔍 Direct WhatsApp Search** - Find chats without pre-scanning (3-5 seconds!)
- **🎨 Improved Search UI** - Better feedback, no clutter, smart filtering
- **🔧 Production-Ready Code** - Better error handling, resource management, security

### 📊 Performance Improvements

- Search Speed: **60s → 5s** (12x faster!)
- Time to send 1 message: **2 min → 30s** (4x faster!)
- Pre-scan now optional (saves time for single chats)

---

## Features

### Core Functionality

- **Bulk Message Forwarding** - Send the same message to multiple contacts/groups/channels
- **Dual-Box Selection System** - Intuitive click-to-select UI with visual feedback
- **Auto Chat Detection** - Automatically scans and categorizes all your WhatsApp chats
- **Category Filtering** - Separate views for People, Groups, and Channels
- **📅 Message Scheduling** - Queue messages to send at exact times (HH:MM format)
- **🔍 Direct Search** - Find any chat without pre-scanning

### Anti-Detection (Ban-Proofing)

- **Variable Delays** - 8-25s between messages with exponential distribution
- **Message Variation** - Invisible Unicode characters prevent hash-based detection
- **Human Simulation** - Random scrolling and browsing behavior between sends
- **Warmup Period** - Slower delays for first 5 messages
- **Safe Mode Limits** - Configurable session/daily limits with warnings

### User Experience

- **Dark Modern UI** - CustomTkinter with WhatsApp-inspired color scheme
- **Real-time Progress** - Progress bar and live activity log
- **Smart Search & Filter** - Find specific chats instantly (with or without pre-scan)
- **Quick Select** - One-click select All/None/Groups/Channels
- **Session Persistence** - Stay logged in via saved Chrome profile
- **Better Error Handling** - Helpful messages for troubleshooting

---

## Screenshots

### Main Interface - Dual-Box Selection

![Screenshot 1](Ss1.png)

### In Action - Message Forwarding

![Screenshot 2](Ss2.png)

---

## Installation

### Prerequisites

- Python 3.8 or higher
- Google Chrome browser installed
- WhatsApp Web account (phone required for QR scan)

### Step 1: Clone or Download

```bash
git clone https://github.com/Wasiq2006/Whatsapp-Message-Forwarder-Bot.git
cd Whatsapp-Message-Forwarder-Bot
```

### Step 2: Install Dependencies

```bash
pip install customtkinter selenium webdriver-manager
```

### Step 3: Run the Application

```bash
python wa_forwarder_gui.py
```

---

## Usage Guide

### Phase 1: Connect to WhatsApp

1. Click **"⚡ Launch & Scan QR"**
2. Chrome browser will open with WhatsApp Web
3. Scan the QR code using your phone (WhatsApp → Linked Devices)
4. Wait for "Connected" status

### Phase 2: Detect Chats

1. Click **"🔍 Scan Sidebar for Chats"**
2. The scraper will read all chats from your sidebar
3. View counts: Contacts · Groups · Channels

### Phase 3: Select Targets

1. **Click** any chat in the **left box** to add it to **Selected Targets**
2. Click again (or press ✕) to remove
3. Use **Quick Select** buttons:
   - **All** - Select all visible chats
   - **None** - Deselect everything
   - **Groups** - Select only groups
   - **Channels** - Select only channels
4. Use the **search bar** to filter chats by name

### Phase 4: Message & Forward

1. Type your message in the text box
2. Click **"📤 Forward to Selected Targets"**
3. Watch real-time progress in the activity log
4. Wait for completion (do not close browser)

---

## Configuration

### Safe Mode Settings

Edit `SAFE_MODE_CONFIG` in the script to customize:

```python
SAFE_MODE_CONFIG = {
    "min_delay_between_messages": 8.0,      # Minimum delay (seconds)
    "max_delay_between_messages": 25.0,     # Maximum delay (seconds)
    "daily_limit": 30,                       # Max messages per day
    "session_limit": 15,                     # Max messages per session
    "warmup_count": 5,                       # Slow messages for first N
    "warmup_delay_multiplier": 2.0,          # Warmup delay multiplier
    "message_variation": True,               # Add invisible chars
    "human_actions_between": True,           # Random scrolling
}
```

---

## Project Structure

```
wa-forwarder/
├── wa_forwarder_gui.py    # Main application
├── wa_session/            # Auto-generated: Chrome session data
├── README.md              # This file
└── requirements.txt       # Python dependencies
```

---

## Safety & Warnings

### ⚠️ Ban Risk

This tool automates WhatsApp Web. While we've implemented anti-detection:

- **Low Risk:** < 20 messages/session
- **Medium Risk:** 20-50 messages/session
- **High Risk:** 50+ messages/session

### Best Practices

1. Start with small batches (5-10 messages)
2. Use longer delays for large campaigns
3. Don't send identical messages to hundreds
4. Avoid messaging users who haven't contacted you
5. Consider WhatsApp Business API for legitimate bulk needs

### Disclaimer

> This tool is for educational and personal use only. The authors are not responsible for any misuse or account suspensions. Use at your own risk. WhatsApp is a trademark of Meta Platforms, Inc.

---

## Troubleshooting

| Issue                  | Solution                                       |
| ---------------------- | ---------------------------------------------- |
| Browser won't open     | Ensure Chrome is installed and in PATH         |
| QR code not showing    | Delete `wa_session/` folder and retry          |
| Chat names not loading | Scroll WhatsApp sidebar manually, then re-scan |
| "Search box not found" | Make sure WhatsApp Web is fully loaded         |
| Messages not sending   | Check internet connection and WhatsApp status  |

---

## Dependencies

| Package             | Purpose                        |
| ------------------- | ------------------------------ |
| `customtkinter`     | Modern GUI framework           |
| `selenium`          | Browser automation             |
| `webdriver-manager` | Auto ChromeDriver installation |

---

## Version History

| Version | Changes                                                               |
| ------- | --------------------------------------------------------------------- |
| v3.1    | Message scheduling, direct search, improved UI, better error handling |
| v3.0    | Dual-box UI, fixed scraper, ban-proofing                              |
| v2.0    | CustomTkinter GUI, auto chat detection                                |
| v1.0    | Basic CLI forwarder                                                   |

---

## Quick Reference

### Schedule a Message

1. Check **"📅 Schedule Message"** checkbox
2. Enter time in **HH:MM** format (24-hour, e.g., 14:30)
3. Select target chats
4. Type your message
5. Click **"📅 Schedule Message"** button
6. ✅ Message will send automatically at that time

### Find a Chat Without Pre-scanning

1. Type chat name in search box (e.g., "Mom")
2. Click **"🔎 Search on WA"** button
3. WhatsApp opens and auto-selects the chat
4. Type message and send
5. ✅ Done in ~5 seconds!

---

## License

MIT License - Feel free to modify and distribute.

---

**Made with ❤️ for automation enthusiasts**
