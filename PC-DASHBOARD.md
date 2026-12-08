# Your USB PC dashboard

Windows is the supported platform. End-to-end operation on macOS is unverified. See the [platform support table](README.md#platform-support).

**Guided setup** opens on first launch. You can reopen it from the sidebar or from **Display → Help me choose a layout**. Check USB detection and orientation, choose a page or rotation, then review brightness and theme. The sample preview works while the display is disconnected. **Cancel** leaves your saved setup intact.

**Prayer times** starts with Makkah, Saudi Arabia. In **Sources** or Guided Setup, use **Check city** to fetch the five daily prayer times from AlAdhan, then select **Accept these times**. The check requires an internet connection. In **Sources**, accepting saves the prayer settings immediately.

**Custom widgets** lets you filter and sort the catalog and arrange two to eight cards. The sample preview follows their display order. Select **Continue** to review the layout before applying it.

Double-click **Start Dashboard.cmd** to open the desktop controls and start the display.
The dashboard continues when you close the controls. Open the launcher again to change settings.
Use **Stop / release USB** in the controls, or **Stop Dashboard.cmd**, to stop it.
Stopping releases the serial port after the current frame finishes. It leaves the last image visible.

## Pages and computer connections

Select the pages to rotate and their timing in the controls. Available pages:

- **Overview:** AMD Ryzen 9 9950X3D load and history, 16 cores / 32 threads, memory usage, RTX 3080 Ti load, GPU temperature, GPU power and VRAM, C: free space, and live network throughput.
- **Network:** selected adapter, local IPv4 address, negotiated link speed, download/upload rate, physical/VPN/virtual adapter states, and local established/listening TCP counts.
- **Apps:** the five largest readable processes by resident memory and the three highest CPU users. CPU values are normalized to the entire machine; the first sample has no process-usage interval and shows zero.

The PC pages include the computer name, time in Saudi Arabia, and uptime. The custom page can show any of these as selected widgets. Readings come from this PC through psutil, the CPU registry description, and the installed NVIDIA `nvidia-smi` command. GPU readings are refreshed every eight seconds, TCP counts every ten seconds. Network rates are per selected adapter and do not sum virtual adapters, avoiding double counting VPN traffic.

The default chooses an active Wi-Fi/Ethernet interface. You can select a VPN or virtual adapter explicitly. **Adapter ON** means its link is up; it does not prove internet access, VPN tunnel health, or remote reachability. TCP counts describe local sockets, not bandwidth or unique people/devices. Network collectors make no external probes. The optional AI usage reader connects to the signed-in Codex account through the installed app server.

## Desktop controls

Use **Display** to choose the content, page, orientation, brightness, refresh interval, and sleep schedule. **Rotation** selects the pages shown in Automatic rotation. **Sources** holds the network adapter, prayer location and calculation settings, and refresh actions.

For custom content, choose **Custom text** or **Image** under Display. Select **Dashboard pages** to return to the page picker. Press **Apply & start** to save and use the selected content. **Stop display** releases the USB port.
The live preview follows the most recent frame sent to USB.

Settings are saved in `dashboard-settings.json` and picked up on the next refresh. The worker automatically retries if the device is temporarily disconnected or its COM number changes. Only one dashboard worker can own the session. A stale preview is retained during reconnects and the controls show the error.

## Command line

From the repository root folder:

```powershell
# Live dashboard until Ctrl+C
python .\pc_dashboard.py

# Fix the page rather than rotating
python .\pc_dashboard.py --page network

# Bounded run for one minute
python .\pc_dashboard.py --seconds 60

# Generate all page previews without using USB (cached AI figures)
python .\pc_dashboard.py --preview

# Open only the controls
python .\dashboard_control.py

# Run the meaningful rendering/update checks
python .\test_dashboard.py
```

Stop the dashboard before using the original UsbMonitor app or `usb_display.py` directly; Windows serial ports have a single owner. The GUI's image/text controls share the worker and can switch without stopping it. CPU temperature is unavailable through the current collectors; it is not fabricated. Some process/network details can be inaccessible in restricted execution contexts and will be omitted or labeled unavailable. Normal desktop launch uses your Windows user's access.

## Files and validation

- `pc_dashboard.py`: collectors, portrait/landscape rendering, partial USB updates, reconnects, and worker lifecycle.
- `dashboard_control.py`: desktop controls and preview.
- `usb_display.py`: reusable display protocol; its fonts are now cached and empty image rectangles are rejected.
- `display-output/dashboard-status.json`: current state, errors, frame/byte counts, and last PC sample.
- `display-output/dashboard-live.png`: most recently sent image.
- `display-output/dashboard.log` and `dashboard-launch.log`: diagnostics.

Rendering tests verify that partial rectangles reconstruct the complete changed frame, unchanged frames send nothing, and all pages render with unavailable GPU/network/process details in both layouts. Static syntax checks and desktop-control initialization also passed. Physical USB validation is recorded in `display-output/dashboard-validation.json`.

The dashboard uses the existing Windows and NVIDIA interfaces; it does not load the vendor's HWiNFO/CPUID DLLs. Partial changes are sent as small rectangles rather than continuously transmitting 307 KB full frames. Portrait and landscape have separate native layouts, and the refresh interval accommodates the screen's limited transfer rate.

Collector reference: [psutil API documentation](https://psutil.io/).

## Customization and AI usage

Use **Widgets** to select and order up to eight cards or load a preset. Every selected card is displayed in list order. **Appearance** controls the screen theme, accent, Custom widgets title, and text scale. To pin **Custom widgets** or **Codex usage**, select it under Display. The dedicated Codex page shows quota, today, lifetime, streak, and clock cards. Custom cards also include local input, output, and cached-input counts.

**AI usage** reads `account/rateLimits/read` and `account/usage/read` from the installed Codex app server, using its existing login. It does not start model turns, consume earned resets, send messages, or extract authentication credentials. Figures refresh in a background thread every five minutes; **Refresh AI usage now** requests an earlier refresh. Network failures retain cached figures and show the error/age. The worker terminates its reader process when stopped.

Five-hour and weekly figures are **Codex quota windows for the signed-in ChatGPT account**. They are not a general ChatGPT message limit or an API token budget. Cards show remaining percentage and the next reset in your Windows local time. The sidebar shows used and remaining percentages.

Today uses the server's date bucket when available and falls back to **Local Codex / this PC**. Local counting uses token metadata in `~/.codex/sessions` and `archived_sessions`, with the Windows local date boundary. It deduplicates replayed counters and copied fork history. It is a partial local measure: it cannot include missing/deleted logs, other computers, or ordinary ChatGPT chats. Cached input is included in total/input counts; cached tokens and reasoning details must not be added again. No today value is inferred from yesterday. Server bucket timezone and update latency are not specified by the endpoint, so account and local daily figures may differ.

`ai_usage.py` collects and caches metrics; `codex_usage_client.py` performs bounded read-only app-server requests; `dashboard_widgets.py` contains selectable cards/themes/presets. `display-output/ai-usage.json` holds the local metrics cache.

Run `python -m unittest -v test_dashboard` for hardware-free checks.

Official integration reference: [Codex app-server account and usage APIs](https://learn.chatgpt.com/docs/app-server).
