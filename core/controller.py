import time
import ctypes
from ctypes import wintypes
from typing import Optional, Tuple
import pydirectinput

# 1. Enable DPI Awareness so screen pixel coordinates match mouse coordinates 1:1
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32

# Configure PyDirectInput
pydirectinput.PAUSE = 0.05
pydirectinput.FAILSAFE = True

# Windows SendInput structures
INPUT_KEYBOARD = 1
INPUT_MOUSE = 0
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_ABSOLUTE = 0x8000


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong)
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_ulonglong)
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD)
    ]


class INPUT(ctypes.Structure):
    class _INPUT(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]
    _anonymous_ = ("_input",)
    _fields_ = [("type", wintypes.DWORD), ("_input", _INPUT)]


def send_unicode_char(char: str) -> None:
    for code_pt in [ord(c) for c in char]:
        down = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(wVk=0, wScan=code_pt, dwFlags=KEYEVENTF_UNICODE, time=0, dwExtraInfo=0)
        )
        up = INPUT(
            type=INPUT_KEYBOARD,
            ki=KEYBDINPUT(wVk=0, wScan=code_pt, dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, time=0, dwExtraInfo=0)
        )
        user32.SendInput(1, ctypes.byref(down), ctypes.sizeof(INPUT))
        time.sleep(0.02)
        user32.SendInput(1, ctypes.byref(up), ctypes.sizeof(INPUT))
        time.sleep(0.02)


class InputController:
    def __init__(self):
        pass

    def get_screen_resolution(self) -> Tuple[int, int]:
        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        return (max(1, sw), max(1, sh))

    def move_mouse(self, x: int, y: int, smooth: bool = False) -> None:
        sw, sh = self.get_screen_resolution()
        if smooth:
            curr_point = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(curr_point))
            curr_x, curr_y = curr_point.x, curr_point.y
            steps = 10
            for i in range(1, steps + 1):
                nx = int(curr_x + (x - curr_x) * (i / steps))
                ny = int(curr_y + (y - curr_y) * (i / steps))
                user32.SetCursorPos(nx, ny)
                norm_x = int(nx * 65535 / sw)
                norm_y = int(ny * 65535 / sh)
                user32.mouse_event(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, norm_x, norm_y, 0, 0)
                time.sleep(0.008)
        else:
            user32.SetCursorPos(x, y)
            norm_x = int(x * 65535 / sw)
            norm_y = int(y * 65535 / sh)
            user32.mouse_event(MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, norm_x, norm_y, 0, 0)

    def click(self, x: Optional[int] = None, y: Optional[int] = None, hold_ms: int = 90) -> None:
        sw, sh = self.get_screen_resolution()
        if x is not None and y is not None:
            self.move_mouse(x, y, smooth=True)
            time.sleep(0.06)
            target_x, target_y = x, y
        else:
            curr_point = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(curr_point))
            target_x, target_y = curr_point.x, curr_point.y

        norm_x = int(target_x * 65535 / sw)
        norm_y = int(target_y * 65535 / sh)

        # 1. Update OS cursor position
        user32.SetCursorPos(target_x, target_y)

        # 2. Send Mouse Down via SendInput with exact normalized coordinates
        input_down = INPUT(
            type=INPUT_MOUSE,
            mi=MOUSEINPUT(dx=norm_x, dy=norm_y, mouseData=0, dwFlags=MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTDOWN, time=0, dwExtraInfo=0)
        )
        user32.SendInput(1, ctypes.byref(input_down), ctypes.sizeof(INPUT))

        # Secondary fallback for DirectInput/RawInput games
        user32.mouse_event(MOUSEEVENTF_LEFTDOWN, norm_x, norm_y, 0, 0)

        # Human-like hold duration so game loop catches the click
        time.sleep(max(0.06, hold_ms / 1000.0))

        # 3. Send Mouse Up
        input_up = INPUT(
            type=INPUT_MOUSE,
            mi=MOUSEINPUT(dx=norm_x, dy=norm_y, mouseData=0, dwFlags=MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_MOVE | MOUSEEVENTF_LEFTUP, time=0, dwExtraInfo=0)
        )
        user32.SendInput(1, ctypes.byref(input_up), ctypes.sizeof(INPUT))
        user32.mouse_event(MOUSEEVENTF_LEFTUP, norm_x, norm_y, 0, 0)

        time.sleep(0.06)

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None) -> None:
        self.click(x, y, hold_ms=80)
        time.sleep(0.08)
        self.click(x, y, hold_ms=80)

    def clear_field(self) -> None:
        pydirectinput.keyDown("ctrl")
        time.sleep(0.05)
        pydirectinput.press("a")
        time.sleep(0.05)
        pydirectinput.keyUp("ctrl")
        time.sleep(0.08)
        pydirectinput.press("backspace")
        time.sleep(0.08)

    def type_string(self, text: str, delay_ms: int = 35, method: str = "directinput") -> None:
        delay_sec = max(0.02, delay_ms / 1000.0)

        for char in text:
            if method == "directinput":
                if char.isupper():
                    pydirectinput.keyDown("shift")
                    time.sleep(0.02)
                    pydirectinput.press(char.lower())
                    time.sleep(0.02)
                    pydirectinput.keyUp("shift")
                elif char == "_":
                    pydirectinput.keyDown("shift")
                    time.sleep(0.02)
                    pydirectinput.press("-")
                    time.sleep(0.02)
                    pydirectinput.keyUp("shift")
                elif char.lower() in pydirectinput.KEYBOARD_MAPPING or char in pydirectinput.KEYBOARD_MAPPING:
                    pydirectinput.press(char.lower())
                else:
                    send_unicode_char(char)
            else:
                send_unicode_char(char)

            time.sleep(delay_sec)

    def press_key(self, key_name: str, hold_sec: float = 0.08) -> None:
        pydirectinput.keyDown(key_name)
        time.sleep(hold_sec)
        pydirectinput.keyUp(key_name)

    def send_confirm(self, confirm_pos: Optional[Tuple[int, int]] = None, method: str = "both") -> None:
        if method in ("space", "both"):
            self.press_key("space", hold_sec=0.1)
            time.sleep(0.12)

        if method in ("click", "both") and confirm_pos is not None:
            cx, cy = confirm_pos
            self.click(cx, cy, hold_ms=90)
            time.sleep(0.1)

    def press_esc(self) -> None:
        self.press_key("esc", hold_sec=0.08)
