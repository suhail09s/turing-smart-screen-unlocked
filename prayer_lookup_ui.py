"""Nonblocking prayer lookup shared by the Control Center and Guided Setup."""
from queue import Empty, Queue
from threading import Thread

from prayer_times import fetch_prayer_schedule


PRAYER_METHODS = {
    4: 'Umm Al-Qura (Saudi Arabia)',
    3: 'Muslim World League',
    2: 'ISNA (North America)',
    5: 'Egyptian General Authority of Survey',
    1: 'University of Islamic Sciences (Karachi)',
    0: 'Shia Ithna-Ashari (Leva Institute, Qum)',
    7: 'Institute of Geophysics (Tehran)',
    8: 'Gulf Region',
    9: 'Kuwait',
    10: 'Qatar',
    11: 'MUIS (Singapore)',
    12: 'Union of Islamic Organizations (France)',
    13: 'Diyanet (Türkiye)',
    14: 'Spiritual Administration of Muslims (Russia)',
    15: 'Moonsighting Committee Worldwide',
    16: 'Dubai',
    17: 'JAKIM (Malaysia)',
    18: 'Tunisia',
    19: 'Algeria',
    20: 'Kemenag (Indonesia)',
    21: 'Morocco',
    22: 'Islamic Community of Lisbon (Portugal)',
    23: 'Ministry of Awqaf (Jordan)',
}
ASR_RULES = {0: 'Standard (Shafi‘i, Maliki, Hanbali)', 1: 'Hanafi (later Asr)'}


def lookup_prayers(window, query, on_result):
    result = Queue()

    def fetch():
        try:
            result.put(fetch_prayer_schedule(*query))
        except Exception:
            result.put(None)

    def receive():
        try:
            payload = result.get_nowait()
        except Empty:
            window.after(100, receive)
        else:
            on_result(payload)

    Thread(target=fetch, daemon=True).start()
    window.after(100, receive)


def describe_schedule(location, payload):
    times = payload['times']
    return (f"{', '.join(location[:2])} · {payload['date']}\n"
            f"Fajr {times['Fajr']}    Dhuhr {times['Dhuhr']}    Asr {times['Asr']}\n"
            f"Maghrib {times['Maghrib']}    Isha {times['Isha']}")
