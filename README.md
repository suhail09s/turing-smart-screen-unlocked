# Turing Smart Screen: Unlocked

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey.svg)](#platform-support)
[![Hardware](https://img.shields.io/badge/display-Turing%203.5%22%20USB%20LCD-orange.svg)](https://github.com/suhai09s/turing-smart-screen-unlocked)

A high-performance, vendor-free Python dashboard, cryptocurrency ticker, and animated GIF media player built specifically for the **Turing 3.5-inch USB LCD screen** (`USB35INCHIPSV2` / Revision A protocol).

The dashboard talks directly to the display over USB serial. It sends changed regions of each frame to reduce traffic and can run in the background without the vendor application.

## What's new

- **Redesigned Control Center and display pages.** Display, Rotation, Widgets, Appearance, and Sources each have their own section. The live preview stays visible and the USB pages share a consistent header.

- **Now Playing** shows artwork, title, player, and playback progress from Windows media sessions. Arabic titles support joined letters and mixed Arabic and English text.
- **Prayer Times** shows the five daily prayers and a countdown to the next one. Choose a city, country, calculation method, and Asr school in the Control Center.
- **Network widgets** show the app with the most visible TCP connections and a list of local listening ports. The **Network apps** preset puts these on the Custom page.
- **Windows release checks** run the test suite and generate USB-free previews for Python 3.11 and 3.12.

---

## 📸 Screen Gallery

| **System Overview** | **Crypto Spot Markets** | **Seinfeld TV Mode** |
|:---:|:---:|:---:|
| ![System Overview](docs/screenshots/dashboard-overview.png) | ![Crypto Ticker](docs/screenshots/dashboard-crypto.png) | ![Seinfeld Mode](docs/screenshots/dashboard-seinfeld.png) |

| **AI Quota & Usage** | **Custom Widget Cards** | **Landscape Crypto** |
|:---:|:---:|:---:|
| ![AI Usage](docs/screenshots/dashboard-ai.png) | ![Custom Cards](docs/screenshots/dashboard-custom.png) | ![Landscape Crypto](docs/screenshots/dashboard-crypto-landscape.png) |

| **Prayer Times** | **Now Playing** |
|:---:|:---:|
| ![Prayer times with sample data](docs/screenshots/dashboard-prayer.png) | ![Now playing with sample data](docs/screenshots/dashboard-media-landscape.png) |

Screenshots use sample data.

---

## ✨ Features

- **🔌 Direct Native USB Driver (`usb_display.py`)**  
  Communicates natively with the Turing 3.5" USB display (`VID 0x1A86`, `PID 0x5722`) via custom packet framing and vectorized RGB565 encoding. Completely bypasses vendor apps.

- **⚡ Partial Dirty-Rectangle Diffing**  
  Sends only changed regions after the first frame. Transfer size and animation speed depend on how much of the display changes.

- **📊 Comprehensive PC Telemetry**  
  - **Overview**: Real-time CPU usage with 70-sample sparkline history, CPU model detection, RAM usage, NVIDIA GPU metrics (load, temperature, power draw, and VRAM via NVML), disk space, and network rates.  
  - **Network**: Selected interface IP, negotiated link speed, live upload/download bandwidth, adapter status, and local TCP connection counters.  
  - **Processes**: Top 5 memory-consuming apps and top 3 CPU hogs.

- **🪙 Live Bitcoin & Ethereum Tracker (`crypto_tracker.py`)**  
  - Real-time spot prices from Binance (with CoinGecko automatic fallback).  
  - 24-hour percentage change with color badges, 24-hour high & low price markers, and visual progress bar showing current position in the daily trading range.  
  - Vector Bitcoin (`₿`) and 3D faceted Ethereum crystal emblems, paired with coin-branded backgrounds (dark amber for BTC, deep indigo for ETH).

- **🕌 Prayer times (`prayer_times.py`)**
  - Dedicated prayer page shows all five daily prayer times and highlights the next prayer with a live countdown in portrait or landscape.
  - Select a city and country in the Control Center and use the countdown widget on custom cards as well.
  - Choose a calculation method and Shafi/Hanafi Asr school. Timings are fetched in the background, cached, and use the location's timezone; the service notes that times may differ from local mosque schedules.
  - Add **Next prayer and time remaining** from the widget list, or load the **Prayer & PC** preset.

- **🎵 Now Playing media page**
  - Reads the active Windows media session for track/video title, artist, album, player, artwork, playback state, and timeline when the player publishes them.
  - Shows a large cover image, progress bar, and elapsed/total time in portrait and landscape layouts. In Control Center, select **Now playing** or include it in automatic page rotation.
  - Arabic titles are shaped and laid out right-to-left, including mixed Arabic and Latin text.
  - YouTube and other browser playback can appear when the browser exposes the tab as a Windows media session. The page shows a clear idle state if no app publishes one.

- **📺 Dedicated Seinfeld TV & Meme Player (`seinfeld_content.py`)**  
  - Built-in library of 10 handcrafted animated GIFs celebrating classic Seinfeld moments (*Soup Nazi, George's Lie, Kramer Door Slide, Vandelay Industries, Serenity Now, Festivus, Pretzels, The Reservation, Marine Biologist, and Newman*).  
  - Automatic cyclic playback every 8 seconds, manual joke skipping, and dynamic adaptation between portrait Monk's Diner TV framing and edge-to-edge landscape mode.  
  - **Extensible**: Simply drop any `.gif`, `.png`, or `.jpg` into `media/seinfeld/` and it will automatically enter the playlist.

- **🎨 Themes & Procedural Vector Icons (`theme_icons.py`)**  
  - Choose between **Midnight**, **Obsidian**, **Forest**, **Crimson**, **Cyberpunk**, **Crypto**, and the Marvel-inspired **Doctor Strange "Sanctum"** theme (featuring glowing mystic Tao Mandalas, Vishanti seal emblems, and Eldritch amber borders).  
  - High-resolution procedural vector icons rendered directly in Pillow.

- **🎛️ Desktop Control Center (`dashboard_control.py`)**  
  Full Tkinter GUI featuring:  
  - One-click page switching and automatic rotation checklist.  
  - Sliders for brightness, refresh interval, and rotation duration.  
  - Widget reordering for the customizable card layout.  
  - Live preview screen that mirrors the USB display in real time.  
  - Quick triggers: "Seinfeld TV", "Next Seinfeld Joke ⏩", "Refresh Crypto", and "Refresh AI".
  - Prayer location, calculation method, and Asr school settings.

- **🌙 Scheduled Night Sleep Mode**  
  Automatically sends display power-off commands during sleep hours (default 23:00 to 07:00) and wakes the screen up in the morning, extending panel life.

- **🪟 100% Windowless Background Operation**  
  Launches quietly in the background via `pythonw` with `CREATE_NO_WINDOW` flags and a Win32 Named Mutex single-instance lock—no annoying command prompt windows popping up.

---

## 🛠️ Hardware Requirements

- **Screen**: Turing 3.5-inch USB Type-C LCD Display (IPS V2 / Revision A).  
- **Identifier**: USB `VID: 0x1A86`, `PID: 0x5722` (`USB35INCHIPSV2`).  
- **Resolution**: 320 × 480 (Portrait) or 480 × 320 (Landscape).  

![Turing 3.5-inch USB LCD screen](docs/turing-35-inch-usb-display.png)

## Platform support

| Platform | Status |
| --- | --- |
| Windows 10 and 11 (64-bit) | Supported. Includes the `.cmd` launchers and Windows Now Playing integration. |

**macOS support is coming soon.**

---

## 🚀 Quick Start

### 1. Install on Windows

1. Download the **Windows runtime ZIP** from the [latest release](https://github.com/suhail09s/turing-smart-screen-unlocked/releases/latest) and extract it to a folder you can write to, such as Documents.
2. Install [64-bit Python](https://www.python.org/downloads/windows/) with Tkinter and add Python to PATH. Python 3.11 and 3.12 are tested.
3. Open PowerShell in the extracted folder and run:

```powershell
python --version
python -m pip install -r requirements.txt
```

If you prefer Git, clone the repository and run the same commands from its root.

### 2. Connect and start

1. Connect the screen with a USB data cable. Close UsbMonitor or any other app using the display.
2. Double-click **`Start Dashboard.cmd`**. On first launch, follow **Guided setup** to check detection, choose an orientation and layout, and select **Apply & start**.
3. To change the layout later, reopen the Control Center. Use **Display** to select a page, **Widgets** to choose cards, and **Sources** to configure prayer times and refresh data.

If the launcher does not open, run `python .\dashboard_control.py --start` in PowerShell to see any startup errors. To check the renderer without connecting USB, run `python .\pc_dashboard.py --preview`. Preview images are saved in `display-output/`.

### 3. Stopping the Dashboard

- Click **Stop display** inside the Desktop Control Center, or
- Double-click **`Stop Dashboard.cmd`**.  
*This releases the COM port cleanly so other applications can access the device.*

Your settings are saved in a local `dashboard-settings.json` file and excluded from Git. Runtime previews, logs, and caches are written to `display-output/`.

The live dashboard requests market prices from Binance or CoinGecko and sends the configured prayer city, country, and calculation settings to AlAdhan. The Codex cards use the installed, signed-in Codex client when available. Previews and status files can contain PC details and the current media title.

---

## 💻 CLI Usage

```powershell
# Run live dashboard continuously
python .\pc_dashboard.py

# Pin a specific page (overview, network, processes, ai, crypto, prayer, media, seinfeld, custom)
python .\pc_dashboard.py --page crypto
python .\pc_dashboard.py --page prayer
python .\pc_dashboard.py --page media
python .\pc_dashboard.py --page seinfeld

# Run for a bounded duration (e.g., 60 seconds)
python .\pc_dashboard.py --seconds 60

# Generate offline preview images without opening the USB port
python .\pc_dashboard.py --preview

# Test raw display commands or play a standalone GIF
python .\usb_display.py demo
python .\usb_display.py play .\media\seinfeld\01_soup_nazi.gif --seconds 15
```

---

## 📁 Project Architecture

```
turing-smart-screen-unlocked/
├── pc_dashboard.py          # Main daemon: sensors, rendering, partial-region diffing & USB stream
├── dashboard_control.py     # Desktop GUI Control Center & live preview mirror
├── seinfeld_content.py      # Seinfeld GIF engine, playlist manager & frame cache
├── crypto_tracker.py        # Real-time Bitcoin & Ethereum price collector (Binance + CoinGecko)
├── theme_icons.py           # Procedural vector icon system & Doctor Strange Sanctum emblems
├── dashboard_widgets.py     # Widget card engine, themes (Midnight, Sanctum, etc.) & presets
├── usb_display.py           # Native USB protocol driver for Turing 3.5" (Revision A)
├── ai_usage.py              # AI account usage & local token tracker
├── prayer_times.py          # Prayer schedule and offline cache
├── test_dashboard.py        # Automated tests
├── requirements.txt         # Python dependencies
├── Start Dashboard.cmd      # Windowless GUI launcher
├── Stop Dashboard.cmd       # Graceful USB release script
├── media/seinfeld/          # Curated suite of 10 animated Seinfeld GIFs
└── docs/screenshots/        # UI and page preview screenshots
```

---

## 🧪 Running Tests

A comprehensive unit test suite is included to verify rendering logic, partial diffing, themes, and media engines:

```powershell
python -m unittest -v test_dashboard
```

---

## ❓ Frequently Asked Questions

<details>
<summary><b>Q: Display error: Port is already open / Access is denied</b></summary>
Windows serial ports allow only one owner at a time. If the official vendor software (UsbMonitor) is running, close it. If another instance of the dashboard is active, run <code>Stop Dashboard.cmd</code> to release the port.
</details>

<details>
<summary><b>Q: How do I add my own GIFs or memes?</b></summary>
Place any <code>.gif</code>, <code>.png</code>, or <code>.jpg</code> file directly into the <code>media/seinfeld/</code> folder. The player will automatically detect it and include it in the rotation.
</details>

<details>
<summary><b>Q: Does this work in landscape mode?</b></summary>
Yes! Open the Desktop Control Center, select <b>Orientation: landscape</b>, and click <b>Apply &amp; start</b>. All layouts, crypto charts, and Seinfeld GIFs will automatically adapt to 480×320.
</details>

---

## 📄 License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for full details.
