"""Doctor Strange Sanctum Sanctorum vector icons and theme emblems.

Rendered procedurally with PIL ImageDraw to ensure crisp, zero-latency,
resolution-independent visuals across both 320x480 and 480x320 orientations.
"""
import math
from PIL import ImageDraw

def draw_vishanti_seal(draw, x, y, size=20, color='#ff9f1c', secondary='#ffd166'):
    """Seal of the Vishanti (The iconic Window of the Worlds from the Sanctum Sanctorum roof)."""
    r = size / 2.0
    cx, cy = x + r, y + r
    # Outer circle
    draw.ellipse((x, y, x + size, y + size), outline=color, width=2)
    # Inner circular ring
    draw.ellipse((x + 2, y + 2, x + size - 2, y + size - 2), outline=secondary, width=1)
    
    # The two sweeping iconic Vishanti S-curves that cross at the center:
    steps = 16
    pts1 = []
    for i in range(steps + 1):
        t = i / steps
        px = cx + (r * 0.55) * math.sin(t * math.pi * 2)
        py = y + 2 + t * (size - 4)
        pts1.append((px, py))
    draw.line(pts1, fill=color, width=1)
    
    pts2 = []
    for i in range(steps + 1):
        t = i / steps
        py = cy - (r * 0.55) * math.sin(t * math.pi * 2)
        px = x + 2 + t * (size - 4)
        pts2.append((px, py))
    draw.line(pts2, fill=color, width=1)
    
    # Central mystic seal node
    draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=secondary)

def draw_eye_of_agamotto(draw, x, y, size=20, color='#ff9f1c', secondary=None, stone_color=None, **kwargs):
    """The Eye of Agamotto amulet housing the glowing Time Stone."""
    r = size // 2
    cx, cy = x + r, y + r
    stone = stone_color or '#00e575'
    # Almond / Eye outer silhouette
    draw.arc((x, cy - r, x + size, cy + r), start=30, end=150, fill=color, width=2)
    draw.arc((x, cy - r, x + size, cy + r), start=210, end=330, fill=color, width=2)
    
    # Outer amulet ring
    draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=color, width=1)
    # Time stone iris
    draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), fill=stone)
    # Eyelid mystic glyph marks
    draw.line((cx, y + 1, cx, y + 4), fill=color, width=1)
    draw.line((cx, y + size - 1, cx, y + size - 4), fill=color, width=1)

def draw_sling_ring_portal(draw, x, y, size=20, color='#ff9f1c', secondary=None, spark_color=None, **kwargs):
    """Sling Ring Portal with burning Eldritch sparks and embers."""
    r = size // 2
    cx, cy = x + r, y + r
    spark = spark_color or secondary or '#ffe066'
    draw.ellipse((x + 2, y + 2, x + size - 2, y + size - 2), outline=color, width=2)
    draw.ellipse((x + 5, y + 5, x + size - 5, y + size - 5), outline=spark, width=1)
    for i in range(8):
        angle = i * (math.pi / 4) + 0.2
        sx = cx + int((r - 1) * math.cos(angle))
        sy = cy + int((r - 1) * math.sin(angle))
        draw.point((sx, sy), fill=spark)
        draw.point((sx + 1, sy), fill=color)

def draw_eldritch_mandala(draw, x, y, size=20, color='#ff9f1c', secondary='#ffd166'):
    """Tao Mandalas (Doctor Strange's geometric shield magic)."""
    r = size // 2
    cx, cy = x + r, y + r
    draw.ellipse((x + 1, y + 1, x + size - 1, y + size - 1), outline=color, width=1)
    pad = 4
    pts1 = [(cx, y + pad), (x + size - pad, cy), (cx, y + size - pad), (x + pad, cy)]
    draw.polygon(pts1, outline=secondary)
    draw.ellipse((cx - 3, cy - 3, cx + 3, cy + 3), outline=color, width=1)
    draw.point((cx, cy), fill=secondary)

def draw_book_of_vishanti(draw, x, y, size=20, color='#ff9f1c', secondary='#ffd166'):
    """The ancient Book of Vishanti spellbook."""
    top = y + 4
    bot = y + size - 4
    mid = x + size // 2
    draw.line((mid, top + 2, mid, bot), fill=color, width=1)
    draw.polygon([(mid, top + 2), (x + 2, top), (x + 2, bot - 2), (mid, bot)], outline=color)
    draw.polygon([(mid, top + 2), (x + size - 2, top), (x + size - 2, bot - 2), (mid, bot)], outline=color)
    draw.line((x + 5, top + 4, mid - 3, top + 5), fill=secondary, width=1)
    draw.line((x + 5, top + 7, mid - 3, top + 8), fill=secondary, width=1)
    draw.line((mid + 3, top + 5, x + size - 5, top + 4), fill=secondary, width=1)
    draw.line((mid + 3, top + 8, x + size - 5, top + 7), fill=secondary, width=1)

def draw_mirror_dimension(draw, x, y, size=20, color='#ff9f1c', secondary='#38bdf8'):
    """Mirror Dimension fractured crystal shards."""
    cx, cy = x + size // 2, y + size // 2
    pts = [
        (cx, y + 2),
        (x + size - 3, y + 6),
        (x + size - 4, y + size - 3),
        (cx - 1, y + size - 2),
        (x + 3, y + size - 6),
        (x + 2, y + 7),
    ]
    draw.polygon(pts, outline=color)
    draw.line((cx, y + 2, cx - 1, y + size - 2), fill=secondary, width=1)
    draw.line((x + 2, y + 7, x + size - 3, y + 6), fill=secondary, width=1)

def draw_cloak_of_levitation(draw, x, y, size=20, color='#e63946', secondary='#ff9f1c'):
    """The Cloak of Levitation high collar silhouette and golden clasps."""
    cx, cy = x + size // 2, y + size // 2
    pts = [
        (x + 4, y + 2),
        (cx - 2, y + 8),
        (cx, y + 9),
        (cx + 2, y + 8),
        (x + size - 4, y + 2),
        (x + size - 2, y + size - 3),
        (cx + 4, y + size - 5),
        (cx, y + size - 4),
        (cx - 4, y + size - 5),
        (x + 2, y + size - 3)
    ]
    draw.polygon(pts, outline=color, fill='#3b0d14')
    draw.ellipse((cx - 4, y + 9, cx - 1, y + 12), fill=secondary)
    draw.ellipse((cx + 1, y + 9, cx + 4, y + 12), fill=secondary)

def draw_astral_form(draw, x, y, size=20, color='#38bdf8', secondary='#fff4e0'):
    """Astral projection third-eye meditation aura."""
    cx, cy = x + size // 2, y + size // 2
    draw.arc((x + 1, y + 1, x + size - 1, y + size - 1), start=200, end=340, fill=color, width=1)
    draw.ellipse((cx - 3, y + 4, cx + 3, y + 10), fill=color)
    draw.point((cx, y + 6), fill=secondary)
    draw.arc((cx - 7, y + 9, cx + 7, y + size - 1), start=180, end=360, fill=color, width=2)

def draw_alchemical_sigil(draw, x, y, size=20, color='#ff9f1c', secondary='#ffd166'):
    """Alchemical gold rune & mystic coin sigil."""
    r = size // 2
    cx, cy = x + r, y + r
    draw.ellipse((x + 1, y + 1, x + size - 1, y + size - 1), outline=color, width=2)
    pts = [(cx, y + 4), (x + size - 5, y + size - 5), (x + 5, y + size - 5)]
    draw.polygon(pts, outline=secondary)
    draw.ellipse((cx - 2, cy - 2, cx + 2, cy + 2), fill=color)

def draw_spellsong(draw, x, y, size=20, color='#ff9f1c', secondary='#38bdf8'):
    """Mystic harmonics sound ripples."""
    cx, cy = x + size // 2, y + size // 2
    draw.arc((x + 2, y + 2, x + size - 2, y + size - 2), start=300, end=60, fill=color, width=2)
    draw.arc((x + 6, y + 6, x + size - 6, y + size - 6), start=300, end=60, fill=secondary, width=1)
    draw.point((cx - 2, cy), fill=color)
    draw.point((cx + 2, cy), fill=secondary)

from usb_display import font

def draw_bitcoin_icon(draw, x, y, size=20, bg='#f7931a', fg='#ffffff', **kwargs):
    """Official Bitcoin orange circle with white double-barred ₿."""
    r = size / 2.0
    cx, cy = x + r, y + r
    draw.ellipse((x, y, x + size, y + size), fill=bg)
    f_size = max(10, int(size * 0.72))
    f = font(f_size)
    txt = '₿'
    bbox = draw.textbbox((0, 0), txt, font=f)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw / 2.0 - bbox[0]
    ty = cy - th / 2.0 - bbox[1]
    draw.text((tx, ty), txt, font=f, fill=fg)

def draw_ethereum_icon(draw, x, y, size=20, bg='#627eea', fg='#ffffff', **kwargs):
    """Official Ethereum diamond crystal octahedron with faceted shading."""
    r = size / 2.0
    cx, cy = x + r, y + r
    draw.ellipse((x, y, x + size, y + size), fill=bg)
    pad = size * 0.18
    w = (size - 2 * pad) / 2.0
    h = size - 2 * pad
    top = (cx, y + pad)
    mid_left = (cx - w, y + pad + h * 0.52)
    mid_right = (cx + w, y + pad + h * 0.52)
    bot = (cx, y + size - pad)
    center_top = (cx, y + pad + h * 0.40)
    center_bot = (cx, y + pad + h * 0.56)
    draw.polygon([top, mid_left, center_top], fill='#ffffff')
    draw.polygon([top, center_top, mid_right], fill='#c0c8eb')
    draw.polygon([mid_left, bot, center_bot], fill='#e2e6f7')
    draw.polygon([mid_right, center_bot, bot], fill='#9ba6db')

def draw_crypto_pair_icon(draw, x, y, size=20, **kwargs):
    """Twin overlapping mini Bitcoin and Ethereum icons for dual market widgets."""
    sub = max(10, int(size * 0.72))
    draw_bitcoin_icon(draw, x, y + size - sub, size=sub)
    draw_ethereum_icon(draw, x + size - sub, y, size=sub)

WIDGET_ICONS = {
    'cpu': draw_vishanti_seal,
    'ram': draw_eldritch_mandala,
    'gpu': draw_sling_ring_portal,
    'storage': draw_mirror_dimension,
    'network': draw_sling_ring_portal,
    'connections': draw_mirror_dimension,
    'uptime': draw_eye_of_agamotto,
    'clock': draw_eye_of_agamotto,
    'prayer_next': draw_eye_of_agamotto,
    'codex_5h': draw_book_of_vishanti,
    'codex_week': draw_book_of_vishanti,
    'tokens_today': draw_eldritch_mandala,
    'tokens_input': draw_eldritch_mandala,
    'tokens_output': draw_eldritch_mandala,
    'tokens_cached': draw_eldritch_mandala,
    'tokens_lifetime': draw_vishanti_seal,
    'streak': draw_eye_of_agamotto,
    'top_app': draw_cloak_of_levitation,
    'git_status': draw_book_of_vishanti,
    'agent_status': draw_astral_form,
    'media_now': draw_spellsong,
    'btc_price': draw_bitcoin_icon,
    'eth_price': draw_ethereum_icon,
    'crypto_highlow': draw_crypto_pair_icon,
}

def theme_icon_colors(theme):
    """Return (primary_color, secondary_color) for icons according to active theme."""
    if theme == 'sanctum':
        return '#ff9f1c', '#ffd166'
    elif theme == 'ocean':
        return '#00d2ff', '#ecfaff'
    elif theme == 'graphite':
        return '#f5f5f5', '#909090'
    elif theme == 'light':
        return '#0284c7', '#526780'
    elif theme == 'crypto':
        return '#f7931a', '#627eea'
    else:  # midnight or default
        return '#5ba7ff', '#30ddb0'

def draw_widget_icon(draw, key, x, y, size=18, color=None, secondary=None, theme='midnight'):
    """Draw the corresponding icon for a widget key with theme-aware styling."""
    fn = WIDGET_ICONS.get(key)
    if not fn:
        return
    # Dedicated crypto icons preserve their authentic brand colors unless forced
    if key in ('btc_price', 'eth_price', 'crypto_highlow'):
        fn(draw, x, y, size=size)
        return
    th_pri, th_sec = theme_icon_colors(theme)
    pri = color or th_pri
    sec = secondary or th_sec
    fn(draw, x, y, size=size, color=pri, secondary=sec)

def draw_theme_emblem(draw, theme, x, y, size=24, color=None, secondary=None):
    """Draw header emblem for theme."""
    if theme == 'sanctum':
        draw_vishanti_seal(draw, x, y, size=size, color=color or '#ff9f1c', secondary=secondary or '#ffd166')
    elif theme == 'crypto':
        draw_bitcoin_icon(draw, x, y, size=size)
