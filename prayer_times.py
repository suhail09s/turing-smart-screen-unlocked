"""Prayer times from AlAdhan, with a cached city-based lookup."""
from datetime import datetime, timedelta, timezone
import threading
import time
import json
from zoneinfo import ZoneInfo
from pathlib import Path

import requests

PRAYERS = (('Fajr', 'Fajr'), ('Dhuhr', 'Dhuhr'), ('Asr', 'Asr'),
           ('Maghrib', 'Maghrib'), ('Isha', 'Isha'))
API_URL = 'https://api.aladhan.com/v1/timingsByCity'

def fetch_prayer_schedule(city, country, method=4, school=0):
    """Resolve a location through AlAdhan and validate all five prayer times."""
    lookup_city = 'Mecca' if city.casefold() == 'makkah' and country.casefold() == 'saudi arabia' else city
    response = requests.get(API_URL, params={
        'city': lookup_city, 'country': country, 'method': method, 'school': school,
    }, timeout=10, headers={'User-Agent': 'PCInfoDisplay/1.0'})
    response.raise_for_status()
    result = response.json()['data']
    meta = result['meta']
    times = {}
    for key, _ in PRAYERS:
        raw = result['timings'][key].split()[0]
        times[key] = datetime.strptime(raw, '%H:%M').strftime('%H:%M')
    timezone_name = meta['timezone']
    ZoneInfo(timezone_name)
    return {'times': times, 'timezone': timezone_name,
            'date': result['date']['gregorian']['date'], 'error': None}


def schedule_timezone(payload):
    try:
        return ZoneInfo(payload.get('timezone') or 'UTC')
    except (KeyError, ValueError, TypeError):
        return timezone.utc


def next_prayer(payload, now=None):
    """Return today's prayer schedule and the next prayer countdown."""
    if not payload or not (payload.get('times') or payload.get('timings')):
        return None
    # The collector's normalized cache uses ``times``; accept the API's
    # original ``timings`` key too so both response and cache shapes work.
    timings = payload.get('times') or payload.get('timings') or {}
    tz = schedule_timezone(payload)
    current = now.astimezone(tz) if now else datetime.now(tz)
    events = []
    for key, label in PRAYERS:
        raw = timings.get(key)
        if not raw:
            continue
        try:
            hour, minute = (int(part) for part in raw.split(':')[:2])
            event = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
        except (ValueError, TypeError):
            continue
        events.append((event, label, raw))
    if not events:
        return None
    upcoming = next((item for item in events if item[0] > current), None)
    if upcoming is None:
        # Tomorrow's Fajr is the next prayer after Isha.
        event, label, raw = events[0]
        upcoming = (event + timedelta(days=1), label, raw)
    remaining = max(0, int((upcoming[0] - current).total_seconds()))
    hours, rem = divmod(remaining, 3600)
    minutes = rem // 60
    return {
        'next_name': upcoming[1],
        'next_time': upcoming[2],
        'remaining_seconds': remaining,
        'remaining': f'{hours}h {minutes:02d}m' if hours else f'{minutes}m',
        'times': {label: value for _, label, value in events},
        'timezone': str(tz),
        'date': current.date().isoformat(),
    }


class PrayerTimesCollector:
    """Fetch timings in a background thread and keep last good data on errors."""
    def __init__(self, cache_path=None):
        self.data = None
        self.location_key = None
        self.checked_at = 0
        self.busy = False
        self.lock = threading.Lock()
        self.cache_path = Path(cache_path) if cache_path else None
        cached = self._read_cache()
        if cached:
            self.location_key, self.data = cached

    def _read_cache(self):
        """Load the last successful schedule, or migrate it from old status JSON."""
        candidates = [self.cache_path] if self.cache_path else []
        if self.cache_path:
            candidates.append(self.cache_path.parent / 'dashboard-status.json')
        for path in candidates:
            if not path or not path.exists():
                continue
            try:
                saved = json.loads(path.read_text(encoding='utf-8'))
                if path.name == 'dashboard-status.json':
                    saved = ((saved.get('data') or {}).get('prayer') or {})
                    location = saved.get('location', '')
                    city, _, country = location.partition(',')
                    key = (city.strip().casefold(), country.strip().casefold(), 4, 0)
                    payload = saved
                else:
                    key = tuple(saved['key'])
                    payload = saved['payload']
                if payload.get('times'):
                    return key, {k: payload.get(k) for k in ('times', 'timezone', 'date')} | {'error': None}
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                continue
        return None

    def _write_cache(self, key, payload):
        if not self.cache_path:
            return
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.cache_path.with_suffix('.tmp')
            temp.write_text(json.dumps({'key': key, 'payload': payload}, indent=2), encoding='utf-8')
            temp.replace(self.cache_path)
        except OSError:
            pass

    def sample(self, city, country, method=4, school=0):
        city = (city or '').strip()
        country = (country or '').strip()
        if not city or not country:
            return {'error': 'Set a city and country in dashboard settings'}
        key = (city.casefold(), country.casefold(), int(method), int(school))
        now = time.time()
        with self.lock:
            if key != self.location_key:
                self.location_key = key
                self.data = None
                self.checked_at = 0
            if not self.busy and now >= self.checked_at:
                self.busy = True
                threading.Thread(target=self._fetch, args=(key,), daemon=True).start()
            loading = self.busy
        cached = self.cached_schedule(city, country, method, school)
        cached['loading'] = loading
        if not cached.get('times') and not cached.get('error'):
            cached['error'] = 'Loading prayer times...'
        return cached

    def cached_schedule(self, city, country, method=4, school=0):
        key = (city.strip().casefold(), country.strip().casefold(), int(method), int(school))
        with self.lock:
            cached = dict(self.data or {}) if self.location_key == key else {}
        cached['location'] = f'{city}, {country}'
        return cached

    def _fetch(self, key):
        city, country, method, school = key
        try:
            data = fetch_prayer_schedule(city, country, method, school)
            with self.lock:
                if self.location_key == key:
                    self.data = data
                    local_now = datetime.now(schedule_timezone(data))
                    midnight = (local_now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
                    self.checked_at = min(time.time() + 6 * 3600, midnight.timestamp())
                    self._write_cache(key, data)
        except Exception as exc:
            with self.lock:
                if self.location_key == key:
                    if self.data:
                        self.data['error'] = f'Using cached times; refresh failed: {exc}'
                    else:
                        self.data = {'error': f'Prayer times unavailable: {exc}'}
                    self.checked_at = time.time() + 60
        finally:
            with self.lock:
                self.busy = False
