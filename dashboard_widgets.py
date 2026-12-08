"""Selectable cards rendered at native screen resolution."""
from datetime import datetime
import math
import time
from PIL import Image, ImageDraw
from usb_display import font
from ai_usage import today_tokens
from display_layout import PAGE_NAMES, draw_page_header, fit_text

WIDGETS = {
    'cpu': 'CPU usage',
    'ram': 'Memory usage',
    'gpu': 'GPU and temperature',
    'storage': 'Storage and disk activity',
    'network': 'Network speed and IP',
    'connections': 'TCP connections',
    'network_app': 'App using most network connections',
    'ports': 'Listening network ports',
    'prayer_next': 'Next prayer and time remaining',
    'uptime': 'PC uptime',
    'codex_5h': 'Codex five-hour quota',
    'codex_week': 'Codex weekly quota',
    'tokens_today': 'Tokens today',
    'tokens_lifetime': 'Account lifetime tokens',
    'streak': 'Account activity streak',
    'top_app': 'Largest memory app',
    'clock': 'Clock and date',
    'tokens_input': 'Local input tokens today',
    'tokens_output': 'Local output tokens today',
    'tokens_cached': 'Local cached input today',
    'git_status': 'Git branch & modified files',
    'agent_status': 'Local AI agent activity',
    'media_now': 'Active audio / media status',
    'btc_price': 'Bitcoin (BTC) price & 24h',
    'eth_price': 'Ethereum (ETH) price & 24h',
    'crypto_highlow': 'BTC & ETH 24h High/Low range',
}
THEMES = {
    'midnight': {'bg': '#0b1220', 'panel': '#152237', 'text': '#f1f5fc', 'muted': '#8ca4c3'},
    'sanctum': {'bg': '#08070e', 'panel': '#151026', 'text': '#fff4e0', 'muted': '#a8947c'},
    'crypto': {'bg': '#080c14', 'panel': '#101726', 'text': '#ffffff', 'muted': '#848e9c'},
    'graphite': {'bg': '#151515', 'panel': '#292929', 'text': '#f5f5f5', 'muted': '#b5b5b5'},
    'ocean': {'bg': '#031d2b', 'panel': '#0b3345', 'text': '#ecfaff', 'muted': '#94bbc9'},
    'light': {'bg': '#e8eef5', 'panel': '#ffffff', 'text': '#142437', 'muted': '#526780'},
}
PRESETS = {
    'Balanced': ['cpu', 'ram', 'gpu', 'network', 'codex_5h', 'tokens_today'],
    'Sanctum': ['cpu', 'ram', 'gpu', 'uptime', 'network', 'clock'],
    'Performance': ['cpu', 'ram', 'gpu', 'storage', 'top_app', 'uptime'],
    'AI usage': ['codex_5h', 'codex_week', 'tokens_today', 'tokens_lifetime', 'streak', 'clock'],
    'Developer': ['git_status', 'agent_status', 'cpu', 'ram', 'tokens_today', 'clock'],
    'Crypto': ['btc_price', 'eth_price', 'crypto_highlow', 'clock', 'cpu', 'ram'],
    'Connections': ['network', 'connections', 'storage', 'uptime', 'cpu', 'clock'],
    'Network apps': ['network_app', 'connections', 'ports', 'network', 'top_app', 'clock'],
    'Prayer & PC': ['prayer_next', 'clock', 'cpu', 'ram', 'network', 'uptime'],
}

def palette(settings):
    th = THEMES.get(settings.get('theme'), THEMES['midnight'])
    res = {**th, 'green': settings.get('accent', '#30ddb0'), 'blue': '#5ba7ff', 'orange': '#ffb95b', 'red': '#ff6579'}
    if settings.get('theme') == 'sanctum':
        res.update({'accent': '#ff9f1c', 'green': '#00e575', 'blue': '#38bdf8', 'orange': '#f59e0b', 'red': '#e63946', 'panel_border': '#b45309'})
    elif settings.get('theme') == 'crypto':
        res.update({'accent': '#f7931a', 'green': '#0ecb81', 'blue': '#627eea', 'orange': '#ff9f1c', 'red': '#f6465d', 'panel_border': '#1e293b'})
    return res

def compact(value):
    if value is None: return 'Unavailable'
    if value>=1e9: return f'{value/1e9:.2f}B'
    if value>=1e6: return f'{value/1e6:.2f}M'
    if value>=1e3: return f'{value/1e3:.1f}K'
    return str(round(value))

def bytes_text(value):
    for suffix in ['B','KiB','MiB','GiB','TiB']:
        if abs(value)<1024: return f'{value:.1f} {suffix}'
        value/=1024
    return f'{value:.1f} PiB'

def quota(ai, slot):
    limits=ai.get('limits') or {}
    bucket=(limits.get('rateLimitsByLimitId') or {}).get('codex') or limits.get('rateLimits') or {}
    return bucket.get(slot),ai.get('limits_updated_at')

def card_data(key,data):
    ai=data.get('ai') or {}; gpu=data.get('gpu') or {}; net=data.get('network') or {}
    if key=='cpu': return f"{data['cpu']:.0f}%",data['cpu_name'],data['cpu']
    if key=='ram': return f"{data['ram_percent']:.0f}%",f"{bytes_text(data['ram_used'])} / {bytes_text(data['ram_total'])}",data['ram_percent']
    if key=='gpu':
        load=gpu.get('load'); temp=gpu.get('temp')
        return (f'{load:.0f}%' if load is not None else '--')+(f' / {temp:.0f} C' if temp is not None else ''),gpu.get('name','Sensor unavailable'),load
    if key=='storage': return bytes_text(data['disk_free'])+' free',f"{data.get('disk_root', 'Disk')} · {data['disk_percent']:.0f}% used",data['disk_percent']
    if key=='network': return bytes_text(net.get('rx',0))+'/s',f"Up {bytes_text(net.get('tx',0))}/s | {net.get('ip','Offline')}",None
    if key=='connections':
        con=data.get('connections') or {}
        return str(con.get('established','--'))+' active',f"{con.get('listening','--')} listening | {con.get('remote_hosts','--')} remote",None
    if key=='network_app':
        app=(data.get('network_apps') or {}).get('top') or {}
        if not app: return '--','No visible TCP connections',None
        return app.get('name','Unknown app'),f"{app.get('connections',0)} TCP connections",None
    if key=='ports':
        con=data.get('connections') or {}
        ports=con.get('ports') or []
        if not ports: return str(con.get('listening','--'))+' listening','No listening ports detected',None
        labels=', '.join(str(p) for p in ports[:5])
        return str(con.get('listening','--'))+' listening',f"Ports: {labels}",None
    if key=='prayer_next':
        prayer = data.get('prayer') or {}
        if not prayer.get('next_name'):
            return '--', prayer.get('error') or 'Prayer times loading...', None
        return f"{prayer['next_name']} in {prayer['remaining']}", f"{prayer['location']} | {prayer['next_time']}", None
    if key=='uptime': return f"{int(data['uptime']//3600)}h {int(data['uptime']//60%60)}m",f"{data['cores']} cores / {data['threads']} threads",None
    if key in ('codex_5h','codex_week'):
        window,updated=quota(ai,'primary' if key=='codex_5h' else 'secondary')
        if not window: return '--',ai.get('error') or ai.get('limits_error') or 'Connecting to account...',None
        remaining=max(0,min(100,100-window['usedPercent']))
        reset=datetime.fromtimestamp(window['resetsAt']).astimezone().strftime('%a %H:%M') if window.get('resetsAt') else 'unavailable'
        stale='Cached | ' if not updated or time.time()-updated>600 else ''
        return f'{remaining:.0f}% left',stale+'Reset '+reset,remaining
    if key=='tokens_today':
        value,source=today_tokens(ai)
        return compact(value),source,None
    if key in ('tokens_input','tokens_output','tokens_cached'):
        local=ai.get('local_today') or {}
        if local.get('date')!=datetime.now().astimezone().date().isoformat(): local={}
        field={'tokens_input':'input_tokens','tokens_output':'output_tokens','tokens_cached':'cached_input_tokens'}[key]
        return compact(local.get(field)),'Local Codex / this PC',None
    summary=(ai.get('usage') or {}).get('summary') or {}
    if key=='tokens_lifetime': return compact(summary.get('lifetimeTokens')),'Account token activity',None
    if key=='streak': return str(summary.get('currentStreakDays','--'))+' days',f"Best {summary.get('longestStreakDays','--')} days",None
    if key=='top_app':
        proc=next(iter(data.get('processes') or []),{})
        return proc.get('name','Unavailable'),bytes_text(proc.get('ram',0)),None
    if key=='clock': return data['time'],datetime.now().astimezone().strftime('%a %d %b %Y'),None
    if key=='git_status':
        git = data.get('git') or {}
        branch = git.get('branch', 'No Git Repo')
        detail = 'Active local branch' if branch != 'No Git Repo' else 'Outside repository'
        return branch, detail, None
    if key=='agent_status':
        agent = data.get('agent') or {}
        status = agent.get('status', 'Ready')
        detail = agent.get('detail', 'Monitoring agent')
        return status, detail, None
    if key=='media_now':
        media = data.get('media') or {}
        title = media.get('title', 'Audio Idle')
        artist = media.get('artist', 'No media playing')
        return title, artist, None
    if key in ('btc_price', 'eth_price'):
        crypto = data.get('crypto') or {}
        sym = 'btc' if key == 'btc_price' else 'eth'
        coin = crypto.get(sym) or {}
        price = coin.get('price')
        if price is None:
            return '--', crypto.get('error') or 'Connecting to market...', None
        chg = coin.get('change_24h', 0)
        sign = '+' if chg >= 0 else ''
        high = coin.get('high_24h', price)
        low = coin.get('low_24h', price)
        bar = ((price - low) / (high - low) * 100) if high > low else 50
        price_str = f"${price:,.2f}" if price < 10000 else f"${price:,.0f}"
        return price_str, f"{sign}{chg:.2f}% | H:${high:,.0f} L:${low:,.0f}", max(0, min(100, bar))
    if key == 'crypto_highlow':
        crypto = data.get('crypto') or {}
        btc = crypto.get('btc') or {}
        eth = crypto.get('eth') or {}
        if not btc.get('price') or not eth.get('price'):
            return '--', crypto.get('error') or 'Connecting to market...', None
        btc_str = f"BTC ${btc.get('price', 0):,.0f}"
        eth_str = f"ETH: ${eth.get('low_24h', 0):,.0f}-${eth.get('high_24h', 0):,.0f}"
        return btc_str, eth_str, None
    return '--','Unavailable',None

def render_cards(data,page,size,settings):
    from theme_icons import draw_widget_icon
    colors=palette(settings); im=Image.new('RGB',size,colors['bg']); draw=ImageDraw.Draw(im)
    width,height=size; scale=settings.get('font_scale',1)
    th_name = settings.get('theme', 'midnight')
    is_sanctum = (th_name == 'sanctum')
    is_crypto_theme = (th_name == 'crypto')
    def text(x,y,value,size=15,color='text',max_width=None):
        face = font(max(10, round(size * scale)))
        value = fit_text(draw, value, face, max_width or width - x - 12)
        draw.text((x, y), value, font=face, fill=colors.get(color, color))
    widgets=PRESETS['AI usage'] if page=='ai' else settings.get('widgets',PRESETS['Balanced'])
    widgets = widgets[:8]
    cols = 2 if (width > height and len(widgets) > 1) or len(widgets) > 6 else 1
    rows=max(1, math.ceil(len(widgets)/cols))
    top=59; bottom=height-22; gap=8; margin=10
    card_w=(width-margin*2-gap*(cols-1))//cols; card_h=(bottom-top-gap*(rows-1))//rows

    title = PAGE_NAMES['ai'] if page == 'ai' else settings.get('title') or PAGE_NAMES['custom']
    subtitle = 'Codex account and local activity' if page == 'ai' else f"{data.get('host', 'PC')} · {data.get('time', '')}"
    draw_page_header(draw, width, title, subtitle, colors)
    if not widgets:
        text(18, 80, 'No widgets selected', 18)
        text(18, 112, 'Add cards in the Control Center.', 13, 'muted')

    for index,key in enumerate(widgets):
        x=margin+(index%cols)*(card_w+gap); y=top+(index//cols)*(card_h+gap)
        if key == 'btc_price':
            draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=8, fill='#191207', outline='#5c3706', width=1)
        elif key == 'eth_price':
            draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=8, fill='#0d1224', outline='#243160', width=1)
        elif key == 'crypto_highlow':
            draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=8, fill='#121622', outline='#27314a', width=1)
        elif is_sanctum:
            draw.rounded_rectangle((x,y,x+card_w,y+card_h),radius=8,fill=colors['panel'],outline='#b45309',width=1)
            draw.line((x+2,y+2,x+8,y+2),fill='#ff9f1c',width=1)
            draw.line((x+2,y+2,x+2,y+8),fill='#ff9f1c',width=1)
            draw.line((x+card_w-8,y+2,x+card_w-2,y+2),fill='#ff9f1c',width=1)
            draw.line((x+card_w-2,y+2,x+card_w-2,y+8),fill='#ff9f1c',width=1)
        elif colors.get('panel_border'):
            draw.rounded_rectangle((x, y, x + card_w, y + card_h), radius=8, fill=colors['panel'], outline=colors['panel_border'], width=1)
        else:
            draw.rounded_rectangle((x,y,x+card_w,y+card_h),radius=8,fill=colors['panel'])

        draw_widget_icon(draw, key, x + card_w - 26, y + 6, size=18, theme=th_name)

        label=WIDGETS.get(key,key); value,detail,bar=card_data(key,data)
        text(x+10,y+4,label.upper(),min(11,12/scale),'muted',card_w-38)
        val_col = '#ffffff' if key in ('btc_price', 'eth_price') else ('accent' if (is_sanctum or is_crypto_theme) else 'green')
        value_size = min(23, (card_h - 36) / scale)
        if bar is not None and card_h >= 70:
            value_size = min(value_size, max(11, (card_h - 50) / scale))
        text(x+10,y+17,value,value_size,val_col,card_w-20)
        text(x+10,y+card_h-18,detail,min(11,12/scale),'muted',card_w-20)
        if bar is not None and card_h>=70:
            bx=x+10; by=y+card_h-26
            if key == 'btc_price':
                track_col = '#2c1f0d'; bar_fill = '#f7931a'
            elif key == 'eth_price':
                track_col = '#1b2344'; bar_fill = '#627eea'
            elif is_sanctum:
                track_col = '#2d1f47'; bar_fill = colors.get('accent', '#ff9f1c')
            else:
                track_col = colors['muted']; bar_fill = colors['green']
            draw.rectangle((bx,by,bx+card_w-20,by+3),fill=track_col)
            fill_len = round((card_w-20)*max(0,min(100,bar))/100)
            draw.rectangle((bx,by,bx+fill_len,by+3),fill=bar_fill)
            if is_sanctum and fill_len > 4 and key not in ('btc_price', 'eth_price'):
                draw.rectangle((bx+fill_len-2,by-1,bx+fill_len+1,by+4),fill='#00e575')

    ai_updated = (data.get('ai') or {}).get('checked_at')
    crypto_updated = (data.get('crypto') or {}).get('updated_at')
    if is_sanctum:
        footer = "* SANCTUM SANCTORUM • VISHANTI SEAL ACTIVE *"
    elif any(k.startswith(('btc', 'eth', 'crypto')) for k in widgets):
        footer = ('Crypto ' + datetime.fromtimestamp(crypto_updated).strftime('%H:%M')) if crypto_updated else 'Crypto connecting...'
    elif any(k.startswith(('codex','tokens','streak')) for k in widgets):
        footer = ('AI checked ' + datetime.fromtimestamp(ai_updated).strftime('%H:%M')) if ai_updated else 'AI connecting...'
    else:
        footer = 'LIVE PC SENSORS'
    text(12,height-19,footer,11,'muted')
    return im
