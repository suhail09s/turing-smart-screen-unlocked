import unittest
import tempfile
import json
from pathlib import Path
from datetime import datetime, timezone
from PIL import Image
from pc_dashboard import changed_regions, render, read_settings, Collector, PAGES
from ai_usage import local_tokens_today, today_tokens
from dashboard_widgets import PRESETS, THEMES, render_cards, WIDGETS, card_data
from prayer_times import next_prayer

class DashboardChecks(unittest.TestCase):
    def test_all_selected_custom_widgets_render_with_legacy_count(self):
        from unittest.mock import patch
        from dashboard_setup import sample_data
        from pc_dashboard import DEFAULTS

        data = sample_data(DEFAULTS)
        with patch('dashboard_widgets.card_data', wraps=card_data) as read_card:
            for count in range(2, 9):
                widgets = list(WIDGETS)[:count]
                settings = {**DEFAULTS, 'widgets': widgets, 'card_count': 6}
                for size in ((320, 480), (480, 320)):
                    with self.subTest(count=count, size=size):
                        read_card.reset_mock()
                        self.assertEqual(render(data, 'custom', size, settings).size, size)
                        self.assertEqual([call.args[0] for call in read_card.call_args_list], widgets)

    def test_partial_updates_reconstruct_frame(self):
        before=Image.new('RGB',(320,480),'black'); after=before.copy()
        after.paste('red',(29,30,74,71)); after.paste('blue',(100,415,300,450))
        regions=changed_regions(before,after)
        self.assertLess(sum((b[2]-b[0])*(b[3]-b[1]) for b in regions),320*480)
        for box in regions: before.paste(after.crop(box),box[:2])
        self.assertEqual(before.tobytes(),after.tobytes())
        self.assertEqual(changed_regions(after,after),[])

    def test_missing_sensors_render_all_pages_and_orientations(self):
        data={'host':'Test PC','time':'22:00:00','cpu':35,'cpu_name':'CPU','cores':16,'threads':32,
              'ram_percent':60,'ram_used':20*2**30,'ram_total':32*2**30,'gpu':None,
              'disk_free':10*2**30,'disk_percent':95,'network':None,'interfaces':[],
              'connections':None,'processes':[],'cpu_processes':[],'process_count':0,
              'history':[0,100,35],'uptime':3600}
        for size in [(320,480),(480,320)]:
            for page in ['overview','network','processes','crypto','media']:
                self.assertEqual(render(data,page,size).size,size)

    def test_initial_frame_is_complete(self):
        im=Image.new('RGB',(320,480))
        self.assertEqual(changed_regions(None,im),[(0,0,320,480)])

    def test_token_events_deduplicate_replays_and_forked_history(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            root=Path(folder); sessions=root/'sessions'; sessions.mkdir()
            def event(stamp,total,last):
                return json.dumps({'timestamp':stamp,'type':'event_msg','payload':{'type':'token_count','info':{
                    'total_token_usage':{'total_tokens':total,'input_tokens':total-10,'output_tokens':10},
                    'last_token_usage':{'total_tokens':last,'input_tokens':last-5,'output_tokens':5}}}})+'\n'
            before=event('2026-10-10T23:00:00Z',100,100)
            first=event('2026-10-11T01:00:00Z',150,50)
            second=event('2026-10-11T02:00:00Z',220,70)
            (sessions/'original.jsonl').write_text(before+first+first+second)
            (sessions/'fork.jsonl').write_text(before+first)
            stats=local_tokens_today(root,datetime(2026,10,11,12,tzinfo=timezone.utc))
            self.assertEqual(stats['total_tokens'],120)

    def test_missing_today_bucket_does_not_use_yesterday(self):
        ai={'usage':{'dailyUsageBuckets':[{'startDate':'2000-01-01','tokens':999}]}}
        self.assertIsNone(today_tokens(ai)[0])

    def test_custom_cards_handle_unavailable_ai_and_all_themes(self):
        data=Collector().sample()
        for size in [(320,480),(480,320)]:
            for theme in THEMES:
                for preset in PRESETS.values():
                    im=render_cards(data,'custom',size,{'theme':theme,'widgets':preset,'font_scale':1.3})
                    self.assertEqual(im.size,size)

    def test_rgb565_vectorization_matches_struct_pack(self):
        import struct
        from usb_display import rgb565
        im = Image.new('RGB', (16, 16), color=(123, 210, 45))
        # Expected bytes via manual struct packing
        expected = bytearray(16 * 16 * 2)
        pixels = im.get_flattened_data() if hasattr(im, 'get_flattened_data') else im.getdata()
        for i, (r, g, b) in enumerate(pixels):
            struct.pack_into('<H', expected, i * 2, ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))
        self.assertEqual(rgb565(im), bytes(expected))

    def test_night_time_schedule_logic(self):
        from pc_dashboard import is_night_time
        # Disabled
        self.assertFalse(is_night_time({'night_mode': False}))
        # Standard range within day (e.g. 1 to 5)
        # Test logic with mock settings:
        settings_day = {'night_mode': True, 'night_start': 0, 'night_end': 24}
        self.assertTrue(is_night_time(settings_day))

    def test_single_instance_lock(self):
        from pc_dashboard import SingleInstanceLock
        lock1 = SingleInstanceLock(name="Local\\TestTuringDisplayMutex_123")
        try:
            with self.assertRaises(RuntimeError):
                SingleInstanceLock(name="Local\\TestTuringDisplayMutex_123")
        finally:
            lock1.close()

    def test_new_developer_widgets_render(self):
        data = Collector().sample()
        data['git'] = {'branch': 'feature/dashboard-v2', 'dirty_count': 3}
        data['agent'] = {'status': 'Active', 'detail': 'Running test'}
        data['media'] = {'title': 'My Song', 'artist': 'Artist'}
        for size in [(320, 480), (480, 320)]:
            im = render_cards(data, 'custom', size, {
                'theme': 'midnight',
                'widgets': ['git_status', 'agent_status', 'media_now', 'cpu', 'ram', 'clock'],
                'font_scale': 1.0,
            })
            self.assertEqual(im.size, size)

    def test_network_detail_widgets_render_with_partial_socket_visibility(self):
        from dashboard_widgets import card_data
        data = Collector().sample()
        data['connections'] = {
            'established': 24, 'listening': 8, 'remote_hosts': 7,
            'ports': [135, 445, 5040, 5357, 7680],
        }
        data['network_apps'] = {
            'top': {'pid': 4321, 'name': 'browser.exe', 'connections': 12},
            'checked_at': 1, 'visible_processes': 4,
        }
        self.assertEqual(card_data('network_app', data)[0], 'browser.exe')
        self.assertIn('7 remote', card_data('connections', data)[1])
        self.assertIn('135, 445', card_data('ports', data)[1])
        # Empty/permission-restricted snapshots should stay renderable and informative.
        data['network_apps'] = {'top': None}
        self.assertEqual(card_data('network_app', data)[0], '--')
        for size in [(320, 480), (480, 320)]:
            image = render_cards(data, 'custom', size, {
                'theme': 'ocean', 'widgets': ['network_app', 'connections', 'ports'],
                'font_scale': 1, 'card_count': 4,
            })
            self.assertEqual(image.size, size)

    def test_prayer_next_countdown_rollover_and_widget(self):
        from zoneinfo import ZoneInfo
        payload = {
            'timezone': 'Asia/Riyadh',
            'timings': {'Fajr':'05:00', 'Dhuhr':'12:00', 'Asr':'15:30',
                        'Maghrib':'18:10', 'Isha':'19:40'},
        }
        current = datetime(2026, 11, 13, 18, 0, tzinfo=ZoneInfo('Asia/Riyadh'))
        result = next_prayer(payload, current)
        self.assertEqual(result['next_name'], 'Maghrib')
        self.assertEqual(result['remaining'], '10m')
        late = datetime(2026, 11, 13, 21, 0, tzinfo=ZoneInfo('Asia/Riyadh'))
        result = next_prayer(payload, late)
        self.assertEqual(result['next_name'], 'Fajr')
        self.assertEqual(result['remaining'], '8h 00m')
        card = {'prayer': {'next_name':'Asr','remaining':'25m','next_time':'15:30',
                           'location':'Riyadh, Saudi Arabia'}}
        self.assertEqual(card_data('prayer_next', card),
                         ('Asr in 25m','Riyadh, Saudi Arabia | 15:30',None))
        self.assertIn('prayer_next', WIDGETS)
        self.assertIn('prayer_next', PRESETS['Prayer & PC'])
        normalized = next_prayer({
            'timezone':'Asia/Riyadh',
            'times': {'Fajr':'05:00','Dhuhr':'12:00','Asr':'15:30',
                      'Maghrib':'18:10','Isha':'19:40'},
        }, current)
        self.assertEqual(normalized['next_name'], 'Maghrib')

    def test_dedicated_prayer_page_portrait_landscape_and_no_data(self):
        self.assertIn('prayer', PAGES)
        data = Collector().sample()
        data['prayer'] = {
            'location':'Al Wajh, Saudi Arabia', 'timezone':'Asia/Riyadh',
            'date':'2026-11-13',
            'times':{'Fajr':'05:29','Dhuhr':'12:19','Asr':'15:24',
                     'Maghrib':'17:45','Isha':'19:15'},
            'next_name':'Asr','next_time':'15:24','remaining':'1h 12m',
        }
        for size in [(320, 480), (480, 320)]:
            self.assertEqual(render(data, 'prayer', size).size, size)
        data['prayer'] = {'location':'Test City, Test Country','error':'Offline'}
        for size in [(320, 480), (480, 320)]:
            self.assertEqual(render(data, 'prayer', size).size, size)

    def test_dedicated_media_page_metadata_and_empty_state(self):
        import time
        self.assertIn('media', PAGES)
        collector = Collector()
        fixture = {
            'title': 'A long video title for display testing', 'artist': 'Example Channel',
            'album': 'Videos', 'source': 'Chrome', 'status': 'Playing',
            'position': 74, 'duration': 215, 'thumbnail': None,
        }
        started = time.monotonic()
        collector.media = {**fixture, 'position_sampled_at': started}
        collector.media_checked = started
        media = collector.media_info(started)
        self.assertEqual(media['title'], fixture['title'])
        self.assertAlmostEqual(collector.media_info(started + 2)['position'], 76)
        data = {'media': fixture}
        for size in [(320, 480), (480, 320)]:
            self.assertEqual(render(data, 'media', size).size, size)
        data['media'] = {'title':'Nothing is playing','artist':'Start audio or video',
                         'status':'Idle','position':0,'duration':0,'thumbnail':None}
        for size in [(320, 480), (480, 320)]:
            self.assertEqual(render(data, 'media', size).size, size)

    def test_media_artwork_reader_fills_a_byte_buffer(self):
        from io import BytesIO
        from unittest.mock import patch

        encoded = BytesIO()
        Image.new('RGB', (9, 7), 'magenta').save(encoded, format='PNG')
        payload = encoded.getvalue()

        class FakeReader:
            def read_bytes(self, buffer): buffer[:] = self.payload

        with tempfile.TemporaryDirectory() as folder:
            with patch('pc_dashboard.OUT', Path(folder)):
                collector = Collector()
                reader = FakeReader()
                reader.payload = payload
                decoded = collector._media_reader_bytes(reader, len(payload))
                target = Path(folder) / 'media-artwork.png'
                collector._store_media_artwork(decoded, target)
                with Image.open(target) as artwork:
                    self.assertEqual(artwork.size, (9, 7))

    def test_arabic_media_titles_are_shaped_and_mixed_direction(self):
        from pc_dashboard import shape_display_text
        title = 'تجربة فيديو YouTube الحلقة ١'
        self.assertNotEqual(shape_display_text(title), title)
        media = {'title':title, 'artist':'القناة العربية', 'status':'Playing',
                 'source':'Chrome', 'position':32, 'duration':360, 'thumbnail':None}
        for size in [(320, 480), (480, 320)]:
            rendered = render({'media':media}, 'media', size)
            self.assertEqual(rendered.size, size)

    def test_prayer_location_settings_are_validated(self):
        from unittest.mock import patch
        from pc_dashboard import DEFAULTS
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            path.write_text(json.dumps({
                'prayer_city':'  Jeddah  ', 'prayer_country':'Saudi Arabia',
                'prayer_method':999, 'prayer_school':'bad',
            }))
            with patch('pc_dashboard.SETTINGS', path):
                settings = read_settings()
        self.assertEqual(settings['prayer_city'], 'Jeddah')
        self.assertEqual(settings['prayer_country'], 'Saudi Arabia')
        self.assertEqual(settings['prayer_method'], 23)
        self.assertEqual(settings['prayer_school'], DEFAULTS['prayer_school'])

    def test_settings_recover_from_invalid_types(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'settings.json'
            path.write_text(json.dumps({
                'enabled_pages': None, 'widgets': [{}, 'cpu', 'cpu'],
                'theme': [], 'mode': 'unknown', 'network': None,
            }), encoding='utf-8')
            with patch('pc_dashboard.SETTINGS', path):
                settings = read_settings()
        self.assertIn('overview', settings['enabled_pages'])
        self.assertEqual(settings['widgets'], ['cpu'])
        self.assertEqual(settings['theme'], 'midnight')
        self.assertEqual(settings['mode'], 'dashboard')
        self.assertEqual(settings['network'], 'auto')

    def test_prayer_collector_migrates_last_dashboard_status_when_offline(self):
        from prayer_times import PrayerTimesCollector
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            status = {'data': {'prayer': {
                'times': {'Fajr':'05:10','Dhuhr':'12:00','Asr':'15:20',
                          'Maghrib':'18:00','Isha':'19:30'},
                'timezone':'Asia/Riyadh','date':'13-11-2026',
                'location':'Al Wajh, Saudi Arabia',
            }}}
            (root/'dashboard-status.json').write_text(json.dumps(status))
            collector = PrayerTimesCollector(root/'prayer-times.json')
            result = collector.sample('al wajh','Saudi Arabia',4,0)
            self.assertEqual(result['times']['Fajr'], '05:10')
            self.assertEqual(result['timezone'], 'Asia/Riyadh')
            self.assertEqual(result['location'], 'al wajh, Saudi Arabia')

    def test_crypto_page_and_widgets(self):
        sample_crypto = {
            'updated_at': 1770000000,
            'source': 'Binance',
            'btc': {
                'symbol': 'BTCUSDT', 'price': 91250.50, 'change_24h': 3.45,
                'high_24h': 92000.0, 'low_24h': 88000.0, 'price_change': 3045.2,
                'volume_base': 25000.0, 'volume_quote': 2280000000.0
            },
            'eth': {
                'symbol': 'ETHUSDT', 'price': 2750.25, 'change_24h': -1.82,
                'high_24h': 2820.0, 'low_24h': 2690.0, 'price_change': -51.0,
                'volume_base': 180000.0, 'volume_quote': 495000000.0
            }
        }
        data = Collector().sample()
        data['crypto'] = sample_crypto
        # Test full crypto page portrait and landscape
        for size in [(320, 480), (480, 320)]:
            im = render(data, 'crypto', size)
            self.assertEqual(im.size, size)
            # Test custom card preset with crypto widgets
            im_cards = render_cards(data, 'custom', size, {
                'theme': 'midnight',
                'widgets': PRESETS['Crypto'],
                'font_scale': 1.0,
            })
            self.assertEqual(im_cards.size, size)

        # Test error state
        data_err = Collector().sample()
        data_err['crypto'] = {'error': 'Offline / Rate Limited'}
        for size in [(320, 480), (480, 320)]:
            im_err = render(data_err, 'crypto', size)
            self.assertEqual(im_err.size, size)

    def test_sanctum_theme_and_doctor_strange_icons(self):
        from theme_icons import WIDGET_ICONS, draw_widget_icon, draw_theme_emblem
        from PIL import ImageDraw
        data = Collector().sample()
        for key in WIDGETS:
            im = Image.new('RGB', (32, 32))
            draw = ImageDraw.Draw(im)
            draw_widget_icon(draw, key, 0, 0, size=24, color='#ff9f1c')

        im_emb = Image.new('RGB', (32, 32))
        draw_theme_emblem(ImageDraw.Draw(im_emb), 'sanctum', 0, 0, size=24)

        for size in [(320, 480), (480, 320)]:
            im = render_cards(data, 'custom', size, {
                'theme': 'sanctum',
                'widgets': PRESETS['Sanctum'],
                'font_scale': 1.0,
            })
            self.assertEqual(im.size, size)
            for page in ['overview', 'crypto', 'custom', 'ai', 'seinfeld']:
                im_page = render(data, page, size, {'theme': 'sanctum'})
                self.assertEqual(im_page.size, size)

    def test_seinfeld_mode_and_player(self):
        from seinfeld_content import SeinfeldPlayer, render_seinfeld, generate_default_seinfeld_media
        data = Collector().sample()

        # Test rendering via main render function
        for size in [(320, 480), (480, 320)]:
            im = render(data, 'seinfeld', size)
            self.assertEqual(im.size, size)

        # Test SeinfeldPlayer operations
        player = SeinfeldPlayer()
        self.assertGreaterEqual(len(player.playlist), 1)

        # Status check
        status = player.get_status()
        self.assertIn('index', status)
        self.assertIn('total', status)
        self.assertIn('name', status)

        # Next & previous navigation
        idx_initial = player.current_index
        player.next_meme()
        self.assertEqual(player.current_index, (idx_initial + 1) % len(player.playlist))
        player.prev_meme()
        self.assertEqual(player.current_index, idx_initial)

        # Frame delay check
        delay = player.get_frame_delay()
        self.assertGreater(delay, 0)
        self.assertLessEqual(delay, 1.0)

        # Test rendering multiple frames advances animation
        frame1 = player.get_frame((480, 320), current_time=100.0)
        self.assertEqual(frame1.size, (480, 320))
        frame2 = player.get_frame((480, 320), current_time=100.2)
        self.assertEqual(frame2.size, (480, 320))

        # Test auto-generation in temporary directory
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp_dir:
            tmp_path = Path(tmp_dir) / 'empty_seinfeld'
            p_tmp = SeinfeldPlayer(media_dir=tmp_path)
            self.assertGreaterEqual(len(p_tmp.playlist), 1)
            frame_tmp = p_tmp.get_frame((320, 480))
            self.assertEqual(frame_tmp.size, (320, 480))

if __name__=='__main__': unittest.main()
