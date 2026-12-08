"""Live local computer dashboard for the connected USB display."""
import argparse
from collections import deque
from datetime import datetime, timezone, timedelta
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import threading
import time
import unicodedata

from usb_display import Display, font, serial
import psutil
from PIL import Image, ImageDraw, ImageChops, ImageOps
from ai_usage import UsageCollector
from crypto_tracker import CryptoCollector
from prayer_times import PrayerTimesCollector, next_prayer
from display_layout import PAGE_NAMES, draw_page_header, fit_text, shape_display_text
from dashboard_widgets import WIDGETS, THEMES, PRESETS, palette, render_cards

ROOT = Path(__file__).parent
OUT = ROOT / 'display-output'
SETTINGS = ROOT / 'dashboard-settings.json'
PAGES = ['overview', 'network', 'processes', 'ai', 'crypto', 'prayer', 'media', 'seinfeld', 'custom']
DEFAULTS = {'page':'auto', 'brightness':65, 'interval':2, 'rotate_seconds':15,
            'orientation':'portrait', 'network':'auto', 'message':'', 'image':'', 'mode':'dashboard',
            'enabled_pages':['overview','network','processes','ai','crypto','seinfeld'], 'widgets':PRESETS['Balanced'],
            'theme':'midnight','accent':'#30ddb0','font_scale':1,'card_count':6,'title':'MY DASHBOARD',
            'night_mode':False, 'night_start':23, 'night_end':7,
            'prayer_city':'Makkah','prayer_country':'Saudi Arabia','prayer_method':4,'prayer_school':0}
def read_settings():
    settings = DEFAULTS.copy()
    try:
        saved = json.loads(SETTINGS.read_text(encoding='utf-8'))
        if isinstance(saved, dict):
            settings.update(saved)
    except (OSError, ValueError, TypeError): pass
    if settings.get('page') not in PAGES + ['auto']: settings['page']='auto'
    if settings.get('orientation') not in ['portrait','landscape','reverse-portrait','reverse-landscape']:
        settings['orientation']='portrait'
    for key, lower, upper in [('brightness',0,100),('interval',1,30),('rotate_seconds',5,300)]:
        try: settings[key]=max(lower,min(upper,float(settings[key])))
        except (ValueError,TypeError): settings[key]=DEFAULTS[key]
    for key, choices, limit in (('enabled_pages', PAGES, len(PAGES)), ('widgets', WIDGETS, 8)):
        values = settings[key]
        if not isinstance(values, list):
            values = DEFAULTS[key]
        settings[key] = list(dict.fromkeys(
            value for value in values if isinstance(value, str) and value in choices
        ))[:limit]
    settings['enabled_pages'] = settings['enabled_pages'] or ['overview']
    for key, default in DEFAULTS.items():
        if isinstance(default, str) and not isinstance(settings[key], str):
            settings[key] = default
    if settings['theme'] not in THEMES: settings['theme']='midnight'
    if settings['mode'] not in ('dashboard', 'image', 'text', 'seinfeld'):
        settings['mode'] = DEFAULTS['mode']
    import re
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',str(settings.get('accent'))): settings['accent']=DEFAULTS['accent']
    try: settings['font_scale']=max(.8,min(1.3,float(settings['font_scale'])))
    except (ValueError,TypeError): settings['font_scale']=1
    try:
        settings['card_count'] = max(2, min(8, int(settings['card_count'])))
    except (ValueError, TypeError, OverflowError):
        settings['card_count'] = DEFAULTS['card_count']
    for key in ('prayer_city', 'prayer_country'):
        settings[key] = str(settings.get(key, DEFAULTS[key])).strip()[:80] or DEFAULTS[key]
    try: settings['prayer_method'] = max(0, min(23, int(settings.get('prayer_method', 4))))
    except (ValueError, TypeError, OverflowError): settings['prayer_method'] = 4
    try: settings['prayer_school'] = 1 if int(settings.get('prayer_school', 0)) == 1 else 0
    except (ValueError, TypeError, OverflowError): settings['prayer_school'] = 0
    settings['night_mode']=bool(settings.get('night_mode',False))
    try:
        settings['night_start']=max(0,min(23,int(settings.get('night_start',23))))
        settings['night_end']=max(0,min(23,int(settings.get('night_end',7))))
    except (ValueError,TypeError,OverflowError):
        settings['night_start']=23; settings['night_end']=7
    return settings

def save_settings(settings):
    temp = SETTINGS.with_suffix('.tmp')
    temp.write_text(json.dumps(settings,indent=2),encoding='utf-8')
    temp.replace(SETTINGS)

def human_bytes(value):
    for suffix in ['B','KiB','MiB','GiB','TiB']:
        if abs(value)<1024: return f'{value:.1f} {suffix}'
        value/=1024
    return f'{value:.1f} PiB'

def human_usd(val):
    if val is None: return '$0'
    if abs(val) >= 1e12: return f'${val/1e12:.2f}T'
    if abs(val) >= 1e9: return f'${val/1e9:.2f}B'
    if abs(val) >= 1e6: return f'${val/1e6:.1f}M'
    if abs(val) >= 1e3: return f'${val/1e3:.1f}K'
    return f'${val:.2f}'

def cpu_name():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as k:
            return winreg.QueryValueEx(k,'ProcessorNameString')[0].strip()
    except (OSError,ImportError): return platform.processor()

class Collector:
    def __init__(self):
        self.cpu_name = cpu_name()
        self.history = deque(maxlen=70)
        self.previous_net = psutil.net_io_counters(pernic=True)
        self.previous_disk = psutil.disk_io_counters()
        self.previous_time = time.monotonic()
        self.gpu = None
        self.gpu_checked = 0
        self.connections = None
        self.connections_checked = 0
        self.network_apps = {'top': None, 'checked_at': 0}
        self.git = None
        self.git_checked = 0
        self.agent = None
        self.agent_checked = 0
        self.media = None
        self.media_checked = 0
        self.media_art_key = None
        self.media_diagnostic = None
        self.media_lock = threading.Lock()
        self.media_fetching = False
        self.processes_cache = []
        self.processes_checked = 0
        self.smi = shutil.which('nvidia-smi')
        self.nvml_initialized = False
        self.nvml_handle = None
        self._init_nvml()
        psutil.cpu_percent(None)

    def _init_nvml(self):
        try:
            import pynvml
            pynvml.nvmlInit()
            self.nvml_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            self.nvml_initialized = True
        except Exception:
            self.nvml_initialized = False
            self.nvml_handle = None

    def gpu_info(self, now):
        if now - self.gpu_checked < 2 and self.gpu is not None:
            return self.gpu
        self.gpu_checked = now
        if self.nvml_initialized and self.nvml_handle is not None:
            try:
                import pynvml
                name = pynvml.nvmlDeviceGetName(self.nvml_handle)
                if isinstance(name, bytes):
                    name = name.decode('utf-8')
                util = pynvml.nvmlDeviceGetUtilizationRates(self.nvml_handle).gpu
                temp = pynvml.nvmlDeviceGetTemperature(self.nvml_handle, pynvml.NVML_TEMPERATURE_GPU)
                mem = pynvml.nvmlDeviceGetMemoryInfo(self.nvml_handle)
                power = pynvml.nvmlDeviceGetPowerUsage(self.nvml_handle) / 1000.0
                self.gpu = {
                    'name': name,
                    'load': float(util),
                    'temp': float(temp),
                    'memory_used': float(mem.used // (1024 * 1024)),
                    'memory_total': float(mem.total // (1024 * 1024)),
                    'power': float(power),
                }
                return self.gpu
            except Exception:
                self.nvml_initialized = False
        if not self.smi:
            return None
        try:
            result = subprocess.run(
                [self.smi, '--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total,power.draw',
                 '--format=csv,noheader,nounits'],
                capture_output=True, text=True, timeout=3,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
            )
            if result.returncode:
                return None
            rows = []
            for line in result.stdout.strip().splitlines():
                fields = [x.strip() for x in line.split(',')]
                if len(fields) != 6:
                    continue
                def number(s):
                    try:
                        return float(s)
                    except ValueError:
                        return None
                rows.append(dict(zip(['name', 'load', 'temp', 'memory_used', 'memory_total', 'power'],
                                     [fields[0]] + [number(s) for s in fields[1:]])))
            self.gpu = rows[0] if rows else None
        except (OSError, subprocess.TimeoutExpired):
            pass
        return self.gpu

    def git_info(self, now):
        if now - self.git_checked < 5 and self.git is not None:
            return self.git
        self.git_checked = now
        try:
            head_path = ROOT / '.git' / 'HEAD'
            if head_path.exists():
                content = head_path.read_text(encoding='utf-8', errors='ignore').strip()
                if content.startswith('ref: refs/heads/'):
                    branch = content[len('ref: refs/heads/'):]
                else:
                    branch = content[:7]
                self.git = {'branch': branch or 'main', 'dirty_count': 0}
            else:
                self.git = {'branch': 'No Git Repo', 'dirty_count': 0}
        except Exception:
            self.git = {'branch': 'No Git Repo', 'dirty_count': 0}
        return self.git

    def agent_info(self, now):
        if now - self.agent_checked < 10 and self.agent is not None:
            return self.agent
        self.agent_checked = now
        try:
            sessions_dir = Path.home() / '.codex' / 'sessions'
            if sessions_dir.exists():
                recent = [p for p in sessions_dir.glob('*.jsonl') if time.time() - p.stat().st_mtime < 120]
                if recent:
                    self.agent = {'status': 'Active (Running)', 'detail': f'{len(recent)} active session(s)'}
                    return self.agent
            self.agent = {'status': 'Idle / Ready', 'detail': 'Monitoring agent'}
        except Exception:
            self.agent = {'status': 'Ready', 'detail': 'Codex & Antigravity'}
        return self.agent

    def media_info(self, now):
        with self.media_lock:
            if now - self.media_checked >= 5 and not self.media_fetching:
                self.media_checked = now
                self.media_fetching = True
                threading.Thread(target=self._refresh_media_info, args=(now,), daemon=True,
                                 name='MediaSessionReader').start()
            cached = self.media.copy() if self.media else None
        if cached is None:
            cached = self._fallback_media()
        if str(cached.get('status', '')).lower() == 'playing':
            try:
                sampled_at = float(cached.get('position_sampled_at', now))
                elapsed = max(0.0, now - sampled_at)
                cached_position = float(cached.get('position') or 0) + elapsed
                cached['position'] = min(float(cached.get('duration') or cached_position), cached_position)
            except (TypeError, ValueError):
                pass
        return cached

    def _refresh_media_info(self, started_at):
        try:
            media = self._windows_media_session(started_at) or self._fallback_media()
        except Exception as exc:
            self.media_diagnostic = f'{type(exc).__name__}: {exc}'[:140]
            media = self._fallback_media()
        with self.media_lock:
            self.media = media
            self.media_fetching = False
            self.media_checked = time.monotonic()

    def _fallback_media(self):
        try:
            media_apps = {'spotify.exe': 'Spotify', 'vlc.exe': 'VLC Media', 'itunes.exe': 'iTunes', 'foobar2000.exe': 'foobar2000'}
            for proc in psutil.process_iter(['name']):
                pname = (proc.info.get('name') or '').lower()
                if pname in media_apps:
                    return {'title': media_apps[pname], 'artist': 'Active player',
                            'source': media_apps[pname], 'status': 'Player open',
                            'position': 0, 'duration': 0, 'thumbnail': None,
                            'diagnostic': self.media_diagnostic}
            return {'title': 'Nothing is playing', 'artist': 'Start audio or video on this PC',
                    'source': '', 'status': 'Idle', 'position': 0, 'duration': 0,
                    'thumbnail': None, 'diagnostic': self.media_diagnostic}
        except Exception:
            return {'title': 'Media unavailable', 'artist': 'No active media session detected',
                    'source': '', 'status': 'Unavailable', 'position': 0, 'duration': 0,
                    'thumbnail': None, 'diagnostic': self.media_diagnostic}

    def _windows_media_session(self, now):
        """Read metadata published by Windows media controls (Windows 10 1809+)."""
        if os.name != 'nt':
            self.media_diagnostic = 'Windows media sessions are unavailable on this platform'
            return None
        try:
            import asyncio
            from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager

            async def read_session():
                manager = await asyncio.wait_for(Manager.request_async(), timeout=3)
                sessions = list(manager.get_sessions())
                if not sessions:
                    self.media_diagnostic = 'Windows reports no active media sessions'
                    return None
                current = manager.get_current_session()
                session = current or sessions[0]
                for candidate in sessions:
                    candidate_status = getattr(candidate.get_playback_info(), 'playback_status', None)
                    if 'playing' in str(getattr(candidate_status, 'name', candidate_status)).lower():
                        session = candidate
                        break
                props = await asyncio.wait_for(session.try_get_media_properties_async(), timeout=3)
                playback = session.get_playback_info()
                timeline = session.get_timeline_properties()
                raw_status = getattr(playback, 'playback_status', None)
                status_value = str(getattr(raw_status, 'name', raw_status or 'Unknown')).split('.')[-1].replace('_', ' ').title()
                title = (getattr(props, 'title', '') or '').strip()
                artist = (getattr(props, 'artist', '') or '').strip()
                album = (getattr(props, 'album_title', '') or '').strip()
                source = str(getattr(session, 'source_app_user_model_id', '') or '').split('!')[0]
                if not title and not artist and not album:
                    self.media_diagnostic = 'The active session publishes no title or artist'
                    return None
                def seconds(value):
                    try:
                        return max(0.0, value.total_seconds())
                    except (AttributeError, TypeError):
                        return 0.0
                position = seconds(getattr(timeline, 'position', None))
                start = seconds(getattr(timeline, 'start_time', None))
                end = seconds(getattr(timeline, 'end_time', None))
                duration = max(0.0, end - start)
                if duration <= 0:
                    maximum = seconds(getattr(timeline, 'max_seek_time', None))
                    minimum = seconds(getattr(timeline, 'min_seek_time', None))
                    duration = max(0.0, maximum - minimum)
                position = max(0.0, position - start)
                art_key = f'{source}|{title}|{artist}|{album}'
                sampled_at = time.monotonic()
                try:
                    thumbnail = await asyncio.wait_for(
                        self._save_media_thumbnail(getattr(props, 'thumbnail', None), art_key), timeout=4)
                except TimeoutError:
                    thumbnail = None
                self.media_diagnostic = None
                return {'title': title or 'Unknown title', 'artist': artist or album or source or 'Unknown artist',
                        'album': album, 'source': source, 'status': status_value,
                        'position': min(position, duration) if duration else position,
                        'duration': duration, 'thumbnail': thumbnail,
                        'position_sampled_at': sampled_at}

            return asyncio.run(read_session())
        except ImportError:
            self.media_diagnostic = 'WinRT media bindings are missing; install requirements.txt'
            return None
        except (OSError, RuntimeError, AttributeError, TypeError, ValueError) as exc:
            self.media_diagnostic = f'{type(exc).__name__}: {exc}'[:140]
            return None
        except Exception as exc:
            self.media_diagnostic = f'{type(exc).__name__}: {exc}'[:140]
            return None

    async def _save_media_thumbnail(self, reference, art_key):
        if reference is None:
            return None
        try:
            target = OUT / 'media-artwork.png'
            if self.media_art_key == art_key and target.exists():
                return str(target)
            from winrt.windows.storage.streams import DataReader
            stream = await reference.open_read_async()
            size = int(stream.size)
            if not size or size > 12 * 1024 * 1024:
                return None
            reader = DataReader(stream.get_input_stream_at(0))
            await reader.load_async(size)
            blob = self._media_reader_bytes(reader, size)
            self._store_media_artwork(blob, target)
            self.media_art_key = art_key
            return str(target)
        except Exception:
            return None

    @staticmethod
    def _media_reader_bytes(reader, size):
        """PyWinRT DataReader.read_bytes fills a mutable buffer and returns None."""
        buffer = bytearray(size)
        reader.read_bytes(buffer)
        return bytes(buffer)

    @staticmethod
    def _store_media_artwork(blob, target):
        OUT.mkdir(exist_ok=True)
        temp = target.with_name(target.stem + '.tmp')
        with Image.open(BytesIO(blob)) as source:
            source.convert('RGB').save(temp, format='PNG')
        temp.replace(target)

    def sample(self, preferred='auto', need_processes=False):
        now = time.monotonic()
        elapsed = max(now - self.previous_time, 0.01)
        cpu = psutil.cpu_percent(None)
        self.history.append(cpu)
        mem = psutil.virtual_memory()
        stats = psutil.net_if_stats()
        addresses = psutil.net_if_addrs()
        counters = psutil.net_io_counters(pernic=True)
        interfaces = []
        for name, stat in stats.items():
            ips = [a.address for a in addresses.get(name, []) if a.family == socket.AF_INET and not a.address.startswith('127.')]
            if not ips:
                continue
            current = counters.get(name)
            previous = self.previous_net.get(name)
            rx = max(0, current.bytes_recv - previous.bytes_recv) / elapsed if current and previous else 0
            tx = max(0, current.bytes_sent - previous.bytes_sent) / elapsed if current and previous else 0
            interfaces.append({'name': name, 'up': stat.isup, 'ip': ips[0], 'speed': stat.speed, 'rx': rx, 'tx': tx})
        active = [i for i in interfaces if i['up']]
        chosen = next((i for i in interfaces if i['name'] == preferred), None)
        if chosen is None:
            chosen = next((i for i in active if i['name'].lower().startswith(('wi-fi', 'ethernet'))),
                          max(active, key=lambda i: i['rx'] + i['tx'], default=None))
        interfaces.sort(key=lambda i: (i['name'] != (chosen['name'] if chosen else ''), not i['up'], i['name']))
        disk_root = os.environ.get('SystemDrive', 'C:') + '/' if os.name == 'nt' else '/'
        disk = psutil.disk_usage(disk_root)
        io = psutil.disk_io_counters()
        disk_rx = max(0, io.read_bytes - self.previous_disk.read_bytes) / elapsed if io and self.previous_disk else 0
        disk_tx = max(0, io.write_bytes - self.previous_disk.write_bytes) / elapsed if io and self.previous_disk else 0
        self.previous_net = counters
        self.previous_disk = io
        self.previous_time = now

        if need_processes or (now - self.processes_checked > 8 and self.processes_cache):
            processes = []
            for proc in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_percent']):
                try:
                    info = proc.info
                    if info['pid'] != 0 and info['memory_info']:
                        processes.append({'pid': info['pid'], 'name': info['name'] or 'unknown',
                                          'ram': info['memory_info'].rss,
                                          'cpu': min(100, (info['cpu_percent'] or 0) / (psutil.cpu_count() or 1))})
                except (psutil.Error, OSError):
                    pass
            self.processes_cache = processes
            self.processes_checked = now
        else:
            processes = self.processes_cache

        if now - self.connections_checked > 10:
            self.connections_checked = now
            try:
                connections = psutil.net_connections(kind='tcp')
                established = [c for c in connections if c.status == 'ESTABLISHED']
                listening = [c for c in connections if c.status == 'LISTEN']
                ports = sorted({c.laddr.port for c in listening if c.laddr and c.laddr.port})
                self.connections = {'established': len(established),
                                    'listening': len(listening),
                                    'remote_hosts': len({c.raddr.ip for c in established if c.raddr}),
                                    'ports': ports[:8]}
                # Resolve process names separately and cache them with the socket snapshot.
                # Access may be denied for elevated/system processes; those are skipped.
                by_pid = {}
                for conn in established:
                    if conn.pid is not None:
                        by_pid[conn.pid] = by_pid.get(conn.pid, 0) + 1
                counts = []
                for pid, count in by_pid.items():
                    try:
                        counts.append({'pid': pid, 'name': psutil.Process(pid).name(), 'connections': count})
                    except (psutil.Error, OSError):
                        continue
                counts.sort(key=lambda item: (-item['connections'], item['name'].lower()))
                self.network_apps = {'top': counts[0] if counts else None,
                                     'checked_at': time.time(), 'visible_processes': len(counts)}
            except (psutil.Error, OSError, RuntimeError):
                # Preserve the last successful snapshot if Windows briefly denies access.
                if self.connections is None:
                    self.connections = {'established': None, 'listening': None,
                                        'remote_hosts': None, 'ports': []}

        data = {
            'host': socket.gethostname(),
            'cpu_name': self.cpu_name,
            'cpu': cpu,
            'cores': psutil.cpu_count(logical=False),
            'threads': psutil.cpu_count(),
            'ram_percent': mem.percent,
            'ram_used': mem.total - mem.available,
            'ram_total': mem.total,
            'disk_percent': disk.percent,
            'disk_free': disk.free,
            'disk_root': disk_root.rstrip('/') or '/',
            'disk_rx': disk_rx,
            'disk_tx': disk_tx,
            'network': chosen,
            'interfaces': interfaces,
            'connections': self.connections,
            'network_apps': self.network_apps,
            'prayer': {},
            'gpu': self.gpu_info(now),
            'git': self.git_info(now),
            'agent': self.agent_info(now),
            'media': self.media_info(now),
            'uptime': max(0, time.time() - psutil.boot_time()),
            'history': list(self.history),
            'process_count': len(processes),
            'processes': sorted(processes, key=lambda p: p['ram'], reverse=True)[:5],
            'cpu_processes': sorted(processes, key=lambda p: p['cpu'], reverse=True)[:3],
            'time': datetime.now(timezone(timedelta(hours=3))).strftime('%H:%M:%S'),
            'sampled_at': time.time(),
        }
        return data

def shortened(draw, text, max_width, size=16):
    return fit_text(draw, text, font(size), max_width)


CRYPTO_GREEN = '#30ddb0'
CRYPTO_RED = '#ff6579'

def render_crypto_portrait(data, settings=None):
    colors = palette(settings or DEFAULTS)
    im = Image.new('RGB', (320, 480), colors['bg'])
    d = ImageDraw.Draw(im)

    def text(x, y, value, size=16, color='text'):
        d.text((x, y), shortened(d, value, 300 - x, size), font=font(size), fill=colors.get(color, color))

    crypto = data.get('crypto') or {}
    btc = crypto.get('btc') or {}
    eth = crypto.get('eth') or {}

    draw_page_header(d, im.width, PAGE_NAMES['crypto'], '24-hour spot prices · USD', colors)

    from theme_icons import draw_bitcoin_icon, draw_ethereum_icon

    def draw_coin_panel(coin, top, bottom, sym, name, is_btc=True):
        panel_bg = '#191207' if is_btc else '#0d1224'
        panel_border = '#5c3706' if is_btc else '#243160'
        bar_fill = '#f7931a' if is_btc else '#627eea'
        track_bg = '#2c1f0d' if is_btc else '#1b2344'

        d.rounded_rectangle((12, top, 307, bottom), radius=12, fill=panel_bg, outline=panel_border, width=1)
        if is_btc:
            draw_bitcoin_icon(d, 22, top + 10, size=24)
            d.text((54, top + 11), name, font=font(16), fill='#ffffff')
            d.text((120, top + 13), 'BTC / USD', font=font(12), fill=colors['muted'])
        else:
            draw_ethereum_icon(d, 22, top + 10, size=24)
            d.text((54, top + 11), name, font=font(16), fill='#ffffff')
            d.text((126, top + 13), 'ETH / USD', font=font(12), fill=colors['muted'])

        source = crypto.get('source', 'Spot')
        d.text((216, top + 13), source, font=font(11), fill=colors['muted'])

        price = coin.get('price')
        if price is None:
            err = crypto.get('error') or 'Connecting to market...'
            d.text((24, top + 50), '--', font=font(24), fill=colors['muted'])
            d.text((24, top + 90), shortened(d, err, 260, 13), font=font(13), fill=colors['orange'])
            return

        price_str = f"${price:,.2f}"
        d.text((24, top + 42), price_str, font=font(23), fill='#ffffff')
        chg = coin.get('change_24h', 0)
        chg_col = CRYPTO_GREEN if chg >= 0 else CRYPTO_RED
        chg_bg = '#0e3a2a' if chg >= 0 else '#42161e'
        d.rounded_rectangle((210, top + 44, 297, top + 68), radius=6, fill=chg_bg)
        chg_txt = f"+{chg:.2f}%" if chg >= 0 else f"{chg:.2f}%"
        d.text((218, top + 48), chg_txt, font=font(13), fill=chg_col)

        high = coin.get('high_24h', price)
        low = coin.get('low_24h', price)
        d.text((24, top + 76), '24h High:', font=font(12), fill=colors['muted'])
        d.text((82, top + 76), f"${high:,.2f}", font=font(12), fill=CRYPTO_GREEN)
        d.text((168, top + 76), '24h Low:', font=font(12), fill=colors['muted'])
        d.text((224, top + 76), f"${low:,.2f}", font=font(12), fill=colors['orange'])

        d.rounded_rectangle((24, top + 100, 297, top + 107), radius=3, fill=track_bg)
        pct = max(0, min(100, (price - low) / (high - low) * 100)) if high > low else 50
        bar_w = int(273 * pct / 100)
        if bar_w > 0:
            d.rounded_rectangle((24, top + 100, 24 + bar_w, top + 107), radius=3, fill=bar_fill)
        d.text((24, top + 112), f"24h Range: {pct:.0f}% to high", font=font(11), fill=colors['muted'])

        vol_str = human_usd(coin.get('volume_quote'))
        diff = coin.get('price_change', 0)
        diff_txt = f"+${diff:,.2f}" if diff >= 0 else f"-${abs(diff):,.2f}"
        d.text((24, top + 136), f"Vol: {vol_str}", font=font(12), fill=colors['muted'])
        d.text((168, top + 136), f"24h Chg: {diff_txt}", font=font(12), fill=chg_col)

    draw_coin_panel(btc, 66, 248, 'BTC', 'Bitcoin', is_btc=True)
    draw_coin_panel(eth, 258, 440, 'ETH', 'Ethereum', is_btc=False)

    upd = crypto.get('updated_at')
    upd_str = datetime.fromtimestamp(upd).strftime('%H:%M:%S') if upd else 'Pending'
    text(16, 452, f"Updated {upd_str} • 24h USD Spot • Auto-refreshes", 11, 'muted')
    return im

def render_crypto_landscape(data, settings=None):
    colors = palette(settings or DEFAULTS)
    im = Image.new('RGB', (480, 320), colors['bg'])
    d = ImageDraw.Draw(im)

    def text(x, y, value, size=16, color='text', width=204):
        d.text((x, y), shortened(d, value, width, size), font=font(size), fill=colors.get(color, color))

    crypto = data.get('crypto') or {}
    btc = crypto.get('btc') or {}
    eth = crypto.get('eth') or {}

    draw_page_header(d, im.width, PAGE_NAMES['crypto'], '24-hour spot prices · USD', colors)

    from theme_icons import draw_bitcoin_icon, draw_ethereum_icon

    def draw_col(coin, left, right, sym, name, is_btc=True):
        panel_bg = '#191207' if is_btc else '#0d1224'
        panel_border = '#5c3706' if is_btc else '#243160'
        bar_fill = '#f7931a' if is_btc else '#627eea'
        track_bg = '#2c1f0d' if is_btc else '#1b2344'

        d.rounded_rectangle((left, 56, right, 294), radius=10, fill=panel_bg, outline=panel_border, width=1)
        if is_btc:
            draw_bitcoin_icon(d, left + 14, 66, size=24)
            d.text((left + 46, 68), name, font=font(16), fill='#ffffff')
            d.text((left + 112, 70), 'BTC / USD', font=font(11), fill=colors['muted'])
        else:
            draw_ethereum_icon(d, left + 14, 66, size=24)
            d.text((left + 46, 68), name, font=font(16), fill='#ffffff')
            d.text((left + 118, 70), 'ETH / USD', font=font(11), fill=colors['muted'])

        price = coin.get('price')
        if price is None:
            err = crypto.get('error') or 'Connecting to market...'
            d.text((left + 12, 110), '--', font=font(24), fill=colors['muted'])
            d.text((left + 12, 150), shortened(d, err, 190, 13), font=font(13), fill=colors['orange'])
            return

        price_str = f"${price:,.2f}"
        d.text((left + 12, 98), price_str, font=font(20), fill='#ffffff')
        chg = coin.get('change_24h', 0)
        chg_col = CRYPTO_GREEN if chg >= 0 else CRYPTO_RED
        chg_bg = '#0e3a2a' if chg >= 0 else '#42161e'
        d.rounded_rectangle((right - 86, 100, right - 12, 122), radius=5, fill=chg_bg)
        chg_txt = f"+{chg:.2f}%" if chg >= 0 else f"{chg:.2f}%"
        d.text((right - 80, 103), chg_txt, font=font(12), fill=chg_col)

        high = coin.get('high_24h', price)
        low = coin.get('low_24h', price)
        d.text((left + 12, 130), f"H: ${high:,.2f}", font=font(12), fill=CRYPTO_GREEN)
        d.text((left + 120, 130), f"L: ${low:,.2f}", font=font(12), fill=colors['orange'])

        track_w = (right - 12) - (left + 12)
        d.rounded_rectangle((left + 12, 154, right - 12, 161), radius=3, fill=track_bg)
        pct = max(0, min(100, (price - low) / (high - low) * 100)) if high > low else 50
        bar_w = int(track_w * pct / 100)
        if bar_w > 0:
            d.rounded_rectangle((left + 12, 154, left + 12 + bar_w, 161), radius=3, fill=bar_fill)
        d.text((left + 12, 166), f"24h Range: {pct:.0f}% to high", font=font(11), fill=colors['muted'])

        vol_str = human_usd(coin.get('volume_quote'))
        diff = coin.get('price_change', 0)
        diff_txt = f"+${diff:,.2f}" if diff >= 0 else f"-${abs(diff):,.2f}"
        d.text((left + 12, 192), f"24h Vol: {vol_str}", font=font(13), fill=colors['muted'])
        d.text((left + 12, 216), f"24h Chg: {diff_txt}", font=font(13), fill=chg_col)
        d.text((left + 12, 240), f"24h Low:  ${low:,.2f}", font=font(12), fill=colors['muted'])
        d.text((left + 12, 260), f"24h High: ${high:,.2f}", font=font(12), fill=colors['muted'])

    draw_col(btc, 8, 238, 'BTC', 'Bitcoin', is_btc=True)
    draw_col(eth, 242, 472, 'ETH', 'Ethereum', is_btc=False)

    upd = crypto.get('updated_at')
    upd_str = datetime.fromtimestamp(upd).strftime('%H:%M:%S') if upd else 'Pending'
    source = crypto.get('source', 'Spot')
    text(16, 302, f"Updated {upd_str} • {source} • 24h USD", 11, 'muted', 450)
    return im

def render_crypto(data, size=(320, 480), settings=None):
    if size == (480, 320):
        return render_crypto_landscape(data, settings)
    return render_crypto_portrait(data, settings)

def render_prayer(data, size=(320, 480), settings=None):
    """Dedicated prayer schedule with a prominent live next-prayer countdown."""
    colors = palette(settings or DEFAULTS)
    im = Image.new('RGB', size, colors['bg'])
    d = ImageDraw.Draw(im)
    width, height = size
    landscape = width > height
    accent = colors.get('green', '#30ddb0')
    prayer = data.get('prayer') or {}
    times = prayer.get('times') or {}
    next_name = prayer.get('next_name')
    location = prayer.get('location') or 'Set a location in dashboard settings'
    status_note = ('Using cached schedule (offline)' if prayer.get('error') and times
                   else (prayer.get('error') or ''))

    def text(x, y, value, size=16, color='text', max_width=None):
        value = str(value)
        limit = max_width if max_width is not None else width - x - 14
        d.text((x, y), shortened(d, value, limit, size), font=font(size),
               fill=colors.get(color, color))

    def row(y, label, value, selected=False, x=16, row_width=None, row_height=37):
        row_width = row_width or width - 32
        if selected:
            d.rounded_rectangle((x, y, x + row_width, y + row_height - 3), radius=7,
                                fill=colors['panel'])
        text(x + 12, y + 7, label, 17, 'green' if selected else 'text', row_width - 78)
        text(x + row_width - 70, y + 7, value or '--:--', 17,
             'green' if selected else 'muted', 58)

    draw_page_header(d, width, PAGE_NAMES['prayer'], location, colors)

    if landscape:
        # Side-by-side countdown and schedule keep all five times readable on 480x320.
        d.rounded_rectangle((12, 62, 231, 277), radius=12, fill=colors['panel'])
        d.rounded_rectangle((244, 62, 468, 277), radius=12, fill=colors['panel'])
        text(25, 76, 'NEXT PRAYER', 12, 'muted', 190)
        text(25, 105, next_name or 'Loading', 30, 'green', 190)
        text(25, 151, f"in {prayer.get('remaining', '--')}", 21, 'text', 190)
        text(25, 190, f"At {prayer.get('next_time', '--:--')}", 16, 'muted', 190)
        text(25, 231, prayer.get('timezone') or '', 12, 'muted', 190)
        for index, name in enumerate(('Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha')):
            row(73 + index * 38, name, times.get(name), name == next_name,
                x=252, row_width=208, row_height=35)
        footer = status_note or prayer.get('date') or 'Calculated daily schedule'
        text(14, 291, footer, 10 if status_note else 11, 'orange' if status_note else 'muted', 240)
        text(246, 291, 'Check local mosque adjustments', 10, 'muted', 222)
    else:
        d.rounded_rectangle((12, 66, 308, 171), radius=12, fill=colors['panel'])
        text(25, 77, 'NEXT PRAYER', 12, 'muted', 270)
        text(25, 99, next_name or 'Loading', 28, 'green', 270)
        text(25, 136, f"in {prayer.get('remaining', '--')}  •  {prayer.get('next_time', '--:--')}",
             17, 'text', 270)
        for index, name in enumerate(('Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha')):
            row(183 + index * 43, name, times.get(name), name == next_name,
                x=16, row_width=288, row_height=39)
        footer = status_note or prayer.get('date') or 'Calculated daily schedule'
        text(16, 414, footer, 10 if status_note else 11, 'orange' if status_note else 'muted', 288)
        text(16, 440, 'Times may need local mosque adjustments', 10, 'muted', 288)
        text(16, 459, prayer.get('timezone') or '', 10, 'muted', 288)
    return im

def wrap_media_title(draw, title, title_font, width):
    """Wrap logical text, measuring each line after Arabic shaping."""
    lines = []
    line = ''
    def fits(value):
        return draw.textlength(shape_display_text(value), font=title_font) <= width

    for word in title.split():
        candidate = f'{line} {word}' if line else word
        if fits(candidate):
            line = candidate
            continue
        if line:
            lines.append(line)
            line = ''
        # URLs and other unbroken words still need to fit the title area.
        for char in word:
            if line and not unicodedata.combining(char) and not fits(line + char):
                lines.append(line)
                line = ''
            line += char
    if line:
        lines.append(line)
    return lines


def render_media(data, size=(320, 480), settings=None):
    """Dedicated now-playing page with cover art and a playback timeline."""
    colors = palette(settings or DEFAULTS)
    im = Image.new('RGB', size, colors['bg'])
    d = ImageDraw.Draw(im)
    width, height = size
    media = data.get('media') or {}
    title = str(media.get('title') or '').strip() or 'Nothing is playing'
    artist = media.get('artist') or 'Start audio or video on this PC'
    status = str(media.get('status') or 'Idle').replace('_', ' ').title()
    source = media.get('source') or 'WINDOWS MEDIA SESSION'
    accent = colors.get('green', '#30ddb0')

    def text(x, y, value, font_size, color='text', max_width=None):
        d.text((x, y), shortened(d, str(value), max_width or (width - x - 16), font_size),
               font=font(font_size), fill=colors.get(color, color))

    draw_page_header(d, width, PAGE_NAMES['media'], source, colors)
    if width > height:
        art_size, art_x, art_y = 186, 18, 68
        detail_x, detail_y = 220, 65
        title_size, line_height, lines_per_page = 23, 28, 4
        artist_y, album_y = 209, 235
        bar_y, footer_y = 267, 281
    else:
        art_size, art_x, art_y = 188, (width - 188) // 2, 64
        detail_x, detail_y = 18, 258
        title_size, line_height, lines_per_page = 25, 30, 3
        artist_y, album_y = 375, 400
        bar_y, footer_y = 430, 445

    detail_width = width - detail_x - 18
    bar_x, bar_w = 18, width - 36
    text(detail_x, detail_y, status.upper(), 15, 'text', detail_width)
    title_font = font(title_size)
    lines = wrap_media_title(d, title, title_font, detail_width - 4)
    page_count = (len(lines) + lines_per_page - 1) // lines_per_page
    # Keep each group stationary long enough to read, and restart on track changes.
    page_index = int(data.get('media_title_elapsed', 0) // 5) % page_count
    if page_count > 1:
        d.text((width - 18, detail_y), f'{page_index + 1}/{page_count}', anchor='ra',
               font=font(14), fill=colors['muted'])
    direction = next((unicodedata.bidirectional(char) for char in title
                      if unicodedata.bidirectional(char) in ('L', 'R', 'AL')), 'L')
    title_x = width - 20 if direction != 'L' else detail_x
    start = page_index * lines_per_page
    for index, line in enumerate(lines[start:start + lines_per_page]):
        d.text((title_x, detail_y + 24 + index * line_height), shape_display_text(line),
               anchor='ra' if direction != 'L' else 'la', font=title_font, fill=colors['text'])
    text(detail_x, artist_y, artist, 19, 'muted', detail_width)
    if media.get('album') and media['album'] != artist:
        text(detail_x, album_y, media['album'], 15, 'muted', detail_width)

    art_path = media.get('thumbnail')
    if art_path:
        try:
            with Image.open(art_path) as artwork:
                cover = ImageOps.fit(artwork.convert('RGB'), (art_size, art_size), method=Image.Resampling.LANCZOS)
            im.paste(cover, (art_x, art_y))
            d.rounded_rectangle((art_x, art_y, art_x + art_size, art_y + art_size), radius=8,
                                outline=colors['panel'], width=2)
        except (OSError, ValueError):
            art_path = None
    if not art_path:
        d.rounded_rectangle((art_x, art_y, art_x + art_size, art_y + art_size), radius=12,
                            fill=colors['panel'])
        center = (art_x + art_size // 2, art_y + art_size // 2)
        radius = min(art_size // 2 - 15, 70)
        d.ellipse((center[0] - radius, center[1] - radius,
                   center[0] + radius, center[1] + radius), fill='#101a2a', outline=accent, width=3)
        for ring in (0.28, 0.52, 0.76):
            r = int(radius * ring)
            d.ellipse((center[0] - r, center[1] - r, center[0] + r, center[1] + r),
                      outline='#344762', width=2)
        d.ellipse((center[0] - 13, center[1] - 13, center[0] + 13, center[1] + 13), fill=accent)

    try:
        duration = max(0.0, float(media.get('duration') or 0))
        position = max(0.0, float(media.get('position') or 0))
    except (ValueError, TypeError):
        duration, position = 0.0, 0.0
    if duration:
        position = min(position, duration)
        progress = position / duration
    else:
        progress = 0.0
    d.rounded_rectangle((bar_x, bar_y, bar_x + bar_w, bar_y + 8), radius=4, fill='#344762')
    if progress:
        d.rounded_rectangle((bar_x, bar_y, bar_x + max(5, int(bar_w * progress)), bar_y + 8),
                            radius=4, fill=accent)

    def stamp(seconds):
        seconds = max(0, int(seconds))
        return f'{seconds // 60}:{seconds % 60:02d}'
    text(bar_x, footer_y, stamp(position), 17)
    if duration:
        d.text((width // 2, footer_y), f'{progress * 100:.1f}%', anchor='ma',
               font=font(16), fill=colors['muted'])
    d.text((bar_x + bar_w, footer_y), stamp(duration) if duration else '--:--', anchor='ra',
           font=font(17), fill=colors['text'])
    return im

def render(data, page='overview', size=(320,480), settings=None):
    if page == 'seinfeld':
        from seinfeld_content import render_seinfeld
        return render_seinfeld(data, size, settings)
    if page == 'crypto': return render_crypto(data, size, settings)
    if page == 'prayer': return render_prayer(data, size, settings)
    if page == 'media': return render_media(data, size, settings)
    if page in ('ai','custom'): return render_cards(data,page,size,settings or DEFAULTS)
    if size==(480,320): return render_landscape(data,page,settings)
    colors = palette(settings or DEFAULTS)
    im=Image.new('RGB',(320,480),colors['bg']); d=ImageDraw.Draw(im)
    def text(x,y,value,size=16,color='text'):
        d.text((x,y),shortened(d,value,300-x,size),font=font(size),fill=colors.get(color,color))
    def panel(top,bottom): d.rounded_rectangle((12,top,307,bottom),radius=12,fill=colors['panel'])
    def bar(y,value,color='green'):
        d.rounded_rectangle((24,y,294,y+7),radius=3,fill='#253a53')
        width=round(270*max(0,min(100,value))/100)
        if width:
            d.rounded_rectangle((24,y,24+width,y+7),radius=3,fill=colors[color])
    draw_page_header(d, 320, PAGE_NAMES[page], f"{data['host']} · {data['time']}", colors)
    if page=='overview':
        panel(70,176); text(24,80,'CPU',13,'muted'); text(245,77,f"{data['cpu']:.0f}%",23,'green')
        text(24,110,data['cpu_name'],13); bar(138,data['cpu'])
        history=data['history']; points=[(24+i*270/max(1,len(history)-1),168-v*.15) for i,v in enumerate(history)]
        if len(points)>1: d.line(points,fill=colors['green'],width=2)
        panel(186,253); text(24,196,'MEMORY',13,'muted'); text(234,192,f"{data['ram_percent']:.0f}%",23,'blue')
        text(24,219,f"{human_bytes(data['ram_used'])} / {human_bytes(data['ram_total'])}",14); bar(242,data['ram_percent'],'blue')
        panel(263,343); gpu=data['gpu']
        text(24,272,gpu['name'] if gpu else 'GPU data unavailable',14,'muted')
        if gpu:
            load=f"{gpu['load']:.0f}%" if gpu['load'] is not None else '--'
            temp=f"{gpu['temp']:.0f} C" if gpu['temp'] is not None else '--'
            power=f"{gpu['power']:.0f} W" if gpu['power'] is not None else '--'
            text(24,299,f'{load} load   {temp}   {power}',19,'orange')
            if gpu['memory_used'] is not None and gpu['memory_total'] is not None:
                text(24,324,f"VRAM {gpu['memory_used']/1024:.1f} / {gpu['memory_total']/1024:.1f} GiB",12,'muted')
        panel(353,444); net=data['network']
        text(24,363,f"{data.get('disk_root', 'Disk')} {human_bytes(data['disk_free'])} free",16)
        bar(388,data['disk_percent'],'orange' if data['disk_percent']>90 else 'blue')
        text(24,404,net['name'] if net else 'No active IPv4 connection',13,'muted')
        if net: text(24,421,f"Down {human_bytes(net['rx'])}/s   Up {human_bytes(net['tx'])}/s",13,'green')
    elif page=='network':
        panel(70,212); net=data['network']
        text(24,81,net['name'] if net else 'No active network',22,'green')
        if net:
            text(24,115,net['ip'],23); text(24,148,f"Link {net['speed']} Mbps" if net['speed'] else 'Link speed unavailable',14,'muted')
            text(24,173,f"Down  {human_bytes(net['rx'])}/s",17,'blue')
            text(24,194,f"Up       {human_bytes(net['tx'])}/s",14,'green')
        panel(223,350); text(24,232,'ADAPTERS WITH IPv4',13,'muted')
        for index,net in enumerate(data['interfaces'][:4]):
            text(24,255+index*22,f"{'ON' if net['up'] else 'OFF'}  {net['name']}",15,'green' if net['up'] else 'muted')
        panel(360,444); con=data['connections']
        text(24,370,'LOCAL TCP CONNECTIONS',13,'muted')
        text(24,397,f"{con['established']} active / {con['listening']} listening" if con else 'Details unavailable',18)
        text(24,423,'Adapter link is not an internet test',12,'muted')
    else:
        panel(70,300); text(24,80,'LARGEST MEMORY USERS',13,'muted')
        for index,proc in enumerate(data['processes']):
            y=108+index*36
            text(24,y,proc['name'],16); text(24,y+20,f"PID {proc['pid']}   {human_bytes(proc['ram'])}",12,'muted')
        panel(310,444); text(24,320,'CPU USERS / MACHINE SHARE',13,'muted')
        for index,proc in enumerate(data['cpu_processes']):
            text(24,346+index*26,f"{proc['cpu']:.1f}%   {proc['name']}",16,'orange')
        text(24,423,f"{data['process_count']} readable processes",12,'muted')
    hours=int(data['uptime']//3600); minutes=int(data['uptime']//60%60)
    text(16,458,f'Up {hours}h {minutes}m  |  {data["cores"]}C / {data["threads"]}T',12,'muted')
    return im

def render_landscape(data, page, settings=None):
    if page == 'seinfeld':
        from seinfeld_content import render_seinfeld
        return render_seinfeld(data, (480, 320), settings)
    if page == 'crypto': return render_crypto_landscape(data, settings)
    colors = palette(settings or DEFAULTS)
    im=Image.new('RGB',(480,320),colors['bg']); d=ImageDraw.Draw(im)
    def text(x,y,value,size=16,color='text',width=204):
        d.text((x,y),shortened(d,value,width,size),font=font(size),fill=colors.get(color,color))
    def panel(x,y,height): d.rounded_rectangle((x,y,x+224,y+height),radius=10,fill=colors['panel'])
    def bar(x,y,value,color='green'):
        d.rounded_rectangle((x,y,x+198,y+6),radius=3,fill='#253a53')
        length=int(198*max(0,min(value,100))/100)
        if length:
            d.rounded_rectangle((x,y,x+length,y+6),radius=3,fill=colors[color])
    draw_page_header(d, 480, PAGE_NAMES[page], f"{data['host']} · {data['time']}", colors)
    if page=='overview':
        panel(8,63,111); text(20,72,f"CPU  {data['cpu']:.0f}%",21,'green')
        text(20,106,data['cpu_name'],12); bar(20,136,data['cpu'])
        text(20,152,f"{data['cores']} cores / {data['threads']} threads",12,'muted')
        panel(8,184,108); text(20,194,f"RAM  {data['ram_percent']:.0f}%",21,'blue')
        text(20,230,f"{human_bytes(data['ram_used'])} / {human_bytes(data['ram_total'])}",14)
        bar(20,268,data['ram_percent'],'blue')
        panel(246,63,111); gpu=data['gpu']; text(258,74,gpu['name'] if gpu else 'GPU unavailable',13,'muted')
        if gpu:
            load=f"{gpu['load']:.0f}%" if gpu['load'] is not None else '--'
            temp=f"{gpu['temp']:.0f} C" if gpu['temp'] is not None else '--'
            power=f"{gpu['power']:.0f} W" if gpu['power'] is not None else '--'
            text(258,105,f'{load} / {temp} / {power}',19,'orange')
            if gpu['memory_used'] is not None: text(258,146,f"VRAM {gpu['memory_used']/1024:.1f} GiB",13,'muted')
        panel(246,184,108); text(258,194,f"{data.get('disk_root', 'Disk')} {human_bytes(data['disk_free'])} free",16)
        bar(258,222,data['disk_percent'],'blue'); net=data['network']
        text(258,240,net['name'] if net else 'No active network',13,'muted')
        if net: text(258,263,f"Down {human_bytes(net['rx'])}/s",14,'green')
    elif page=='network':
        panel(8,63,229); net=data['network']
        text(20,74,net['name'] if net else 'No active network',22,'green')
        if net:
            text(20,111,net['ip'],21); text(20,150,f"Link {net['speed']} Mbps",15,'muted')
            text(20,188,f"Down {human_bytes(net['rx'])}/s",17,'blue')
            text(20,222,f"Up {human_bytes(net['tx'])}/s",17,'green')
            text(20,267,'Link != internet availability',12,'muted')
        panel(246,63,229); text(258,76,'NETWORK ADAPTERS',13,'muted')
        for index,net in enumerate(data['interfaces'][:4]):
            text(258,106+index*26,f"{'ON' if net['up'] else 'OFF'}  {net['name']}",14,'green' if net['up'] else 'muted')
        con=data['connections']; text(258,228,'LOCAL TCP',13,'muted')
        text(258,253,f"{con['established']} active / {con['listening']} listening" if con else 'Details unavailable',15)
    else:
        panel(8,63,229); text(20,76,'MEMORY USERS',13,'muted')
        for index,proc in enumerate(data['processes'][:4]):
            y=105+index*44; text(20,y,proc['name'],16)
            text(20,y+23,human_bytes(proc['ram']),13,'blue')
        panel(246,63,229); text(258,76,'CPU / MACHINE SHARE',13,'muted')
        for index,proc in enumerate(data['cpu_processes']):
            y=109+index*43; text(258,y,proc['name'],15); text(258,y+21,f"{proc['cpu']:.1f}%",13,'orange')
        text(258,267,f"{data['process_count']} readable apps",13,'muted')
    text(16,299,f"Up {int(data['uptime']//3600)}h {int(data['uptime']//60%60)}m",12,'muted')
    return im

class SingleInstanceLock:
    def __init__(self, name="Local\\TuringUsbDisplayDashboardMutex"):
        self.name = name
        self.mutex = None
        self.socket_guard = None
        try:
            import ctypes
            self.kernel32 = ctypes.windll.kernel32
            self.mutex = self.kernel32.CreateMutexW(None, False, self.name)
            if self.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                raise RuntimeError('A dashboard is already running')
        except (AttributeError, OSError, ImportError):
            self.socket_guard = socket.socket()
            try:
                self.socket_guard.bind(('127.0.0.1', 48735))
                self.socket_guard.listen(1)
            except OSError:
                raise RuntimeError('A dashboard is already running')

    def close(self):
        if self.mutex:
            try:
                self.kernel32.CloseHandle(self.mutex)
            except Exception:
                pass
            self.mutex = None
        if self.socket_guard:
            try:
                self.socket_guard.close()
            except Exception:
                pass
            self.socket_guard = None

def is_night_time(settings):
    if not settings.get('night_mode', False):
        return False
    now_hour = datetime.now().hour
    start = settings.get('night_start', 23)
    end = settings.get('night_end', 7)
    if start <= end:
        return start <= now_hour < end
    return now_hour >= start or now_hour < end

def changed_regions(previous, current, band_height=32):
    if previous is None or previous.size != current.size:
        return [(0, 0, current.width, current.height)]
    raw_regions = []
    for y in range(0, current.height, band_height):
        box = (0, y, current.width, min(current.height, y + band_height))
        bbox = ImageChops.difference(previous.crop(box), current.crop(box)).getbbox()
        if bbox:
            raw_regions.append((bbox[0], y + bbox[1], bbox[2], y + bbox[3]))
    if not raw_regions:
        return []
    # Merge vertically adjacent rectangles that have identical or overlapping horizontal bounds
    merged = []
    current_box = raw_regions[0]
    for box in raw_regions[1:]:
        if current_box[3] == box[1] and abs(current_box[0] - box[0]) <= 8 and abs(current_box[2] - box[2]) <= 8:
            current_box = (min(current_box[0], box[0]), current_box[1], max(current_box[2], box[2]), box[3])
        else:
            merged.append(current_box)
            current_box = box
    merged.append(current_box)
    return merged

def write_status(status):
    target = OUT / 'dashboard-status.json'
    temp = OUT / f'dashboard-status-{os.getpid()}.tmp'
    try:
        temp.write_text(json.dumps(status, indent=2), encoding='utf-8')
        for attempt in range(6):
            try:
                temp.replace(target)
                return
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.05)
    except OSError as exc:
        logging.warning('Could not refresh dashboard status: %s', exc)
    finally:
        try:
            temp.unlink(missing_ok=True)
        except OSError:
            pass

def run(args):
    OUT.mkdir(exist_ok=True)
    logging.basicConfig(filename=OUT/'dashboard.log',level=logging.INFO,format='%(asctime)s %(message)s')
    settings=read_settings()
    if args.page: settings['page']=args.page
    if args.preview:
        collector=Collector(); time.sleep(.3); data=collector.sample(settings['network'], need_processes=True)
        try: data['ai']=json.loads((OUT/'ai-usage.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): data['ai']={}
        try: data['crypto']=json.loads((OUT/'crypto-data.json').read_text(encoding='utf-8'))
        except (OSError,ValueError): data['crypto'] = {}
        prayers = PrayerTimesCollector(OUT/'prayer-times.json')
        payload = prayers.cached_schedule(settings['prayer_city'], settings['prayer_country'],
                                          settings['prayer_method'], settings['prayer_school'])
        data['prayer'] = {**payload, **(next_prayer(payload) or {})}
        pages = [args.page] if args.page and args.page != 'auto' else PAGES
        for page in pages:
            render(data, page, settings=settings).save(OUT / f'dashboard-{page}.png')
            render(data, page, size=(480, 320), settings=settings).save(OUT / f'dashboard-{page}-landscape.png')
        (OUT/'pc-snapshot.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
        print('Created dashboard previews and PC snapshot'); return

    # Win32 Named Mutex / local socket single instance guard
    guard = SingleInstanceLock()
    (OUT/'dashboard.pid').write_text(str(os.getpid()))
    stop_file=OUT/'dashboard.stop'
    stop_file.unlink(missing_ok=True)
    collector=Collector(); ai=UsageCollector(OUT); crypto=CryptoCollector(OUT)
    prayers=PrayerTimesCollector(OUT/'prayer-times.json'); screen=None; previous=None; started=time.monotonic(); transferred=0; frames=0
    mode_key=None; orientation=None; brightness=None; error=None; screen_sleeping=False
    status = {'pid': os.getpid(), 'running': True, 'frames': 0, 'pixel_bytes': 0, 'data': {}}
    media_title_key = None
    media_title_started = started
    logging.info('Starting dashboard PID %s',os.getpid())
    try:
        while not stop_file.exists() and (args.seconds==0 or time.monotonic()-started<args.seconds):
            tick=time.monotonic(); settings=read_settings()
            if args.page: settings['page']=args.page
            pages=settings['enabled_pages']
            page=settings['page'] if settings['page']!='auto' else pages[int((tick-started)/settings['rotate_seconds'])%len(pages)]

            # Check night mode / screen sleep schedule
            sleeping = is_night_time(settings)
            if sleeping:
                media_title_key = None
                if screen and not screen_sleeping:
                    try: screen.display_power(False)
                    except Exception: pass
                    screen_sleeping = True
                    logging.info('Screen entered night mode (display turned off)')
                status.update(page=page, mode=settings['mode'], sleeping=True, error=None,
                              device=screen.device.device if screen else None, updated_at=time.time())
                write_status(status)
                time.sleep(1)
                continue
            elif screen_sleeping:
                if screen:
                    try:
                        screen.display_power(True)
                        screen.brightness(settings['brightness'])
                    except Exception: pass
                screen_sleeping = False
                previous = None
                logging.info('Screen woke up from night mode')

            next_req = OUT / 'seinfeld-next.request'
            if next_req.exists():
                next_req.unlink(missing_ok=True)
                try:
                    from seinfeld_content import get_seinfeld_player
                    get_seinfeld_player().next_meme()
                except Exception: pass

            need_proc = (page == 'processes' or 'top_app' in settings.get('widgets', []))
            data=collector.sample(settings['network'], need_processes=need_proc)
            showing_media = page == 'media' and settings['mode'] == 'dashboard'
            media_key = (data['media'].get('source'), data['media'].get('title')) if showing_media else None
            if media_key != media_title_key:
                media_title_key = media_key
                media_title_started = tick
            if showing_media:
                data['media_title_elapsed'] = tick - media_title_started
            data['ai']=ai.sample()
            data['crypto']=crypto.sample()
            prayer_payload = prayers.sample(settings['prayer_city'], settings['prayer_country'],
                                            settings['prayer_method'], settings['prayer_school'])
            data['prayer'] = {**prayer_payload, **(next_prayer(prayer_payload) or {})}
            try:
                if screen is None or orientation!=settings['orientation']:
                    if screen: screen.serial.close()
                    screen=None
                    screen=Display(orientation=settings['orientation']); screen.initialize(settings['brightness'])
                    orientation=settings['orientation']; brightness=settings['brightness']; previous=None
                if brightness!=settings['brightness']:
                    screen.brightness(settings['brightness']); brightness=settings['brightness']
                size=(screen.width,screen.height)
                if settings['mode']=='image' and settings['image']:
                    from usb_display import fitted_image
                    key=(settings['image'],Path(settings['image']).stat().st_mtime,size)
                    if mode_key!=key:
                        with Image.open(settings['image']) as source: custom=fitted_image(source,size)
                        mode_key=key
                    frame=custom
                elif settings['mode']=='text':
                    colors = palette(settings)
                    frame=Image.new('RGB',size,colors['bg'])
                    ImageDraw.Draw(frame).multiline_text((16,24),str(settings['message']).replace('\\n','\n'),font=font(26),fill=colors['text'],spacing=12)
                elif settings['mode']=='seinfeld':
                    from seinfeld_content import render_seinfeld
                    frame=render_seinfeld(data, size, settings)
                else: frame=render(data,page,size,settings)
                regions=changed_regions(previous,frame)
                for box in regions: transferred+=screen.image(frame.crop(box),box[0],box[1])
                previous=frame.copy(); frames+=1; error=None
                frame.save(OUT/'dashboard-live.png')
                thumb = frame.copy(); thumb.thumbnail((230, 420)); thumb.save(OUT/'dashboard-thumb.png')
            except (OSError,RuntimeError,ValueError,serial.SerialException) as exc:
                error=str(exc); logging.warning('Display error: %s',exc)
                if screen: screen.serial.close()
                screen=None; previous=None
            status={'pid':os.getpid(),'running':True,'device':screen.device.device if screen else None,
                    'page':page,'mode':settings['mode'],'frames':frames,'pixel_bytes':transferred,
                    'error':error,'updated_at':time.time(),'data':data}
            write_status(status)
            is_seinfeld = (settings['mode'] == 'seinfeld' or page == 'seinfeld')
            if is_seinfeld:
                from seinfeld_content import get_seinfeld_player
                target_delay = get_seinfeld_player().get_frame_delay()
            elif showing_media:
                target_delay = min(1, settings['interval'])
            else:
                target_delay = settings['interval']
            remaining=max(0,target_delay-(time.monotonic()-tick))
            while remaining>0 and not stop_file.exists():
                delay=min(0.05 if is_seinfeld else .2,remaining); time.sleep(delay); remaining-=delay
    finally:
        crypto.close()
        ai.close()
        if screen: screen.serial.close()
        try:
            status.update(running=False, updated_at=time.time())
            write_status(status)
            (OUT/'dashboard.pid').unlink(missing_ok=True)
            stop_file.unlink(missing_ok=True)
        finally:
            guard.close()
        logging.info('Stopped after %s frames, %s bytes',frames,transferred)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--seconds',type=float,default=0,help='0 runs until stopped')
    parser.add_argument('--page',choices=PAGES+['auto'])
    args=parser.parse_args()
    try: run(args)
    except KeyboardInterrupt: pass
    except Exception as exc:
        logging.exception('Dashboard failed')
        print(f'Dashboard error: {exc}'); raise SystemExit(1)
