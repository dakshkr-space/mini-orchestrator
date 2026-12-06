"""Load config/settings.yaml. Everyone imports: from config.loader import load_settings"""
import os

import yaml

DEFAULT_PATH = os.path.join(os.path.dirname(__file__), "settings.yaml")


def load_settings(path: str | None = None) -> dict:
    with open(path or os.getenv("SETTINGS_PATH", DEFAULT_PATH)) as f:
        return yaml.safe_load(f)
