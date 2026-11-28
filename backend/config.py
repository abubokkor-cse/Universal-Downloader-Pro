"""Paths and persistent user settings (output folder, browser cookies)."""
import json
import os

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BACKEND_DIR)
FRONTEND_DIR = os.path.join(PROJECT_DIR, 'frontend')
CONFIG_FILE = os.path.join(BACKEND_DIR, 'config.json')

DEFAULT_OUTPUT_FOLDER = os.path.expanduser('~/Downloads')


def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            return json.load(f)
    return {'output_folder': DEFAULT_OUTPUT_FOLDER}


def save_config(config):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(config, f, indent=2)


def get_output_folder(config=None):
    config = config or load_config()
    return config.get('output_folder', DEFAULT_OUTPUT_FOLDER)
