"""Persistent settings management."""

import json
import os
from pathlib import Path

DEFAULT_SETTINGS = {
    "selected_sources": [],       # List of NDI source names to display
    "companion_port": 8080,       # HTTP port for Companion integration
    "output_ndi_name": "NDI Multiview Output",
    "multiview_columns": 2,       # Columns in multiview grid
    "clock_format": "%H:%M:%S",
    "clock_date_format": "%A %d %B %Y",
    "output_width": 1920,
    "output_height": 1080,
    "output_fps": 25,
    "background_color": "#1a1a2e",
    "border_color": "#16213e",
    "active_border_color": "#e94560",
    "label_color": "#ffffff",
    "clock_color": "#00d2ff",
    "font_size_label": 14,
    "font_size_clock": 48,
}

SETTINGS_PATH = Path.home() / ".ndi_multiview" / "settings.json"


class SettingsManager:
    def __init__(self):
        self._settings = dict(DEFAULT_SETTINGS)
        self._load()

    def _load(self):
        if SETTINGS_PATH.exists():
            try:
                with open(SETTINGS_PATH) as f:
                    saved = json.load(f)
                self._settings.update(saved)
            except Exception as e:
                print(f"[Settings] Failed to load: {e}")

    def save(self):
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(SETTINGS_PATH, "w") as f:
            json.dump(self._settings, f, indent=2)

    def get(self, key, default=None):
        return self._settings.get(key, default if default is not None else DEFAULT_SETTINGS.get(key))

    def set(self, key, value):
        self._settings[key] = value
        self.save()

    def all(self):
        return dict(self._settings)
