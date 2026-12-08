# Direct control of your USB display

Device detected: USB VID `1A86`, PID `5722`, serial `USB35INCHIPSV2`, port `COM3`.
The controller discovers it by hardware identity, so it can follow a changed COM port.

The initial transfer completed successfully: one 320×480 frame, 307,200 RGB565 pixel bytes, about 1.2 seconds. You confirmed the physical screen displayed the correct text and red/green/blue/white blocks. A subsequent eight-second animation sent 30 frames using small rectangle updates, with all USB writes completing successfully; its individual frames were not separately visually confirmed.

## Use it

Open PowerShell in the repository root directory.
Close the original UsbMonitor application if it owns the serial port.

```powershell
# Identify the display without sending commands
python .\usb_display.py list

# Show the test card
python .\usb_display.py demo

# Show any PNG/JPEG/BMP image, fitted to the screen
python .\usb_display.py image 'C:\path\picture.png'

# Landscape with a picture cropped to fill the screen
python .\usb_display.py --orientation landscape image 'C:\path\picture.png' --fit cover

# Display custom text; literal \n makes a new line
python .\usb_display.py text 'Hello from USB!\nWe control every pixel.'

# Demonstrate live updates for ten seconds
python .\usb_display.py animate --seconds 10

# Play animated GIF/WebP frames for thirty seconds
python .\usb_display.py play 'C:\path\animation.gif' --seconds 30

# Render a preview without accessing the hardware
python .\usb_display.py --preview demo
```

Global options go before the action. `--brightness 0..100` applies on connection.
Orientations are `portrait`, `reverse-portrait`, `landscape`, and `reverse-landscape`.
Image fitting can be `contain`, `cover`, or `stretch`. Ctrl+C stops playback and closes the port.
Last rendered preview and transfer record are in `display-output`.

## From your own code

```python
from usb_display import Display
from PIL import Image, ImageDraw

canvas = Image.new('RGB', (320, 480), 'navy')
ImageDraw.Draw(canvas).text((20, 30), 'Anything we want', fill='white')
with Display() as screen:
    screen.initialize(brightness=65)
    screen.image(canvas)
    # Small rectangle updates also work; x/y locate them on the screen.
    screen.image(Image.new('RGB', (50, 50), 'red'), x=100, y=100)
```

Text, charts, dashboards, artwork, and animation all become pixels before transmission. The theme format and UI limits in the vendor software do not constrain this route. It operates through the existing device display protocol; it does not replace firmware or turn the device into a Windows HDMI monitor.

The known limits are screen resolution, RGB565 color depth, USB transfer speed, and exclusive serial-port ownership. Full-frame animation may be slow; updating small rectangles is more efficient. The initial 1.2-second measurement includes settings and rendering and is not a sustained frame-rate benchmark. No firmware or flash-write commands are used. Reopening the original app can redraw its own theme.

## Evidence and protocol

The six-byte rectangle header and command `0xC5` were independently recovered from the supplied program. Orientation and little-endian RGB565 were cross-checked against the [upstream Rev A implementation](https://github.com/mathoudebine/turing-smart-screen-python/blob/main/library/lcd/lcd_comm_rev_a.py). The new controller implements these protocol facts independently and does not import that project.

The device receives volatile orientation (`121`), screen-on (`109`), brightness (`110`), and bitmap (`197`) commands. Image bytes are RGB565, little endian, transmitted in chunks. The matching serial number and VID/PID are required before the controller opens a port, avoiding unrelated serial devices.

Install the controller dependencies with `python -m pip install -r requirements.txt`. The controller uses pySerial to open the display and Pillow to prepare images.
