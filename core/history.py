import os
import sys
import json
import time
from typing import Dict, Any, Set, Optional, List


def get_history_file() -> str:
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "redeemed_codes.json")


HISTORY_FILE = get_history_file()


def load_history() -> Dict[str, Dict[str, Any]]:
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_history(history: Dict[str, Dict[str, Any]]) -> None:
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(history, f, indent=4, ensure_ascii=False)
    except Exception as e:
        print(f"Error saving history: {e}")


def mark_as_redeemed(code: str, status: str = "success") -> None:
    code_clean = code.strip().upper()
    if not code_clean:
        return
    history = load_history()
    history[code_clean] = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "status": status
    }
    save_history(history)


def unmark_as_redeemed(code: str) -> bool:
    code_clean = code.strip().upper()
    history = load_history()
    if code_clean in history:
        del history[code_clean]
        save_history(history)
        return True
    return False


def mark_multiple_as_redeemed(codes: List[str], status: str = "manual") -> int:
    history = load_history()
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    count = 0
    for code in codes:
        clean = code.strip().upper()
        if clean:
            history[clean] = {
                "timestamp": now_str,
                "status": status
            }
            count += 1
    save_history(history)
    return count


def unmark_multiple_as_redeemed(codes: List[str]) -> int:
    history = load_history()
    count = 0
    for code in codes:
        clean = code.strip().upper()
        if clean in history:
            del history[clean]
            count += 1
    if count > 0:
        save_history(history)
    return count


def is_redeemed(code: str) -> bool:
    code_clean = code.strip().upper()
    history = load_history()
    return code_clean in history


def get_redeemed_codes() -> Set[str]:
    history = load_history()
    return set(history.keys())


def clear_history() -> None:
    if os.path.exists(HISTORY_FILE):
        try:
            os.remove(HISTORY_FILE)
        except Exception:
            pass
