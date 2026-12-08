"""Seinfeld GIF and Meme Engine for Turing USB Display.

Provides animated GIF playback, meme cycling, and default Seinfeld meme generation
featuring iconic quotes, scenes, and Monk's Diner aesthetics.
"""
from pathlib import Path
import math
import sys
import time
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).parent
MEDIA_DIR = ROOT / 'media' / 'seinfeld'

# Authentic Seinfeld / Monk's Diner color palette
DINER_BG = '#0b1220'
SEINFELD_YELLOW = '#f5c518'
SEINFELD_RED = '#d92525'
SEINFELD_BLUE = '#1a365d'
TEXT_WHITE = '#ffffff'
TEXT_MUTED = '#94a3b8'

def get_font(size=16):
    font_path = Path('C:/Windows/Fonts/segoeui.ttf')
    if font_path.exists():
        try:
            return ImageFont.truetype(str(font_path), size)
        except Exception:
            pass
    return ImageFont.load_default()

def get_bold_font(size=16):
    for name in ['segoeuib.ttf', 'arialbd.ttf', 'segoeui.ttf']:
        font_path = Path(f'C:/Windows/Fonts/{name}')
        if font_path.exists():
            try:
                return ImageFont.truetype(str(font_path), size)
            except Exception:
                pass
    return get_font(size)

# ---------------------------------------------------------------------------
# Generator functions for iconic Seinfeld animated memes (480x320)
# ---------------------------------------------------------------------------

def create_01_soup_nazi(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#0e1626')
        d = ImageDraw.Draw(im)
        # Border
        d.rectangle((4, 4, w - 5, h - 5), outline=SEINFELD_RED, width=3)
        # Header banner
        d.rectangle((10, 10, w - 10, 50), fill='#1e293b')
        d.text((22, 16), "MONK'S SOUP COUNTER • 55TH STREET", font=get_bold_font(16), fill=SEINFELD_YELLOW)
        d.text((w - 110, 18), "EST. 1989", font=get_font(13), fill=TEXT_MUTED)

        # Animated steaming soup bowl
        soup_cx, soup_cy = w // 2, 125
        # Bowl body and rim
        d.ellipse((soup_cx - 65, soup_cy + 15, soup_cx + 65, soup_cy + 65), fill='#7c2d12', outline=SEINFELD_YELLOW, width=2)
        d.ellipse((soup_cx - 60, soup_cy + 8, soup_cx + 60, soup_cy + 40), fill='#b45309')
        d.ellipse((soup_cx - 45, soup_cy + 14, soup_cx + 45, soup_cy + 32), fill='#d97706')

        # Rising steam waves
        t = i / num_frames
        for s_idx in [-35, -10, 15, 38]:
            steam_pts = []
            for y_step in range(9):
                sy = soup_cy - y_step * 8
                phase = (t + y_step * 0.14 + s_idx * 0.05) * math.pi * 2
                sx = soup_cx + s_idx + int(12 * math.sin(phase))
                steam_pts.append((sx, sy))
            if len(steam_pts) > 1:
                d.line(steam_pts, fill='#cbd5e1', width=2)

        # Punchline stamp: "NO SOUP FOR YOU!"
        stamp_pulsing = (i % 4 < 2)
        stamp_size = 34 if stamp_pulsing else 32
        f_stamp = get_bold_font(stamp_size)
        txt = "NO SOUP FOR YOU!"
        bbox = d.textbbox((0, 0), txt, font=f_stamp)
        tw = bbox[2] - bbox[0]
        stamp_y = h - 112
        stamp_rect = ((w - tw) // 2 - 16, stamp_y - 6, (w + tw) // 2 + 16, stamp_y + 44)
        d.rounded_rectangle(stamp_rect, radius=8, fill=SEINFELD_RED)
        d.text(((w - tw) // 2, stamp_y), txt, font=f_stamp, fill=TEXT_WHITE)

        # Subtitle
        sub = "ONE YEAR! • NEXT!"
        f_sub = get_bold_font(18)
        s_bbox = d.textbbox((0, 0), sub, font=f_sub)
        d.text(((w - (s_bbox[2] - s_bbox[0])) // 2, h - 52), sub, font=f_sub, fill=SEINFELD_YELLOW)
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=120, loop=0)

def create_02_george_lie(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 18
    for i in range(num_frames):
        im = Image.new('RGB', size, '#1c1917')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#d97706', width=3)

        # Character badge
        d.rounded_rectangle((20, 14, 270, 50), radius=6, fill='#78350f')
        d.text((32, 20), "GEORGE COSTANZA", font=get_bold_font(18), fill=SEINFELD_YELLOW)

        # Signature tortoiseshell round glasses
        gx, gy = w // 2, 85
        d.ellipse((gx - 55, gy - 20, gx - 10, gy + 20), outline='#f59e0b', width=3)
        d.ellipse((gx + 10, gy - 20, gx + 55, gy + 20), outline='#f59e0b', width=3)
        d.line((gx - 10, gy - 5, gx + 10, gy - 5), fill='#f59e0b', width=3)
        d.line((gx - 55, gy, gx - 85, gy - 8), fill='#f59e0b', width=2)
        d.line((gx + 55, gy, gx + 85, gy - 8), fill='#f59e0b', width=2)

        # Typewriter reveal effect
        quote = "Jerry, just remember...\nIt's not a lie\nif you believe it."
        total_len = len(quote)
        chars_to_show = min(total_len, max(12, int((i + 1) / (num_frames - 3) * total_len))) if i < num_frames - 2 else total_len
        visible_text = quote[:chars_to_show]
        if i % 2 == 0 and chars_to_show < total_len:
            visible_text += "▌"

        d.rounded_rectangle((30, 125, w - 30, h - 35), radius=10, fill='#2d261e', outline='#92400e', width=2)
        d.multiline_text((48, 138), visible_text, font=get_bold_font(23), fill=TEXT_WHITE, spacing=7)
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=150, loop=0)

def create_03_kramer_giddyup(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#0b132b')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#38bdf8', width=3)

        # Header badge
        d.rounded_rectangle((16, 14, 280, 50), radius=6, fill='#1c2541')
        d.text((28, 20), "COSMO KRAMER • APT 5B", font=get_bold_font(18), fill='#38bdf8')

        # Sliding door animation
        door_x = 35 + int(25 * math.sin(i / num_frames * math.pi))
        d.rectangle((door_x, 65, door_x + 90, h - 30), fill='#3a506b', outline='#5bc0be', width=2)
        d.ellipse((door_x + 72, (65 + h - 30) // 2, door_x + 80, (65 + h - 30) // 2 + 8), fill='#ffd166')

        # Kramer hair silhouette busting through door
        hair_x = door_x + 105
        hair_y = 95
        hair_pts = [
            (hair_x, hair_y + 45), (hair_x - 10, hair_y + 15),
            (hair_x - 5, hair_y - 15), (hair_x + 15, hair_y - 35),
            (hair_x + 35, hair_y - 45), (hair_x + 55, hair_y - 20),
            (hair_x + 65, hair_y + 10), (hair_x + 50, hair_y + 45)
        ]
        d.polygon(hair_pts, fill='#000000', outline='#ffd166')
        d.ellipse((hair_x + 5, hair_y + 20, hair_x + 45, hair_y + 60), fill='#fed7aa')

        # Giant "GIDDY UP!"
        gu_size = 36 if (i % 2 == 0) else 38
        d.text((260, 92), "GIDDY UP!", font=get_bold_font(gu_size), fill=SEINFELD_YELLOW)

        # Cycling quotes
        quotes = [
            "I'm out there, Jerry!",
            "And I'm LOVING every minute of it!",
            "Levels, Jerry! All levels!"
        ]
        q_idx = (i // 5) % len(quotes)
        d.text((260, 160), quotes[q_idx], font=get_bold_font(16), fill=TEXT_WHITE)
        d.text((260, 200), "Look at me... I'm a fancy boy!", font=get_font(14), fill='#94a3b8')
        d.text((260, 240), "★ Cosmo's Coffee Table Book ★", font=get_font(12), fill='#38bdf8')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=130, loop=0)

def create_04_vandelay_industries(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#141b2d')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#3b82f6', width=3)

        # Letterhead banner
        d.rectangle((10, 10, w - 10, 56), fill='#1e293b')
        d.text((22, 16), "VANDELAY INDUSTRIES", font=get_bold_font(22), fill=SEINFELD_YELLOW)
        d.text((22, 40), "LATEX IMPORTERS & EXPORTERS • NEW YORK", font=get_font(11), fill='#94a3b8')

        # Animated ringing rotary phone graphic
        shake = int(4 * math.sin(i * 1.5))
        px, py = 85 + shake, 135
        # Phone base
        d.rectangle((px - 35, py, px + 35, py + 36), fill='#334155', outline='#64748b', width=2)
        # Rotary dial
        d.ellipse((px - 14, py + 6, px + 14, py + 30), outline='#f1f5f9', width=2)
        # Receiver
        d.rounded_rectangle((px - 45, py - 18, px + 45, py - 5), radius=6, fill='#475569', outline='#94a3b8')
        # Ring sound waves
        if i % 2 == 0:
            d.arc((px - 60, py - 32, px - 35, py + 8), 120, 240, fill=SEINFELD_YELLOW, width=2)
            d.arc((px + 35, py - 32, px + 60, py + 8), 300, 60, fill=SEINFELD_YELLOW, width=2)

        # Right side: Dialogue
        d.rounded_rectangle((165, 80, w - 18, h - 25), radius=8, fill='#1e293b', outline='#475569')
        d.text((180, 92), "GEORGE COSTANZA (PANICKED):", font=get_bold_font(14), fill='#f87171')
        d.text((180, 118), '"SAY VANDELAY!!', font=get_bold_font(22), fill=TEXT_WHITE)
        d.text((180, 146), ' SAY VANDELAY INDUSTRIES!!"', font=get_bold_font(22), fill=SEINFELD_YELLOW)
        d.line((180, 185, w - 35, 185), fill='#334155', width=1)
        d.text((180, 198), "JERRY AT THE COUNTER:", font=get_bold_font(13), fill='#60a5fa')
        d.text((180, 220), '"And you want to be my latex salesman?"', font=get_font(15), fill=TEXT_WHITE)
        d.text((180, 255), "Kel Varnsen / H.E. Pennypacker", font=get_font(12), fill='#94a3b8')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=140, loop=0)

def create_05_serenity_now(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#1a0a0d')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#dc2626', width=3)

        # Header
        d.rectangle((10, 10, w - 10, 48), fill='#2d0f14')
        d.text((20, 16), "FRANK COSTANZA'S HYPERTENSION CLINIC", font=get_bold_font(16), fill='#fca5a5')

        # Expanding concentric acoustic shockwaves
        cx, cy = w // 2, 125
        for wave_idx in range(4):
            r = int(((i * 6 + wave_idx * 30) % 130) + 20)
            alpha_col = '#ef4444' if wave_idx % 2 == 0 else '#f97316'
            d.ellipse((cx - r, cy - r // 2, cx + r, cy + r // 2), outline=alpha_col, width=2)

        # Center megaphone/Frank head silhouette
        d.ellipse((cx - 24, cy - 24, cx + 24, cy + 24), fill='#7f1d1d', outline='#fca5a5', width=2)
        d.polygon([(cx - 8, cy - 12), (cx + 12, cy - 20), (cx + 12, cy + 20), (cx - 8, cy + 12)], fill='#ef4444')

        # Flashing text
        txt_col = SEINFELD_YELLOW if (i % 2 == 0) else TEXT_WHITE
        f_main = get_bold_font(34)
        t_box = d.textbbox((0, 0), "SERENITY NOW!", font=f_main)
        d.text(((w - (t_box[2] - t_box[0])) // 2, 185), "SERENITY NOW!", font=f_main, fill=txt_col)

        # Lloyd Braun quote
        sub = "Serenity now... Insanity later."
        f_sub = get_bold_font(18)
        s_box = d.textbbox((0, 0), sub, font=f_sub)
        d.text(((w - (s_box[2] - s_box[0])) // 2, 235), sub, font=f_sub, fill='#f87171')
        d.text((w // 2 - 130, 275), "Lloyd Braun: The man is in a sanatorium!", font=get_font(13), fill='#94a3b8')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=125, loop=0)

def create_06_festivus(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#091528')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#38bdf8', width=3)

        # Header banner
        d.rectangle((10, 10, w - 10, 52), fill='#172554')
        d.text((20, 16), "DECEMBER 23 • A FESTIVUS CELEBRATION", font=get_bold_font(16), fill='#93c5fd')

        # The Aluminum Pole on the left
        pole_x = 75
        # Pole shadow / base
        d.rectangle((pole_x - 30, h - 35, pole_x + 30, h - 22), fill='#475569')
        # Aluminum pole with high strength-to-weight ratio
        d.rectangle((pole_x - 6, 65, pole_x + 6, h - 35), fill='#cbd5e1', outline='#f8fafc', width=1)
        # Animated glint shining along the pole
        glint_y = 75 + int((i / num_frames) * (h - 130))
        d.ellipse((pole_x - 10, glint_y - 6, pole_x + 10, glint_y + 6), fill='#ffffff')

        # Main slogans on the right
        d.text((140, 72), "A FESTIVUS FOR", font=get_bold_font(24), fill=TEXT_WHITE)
        d.text((140, 102), "THE REST OF US!", font=get_bold_font(30), fill=SEINFELD_YELLOW)

        # Two traditions badges
        trad_step = (i // 4) % 2
        col1 = '#dc2626' if trad_step == 0 else '#1e293b'
        col2 = '#2563eb' if trad_step == 1 else '#1e293b'
        d.rounded_rectangle((140, 155, 450, 195), radius=6, fill=col1)
        d.text((150, 165), "1. AIRING OF GRIEVANCES", font=get_bold_font(15), fill=TEXT_WHITE)
        d.text((150, 204), '"I got a lot of problems with you people!"', font=get_font(14), fill='#fca5a5')

        d.rounded_rectangle((140, 235, 450, 275), radius=6, fill=col2)
        d.text((150, 245), "2. FEATS OF STRENGTH", font=get_bold_font(15), fill=TEXT_WHITE)
        d.text((150, 284), '"Until you pin George, Festivus is not over!"', font=get_font(13), fill='#93c5fd')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=140, loop=0)

def create_07_these_pretzels(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#1c130b')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#f59e0b', width=3)

        # Header
        d.rectangle((10, 10, w - 10, 50), fill='#291e12')
        d.text((20, 16), "THE WOODY ALLEN AUDITION", font=get_bold_font(17), fill=SEINFELD_YELLOW)

        # Giant salted pretzel graphic on left
        pcx, pcy = 90, 155
        # Outer loops
        d.ellipse((pcx - 55, pcy - 40, pcx + 10, pcy + 30), outline='#b45309', width=12)
        d.ellipse((pcx - 10, pcy - 40, pcx + 55, pcy + 30), outline='#b45309', width=12)
        # Salt crystals (white dots)
        salt_spots = [(-35, -25), (30, -20), (0, 15), (-40, 10), (35, 10)]
        for sx, sy in salt_spots:
            d.rectangle((pcx + sx - 2, pcy + sy - 2, pcx + sx + 2, pcy + sy + 2), fill='#ffffff')

        # Foaming beer stein next to it
        bx, by = 90, 240
        d.rectangle((bx - 25, by, bx + 25, by + 45), fill='#d97706', outline='#f59e0b', width=2)
        # Foam on top
        foam_wave = int(3 * math.sin(i * 0.8))
        d.ellipse((bx - 30, by - 12 + foam_wave, bx + 30, by + 8 + foam_wave), fill='#fef3c7')

        # Delivery options cycling
        deliveries = [
            ("THESE PRETZELS...", "ARE MAKING ME THIRSTY!", '#f59e0b'),
            ("These pretzels...", "are making ME thirsty?!", '#38bdf8'),
            ("THESE PRETZELS", "ARE MAKIN' ME THIRSTY!!", '#ef4444')
        ]
        line1, line2, col = deliveries[(i // 5) % len(deliveries)]
        d.text((170, 85), "THE LINE:", font=get_bold_font(13), fill='#94a3b8')
        d.text((170, 110), line1, font=get_bold_font(21), fill=TEXT_WHITE)
        d.text((170, 142), line2, font=get_bold_font(21), fill=col)

        d.rounded_rectangle((170, 195, w - 20, h - 25), radius=8, fill='#291e12', outline='#78350f')
        d.text((185, 208), "Kramer's acting masterclass:", font=get_bold_font(14), fill=SEINFELD_YELLOW)
        d.text((185, 235), "George: \"You don't know how to act.\"", font=get_font(14), fill='#cbd5e1')
        d.text((185, 260), "Jerry: \"I don't think Woody heard you.\"", font=get_font(13), fill='#94a3b8')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=150, loop=0)

def create_08_the_reservation(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#111827')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#3b82f6', width=3)

        # Header
        d.rectangle((10, 10, w - 10, 52), fill='#1f2937')
        d.text((20, 16), "MIDTOWN CAR RENTAL COUNTER", font=get_bold_font(17), fill=SEINFELD_YELLOW)
        d.text((w - 145, 18), "AIRPORT FLEET", font=get_font(13), fill='#94a3b8')

        # Flashing "RESERVED" stamp that vanishes
        show_reserved = (i % 4 < 2)
        if show_reserved:
            d.rounded_rectangle((25, 75, 140, 115), radius=6, fill='#dc2626')
            d.text((36, 85), "RESERVED", font=get_bold_font(16), fill=TEXT_WHITE)
        else:
            d.rounded_rectangle((25, 75, 140, 115), radius=6, outline='#64748b', width=2)
            d.text((45, 85), "EMPTY", font=get_bold_font(16), fill='#94a3b8')

        # Car graphic
        cx, cy = 82, 165
        d.rounded_rectangle((cx - 45, cy, cx + 45, cy + 25), radius=5, fill='#2563eb')
        d.ellipse((cx - 35, cy + 18, cx - 15, cy + 34), fill='#000000', outline='#cbd5e1', width=2)
        d.ellipse((cx + 15, cy + 18, cx + 35, cy + 34), fill='#000000', outline='#cbd5e1', width=2)

        # Monologue speech bubble
        d.rounded_rectangle((160, 72, w - 18, h - 25), radius=8, fill='#1e293b', outline='#475569')
        d.text((176, 84), "JERRY AT THE COUNTER:", font=get_bold_font(14), fill='#60a5fa')
        d.text((176, 110), '"You know how to TAKE the reservation...', font=get_font(15), fill=TEXT_WHITE)
        d.text((176, 136), 'You just don\'t know how to', font=get_font(15), fill=TEXT_WHITE)
        d.text((176, 160), 'HOLD THE RESERVATION!', font=get_bold_font(20), fill=SEINFELD_YELLOW)
        d.line((176, 195, w - 35, 195), fill='#334155', width=1)
        d.text((176, 206), "And that's really the most important", font=get_font(14), fill='#cbd5e1')
        d.text((176, 228), "part of the reservation.", font=get_font(14), fill='#cbd5e1')
        d.text((176, 256), 'Anyone can just take \'em!"', font=get_bold_font(16), fill='#f87171')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=140, loop=0)

def create_09_marine_biologist(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#061727')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#0284c7', width=3)

        # Header
        d.rectangle((10, 10, w - 10, 50), fill='#0c4a6e')
        d.text((20, 16), "GEORGE COSTANZA • THE MARINE BIOLOGIST", font=get_bold_font(16), fill='#38bdf8')

        # Animated ocean storm waves on the left
        t = i / num_frames
        wave_pts = [(15, 230)]
        for wx in range(15, 185, 10):
            wy = 200 + int(15 * math.sin((wx * 0.05 + t * 2 * math.pi)))
            wave_pts.append((wx, wy))
        wave_pts.append((185, 290))
        wave_pts.append((15, 290))
        d.polygon(wave_pts, fill='#0369a1')

        # Whale spout and golf ball flying
        spout_x = 90
        ball_y = 110 + int(20 * math.sin(t * 2 * math.pi))
        # Spout spray
        d.line([(spout_x, 195), (spout_x, ball_y + 12)], fill='#bae6fd', width=3)
        # Titleist golf ball
        d.ellipse((spout_x - 10, ball_y - 10, spout_x + 10, ball_y + 10), fill='#ffffff', outline='#94a3b8')
        d.text((spout_x - 5, ball_y - 7), "•", font=get_font(12), fill='#dc2626')

        # Right side: Epic Monologue
        d.rounded_rectangle((195, 68, w - 16, h - 22), radius=8, fill='#082f49', outline='#0284c7')
        d.text((208, 80), '"The sea was angry that day,', font=get_bold_font(16), fill=TEXT_WHITE)
        d.text((208, 104), ' my friends—', font=get_bold_font(16), fill=TEXT_WHITE)
        d.text((208, 130), 'like an old man trying to', font=get_font(15), fill='#bae6fd')
        d.text((208, 154), 'send back soup in a deli!"', font=get_font(15), fill=SEINFELD_YELLOW)
        d.line((208, 186, w - 30, 186), fill='#0369a1', width=1)
        d.text((208, 198), "Kramer: \"Is that a Titleist?\"", font=get_bold_font(14), fill='#f87171')
        d.text((208, 226), "George: \"A hole in one, huh?\"", font=get_font(14), fill='#cbd5e1')
        d.text((208, 256), "— George pulls golf ball from pocket", font=get_font(12), fill='#94a3b8')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=130, loop=0)

def create_10_hello_newman(out_path, size=(480, 320)):
    w, h = size
    frames = []
    num_frames = 16
    for i in range(num_frames):
        im = Image.new('RGB', size, '#130f1c')
        d = ImageDraw.Draw(im)
        d.rectangle((4, 4, w - 5, h - 5), outline='#9333ea', width=3)

        # Header
        d.rectangle((10, 10, w - 10, 50), fill='#2e1065')
        d.text((20, 16), "APARTMENT 5E • THE POSTAL WORKER", font=get_bold_font(16), fill='#c084fc')

        # Shadowy door silhouette of Newman
        nx, ny = 95, 140
        # Door frame
        d.rectangle((nx - 45, 65, nx + 45, h - 35), fill='#1e1b4b', outline='#4338ca', width=2)
        # Newman silhouette (chunky coat + postal hat)
        d.ellipse((nx - 30, ny - 20, nx + 30, ny + 50), fill='#090514')
        d.ellipse((nx - 20, ny - 50, nx + 20, ny - 15), fill='#090514')
        # Postal visor
        d.rectangle((nx - 24, ny - 45, nx + 24, ny - 38), fill='#312e81')
        # Menacing glowing eyes
        eye_col = '#ef4444' if (i % 4 < 2) else '#fbbf24'
        d.ellipse((nx - 12, ny - 35, nx - 6, ny - 29), fill=eye_col)
        d.ellipse((nx + 6, ny - 35, nx + 12, ny - 29), fill=eye_col)

        # Right side punchline
        f_jerry = get_bold_font(30)
        t_box = d.textbbox((0, 0), "HELLO, NEWMAN...", font=f_jerry)
        d.text((165, 80), "HELLO, NEWMAN...", font=f_jerry, fill='#ef4444')

        d.text((165, 130), 'Newman: "...Hello, Jerry."', font=get_bold_font(18), fill=SEINFELD_YELLOW)
        d.rounded_rectangle((165, 175, w - 20, h - 30), radius=8, fill='#2e1065', outline='#6b21a8')
        d.text((180, 190), '"Because the mail never stops.', font=get_font(15), fill=TEXT_WHITE)
        d.text((180, 215), 'It just keeps coming and coming!"', font=get_font(15), fill=TEXT_WHITE)
        d.text((180, 248), '— Newman on postal logistics', font=get_font(12), fill='#c084fc')
        frames.append(im)

    frames[0].save(out_path, save_all=True, append_images=frames[1:], duration=130, loop=0)

GENERATORS = [
    ("01_soup_nazi.gif", create_01_soup_nazi),
    ("02_george_lie.gif", create_02_george_lie),
    ("03_kramer_giddyup.gif", create_03_kramer_giddyup),
    ("04_vandelay_industries.gif", create_04_vandelay_industries),
    ("05_serenity_now.gif", create_05_serenity_now),
    ("06_festivus.gif", create_06_festivus),
    ("07_these_pretzels.gif", create_07_these_pretzels),
    ("08_the_reservation.gif", create_08_the_reservation),
    ("09_marine_biologist.gif", create_09_marine_biologist),
    ("10_hello_newman.gif", create_10_hello_newman),
]

def generate_default_seinfeld_media(target_dir=MEDIA_DIR):
    """Generate the full suite of default Seinfeld memes and animated GIFs."""
    target_dir.mkdir(parents=True, exist_ok=True)
    generated = []
    for filename, fn in GENERATORS:
        out_file = target_dir / filename
        if not out_file.exists():
            fn(out_file)
            generated.append(filename)
    return generated

# ---------------------------------------------------------------------------
# Seinfeld Player Engine
# ---------------------------------------------------------------------------

class SeinfeldPlayer:
    """Manages playback, caching, and cyclic display of Seinfeld memes and GIFs."""

    def __init__(self, media_dir=None, meme_duration=8.0):
        self.media_dir = Path(media_dir) if media_dir else MEDIA_DIR
        self.meme_duration = max(3.0, float(meme_duration))
        self.playlist = []
        self.current_index = 0
        self.frame_index = 0
        self.cached_frames = []
        self.cached_durations = []
        self.last_frame_time = 0.0
        self.meme_start_time = 0.0
        self.cached_size = None
        self.cached_fitted_frames = []

        self._ensure_media()
        self.refresh_playlist()

    def _ensure_media(self):
        self.media_dir.mkdir(parents=True, exist_ok=True)
        existing = [f for f in self.media_dir.glob('*.*') if f.suffix.lower() in ('.gif', '.png', '.jpg', '.jpeg', '.webp')]
        if not existing:
            generate_default_seinfeld_media(self.media_dir)

    def refresh_playlist(self):
        """Scans media directory for GIF/image files."""
        patterns = ('*.gif', '*.png', '*.jpg', '*.jpeg', '*.webp')
        found = []
        for p in patterns:
            found.extend(self.media_dir.glob(p))
        self.playlist = sorted(dict.fromkeys(found), key=lambda x: x.name)
        if not self.playlist:
            # Fallback to generating default media if empty
            generate_default_seinfeld_media(self.media_dir)
            for p in patterns:
                self.playlist.extend(self.media_dir.glob(p))
            self.playlist = sorted(dict.fromkeys(self.playlist), key=lambda x: x.name)
        if self.current_index >= len(self.playlist):
            self.current_index = 0
        self._load_current_meme()

    def _load_current_meme(self):
        """Pre-extracts all frames and durations for the active meme."""
        self.cached_frames = []
        self.cached_durations = []
        self.cached_fitted_frames = []
        self.cached_size = None
        self.frame_index = 0
        self.meme_start_time = time.monotonic()
        self.last_frame_time = self.meme_start_time

        if not self.playlist:
            return

        target = self.playlist[self.current_index]
        try:
            with Image.open(target) as img:
                n_frames = getattr(img, 'n_frames', 1)
                for idx in range(n_frames):
                    img.seek(idx)
                    frame_rgb = img.convert('RGB')
                    dur = max(img.info.get('duration', 100) / 1000.0, 0.05)
                    self.cached_frames.append(frame_rgb)
                    self.cached_durations.append(dur)
        except Exception:
            # Create a simple emergency fallback frame
            im = Image.new('RGB', (480, 320), '#0b1220')
            d = ImageDraw.Draw(im)
            d.text((40, 140), "NO SEINFELD MEMES AVAILABLE", font=get_bold_font(20), fill=SEINFELD_YELLOW)
            self.cached_frames = [im]
            self.cached_durations = [1.0]

    def next_meme(self):
        """Explicitly switch to the next meme."""
        if not self.playlist:
            return
        self.current_index = (self.current_index + 1) % len(self.playlist)
        self._load_current_meme()

    def prev_meme(self):
        """Explicitly switch to previous meme."""
        if not self.playlist:
            return
        self.current_index = (self.current_index - 1) % len(self.playlist)
        self._load_current_meme()

    def get_frame_delay(self):
        """Returns the recommended tick delay for the dashboard loop."""
        if not self.cached_durations:
            return 0.2
        return self.cached_durations[self.frame_index % len(self.cached_durations)]

    def get_status(self):
        """Returns playback metadata."""
        current_name = self.playlist[self.current_index].stem if self.playlist else 'None'
        return {
            'index': self.current_index,
            'total': len(self.playlist),
            'name': current_name,
            'frame': self.frame_index,
            'frames_total': len(self.cached_frames)
        }

    def get_frame(self, size=(320, 480), current_time=None):
        """Returns the current rendered frame, scaled and fitted to `size`."""
        if current_time is None:
            current_time = time.monotonic()

        if not self.cached_frames:
            self._load_current_meme()
            if not self.cached_frames:
                im = Image.new('RGB', size, '#0b1220')
                return im

        # Auto-advance meme after `meme_duration` seconds
        if current_time - self.meme_start_time >= self.meme_duration:
            self.next_meme()

        # Advance animation frame if time elapsed >= frame duration
        current_dur = self.cached_durations[self.frame_index % len(self.cached_durations)]
        if current_time - self.last_frame_time >= current_dur:
            self.frame_index = (self.frame_index + 1) % len(self.cached_frames)
            self.last_frame_time = current_time

        # If cached for this target size, use pre-fitted frame
        if self.cached_size != size:
            self._fit_frames_to_size(size)

        return self.cached_fitted_frames[self.frame_index % len(self.cached_fitted_frames)]

    def _fit_frames_to_size(self, size):
        """Scales and styles frames for target orientation."""
        self.cached_fitted_frames = []
        self.cached_size = size
        w, h = size

        for frame in self.cached_frames:
            canvas = Image.new('RGB', size, DINER_BG)
            if size == (480, 320):
                # Landscape: edge-to-edge or fit
                if frame.size == size:
                    canvas = frame.copy()
                else:
                    fitted = ImageOps.contain(frame, size)
                    canvas.paste(fitted, ((w - fitted.width) // 2, (h - fitted.height) // 2))
            else:
                # Portrait (320, 480): Monk's Diner TV frame styling
                # Top header banner (44px)
                d = ImageDraw.Draw(canvas)
                d.rectangle((0, 0, w, 42), fill='#121a2d')
                d.line((0, 42, w, 42), fill=SEINFELD_YELLOW, width=2)
                d.text((12, 10), "MONK'S TV • SEINFELD", font=get_bold_font(15), fill=SEINFELD_YELLOW)
                meme_num = f"[{self.current_index + 1}/{len(self.playlist)}]"
                d.text((w - 58, 12), meme_num, font=get_bold_font(12), fill=TEXT_MUTED)

                # Fit image into center area (between y=44 and y=434)
                content_area = (w, h - 86)
                fitted = ImageOps.contain(frame, content_area)
                paste_y = 44 + (content_area[1] - fitted.height) // 2
                paste_x = (w - fitted.width) // 2
                canvas.paste(fitted, (paste_x, paste_y))

                # Bottom footer bar (44px)
                d.rectangle((0, h - 42, w, h), fill='#121a2d')
                d.line((0, h - 42, w, h - 42), fill='#334155', width=1)
                name_clean = self.playlist[self.current_index].stem.replace('_', ' ').upper()
                d.text((12, h - 32), name_clean[:24], font=get_bold_font(12), fill=TEXT_WHITE)
                d.text((w - 76, h - 32), "AUTO-PLAY", font=get_font(11), fill='#38bdf8')

            self.cached_fitted_frames.append(canvas)

# Global singleton player instance
_SEINFELD_PLAYER = None

def get_seinfeld_player():
    global _SEINFELD_PLAYER
    if _SEINFELD_PLAYER is None:
        _SEINFELD_PLAYER = SeinfeldPlayer()
    return _SEINFELD_PLAYER

def render_seinfeld(data=None, size=(320, 480), settings=None):
    """Standard dashboard render function for Seinfeld mode / page."""
    player = get_seinfeld_player()
    return player.get_frame(size)

if __name__ == '__main__':
    print("Generating default Seinfeld GIFs in:", MEDIA_DIR)
    gen = generate_default_seinfeld_media(MEDIA_DIR)
    print(f"Generated {len(gen)} files: {gen}")
    p = get_seinfeld_player()
    print(f"Playlist has {len(p.playlist)} items.")
    test_portrait = p.get_frame((320, 480))
    test_landscape = p.get_frame((480, 320))
    print(f"Portrait frame size: {test_portrait.size}, Landscape frame size: {test_landscape.size}")
