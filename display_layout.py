"""Shared typography and page names for the display and Control Center."""
from usb_display import font


PAGE_NAMES = {
    'overview': 'System overview', 'network': 'Network', 'processes': 'Processes',
    'ai': 'Codex usage', 'crypto': 'Crypto markets', 'prayer': 'Prayer times',
    'media': 'Now playing', 'seinfeld': 'Seinfeld TV', 'custom': 'Custom widgets',
    'auto': 'Automatic rotation',
}


def draw_page_header(draw, width, title, subtitle, colors):
    """Reserve the first 54 pixels for the page identity and supporting detail."""
    title_font = font(23)
    subtitle_font = font(13)
    space = width - 36
    draw.text((18, 6), fit_text(draw, title, title_font, space), font=title_font, fill=colors['text'])
    draw.text((18, 34), fit_text(draw, subtitle, subtitle_font, space), font=subtitle_font,
              fill=colors['muted'])
    draw.line((18, 53, width - 18, 53), fill=colors['panel'], width=2)


def shape_display_text(value):
    """Shape Arabic and reorder mixed RTL/LTR text for Pillow's basic layout."""
    text = str(value)
    if not any('\u0600' <= char <= '\u08ff' for char in text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        return get_display(arabic_reshaper.reshape(text), base_dir='R')
    except ImportError:
        # Keep text intact if optional shaping packages have not been installed yet.
        return text

def fit_text(draw, text, f, max_width):
    text = str(text)
    rendered = shape_display_text(text)
    if draw.textlength(rendered, font=f) <= max_width:
        return rendered
    # Truncate logical text before shaping, keeping Arabic word order intact.
    low, high = 1, len(text)
    best = shape_display_text('…')
    while low <= high:
        middle = (low + high) // 2
        candidate = shape_display_text(text[:middle].rstrip() + '…')
        if draw.textlength(candidate, font=f) <= max_width:
            best = candidate
            low = middle + 1
        else:
            high = middle - 1
    return best
