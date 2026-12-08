"""Guided setup for the desktop Control Center."""
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from display_layout import PAGE_NAMES
from dashboard_widgets import PRESETS, THEMES, WIDGETS
from pc_dashboard import PAGES, ROOT, render
from prayer_times import next_prayer
from prayer_lookup_ui import ASR_RULES, PRAYER_METHODS, describe_schedule, lookup_prayers
from usb_display import ORIENTATIONS, discover


STEP_TITLES = ('Connect the display', 'Choose a layout', 'Review and apply')
LAYOUT_HINTS = {
    'overview': 'See CPU, memory, graphics, and storage at a glance.',
    'media': 'See the current title, artwork, and playback progress from Windows media sessions.',
    'prayer': 'See prayer times and a countdown for the city you choose.',
    'auto': 'Cycle through the pages selected under Rotation.',
    'custom': 'Choose 2–8 widgets. The preview follows their display order.',
}
WIDGET_GROUPS = {
    'System': ('cpu', 'ram', 'gpu', 'storage', 'uptime', 'top_app', 'clock'),
    'Network': ('network', 'connections', 'network_app', 'ports'),
    'Crypto': ('btc_price', 'eth_price', 'crypto_highlow'),
    'Codex': ('codex_5h', 'codex_week', 'tokens_today', 'tokens_lifetime', 'streak',
              'tokens_input', 'tokens_output', 'tokens_cached'),
    'Developer': ('git_status', 'agent_status'),
    'Prayer and media': ('prayer_next', 'media_now'),
}


class GuidedSetup:
    def __init__(self, controls, settings):
        self.controls = controls
        self.settings = settings
        self.step = 0
        self.photo = None
        self.window = tk.Toplevel(controls.window)
        self.window.title('Guided setup · PC Info Display')
        self.window.geometry('860x600')
        self.window.minsize(800, 580)
        self.window.transient(controls.window)
        self.window.protocol('WM_DELETE_WINDOW', self.window.destroy)
        self.window.bind('<Escape>', lambda _: self.window.destroy())
        self.orientation = tk.StringVar(self.window, settings['orientation'])
        self.page = tk.StringVar(self.window, PAGE_NAMES[settings['page']])
        self.theme = tk.StringVar(self.window, settings['theme'])
        self.brightness = tk.StringVar(self.window, str(round(settings['brightness'])))
        self.city = tk.StringVar(self.window, settings['prayer_city'])
        self.country = tk.StringVar(self.window, settings['prayer_country'])
        self.preset = tk.StringVar(self.window, 'Keep current widgets')
        self.widgets = list(settings['widgets'])
        self.category = tk.StringVar(self.window, 'All categories')
        self.sort_order = tk.StringVar(self.window, 'A–Z')
        self.widget_choice = tk.StringVar(self.window)
        self.widget_count = tk.StringVar(self.window)
        self.prayer_result = None
        self.accepted_location = None
        self.prayer_pending = False
        self.prayer_message = tk.StringVar(self.window, 'Check the city to see today’s five prayer times.')
        self.rotation = {key: tk.BooleanVar(self.window, key in settings['enabled_pages']) for key in PAGES}
        self.connection = tk.StringVar(self.window)
        self.preview_note = tk.StringVar(self.window)

        shell = ttk.Frame(self.window, padding=18)
        shell.pack(fill='both', expand=True)
        self.progress = ttk.Label(shell, style='Muted.TLabel')
        self.progress.pack(anchor='w', pady=(0, 10))
        footer = ttk.Frame(shell)
        footer.pack(side='bottom', fill='x', pady=(12, 0))
        ttk.Button(footer, text='Cancel', command=self.window.destroy).pack(side='left')
        self.next_button = ttk.Button(footer, style='Primary.TButton', command=self.advance)
        self.next_button.pack(side='right')
        self.back_button = ttk.Button(footer, text='Back', command=self.back)
        self.back_button.pack(side='right', padx=8)

        form = ttk.Frame(shell, style='Panel.TFrame')
        form.pack(side='left', fill='both', expand=True)
        canvas = tk.Canvas(form, bg='#1b2330', highlightthickness=0)
        scrollbar = ttk.Scrollbar(form, orient='vertical', command=canvas.yview)
        scrollbar.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        self.panel = ttk.Frame(canvas, style='Panel.TFrame', padding=16)
        content = canvas.create_window(0, 0, window=self.panel, anchor='nw')
        self.panel.bind('<Configure>', lambda _: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda event: canvas.itemconfigure(content, width=event.width))
        self.canvas = canvas
        monitor = ttk.Frame(shell, style='Panel.TFrame', width=310, padding=14)
        monitor.pack(side='right', fill='y', padx=(12, 0))
        monitor.pack_propagate(False)
        ttk.Label(monitor, textvariable=self.preview_note, style='Hint.TLabel').pack(anchor='w')
        self.preview = ttk.Label(monitor, style='Panel.TLabel', anchor='center')
        self.preview.pack(fill='both', expand=True)

        for variable in (self.orientation, self.theme, *self.rotation.values()):
            variable.trace_add('write', self.update_preview)
        for variable in (self.city, self.country):
            variable.trace_add('write', self.location_changed)
        self.check_connection()
        self.show_step()
        self.window.grab_set()

    def key(self):
        return next(key for key, label in PAGE_NAMES.items() if label == self.page.get())

    def draft(self):
        widgets = self.widgets if self.uses_custom() else self.settings['widgets']
        return {**self.settings, 'mode': 'dashboard', 'page': self.key(),
                'orientation': self.orientation.get(), 'theme': self.theme.get(),
                'enabled_pages': [key for key, enabled in self.rotation.items() if enabled.get()],
                'widgets': list(widgets), 'card_count': len(widgets) if self.uses_custom() else self.settings['card_count'],
                'prayer_city': self.city.get().strip(),
                'prayer_country': self.country.get().strip()}

    def uses_custom(self):
        return self.key() == 'custom' or (self.key() == 'auto' and self.rotation['custom'].get())

    def check_connection(self):
        try:
            devices = discover()
        except OSError:
            self.connection.set('USB scan unavailable. You can continue and connect later.')
        else:
            if len(devices) == 1:
                self.connection.set(f'Display detected · {devices[0].device}')
            elif devices:
                self.connection.set('Multiple displays detected. Connect just one before applying.')
            else:
                self.connection.set('No display detected. You can continue and connect later.')

    def show_step(self):
        self.canvas.yview_moveto(0)
        for child in self.panel.winfo_children():
            child.destroy()
        self.progress.configure(text=f'Step {self.step + 1} of {len(STEP_TITLES)}')
        self.back_button.state(['disabled' if self.step == 0 else '!disabled'])
        self.next_button.configure(text='Apply & start' if self.step == 2 else 'Continue')
        hints = (
            'Plug in your Turing display and choose the orientation that matches its position.',
            'Pick a page to show when the display starts.',
            'Adjust the appearance, then save your setup and start the display.',
        )
        self.controls.heading(self.panel, STEP_TITLES[self.step], hints[self.step])
        field = self.controls.field
        if self.step == 0:
            ttk.Label(self.panel, textvariable=self.connection, style='Hint.TLabel',
                      wraplength=355).pack(anchor='w', pady=(0, 8))
            ttk.Button(self.panel, text='Check again', command=self.check_connection).pack(anchor='w', pady=(0, 12))
            field(self.panel, 'Orientation', self.orientation, tuple(ORIENTATIONS))
        elif self.step == 1:
            picker = field(self.panel, 'Layout', self.page, [PAGE_NAMES[key] for key in (*PAGES, 'auto')])
            picker.bind('<<ComboboxSelected>>', lambda _: self.show_step())
            key = self.key()
            ttk.Label(self.panel, text=LAYOUT_HINTS.get(key, f'Keep {PAGE_NAMES[key]} on the display.'),
                      style='Hint.TLabel', wraplength=355).pack(anchor='w', pady=(6, 10))
            if key == 'auto':
                options = ttk.Frame(self.panel, style='Panel.TFrame')
                options.pack(fill='x')
                for index, name in enumerate(PAGES):
                    ttk.Checkbutton(options, text=PAGE_NAMES[name], variable=self.rotation[name],
                                    style='Panel.TCheckbutton', command=self.show_step
                                    ).grid(row=index // 2, column=index % 2, sticky='w')
            self.prayer_fields = ttk.Frame(self.panel, style='Panel.TFrame')
            for label, variable in (('Prayer city', self.city), ('Prayer country', self.country)):
                field(self.prayer_fields, label, variable)
            method = self.settings['prayer_method']
            ttk.Label(self.prayer_fields,
                      text=f"{PRAYER_METHODS.get(method, f'Legacy method ({method})')} · "
                           f"{ASR_RULES[self.settings['prayer_school']]}",
                      style='Hint.TLabel', wraplength=390).pack(anchor='w')
            actions = ttk.Frame(self.prayer_fields, style='Panel.TFrame')
            actions.pack(fill='x', pady=5)
            ttk.Button(actions, text='Check city', command=self.check_city).pack(side='left')
            self.accept_prayer = ttk.Button(actions, text='Accept these times', command=self.confirm_prayer)
            self.accept_prayer.pack(side='left', padx=8)
            ttk.Label(self.prayer_fields, textvariable=self.prayer_message, style='Hint.TLabel',
                      wraplength=435, justify='left').pack(anchor='w')
            self.update_prayer_fields()
            self.refresh_prayer_confirmation()
            if self.uses_custom():
                self.build_widget_picker()
            picker.focus_set()
        else:
            ttk.Label(self.panel, text=f'{self.page.get()} · {self.orientation.get()}',
                      style='Hint.TLabel').pack(anchor='w', pady=(0, 10))
            field(self.panel, 'Theme', self.theme, list(THEMES))
            field(self.panel, 'Brightness (%)', self.brightness, bounds=(0, 100))
            if self.uses_custom():
                ttk.Label(self.panel, text=f'{len(self.widgets)} widgets · shown in preview order',
                          style='Hint.TLabel').pack(anchor='w', pady=8)
        self.update_preview()

    def update_preview(self, *_):
        draft = self.draft()
        size = (480, 320) if 'landscape' in draft['orientation'] else (320, 480)
        page = draft['page']
        if page == 'auto':
            page = ('custom' if self.uses_custom() else
                    'prayer' if self.rotation['prayer'].get() else next(iter(draft['enabled_pages']), 'overview'))
        if page == 'seinfeld':
            # An installed preview keeps guided setup independent of the running playlist.
            name = 'dashboard-seinfeld-landscape.png' if size[0] > size[1] else 'dashboard-seinfeld.png'
            try:
                with Image.open(ROOT / 'docs' / 'screenshots' / name) as source:
                    frame = source.copy()
            except OSError:
                self.preview.configure(image='', text='Preview unavailable')
                self.preview_note.set('Seinfeld TV')
                return
        else:
            data = sample_data(draft)
            if page == 'prayer':
                location = f"{draft['prayer_city']}, {draft['prayer_country']}"
                data['prayer'] = {'location': location, 'error': 'Check city to load prayer times'}
                if self.prayer_result:
                    data['prayer'] = {**(next_prayer(self.prayer_result) or {}),
                                      'location': location, 'date': self.prayer_result['date']}
            frame = render(data, page, size, draft)
        frame.thumbnail((282, 350), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(frame, master=self.window)
        self.preview.configure(image=self.photo, text='')
        caption = 'Checked schedule' if page == 'prayer' and self.prayer_result else 'Preview'
        self.preview_note.set(f'{caption} · {PAGE_NAMES[page]}')

    def update_prayer_fields(self):
        key = self.key()
        if key == 'prayer' or (key == 'auto' and self.rotation['prayer'].get()):
            self.prayer_fields.pack(fill='x', pady=(6, 0))
        else:
            self.prayer_fields.pack_forget()

    def location_key(self):
        return self.city.get().strip(), self.country.get().strip()

    def location_changed(self, *_):
        self.prayer_result = self.accepted_location = None
        self.prayer_message.set('Check the city to see today’s five prayer times.')
        self.refresh_prayer_confirmation()
        self.update_preview()

    def refresh_prayer_confirmation(self):
        if self.step == 1 and hasattr(self, 'accept_prayer') and self.accept_prayer.winfo_exists():
            self.accept_prayer.state(['!disabled' if self.prayer_result else 'disabled'])

    def check_city(self):
        location = self.location_key()
        if self.prayer_pending:
            return
        if not all(location):
            self.prayer_message.set('Enter a city and country first.')
            return
        self.prayer_result = self.accepted_location = None
        self.prayer_pending = True
        self.prayer_message.set('Checking AlAdhan…')
        self.refresh_prayer_confirmation()
        self.update_preview()
        method, school = self.settings['prayer_method'], self.settings['prayer_school']

        def receive(payload):
            self.prayer_pending = False
            if location != self.location_key():
                return
            self.prayer_result = payload
            if payload:
                self.prayer_message.set(describe_schedule(location, payload))
            else:
                self.prayer_message.set('Could not verify this city. Check the spelling and connection, then retry.')
            self.refresh_prayer_confirmation()
            self.update_preview()

        lookup_prayers(self.window, (*location, method, school), receive)

    def confirm_prayer(self):
        if self.prayer_result:
            self.accepted_location = self.location_key()
            self.prayer_message.set('Accepted · ' + self.prayer_message.get().removeprefix('Accepted · '))

    def build_widget_picker(self):
        row = ttk.Frame(self.panel, style='Panel.TFrame')
        row.pack(fill='x', pady=3)
        for variable, choices, width in (
            (self.category, ('All categories', *WIDGET_GROUPS), 19),
            (self.sort_order, ('A–Z', 'Z–A'), 6),
        ):
            box = ttk.Combobox(row, textvariable=variable, values=choices, width=width, state='readonly')
            box.pack(side='left', padx=(0, 6))
            box.bind('<<ComboboxSelected>>', lambda _: self.update_catalog())
        preset = ttk.Combobox(row, textvariable=self.preset, state='readonly',
                              values=('Keep current widgets', *PRESETS), width=17)
        preset.pack(side='left')
        preset.bind('<<ComboboxSelected>>', self.load_widget_preset)
        row = ttk.Frame(self.panel, style='Panel.TFrame')
        row.pack(fill='x', pady=5)
        self.catalog = ttk.Combobox(row, textvariable=self.widget_choice, state='readonly')
        self.catalog.pack(side='left', fill='x', expand=True)
        ttk.Button(row, text='Add', command=self.add_widget).pack(side='left', padx=(6, 0))
        ttk.Label(self.panel, textvariable=self.widget_count, style='Hint.TLabel').pack(anchor='w')
        self.widget_list = tk.Listbox(self.panel, height=8, exportselection=False,
                                     bg='#111923', fg='#edf2f9', selectbackground='#30554f')
        self.widget_list.pack(fill='x', pady=4)
        actions = ttk.Frame(self.panel, style='Panel.TFrame')
        actions.pack(anchor='w')
        for label, move in (('Move up', -1), ('Move down', 1), ('Remove', 0)):
            ttk.Button(actions, text=label, command=lambda direction=move: self.reorder_widget(direction)
                       ).pack(side='left', padx=(0, 6))
        self.update_widget_list()

    def update_catalog(self):
        keys = WIDGET_GROUPS.get(self.category.get(), WIDGETS)
        labels = sorted((WIDGETS[key] for key in keys if key not in self.widgets),
                        key=str.casefold, reverse=self.sort_order.get() == 'Z–A')
        self.catalog.configure(values=labels)
        if self.widget_choice.get() not in labels:
            self.widget_choice.set(labels[0] if labels else '')

    def update_widget_list(self, index=None):
        self.widget_list.delete(0, 'end')
        for number, key in enumerate(self.widgets, 1):
            self.widget_list.insert('end', f'{number}. {WIDGETS[key]}')
        if index is not None:
            self.widget_list.selection_set(index)
        self.widget_count.set(f'{len(self.widgets)} selected · 2–8 cards')
        self.update_catalog()
        self.update_preview()

    def add_widget(self):
        key = next((key for key, label in WIDGETS.items() if label == self.widget_choice.get()), None)
        if key and key not in self.widgets and len(self.widgets) < 8:
            self.widgets.append(key)
            self.update_widget_list(len(self.widgets) - 1)

    def reorder_widget(self, direction):
        selection = self.widget_list.curselection()
        if not selection:
            return
        index = selection[0]
        target = index + direction
        if direction and 0 <= target < len(self.widgets):
            self.widgets[index], self.widgets[target] = self.widgets[target], self.widgets[index]
            self.update_widget_list(target)
        elif not direction:
            self.widgets.pop(index)
            self.update_widget_list(min(index, len(self.widgets) - 1) if self.widgets else None)

    def load_widget_preset(self, *_):
        self.widgets = list(PRESETS.get(self.preset.get(), self.settings['widgets']))
        self.update_widget_list()

    def back(self):
        self.step -= 1
        self.show_step()

    def advance(self):
        draft = self.draft()
        if self.step == 1:
            if draft['page'] == 'auto' and not draft['enabled_pages']:
                messagebox.showerror('Choose rotation pages', 'Select at least one page.', parent=self.window)
                return
            needs_prayer = draft['page'] == 'prayer' or (draft['page'] == 'auto' and 'prayer' in draft['enabled_pages'])
            if needs_prayer and not (draft['prayer_city'] and draft['prayer_country']):
                messagebox.showerror('Choose a prayer location', 'Enter a city and country.', parent=self.window)
                return
            if needs_prayer and self.accepted_location != self.location_key():
                messagebox.showerror('Confirm prayer times', 'Check the city and accept the five returned times.', parent=self.window)
                return
            if self.uses_custom() and not 2 <= len(self.widgets) <= 8:
                messagebox.showerror('Choose widgets', 'Select between 2 and 8 widgets.', parent=self.window)
                return
        if self.step < 2:
            self.step += 1
            self.show_step()
            return
        if not draft['enabled_pages']:
            draft['enabled_pages'] = list(self.settings['enabled_pages'])
        try:
            brightness = int(self.brightness.get())
            if not 0 <= brightness <= 100:
                raise ValueError
        except ValueError:
            messagebox.showerror('Check brightness', 'Enter a whole number from 0 to 100.', parent=self.window)
            return
        draft['brightness'] = brightness
        try:
            self.controls.finish_setup(draft)
        except OSError as exc:
            messagebox.showerror('Could not save setup', str(exc), parent=self.window)
            return
        self.window.destroy()


def sample_data(settings):
    """Representative local data for previews, including when USB is disconnected."""
    net = {'name': 'Wi-Fi', 'ip': '192.0.2.10', 'speed': 866, 'rx': 850_000, 'tx': 42_000, 'up': True}
    prayers = dict(zip(('Fajr', 'Dhuhr', 'Asr', 'Maghrib', 'Isha'),
                       ('05:12', '12:08', '15:24', '17:45', '19:15')))
    return {
        'host': 'Your PC', 'time': '14:36', 'cpu': 28, 'cpu_name': 'Example processor',
        'cores': 8, 'threads': 16, 'history': [12, 24, 16, 35, 28],
        'ram_percent': 43, 'ram_used': 14 * 2**30, 'ram_total': 32 * 2**30,
        'gpu': None, 'disk_free': 240 * 2**30, 'disk_percent': 56, 'uptime': 14200,
        'network': net, 'interfaces': [net], 'processes': [], 'cpu_processes': [],
        'process_count': 0, 'connections': {'established': 22, 'listening': 4},
        'prayer': {'times': prayers, 'next_name': 'Asr', 'next_time': '15:24', 'remaining': '48m',
                   'location': f"{settings['prayer_city']}, {settings['prayer_country']}"},
        'media': {'title': 'A walk through the city at night', 'artist': 'Example video',
                  'source': 'Media player', 'status': 'Playing', 'position': 192, 'duration': 600},
    }
