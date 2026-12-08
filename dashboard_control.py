"""Desktop controls for the USB PC dashboard."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

from pc_dashboard import ROOT, OUT, PAGES, SETTINGS, read_settings, save_settings
from PIL import Image, ImageTk
from dashboard_widgets import WIDGETS, THEMES, PRESETS, quota
from display_layout import PAGE_NAMES
from ai_usage import today_tokens
from prayer_lookup_ui import ASR_RULES, PRAYER_METHODS, describe_schedule, lookup_prayers

MODES = {'dashboard': 'Dashboard pages', 'text': 'Custom text',
         'image': 'Image', 'seinfeld': 'Seinfeld TV (continuous)'}

BG = '#10151e'
PANEL = '#1b2330'
TEXT = '#edf2f9'
MUTED = '#a9b7ca'
ACCENT = '#76e1c2'


class Controls:
    def __init__(self, window):
        self.window = window
        window.title('PC Info Display')
        window.geometry('1120x760')
        window.minsize(960, 670)
        window.configure(bg=BG)
        self.child = self.photo = None
        self.last_preview = None
        self.status = tk.StringVar(value='Display stopped')
        self.notice = tk.StringVar()
        self.live_label = tk.StringVar(value='Waiting for a frame')
        self.codex_status = tk.StringVar(value='Waiting for Codex usage')
        self.market_status = tk.StringVar(value='Waiting for market prices')
        self.media_status = tk.StringVar(value='Waiting for media information')
        self.setup = None
        settings = read_settings()
        self.initial_widgets = settings['widgets']
        self.image = settings['image']
        self.image_label = tk.StringVar(value=Path(self.image).name if self.image else 'No image selected')
        self.accent = settings['accent']
        self.mode_label = tk.StringVar(value=MODES[settings['mode']])
        self.page_label = tk.StringVar(value=PAGE_NAMES[settings['page']])
        for key in ('orientation', 'network', 'interval', 'rotate_seconds', 'message',
                    'theme', 'title', 'font_scale', 'prayer_city', 'prayer_country',
                    'night_start', 'night_end'):
            value = settings[key]
            if key in ('interval', 'rotate_seconds'):
                value = f'{value:g}'
            setattr(self, key, tk.StringVar(value=str(value)))
        self.prayer_methods = dict(PRAYER_METHODS)
        if settings['prayer_method'] not in self.prayer_methods:
            self.prayer_methods[settings['prayer_method']] = f"Legacy method ({settings['prayer_method']})"
        self.prayer_method = tk.StringVar(value=self.prayer_methods[settings['prayer_method']])
        self.prayer_school = tk.StringVar(value=ASR_RULES[settings['prayer_school']])
        self.brightness = tk.IntVar(value=int(settings['brightness']))
        self.night_mode = tk.BooleanVar(value=settings['night_mode'])
        self.enabled = {page: tk.BooleanVar(value=page in settings['enabled_pages']) for page in PAGES}
        self._style()

        header = ttk.Frame(window, padding=(24, 14))
        header.pack(fill='x')
        ttk.Label(header, text='PC Info Display', style='Brand.TLabel').pack(side='left')
        ttk.Label(header, textvariable=self.status, style='Muted.TLabel').pack(side='right')
        footer = ttk.Frame(window, padding=(24, 12))
        footer.pack(side='bottom', fill='x')
        ttk.Button(footer, text='Apply & start', style='Primary.TButton', command=self.start).pack(side='right')
        ttk.Button(footer, text='Stop display', command=self.stop).pack(side='right', padx=8)
        ttk.Label(footer, textvariable=self.notice, style='Muted.TLabel', wraplength=500).pack(side='left')

        body = ttk.Frame(window, padding=(24, 0, 24, 0))
        body.pack(fill='both', expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)
        nav = ttk.Frame(body)
        nav.grid(row=0, column=0, sticky='nsw', padx=(0, 16))
        host = ttk.Frame(body, style='Panel.TFrame')
        host.grid(row=0, column=1, sticky='nsew')
        self.sections = {}
        self.navigation = {}
        for name, build in (
            ('Display', self.build_display), ('Rotation', self.build_rotation),
            ('Widgets', self.build_widgets), ('Appearance', self.build_appearance),
            ('Sources', self.build_sources),
        ):
            section = ttk.Frame(host, style='Panel.TFrame', padding=20)
            self.sections[name] = section
            self.navigation[name] = ttk.Button(nav, text=name, style='Nav.TButton', width=13,
                                               command=lambda item=name: self.select_section(item))
            self.navigation[name].pack(fill='x', pady=(0, 6))
            build(section)
        self.select_section('Sources' if '--sources' in sys.argv else 'Display')
        ttk.Separator(nav).pack(fill='x', pady=8)
        ttk.Button(nav, text='Guided setup', style='Nav.TButton',
                   command=self.open_setup).pack(fill='x')

        monitor = ttk.Frame(body, style='Panel.TFrame', width=324, padding=16)
        monitor.grid(row=0, column=2, sticky='ns', padx=(16, 0))
        monitor.pack_propagate(False)
        ttk.Label(monitor, text='Live preview', style='Section.TLabel').pack(anchor='w')
        ttk.Label(monitor, textvariable=self.live_label, style='Hint.TLabel').pack(anchor='w', pady=(3, 14))
        self.preview = ttk.Label(monitor, text='No frame yet', style='Panel.TLabel', anchor='center')
        self.preview.pack(fill='both', expand=True)
        self.poll()

    def _style(self):
        style = ttk.Style(self.window)
        style.theme_use('clam')
        style.configure('.', font=('Segoe UI', 10), background=BG, foreground=TEXT)
        style.configure('Panel.TFrame', background=PANEL)
        style.configure('Panel.TLabel', background=PANEL)
        style.configure('Brand.TLabel', font=('Segoe UI', 20, 'bold'))
        style.configure('Section.TLabel', background=PANEL, font=('Segoe UI', 16, 'bold'))
        style.configure('Hint.TLabel', background=PANEL, foreground=MUTED)
        style.configure('Muted.TLabel', foreground=MUTED)
        style.configure('Panel.TCheckbutton', background=PANEL, padding=4)
        style.map('Panel.TCheckbutton', background=[('active', PANEL)])
        style.configure('TButton', background='#2a3647', bordercolor='#36465b', padding=(9, 7))
        style.map('TButton', background=[('active', '#3c4e64')])
        style.configure('Nav.TButton', anchor='w', padding=(12, 9))
        style.map('Nav.TButton', background=[('selected', '#30554f'), ('active', '#36465b')])
        style.configure('Primary.TButton', background=ACCENT, foreground=BG, padding=(14, 8))
        style.map('Primary.TButton', background=[('active', '#9bf1da')])
        for control in ('TEntry', 'TCombobox', 'TSpinbox'):
            style.configure(control, fieldbackground='#111923', foreground=TEXT, insertcolor=TEXT,
                            padding=5, arrowcolor=TEXT, background='#2a3647')
            style.map(control, fieldbackground=[('readonly', '#111923')], foreground=[('readonly', TEXT)])
        self.window.option_add('*TCombobox*Listbox.background', '#111923')
        self.window.option_add('*TCombobox*Listbox.foreground', TEXT)

    def select_section(self, name):
        for key, panel in self.sections.items():
            panel.pack_forget()
            self.navigation[key].state(['selected' if key == name else '!selected'])
        self.sections[name].pack(fill='both', expand=True)

    def heading(self, parent, title, hint):
        ttk.Label(parent, text=title, style='Section.TLabel').pack(anchor='w')
        ttk.Label(parent, text=hint, style='Hint.TLabel', wraplength=360).pack(anchor='w', pady=(4, 16))

    def field(self, parent, label, variable, values=None, bounds=None):
        row = ttk.Frame(parent, style='Panel.TFrame')
        row.pack(fill='x', pady=5)
        ttk.Label(row, text=label, width=17, style='Panel.TLabel').pack(side='left')
        if values is not None:
            entry = ttk.Combobox(row, textvariable=variable, values=values, state='readonly')
        elif bounds is not None:
            entry = ttk.Spinbox(row, textvariable=variable, from_=bounds[0], to=bounds[1])
        else:
            entry = ttk.Entry(row, textvariable=variable)
        entry.pack(side='left', fill='x', expand=True)
        return entry

    def build_display(self, panel):
        self.heading(panel, 'Display', 'Choose what appears on the USB screen.')
        ttk.Button(panel, text='Help me choose a layout', command=self.open_setup).pack(anchor='w', pady=(0, 8))
        self.field(panel, 'Content', self.mode_label, list(MODES.values()))
        self.content = ttk.Frame(panel, style='Panel.TFrame')
        self.content.pack(fill='x')
        self.mode_label.trace_add('write', self.show_content_fields)
        self.page_label.trace_add('write', self.update_page_actions)
        self.show_content_fields()
        ttk.Separator(panel).pack(fill='x', pady=16)
        self.field(panel, 'Orientation', self.orientation, ('portrait', 'landscape', 'reverse-portrait', 'reverse-landscape'))
        self.field(panel, 'Brightness (%)', self.brightness, bounds=(0, 100))
        self.field(panel, 'Refresh (sec)', self.interval, bounds=(1, 30))
        ttk.Checkbutton(panel, text='Turn off the screen at night', style='Panel.TCheckbutton',
                        variable=self.night_mode).pack(anchor='w', pady=(15, 3))
        hours = [str(hour) for hour in range(24)]
        self.field(panel, 'Sleep hour', self.night_start, hours)
        self.field(panel, 'Wake hour', self.night_end, hours)

    def show_content_fields(self, *_):
        for child in self.content.winfo_children():
            child.destroy()
        mode = self.mode_label.get()
        if mode == MODES['dashboard']:
            self.field(self.content, 'Page', self.page_label, [PAGE_NAMES[key] for key in ('auto', *PAGES)])
            self.page_actions = ttk.Frame(self.content, style='Panel.TFrame')
            self.update_page_actions()
        elif mode == MODES['text']:
            self.field(self.content, 'Message', self.message)
            ttk.Label(self.content, text=r'Use \n for a new line.', style='Hint.TLabel').pack(anchor='w')
        elif mode == MODES['image']:
            ttk.Button(self.content, text='Choose image…', command=self.show_image).pack(anchor='w', pady=5)
            ttk.Label(self.content, textvariable=self.image_label, style='Hint.TLabel',
                      wraplength=330).pack(anchor='w')
        else:
            ttk.Button(self.content, text='Next clip', command=self.next_seinfeld).pack(anchor='w', pady=5)

    def update_page_actions(self, *_):
        if self.mode_label.get() != MODES['dashboard']:
            return
        for child in self.page_actions.winfo_children():
            child.destroy()
        if self.page_label.get() == PAGE_NAMES['seinfeld']:
            ttk.Button(self.page_actions, text='Next clip', command=self.next_seinfeld).pack(anchor='w')
            self.page_actions.pack(fill='x', pady=5)
        else:
            self.page_actions.pack_forget()

    def build_rotation(self, panel):
        self.heading(panel, 'Page rotation', 'These pages appear when Display is set to Automatic rotation.')
        self.field(panel, 'Seconds per page', self.rotate_seconds, bounds=(5, 300))
        grid = ttk.Frame(panel, style='Panel.TFrame')
        grid.pack(fill='x', pady=14)
        for index, key in enumerate(PAGES):
            ttk.Checkbutton(grid, text=PAGE_NAMES[key], variable=self.enabled[key],
                            style='Panel.TCheckbutton').grid(row=index // 2, column=index % 2, sticky='w', padx=(0, 10))

    def build_widgets(self, panel):
        self.heading(panel, 'Custom widgets', 'Choose up to eight cards. Every card in this list appears in order.')
        self.preset = tk.StringVar(value='Balanced')
        self.field(panel, 'Preset', self.preset, list(PRESETS))
        ttk.Button(panel, text='Load preset', command=self.load_preset).pack(anchor='w', pady=(3, 12))
        self.widget_choice = tk.StringVar(value=next(iter(WIDGETS.values())))
        self.field(panel, 'Add widget', self.widget_choice, list(WIDGETS.values()))
        ttk.Button(panel, text='Add to layout', command=self.add_widget).pack(anchor='w', pady=(3, 12))
        self.selected = tk.Listbox(panel, height=8, exportselection=False, bg='#111923', fg=TEXT,
                                   selectbackground='#30554f', highlightthickness=0, relief='flat')
        self.selected.pack(fill='x')
        for key in self.initial_widgets:
            self.selected.insert('end', WIDGETS[key])
        actions = ttk.Frame(panel, style='Panel.TFrame')
        actions.pack(anchor='w', pady=8)
        for name, command in (('Move up', lambda: self.move_widget(-1)),
                              ('Move down', lambda: self.move_widget(1)), ('Remove', self.remove_widget)):
            ttk.Button(actions, text=name, command=command).pack(side='left', padx=(0, 5))

    def build_appearance(self, panel):
        self.heading(panel, 'Appearance', 'Choose the screen theme and adjust the Custom widget layout.')
        self.field(panel, 'Theme', self.theme, list(THEMES))
        ttk.Button(panel, text='Choose accent…', command=self.choose_accent).pack(anchor='w', pady=(5, 14))
        self.field(panel, 'Custom title', self.title)
        self.field(panel, 'Widget text scale', self.font_scale, ('0.8', '1', '1.1', '1.2', '1.3'))

    def build_sources(self, panel):
        self.heading(panel, 'Sources', 'Configure live data and refresh sources when needed.')
        canvas = tk.Canvas(panel, bg=PANEL, highlightthickness=0)
        scrollbar = ttk.Scrollbar(panel, orient='vertical', command=canvas.yview)
        scrollbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        panel = ttk.Frame(canvas, style='Panel.TFrame')
        content = canvas.create_window(0, 0, window=panel, anchor='nw')
        panel.bind('<Configure>', lambda _: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda event: canvas.itemconfigure(content, width=event.width))
        try:
            import psutil
            networks = list(psutil.net_if_stats())
        except (OSError, ImportError):
            networks = []
        self.field(panel, 'Network adapter', self.network, ['auto', *networks])
        ttk.Separator(panel).pack(fill='x', pady=12)
        ttk.Label(panel, text='Prayer times', style='Section.TLabel').pack(anchor='w')
        self.field(panel, 'City', self.prayer_city)
        self.field(panel, 'Country', self.prayer_country)
        ttk.Button(panel, text='Use Saudi calculation settings',
                   command=self.use_saudi_prayer_defaults).pack(anchor='w', pady=(4, 8))
        self.field(panel, 'Calculation method', self.prayer_method, list(self.prayer_methods.values()))
        self.field(panel, 'Asr rule', self.prayer_school, list(ASR_RULES.values()))
        ttk.Label(panel, text='The method mainly affects Fajr and Isha. The Asr rule changes Asr only.',
                  style='Hint.TLabel', wraplength=420, justify='left').pack(anchor='w')
        self.prayer_check_message = tk.StringVar(value='Check the city to review today’s five prayer times.')
        self.checked_prayer = None
        self.prayer_lookup_pending = False
        actions = ttk.Frame(panel, style='Panel.TFrame')
        actions.pack(anchor='w', pady=(8, 4))
        self.check_prayer_button = ttk.Button(actions, text='Check city', command=self.check_prayer_city)
        self.check_prayer_button.pack(side='left')
        self.accept_prayer_button = ttk.Button(actions, text='Accept these times', command=self.accept_prayer_times)
        self.accept_prayer_button.pack(side='left', padx=8)
        self.accept_prayer_button.state(['disabled'])
        ttk.Label(panel, textvariable=self.prayer_check_message, style='Hint.TLabel',
                  wraplength=390, justify='left').pack(anchor='w')
        for variable in (self.prayer_city, self.prayer_country, self.prayer_method, self.prayer_school):
            variable.trace_add('write', self.invalidate_prayer_check)

        for title, status, refresh in (
            ('Codex usage', self.codex_status, self.refresh_ai),
            ('Crypto prices', self.market_status, self.refresh_crypto),
            ('Now playing', self.media_status, None),
        ):
            ttk.Separator(panel).pack(fill='x', pady=7)
            row = ttk.Frame(panel, style='Panel.TFrame')
            row.pack(fill='x', padx=(0, 6))
            ttk.Label(row, text=title, style='Panel.TLabel').pack(side='left')
            if refresh:
                ttk.Button(row, text='Refresh', command=refresh).pack(side='right')
            ttk.Label(panel, textvariable=status, style='Hint.TLabel', wraplength=390).pack(anchor='w')

    def prayer_query(self):
        return (self.prayer_city.get().strip(), self.prayer_country.get().strip(),
                next(key for key, label in self.prayer_methods.items() if label == self.prayer_method.get()),
                next(key for key, label in ASR_RULES.items() if label == self.prayer_school.get()))

    def use_saudi_prayer_defaults(self):
        self.prayer_method.set(PRAYER_METHODS[4])
        self.prayer_school.set(ASR_RULES[0])

    def invalidate_prayer_check(self, *_):
        self.checked_prayer = None
        self.accept_prayer_button.state(['disabled'])
        self.prayer_check_message.set('Check the city to review today’s five prayer times.')

    def check_prayer_city(self):
        query = self.prayer_query()
        if self.prayer_lookup_pending:
            return
        if not all(query[:2]):
            self.prayer_check_message.set('Enter a city and country first.')
            return
        self.invalidate_prayer_check()
        self.prayer_lookup_pending = True
        self.check_prayer_button.state(['disabled'])
        self.prayer_check_message.set('Checking AlAdhan…')

        def receive(payload):
            self.prayer_lookup_pending = False
            self.check_prayer_button.state(['!disabled'])
            if query != self.prayer_query():
                return
            if payload:
                self.checked_prayer = (query, payload)
                self.prayer_check_message.set(describe_schedule(query, payload))
                self.accept_prayer_button.state(['!disabled'])
            else:
                self.prayer_check_message.set('Could not verify the city. Check the spelling and connection, then retry.')

        lookup_prayers(self.window, query, receive)

    def accept_prayer_times(self):
        if not self.checked_prayer or self.checked_prayer[0] != self.prayer_query():
            return
        query, payload = self.checked_prayer
        settings = read_settings()
        settings.update(zip(('prayer_city', 'prayer_country', 'prayer_method', 'prayer_school'), query))
        try:
            save_settings(settings)
        except OSError as exc:
            self.prayer_check_message.set(f'Could not save prayer settings: {exc}')
            return
        self.prayer_check_message.set('Accepted · ' + describe_schedule(query, payload))
        self.accept_prayer_button.state(['disabled'])
        self.notice.set('Prayer settings saved')

    def choose_accent(self):
        color=colorchooser.askcolor(self.accent,title='Display accent color')[1]
        if color: self.accent=color

    def add_widget(self):
        value = self.widget_choice.get()
        if self.selected.size() >= 8:
            self.notice.set('Remove a widget before adding another.')
            return
        if value not in self.selected.get(0, 'end'):
            self.selected.insert('end', value)
            self.selected.see('end')

    def remove_widget(self):
        selection=self.selected.curselection()
        if selection: self.selected.delete(selection[0])

    def move_widget(self,direction):
        selection=self.selected.curselection()
        if not selection: return
        index=selection[0]; target=index+direction
        if 0<=target<self.selected.size():
            value=self.selected.get(index); self.selected.delete(index); self.selected.insert(target,value)
            self.selected.selection_set(target)

    def load_preset(self):
        self.selected.delete(0,'end')
        for key in PRESETS[self.preset.get()]: self.selected.insert('end',WIDGETS[key])

    def request(self, filename, notice):
        try:
            OUT.mkdir(exist_ok=True)
            (OUT / filename).touch()
        except OSError as exc:
            self.notice.set(str(exc))
        else:
            self.notice.set(notice)

    def next_seinfeld(self):
        self.request('seinfeld-next.request', 'Next clip requested')

    def refresh_ai(self):
        self.request('ai-refresh.request', 'Codex refresh requested')

    def refresh_crypto(self):
        self.request('crypto-refresh.request', 'Crypto refresh requested')

    def collect_settings(self):
        settings=read_settings()
        page = next(key for key, name in PAGE_NAMES.items() if name == self.page_label.get())
        mode = next(key for key, name in MODES.items() if name == self.mode_label.get())
        city, country, method, school = self.prayer_query()
        settings.update(page=page,orientation=self.orientation.get(),network=self.network.get(),
                        brightness=self.brightness.get(),interval=float(self.interval.get()),
                        rotate_seconds=float(self.rotate_seconds.get()),message=self.message.get(),
                        mode=mode,image=self.image)
        labels={v:k for k,v in WIDGETS.items()}
        settings.update(theme=self.theme.get(),accent=self.accent,title=self.title.get(),
                        font_scale=float(self.font_scale.get()),card_count=max(2, self.selected.size()),
                        prayer_city=city,prayer_country=country,
                        prayer_method=method,prayer_school=school,
                        night_mode=self.night_mode.get(),
                        night_start=int(self.night_start.get()),
                        night_end=int(self.night_end.get()),
                        widgets=[labels[label] for label in self.selected.get(0,'end')],
                        enabled_pages=[p for p,var in self.enabled.items() if var.get()] or ['overview'])
        return settings

    def open_setup(self):
        if self.setup and self.setup.window.winfo_exists():
            self.setup.window.lift()
            return
        from dashboard_setup import GuidedSetup
        self.setup = GuidedSetup(self, read_settings())

    def finish_setup(self, settings):
        save_settings(settings)
        self.mode_label.set(MODES[settings['mode']])
        self.page_label.set(PAGE_NAMES[settings['page']])
        self.orientation.set(settings['orientation'])
        self.brightness.set(int(settings['brightness']))
        for key in ('theme', 'prayer_city', 'prayer_country'):
            getattr(self, key).set(str(settings[key]))
        self.prayer_method.set(self.prayer_methods[settings['prayer_method']])
        self.prayer_school.set(ASR_RULES[settings['prayer_school']])
        self.selected.delete(0, 'end')
        for key in settings['widgets']:
            self.selected.insert('end', WIDGETS[key])
        for key, var in self.enabled.items():
            var.set(key in settings['enabled_pages'])
        self.select_section('Display')
        self.start_worker()

    def show_image(self):
        path = filedialog.askopenfilename(title='Image for USB display',
                                          filetypes=[('Images', '*.png *.jpg *.jpeg *.bmp *.webp'),
                                                     ('All files', '*.*')])
        if path:
            self.image = path
            self.image_label.set(Path(path).name)

    @staticmethod
    def read_status():
        try:
            status = json.loads((OUT / 'dashboard-status.json').read_text(encoding='utf-8'))
            return status if isinstance(status, dict) else {}
        except (OSError, ValueError):
            return {}

    @staticmethod
    def active(status):
        return status.get('running') and time.time() - status.get('updated_at', 0) < 20

    def start(self):
        try:
            settings = self.collect_settings()
            prayer_keys = ('prayer_city', 'prayer_country', 'prayer_method', 'prayer_school')
            saved = read_settings()
            if self.prayer_query() != tuple(saved[key] for key in prayer_keys):
                self.select_section('Sources')
                raise ValueError('Check the city and accept the prayer times before applying the new source settings.')
            if settings['mode'] == 'image' and not Path(settings['image']).is_file():
                raise ValueError('Choose an existing image first.')
            save_settings(settings)
        except (OSError, ValueError, tk.TclError) as exc:
            messagebox.showerror('Could not save dashboard settings', str(exc))
            return
        self.start_worker()

    def start_worker(self):
        if self.active(self.read_status()):
            self.notice.set('Settings applied')
            return
        if self.child and self.child.poll() is None:
            self.notice.set('Dashboard is starting')
            return
        try:
            OUT.mkdir(exist_ok=True)
            python_bin = sys.executable
            startup_options = {}
            if os.name == 'nt':
                startupinfo = subprocess.STARTUPINFO()
                startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                startupinfo.wShowWindow = subprocess.SW_HIDE
                startup_options.update(startupinfo=startupinfo,
                                       creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                startup_options['start_new_session'] = True
            with (OUT / 'dashboard-launch.log').open('a', encoding='utf-8') as log:
                self.child = subprocess.Popen([python_bin, str(ROOT / 'pc_dashboard.py')], cwd=ROOT,
                                              stdout=log, stderr=log, **startup_options)
            self.notice.set('Starting dashboard…')
        except OSError as exc:
            messagebox.showerror('Dashboard could not start',str(exc))

    def stop(self):
        self.request('dashboard.stop', 'Stop requested')

    def poll(self):
        status = self.read_status()
        try:
            if self.active(status):
                if status.get('sleeping'):
                    self.status.set('Night mode')
                elif status.get('error') or not status.get('device'):
                    self.status.set('Waiting for USB display')
                    if status.get('error'):
                        self.live_label.set('Reconnect the display to resume')
                else:
                    self.status.set(f"Connected · {status['device']}")
            elif status.get('running'):
                self.status.set('Dashboard is not responding')
            else:
                self.status.set('Display stopped')
            mode = status.get('mode', 'dashboard')
            if status.get('device') and not status.get('error'):
                label = PAGE_NAMES.get(status.get('page'), 'Dashboard') if mode == 'dashboard' else MODES.get(mode, 'Dashboard')
                self.live_label.set(label if self.active(status) else f'Last frame · {label}')
            data = status.get('data') or {}
            ai = data.get('ai') or {}
            usage = []
            for slot, label in (('primary', '5h'), ('secondary', 'Week')):
                limit, _ = quota(ai, slot)
                if limit and limit.get('usedPercent') is not None:
                    usage.append(f"{label} {100 - limit['usedPercent']:.0f}% left")
            tokens, _ = today_tokens(ai)
            if tokens is not None:
                usage.append(f"{tokens:,} tokens today")
            crypto = data.get('crypto') or {}
            prices = []
            for key in ('btc', 'eth'):
                price = (crypto.get(key) or {}).get('price')
                if price is not None:
                    prices.append(f"{key.upper()} ${price:,.2f}")
            self.codex_status.set('  /  '.join(usage) or 'Unavailable')
            self.market_status.set('  /  '.join(prices) or 'Unavailable')
            media = data.get('media') or {}
            self.media_status.set(' · '.join(filter(None, (media.get('source'), media.get('title'))))
                                  or 'No media session reported')
            path = OUT / 'dashboard-live.png'
            modified = path.stat().st_mtime_ns
            if modified != self.last_preview:
                with Image.open(path) as source:
                    preview = source.copy()
                preview.thumbnail((290, 426), Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(preview)
                self.preview.configure(image=self.photo, text='')
                self.last_preview = modified
        except (OSError, ValueError):
            pass
        finally:
            self.window.after(800, self.poll)


if __name__=='__main__':
    root=tk.Tk(); app=Controls(root)
    if '--setup' in sys.argv or not SETTINGS.exists():
        root.after_idle(app.open_setup)
    elif '--start' in sys.argv:
        root.after(500,app.start)
    root.mainloop()
