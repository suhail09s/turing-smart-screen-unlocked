"""Direct, display-only controller for USB35INCHIPSV2. No vendor software needed.

Protocol independently recovered from UsbMonitor CIL and cross-checked against
https://github.com/mathoudebine/turing-smart-screen-python/blob/main/library/lcd/lcd_comm_rev_a.py
"""
from pathlib import Path
import argparse
import json
import os
import struct
import sys
import time
from functools import lru_cache

import serial
from serial.tools import list_ports
from PIL import Image, ImageDraw, ImageFont, ImageOps

ORIENTATIONS = {'portrait': 0, 'reverse-portrait': 1, 'landscape': 2, 'reverse-landscape': 3}

def discover():
    return [p for p in list_ports.comports() if p.vid == 0x1A86 and p.pid == 0x5722
            and p.serial_number == 'USB35INCHIPSV2']

def packet(command, x=0, y=0, right=0, bottom=0):
    if any(not 0 <= v <= 1023 for v in (x, y, right, bottom)):
        raise ValueError('Coordinates must fit in ten bits')
    return bytes((x >> 2, ((x & 3) << 6) | (y >> 4),
                  ((y & 15) << 4) | (right >> 6),
                  ((right & 63) << 2) | (bottom >> 8), bottom & 255, command))

try:
    import numpy as np
    _HAS_NUMPY = True
except ImportError:
    _HAS_NUMPY = False

def rgb565(image):
    """Convert a PIL RGB Image into 16-bit little-endian RGB565 bytes.
    Uses vectorized NumPy when available (~1.5ms for 320x480), with a pure-Python fallback.
    """
    if _HAS_NUMPY:
        rgb = image.convert('RGB')
        arr = np.asarray(rgb, dtype=np.uint16)
        r = (arr[..., 0] >> 3) << 11
        g = (arr[..., 1] >> 2) << 5
        b = arr[..., 2] >> 3
        return (r | g | b).astype('<u2').tobytes()

    result = bytearray(image.width * image.height * 2)
    rgb = image.convert('RGB')
    pixels = rgb.get_flattened_data() if hasattr(rgb, 'get_flattened_data') else rgb.getdata()
    for i, (r, g, b) in enumerate(pixels):
        struct.pack_into('<H', result, i * 2, ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))
    return result

class Display:
    def __init__(self, port=None, orientation='portrait'):
        candidates = discover()
        if port:
            candidates = [p for p in candidates if p.device.lower() == port.lower()]
        if len(candidates) != 1:
            raise RuntimeError(f'Expected one USB35INCHIPSV2 display, found {len(candidates)}')
        self.device = candidates[0]
        self.width, self.height = (320, 480) if ORIENTATIONS[orientation] < 2 else (480, 320)
        self.serial = serial.Serial(self.device.device, 115200, timeout=0.5, write_timeout=15)
        try:
            self.serial.dtr = True
            self.serial.rts = True
            self.serial.reset_input_buffer()
        except Exception:
            self.serial.close()
            raise
        self.orientation = orientation

    def __enter__(self): return self
    def __exit__(self, *args): self.serial.close()

    def write(self, data):
        sent = self.serial.write(data)
        if sent != len(data): raise IOError(f'Short write: {sent}/{len(data)}')

    def initialize(self, brightness=65):
        # Volatile settings only; no reset, firmware, flash, or device-memory commands.
        config = bytearray(16)
        config[5] = 121
        config[6] = 100 + ORIENTATIONS[self.orientation]
        config[7:11] = struct.pack('>HH', self.width, self.height)
        self.write(config)
        time.sleep(0.03)
        self.write(packet(109))
        self.brightness(brightness)

    def brightness(self, percent):
        if not 0 <= percent <= 100: raise ValueError('Brightness must be 0..100')
        self.write(packet(110, int(255 - percent * 255 / 100)))

    def display_power(self, on=True):
        """Turn display on (command 109) or off (command 108) for power saving/night mode."""
        self.write(packet(109 if on else 108))

    def image(self, image, x=0, y=0):
        if image.width < 1 or image.height < 1 or x < 0 or y < 0 or x + image.width > self.width or y + image.height > self.height:
            raise ValueError('Image rectangle lies outside the display')
        data = rgb565(image)
        self.write(packet(197, x, y, x + image.width - 1, y + image.height - 1))
        for start in range(0, len(data), self.width * 8):
            self.write(data[start:start + self.width * 8])
        self.serial.flush()
        return len(data)

@lru_cache(maxsize=32)
def font(size):
    candidates = (
        Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / 'segoeui.ttf',
        Path('/System/Library/Fonts/Supplemental/Arial.ttf'),
        'DejaVuSans.ttf',
    )
    for path in candidates:
        try:
            # The dashboard already shapes and reorders Arabic before drawing.
            return ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.BASIC)
        except OSError:
            continue
    return ImageFont.load_default(size=size)

def demo(size):
    w, h = size
    im = Image.new('RGB', size, '#10192a')
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), outline='#21dfb2', width=4)
    d.text((20, 22), 'DIRECT USB', font=font(32), fill='white')
    d.text((20, 64), 'DISPLAY CONTROL', font=font(22), fill='#21dfb2')
    d.text((20, 113), 'Your screen. Your pixels.', font=font(20), fill='white')
    for i, color in enumerate(['#ff0000', '#00ff00', '#0000ff', '#ffffff']):
        left = 20 + i * (w - 40) // 4
        right = 20 + (i + 1) * (w - 40) // 4 - 1
        d.rectangle((left, h // 2 - 20, right, h // 2 + 50), fill=color)
    d.text((20, h - 123), 'NO VENDOR APP', font=font(23), fill='white')
    d.text((20, h - 85), f'{w} x {h}  /  RGB565', font=font(19), fill='#a5b6d1')
    d.text((20, h - 49), 'Arbitrary images + text', font=font(19), fill='#a5b6d1')
    return im

def fitted_image(source, size, mode='contain'):
    source = ImageOps.exif_transpose(source).convert('RGB')
    if mode == 'cover': return ImageOps.fit(source, size)
    if mode == 'stretch': return source.resize(size)
    fitted = ImageOps.contain(source, size)
    im = Image.new('RGB', size)
    im.paste(fitted, ((size[0]-fitted.width)//2, (size[1]-fitted.height)//2))
    return im

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', help='Optional COM port; must match the identified display')
    parser.add_argument('--orientation', choices=ORIENTATIONS, default='portrait')
    parser.add_argument('--brightness', type=int, choices=range(101), metavar='0..100', default=65)
    parser.add_argument('--preview', action='store_true', help='Render without opening USB')
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('list')
    sub.add_parser('demo')
    image_parser = sub.add_parser('image')
    image_parser.add_argument('path', type=Path)
    image_parser.add_argument('--fit', choices=['contain', 'cover', 'stretch'], default='contain')
    text_parser = sub.add_parser('text')
    text_parser.add_argument('message')
    text_parser.add_argument('--size', type=int, default=26)
    animation_parser = sub.add_parser('animate')
    animation_parser.add_argument('--seconds', type=float, default=10)
    play_parser = sub.add_parser('play', help='Play a GIF/WebP animation for a bounded time')
    play_parser.add_argument('path', type=Path)
    play_parser.add_argument('--seconds', type=float, default=30)
    if len(sys.argv) == 1: parser.print_help(); return
    args = parser.parse_args()
    if args.action == 'list':
        print(json.dumps([{'port':p.device,'vid':p.vid,'pid':p.pid,'serial':p.serial_number,
                           'description':p.description} for p in discover()], indent=2)); return
    size = (320, 480) if ORIENTATIONS[args.orientation] < 2 else (480, 320)
    if args.action in ('demo', 'animate'): im = demo(size)
    elif args.action in ('image', 'play'):
        with Image.open(args.path) as source:
            im = fitted_image(source, size, getattr(args, 'fit', 'contain'))
    else:
        im = Image.new('RGB', size, '#10192a')
        ImageDraw.Draw(im).multiline_text((16, 20), args.message.replace('\\n', '\n'),
                                         font=font(args.size), fill='white', spacing=10)
    out = Path(__file__).parent / 'display-output'
    out.mkdir(exist_ok=True)
    preview = out / 'last-frame.png'
    im.save(preview)
    if args.preview: print(f'Preview: {preview}'); return
    with Display(args.port, args.orientation) as lcd:
        started = time.monotonic()
        lcd.initialize(args.brightness)
        count = lcd.image(im)
        frames = 1
        if args.action == 'play':
            with Image.open(args.path) as animation:
                if getattr(animation, 'n_frames', 1) > 1:
                    stop = time.monotonic() + min(max(args.seconds, 0), 3600)
                    index = 1
                    while time.monotonic() < stop:
                        animation.seek(index % animation.n_frames)
                        duration = max(animation.info.get('duration', 100) / 1000, 0.05)
                        im = fitted_image(animation, size)
                        frame_start = time.monotonic()
                        count += lcd.image(im)
                        time.sleep(max(0, duration - (time.monotonic()-frame_start)))
                        frames += 1
                        index += 1
                    im.save(preview)
        if args.action == 'animate':
            animation_start = time.monotonic()
            while time.monotonic() - animation_start < min(max(args.seconds, 0), 120):
                patch = Image.new('RGB', (size[0]-40, 36), '#10192a')
                d = ImageDraw.Draw(patch)
                elapsed = time.monotonic() - animation_start
                d.text((0, 0), f'LIVE  {elapsed:05.1f}s   frame {frames}', font=font(19), fill='#21dfb2')
                count += lcd.image(patch, 20, size[1]-170)
                im.paste(patch, (20,size[1]-170))
                frames += 1
                time.sleep(0.2)
            im.save(preview)
        result = {'device':lcd.device.device,'serial':lcd.device.serial_number,
                  'orientation':args.orientation,'size':size,'frames':frames,
                  'pixel_bytes_written':count,'seconds':round(time.monotonic()-started,3),
                  'preview':str(preview),'verification':'USB writes completed; visual confirmation required'}
        (out/'last-transfer.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
        print(json.dumps(result,indent=2))

if __name__ == '__main__':
    try: main()
    except (serial.SerialException, RuntimeError, ValueError, OSError) as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)
