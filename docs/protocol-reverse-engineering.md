# UsbMonitor: Static Protocol Reverse-Engineering Notes

Inspected on 2026-10-11 from official vendor UsbMonitor release (`0128158 35inchENG`).
The supplied program and DLLs were statically analyzed to recover the wire protocol.

## What it is

This is the Turing/TURZX 3.5-inch USB screen controller. The bundled guide names the device, and the executable contains `USB35INCH`, `USB24INCH`, and a TURZX update-page string. Its job is to collect PC measurements, combine them with a selected theme, and send display commands and image data over a USB serial connection.

The program is a 64-bit managed PE containing .NET intermediate language (CIL). It references Windows Forms, System.Drawing, System.Management, NAudio, and a Task Scheduler wrapper. The file version is 2.2.1.0; the assembly is `usb_hid`, version 1.0.0.0. Its metadata specifies CLR `v4.0.30319`; the bundled help refers to .NET Framework 4.5.

Executable SHA-256: `6cd51f19c28c659bec09c366c3669d0a072be7ae7be5fc28660674a01db0dfc9`.

## Architecture & Shipped Files

```mermaid
flowchart LR
  A[Hardware Sensors: CPU / RAM / GPU] --> B[Measurements & Telemetry]
  C[Theme Config & Icons] --> D[Canvas Rendering / Pillow]
  B --> D
  D --> F[Dirty Rectangles & RGB565 Bytes]
  F --> G[COM Port over USB CDC Serial]
  G --> H[320x480 IPS LCD Screen]
```

| Shipped File | Role |
|---|---|
| `UsbMonitor.exe` | Managed UI, settings, themes, rendering, serial commands |
| `msvcr120d.dll` | Version resource identifies HWiNFO32 Client Library 7.37.0.0; x64 PE with UPX0/UPX1 sections |
| `msvcp140_1d.dll` | Version resource identifies CPUID SDK 1.2.6.3 |
| `Driver/usbser/cdc.inf` | USB CDC serial driver definition using standard Windows `usbser.sys` |

## Communication Recovered from the Code

Method token `0x06000172` at RVA `0x27458` constructs and opens a serial port with:

- Baud rate 115200, 8 data bits, one stop bit, no parity.
- DTR and RTS enabled; read timeout 1000 ms.
- Port discovery through WMI query `select * from Win32_SerialPort`, with `PNPDeviceID` and `DeviceID` checks (`VID=0x1A86, PID=0x5722`).

Method `0x06000175` selects 320×480 or 480×320 dimensions. The shared packet constructor, `0x0600017e` at RVA `0x28154`, packs four coordinate values and a command into six bytes:

```python
def packet(command, x=0, y=0, right=0, bottom=0):
    if any(not 0 <= v <= 1023 for v in (x, y, right, bottom)):
        raise ValueError('Coordinates must fit in ten bits')
    return bytes((x >> 2, ((x & 3) << 6) | (y >> 4),
                  ((y & 15) << 4) | (right >> 6),
                  ((right & 63) << 2) | (bottom >> 8), bottom & 255, command))
```

### Command Encodings
- `0x65`: Screen clear
- `0x66`: Display orientation / rotation
- `0x67`: Rectangle bitmap pixel payload write
- `0x68`: Backlight brightness level (`0` to `100`)
- `0x69`: Display power control (`0` = off, `1` = on)
