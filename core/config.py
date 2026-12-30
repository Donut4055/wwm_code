import json
import os
import sys

DEFAULT_CONFIG = {
    "typing_delay_ms": 35,
    "wait_after_open_sec": 0.8,
    "wait_after_confirm_sec": 2.0,
    "countdown_sec": 2.0,
    "confidence_threshold": 0.70,
    "skip_already_redeemed": True,
    "action_method": "directinput",
    "submit_method": "both",
    "close_after_confirm": False,
    "manual_mode": False,
    "manual_coords": {
        "menu_exchange_btn": [0, 0],
        "dialog_input_box": [0, 0],
        "dialog_confirm_btn": [0, 0]
    },
    "hotkeys": {
        "start_batch": "F8",
        "single_code": "F9",
        "stop": "F10",
        "test_scan": "F7"
    }
}


def get_config_file() -> str:
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "config.json")


CONFIG_FILE = get_config_file()


def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                config = DEFAULT_CONFIG.copy()
                config.update(data)
                return config
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()


def save_config(config: dict) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving config: {e}")
