"""Real-time Bitcoin and Ethereum market data collector for the USB display."""
import json
import logging
from pathlib import Path
import threading
import time
import urllib.request
import urllib.error

BINANCE_PRIMARY = 'https://api.binance.com/api/v3/ticker/24hr?symbols=[%22BTCUSDT%22,%22ETHUSDT%22]'
BINANCE_BACKUP = 'https://data-api.binance.vision/api/v3/ticker/24hr?symbols=[%22BTCUSDT%22,%22ETHUSDT%22]'
COINGECKO_FALLBACK = 'https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd&include_24hr_vol=true&include_24hr_change=true'

def fetch_json(url, timeout=5):
    req = urllib.request.Request(
        url,
        headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) TuringDisplay/2.0'}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode('utf-8'))

def parse_binance_data(items):
    btc_raw = next((x for x in items if x.get('symbol') == 'BTCUSDT'), None)
    eth_raw = next((x for x in items if x.get('symbol') == 'ETHUSDT'), None)
    if not btc_raw or not eth_raw:
        raise ValueError('Missing BTCUSDT or ETHUSDT in response')

    def parse_coin(raw, sym, name):
        last_price = float(raw['lastPrice'])
        high_price = float(raw['highPrice'])
        low_price = float(raw['lowPrice'])
        change_pct = float(raw['priceChangePercent'])
        price_change = float(raw['priceChange'])
        volume_quote = float(raw.get('quoteVolume', 0))
        return {
            'symbol': sym,
            'name': name,
            'price': last_price,
            'change_24h': change_pct,
            'high_24h': high_price,
            'low_24h': low_price,
            'price_change': price_change,
            'volume_quote': volume_quote,
        }

    return {
        'btc': parse_coin(btc_raw, 'BTC', 'Bitcoin'),
        'eth': parse_coin(eth_raw, 'ETH', 'Ethereum'),
        'source': 'Binance Spot',
    }

def parse_coingecko_data(raw):
    btc = raw.get('bitcoin', {})
    eth = raw.get('ethereum', {})
    if 'usd' not in btc or 'usd' not in eth:
        raise ValueError('Invalid CoinGecko response')

    def parse_cg(cdata, sym, name):
        price = float(cdata.get('usd', 0))
        change = float(cdata.get('usd_24h_change', 0))
        vol = float(cdata.get('usd_24h_vol', 0))
        # CoinGecko simple/price does not include high/low; estimate bounds
        return {
            'symbol': sym,
            'name': name,
            'price': price,
            'change_24h': change,
            'high_24h': price * (1 + max(0, change / 100)),
            'low_24h': price * (1 + min(0, change / 100)),
            'price_change': price * (change / 100),
            'volume_quote': vol,
        }

    return {
        'btc': parse_cg(btc, 'BTC', 'Bitcoin'),
        'eth': parse_cg(eth, 'ETH', 'Ethereum'),
        'source': 'CoinGecko',
    }

class CryptoCollector:
    def __init__(self, output_dir):
        self.output = Path(output_dir)
        self.output.mkdir(exist_ok=True)
        self.cache_file = self.output / 'crypto-data.json'
        self.sentinel = self.output / 'crypto-refresh.request'
        self.lock = threading.Lock()
        self.busy = False
        self.next_check = 0
        self.cancel = threading.Event()
        self.thread = None
        self.data = self._load_cache()

    def _load_cache(self):
        try:
            if self.cache_file.exists():
                return json.loads(self.cache_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            pass
        return {
            'btc': None,
            'eth': None,
            'updated_at': 0,
            'error': 'Connecting to market...',
            'source': 'None',
        }

    def sample(self):
        if self.sentinel.exists():
            self.sentinel.unlink(missing_ok=True)
            self.next_check = 0

        now = time.monotonic()
        if not self.busy and now >= self.next_check:
            self.busy = True
            self.next_check = now + 45  # refresh every 45 seconds
            self.thread = threading.Thread(target=self._refresh_worker, daemon=True)
            self.thread.start()

        with self.lock:
            return json.loads(json.dumps(self.data))

    def _refresh_worker(self):
        result = None
        error_msg = None

        # Try Binance primary
        for endpoint in (BINANCE_PRIMARY, BINANCE_BACKUP):
            if self.cancel.is_set():
                self.busy = False
                return
            try:
                data = fetch_json(endpoint, timeout=4)
                result = parse_binance_data(data)
                break
            except Exception as exc:
                logging.debug('Binance endpoint %s failed: %s', endpoint, exc)

        # Fallback to CoinGecko if Binance is blocked/down
        if not result and not self.cancel.is_set():
            try:
                data = fetch_json(COINGECKO_FALLBACK, timeout=5)
                result = parse_coingecko_data(data)
            except Exception as exc:
                error_msg = f'All crypto endpoints failed: {exc}'

        with self.lock:
            current = dict(self.data)
            if result:
                current.update(result)
                current['updated_at'] = time.time()
                current['error'] = None
            else:
                current['error'] = error_msg or 'Network error'
            self.data = current

        if result:
            temp = self.cache_file.with_suffix('.tmp')
            try:
                temp.write_text(json.dumps(self.data, indent=2), encoding='utf-8')
                temp.replace(self.cache_file)
            except OSError:
                pass
        else:
            # If failed, retry sooner (in 15s)
            self.next_check = time.monotonic() + 15

        self.busy = False

    def close(self):
        self.cancel.set()
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2)
